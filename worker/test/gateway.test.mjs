// Security gates of worker/src/index.js: webhook signatures, GitHub OIDC verification and the
// remote-run callback. index.js imports "cloudflare:workers", which exists only in the Workers
// runtime, so a loader hook supplies a stub before it is imported.
import assert from "node:assert/strict";
import { createHmac, generateKeyPairSync, sign as nodeSign } from "node:crypto";
import { register } from "node:module";
import test, { beforeEach } from "node:test";

register(
  "data:text/javascript," + encodeURIComponent(`
    export async function resolve(specifier, context, next) {
      if (specifier === "cloudflare:workers") return { url: "data:text/javascript,export class WorkerEntrypoint {}; export class DurableObject {}", shortCircuit: true };
      return next(specifier, context);
    }`),
  import.meta.url,
);
const { default: worker } = await import("../src/index.js");
const { createRemoteRunToken } = await import("../src/remote-run.js");
const { forgetReleaseLookups, RELEASE_LOOKUP_TTL_SECONDS } = await import("../src/release-lookup.js");

// /download/<repository> keeps a successful release lookup for a minute; each test starts cold.
beforeEach(() => forgetReleaseLookups());

const ENV = { DISPATCH_TOKEN: "dispatch-secret" };
const ORIGIN = "https://gateway.test";

function webhookSecret(token = ENV.DISPATCH_TOKEN) {
  return createHmac("sha256", token).update("HereLiesAz/workflows:webhook-signing:v1").digest("hex");
}
function signBody(body, secret = webhookSecret()) {
  return "sha256=" + createHmac("sha256", secret).update(body).digest("hex");
}
function webhook(body, headers = {}) {
  return new Request(`${ORIGIN}/webhook`, { method: "POST", headers: { "X-GitHub-Event": "ping", ...headers }, body });
}

test("/webhook rejects a missing, malformed, wrong-secret or tampered signature", async () => {
  const body = JSON.stringify({ zen: "Keep it logically awesome." });
  const cases = [
    {},
    { "X-Hub-Signature-256": "nope" },
    { "X-Hub-Signature-256": "sha256=zz" },
    { "X-Hub-Signature-256": "sha256=" + "0".repeat(64) },
    { "X-Hub-Signature-256": signBody(body, webhookSecret("another-token")) },
    { "X-Hub-Signature-256": signBody(body, "dispatch-secret") }, // the raw token is not the signing key
    { "X-Hub-Signature-256": signBody(body + " ") }, // signature of a different body
  ];
  for (const headers of cases) {
    const response = await worker.fetch(webhook(body, headers), ENV);
    assert.equal(response.status, 401, JSON.stringify(headers));
  }
});

test("/webhook refuses an oversized body before reading or verifying it, declared or not", async () => {
  const big = "x".repeat(5 * 1024 * 1024 + 1);
  const declared = webhook(big, { "Content-Length": String(big.length) });
  assert.equal((await worker.fetch(declared, ENV)).status, 413);
  const chunked = new Request(`${ORIGIN}/webhook`, {
    method: "POST",
    headers: { "X-GitHub-Event": "ping" },
    body: new ReadableStream({ start(c) { c.enqueue(new TextEncoder().encode(big)); c.close(); } }),
    duplex: "half",
  });
  assert.equal((await worker.fetch(chunked, ENV)).status, 413);
});

test("/webhook accepts the derived-secret signature and answers a ping", async () => {
  const body = JSON.stringify({ zen: "Design for failure." });
  const response = await worker.fetch(webhook(body, { "X-Hub-Signature-256": signBody(body) }), ENV);
  assert.equal(response.status, 200);
  assert.deepEqual(await response.json(), { ok: true, pong: true, zen: "Design for failure." });
});

test("/webhook with a valid signature still needs an event header and JSON", async () => {
  const body = "not json";
  const sig = { "X-Hub-Signature-256": signBody(body) };
  assert.equal((await worker.fetch(webhook(body, sig), ENV)).status, 400);
  const noEvent = new Request(`${ORIGIN}/webhook`, { method: "POST", headers: sig, body });
  assert.equal((await worker.fetch(noEvent, ENV)).status, 400);
});

test("/webhook fails closed when the Worker has no DISPATCH_TOKEN", async () => {
  const body = "{}";
  assert.equal((await worker.fetch(webhook(body, { "X-Hub-Signature-256": signBody(body) }), {})).status, 500);
});

// ---- GitHub OIDC (exercised through /remote-run/start) ----

const { publicKey, privateKey } = generateKeyPairSync("rsa", { modulusLength: 2048 });
const other = generateKeyPairSync("rsa", { modulusLength: 2048 });
const KID = "test-kid";
const JWKS = { keys: [{ ...publicKey.export({ format: "jwk" }), kid: KID, use: "sig", alg: "RS256" }] };

function jwt({ header = {}, claims = {}, key = privateKey } = {}) {
  const now = Math.floor(Date.now() / 1000);
  const h = Buffer.from(JSON.stringify({ alg: "RS256", kid: KID, typ: "JWT", ...header })).toString("base64url");
  const c = Buffer.from(JSON.stringify({
    iss: "https://token.actions.githubusercontent.com",
    aud: "hereliesaz-workflows",
    exp: now + 600,
    repository: "HereLiesAz/workflows",
    repository_owner_id: "103241502",
    workflow_ref: "HereLiesAz/workflows/.github/workflows/ci-validation.yml@refs/heads/main",
    ...claims,
  })).toString("base64url");
  const signature = nodeSign("sha256", Buffer.from(`${h}.${c}`), key).toString("base64url");
  return `${h}.${c}.${signature}`;
}

async function start(token, { jwks = JWKS } = {}) {
  const realFetch = globalThis.fetch;
  globalThis.fetch = async (url) => {
    if (String(url).includes("/.well-known/jwks")) return new Response(JSON.stringify(jwks), { status: 200 });
    throw new Error(`unexpected network call ${url}`);
  };
  try {
    return await worker.fetch(new Request(`${ORIGIN}/remote-run/start`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      body: "{}",
    }), ENV);
  } finally {
    globalThis.fetch = realFetch;
  }
}

async function errorOf(response) {
  return (await response.json()).error;
}

test("OIDC: a correctly signed token from the central CI workflow passes verification", async () => {
  // Verification succeeded when the request reaches body validation (400), not an auth error.
  const response = await start(jwt());
  assert.equal(response.status, 400);
  assert.match(await errorOf(response), /target_repository is invalid/);
});

test("OIDC: bad structure, algorithm, issuer, audience, expiry and signature are all 401", async () => {
  const now = Math.floor(Date.now() / 1000);
  const cases = [
    ["not-a-jwt", /Malformed OIDC token/],
    [jwt({ header: { alg: "HS256" } }), /Unsupported OIDC signing key/],
    [jwt({ header: { alg: "none" } }), /Unsupported OIDC signing key/],
    [jwt({ header: { kid: undefined } }), /Unsupported OIDC signing key/],
    [jwt({ claims: { iss: "https://evil.example" } }), /Unexpected OIDC issuer/],
    [jwt({ claims: { aud: "someone-else" } }), /Unexpected OIDC audience/],
    [jwt({ claims: { exp: now - 3600 } }), /Expired OIDC token/],
    [jwt({ claims: { exp: undefined } }), /Expired OIDC token/],
    [jwt({ claims: { nbf: now + 3600 } }), /not valid yet/],
    [jwt({ key: other.privateKey }), /Invalid GitHub OIDC signature/],
    [jwt({ header: { kid: "unknown-kid" } }), /Unknown GitHub OIDC signing key/],
  ];
  for (const [token, message] of cases) {
    const response = await start(token);
    assert.equal(response.status, 401, String(message));
    assert.match(await errorOf(response), message);
  }
});

test("OIDC: a valid token from another repository, owner or workflow is refused with 403", async () => {
  const cases = [
    [{ repository: "HereLiesAz/other" }, /Only HereLiesAz\/workflows/],
    [{ repository_owner_id: "1" }, /owner mismatch/],
    [{ workflow_ref: "HereLiesAz/workflows/.github/workflows/gateway.yml@refs/heads/main" }, /only be issued by CI Validation/],
  ];
  for (const [claims, message] of cases) {
    const response = await start(jwt({ claims }));
    assert.equal(response.status, 403);
    assert.match(await errorOf(response), message);
  }
});

test("/remote-run/start and /ci-report require a bearer token", async () => {
  for (const path of ["/remote-run/start", "/ci-report"]) {
    const response = await worker.fetch(new Request(`${ORIGIN}${path}`, { method: "POST", body: "{}" }), ENV);
    assert.equal(response.status, 401, path);
  }
});

// ---- remote-run callback ----

function callback(token, body = { state: "success" }) {
  return worker.fetch(new Request(`${ORIGIN}/remote-run/callback`, {
    method: "POST",
    headers: { ...(token ? { Authorization: `Bearer ${token}` } : {}), "Content-Type": "application/json" },
    body: JSON.stringify(body),
  }), ENV);
}

test("/remote-run/callback refuses missing, tampered, wrong-secret and expired tokens", async () => {
  const now = Math.floor(Date.now() / 1000);
  const claims = { kind: "remote-compute", provider: "kaggle", run_ref: "a/b", iat: now, exp: now + 600, publish_release: false, target_repository: "HereLiesAz/x" };
  const good = await createRemoteRunToken(ENV.DISPATCH_TOKEN, claims);

  assert.equal((await callback(null)).status, 401);
  assert.equal((await callback("garbage")).status, 401);

  const [, signature] = good.split(".");
  const forged = Buffer.from(JSON.stringify({ ...claims, v: 1, publish_release: true, target_repository: "HereLiesAz/victim" })).toString("base64url");
  const tampered = await callback(`${forged}.${signature}`);
  assert.equal(tampered.status, 401);
  assert.match(await errorOf(tampered), /Invalid remote-run token/);

  const wrongSecret = await callback(await createRemoteRunToken("not-the-secret", claims));
  assert.equal(wrongSecret.status, 401);

  const expired = await callback(await createRemoteRunToken(ENV.DISPATCH_TOKEN, { ...claims, iat: now - 7200, exp: now - 3600 }));
  assert.equal(expired.status, 401);
  assert.match(await errorOf(expired), /expired/);
});

test("/remote-run/callback validates kind and state before touching GitHub", async () => {
  const now = Math.floor(Date.now() / 1000);
  const base = { provider: "kaggle", run_ref: "a/b", iat: now, exp: now + 600 };
  const wrongKind = await callback(await createRemoteRunToken(ENV.DISPATCH_TOKEN, { ...base, kind: "other" }));
  assert.equal(wrongKind.status, 400);
  const badState = await callback(await createRemoteRunToken(ENV.DISPATCH_TOKEN, { ...base, kind: "remote-compute" }), { state: "running" });
  assert.equal(badState.status, 400);
});

test("/remote-run/callback leaves the token's jti unused when the request fails before the finalizer is dispatched", async () => {
  const now = Math.floor(Date.now() / 1000);
  const claims = { kind: "remote-compute", provider: "kaggle", run_ref: "a/b", iat: now, exp: now + 600, jti: "A".repeat(24) };
  const token = await createRemoteRunToken(ENV.DISPATCH_TOKEN, claims);
  const data = new Map();
  const env = { ...ENV, REMOTE_RUN_JTI: { get: async (k) => data.get(k) ?? null, put: async (k, v) => { data.set(k, v); } } };
  const send = (state) => worker.fetch(new Request(`${ORIGIN}/remote-run/callback`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
    body: JSON.stringify({ state }),
  }), env);
  // A malformed first request, then one that reaches the GitHub call and fails there (this test
  // env has no GitHub App credentials): neither may burn the only token the runner has.
  assert.equal((await send("bogus")).status, 400);
  assert.equal((await send("success")).status >= 500, true);
  assert.equal(data.size, 0);
  assert.equal((await send("bogus")).status, 400, "so the retry is not answered 409");
});


// ---- superseded runs and the expiry sweep, end to end with a stubbed GitHub ----

function fakeKv() {
  const data = new Map();
  return {
    data,
    async get(key) { return data.get(key)?.value ?? null; },
    async put(key, value, options = {}) { data.set(key, { value, metadata: options.metadata }); },
    async delete(key) { data.delete(key); },
    async list({ prefix = "" } = {}) {
      const keys = [...data.keys()].filter((k) => k.startsWith(prefix)).sort().map((name) => ({ name, metadata: data.get(name).metadata }));
      return { keys, list_complete: true };
    },
  };
}

const APP_KEY = generateKeyPairSync("rsa", { modulusLength: 2048 }).privateKey.export({ format: "pem", type: "pkcs8" });
const TARGET = {
  target_repository: "HereLiesAz/onwordly",
  target_sha: "a".repeat(40),
  target_check_sha: "a".repeat(40),
  source_workflow_path: ".github/workflows/kaggle-experiment.yml",
  provider: "kaggle",
  run_ref: "azwashere/onwordly-experiment-aaaaaaaa",
  details_url: "https://www.kaggle.com/code/azwashere/onwordly-experiment-aaaaaaaa",
};

// Routes the Worker's GitHub calls; returns the remote-run-result dispatches it made.
async function withGitHub(fn) {
  const dispatches = [];
  const realFetch = globalThis.fetch;
  globalThis.fetch = async (url, options = {}) => {
    const u = String(url);
    if (u.includes("/.well-known/jwks")) return Response.json(JWKS);
    if (u.endsWith("/app/installations?per_page=100")) return Response.json([{ id: 7, account: { id: 103241502, login: "HereLiesAz" } }]);
    if (u.endsWith("/app/installations/7/access_tokens")) return Response.json({ token: "inst", expires_at: new Date(Date.now() + 3600e3).toISOString() }, { status: 201 });
    if (u.endsWith(`/repos/${TARGET.target_repository}`)) return Response.json({ owner: { id: 103241502, login: "HereLiesAz" } });
    if (u.endsWith("/repos/HereLiesAz/workflows/contents/outcomes/pending?ref=ci-status")) return Response.json({ message: "Not Found" }, { status: 404 });
    if (u.endsWith("/actions/workflows/remote-run-result.yml/dispatches")) {
      dispatches.push(JSON.parse(options.body).inputs);
      return new Response(null, { status: 204 });
    }
    throw new Error(`unexpected network call ${u}`);
  };
  try {
    await fn(dispatches);
  } finally {
    globalThis.fetch = realFetch;
  }
}

async function startRun(env, runId, attempt) {
  const response = await worker.fetch(new Request(`${ORIGIN}/remote-run/start`, {
    method: "POST",
    headers: { Authorization: `Bearer ${jwt({ claims: { run_id: String(runId), run_attempt: String(attempt) } })}`, "Content-Type": "application/json" },
    body: JSON.stringify({ ...TARGET, central_run_id: String(runId), ttl_seconds: 600 }),
  }), env);
  return response;
}

function report(env, token, state) {
  return worker.fetch(new Request(`${ORIGIN}/remote-run/callback`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
    body: JSON.stringify({ state }),
  }), env);
}

test("/remote-run/callback refuses a run superseded by a rerun or a later attempt, without touching the status", async () => {
  await withGitHub(async (dispatches) => {
    const kv = fakeKv();
    const env = { ...ENV, GH_APP_ID: "1", GH_PRIVATE_KEY: APP_KEY, REMOTE_RUN_JTI: kv };
    const first = await startRun(env, 100, 1);
    assert.equal(first.status, 201, await first.clone().text());
    const retried = await startRun(env, 100, 2); // "Re-run jobs": same run id, next attempt
    assert.equal(retried.status, 201);
    const rerun = await startRun(env, 105, 1); // a new central run for the same commit status
    assert.equal(rerun.status, 201);

    for (const old of [first, retried]) {
      const response = await report(env, (await old.json()).callback_token, "success");
      assert.equal(response.status, 409);
      assert.match(await errorOf(response), /superseded by central run 105 attempt 1/);
    }
    assert.equal(dispatches.length, 0, "a superseded result dispatches no finalizer");

    // An older run whose start reaches the Worker late is refused there too.
    const late = await startRun(env, 101, 1);
    assert.equal(late.status, 409);
    assert.match(await errorOf(late), /later central run \(105 attempt 1\)/);

    const latest = await report(env, (await rerun.json()).callback_token, "failure");
    assert.equal(latest.status, 202);
    assert.equal(dispatches.length, 1);
    assert.equal(dispatches[0].remote_state, "failure");
  });
});

test("the scheduled sweep fails a run still pending after its token expired, once", async () => {
  await withGitHub(async (dispatches) => {
    const kv = fakeKv();
    const env = { ...ENV, GH_APP_ID: "1", GH_PRIVATE_KEY: APP_KEY, REMOTE_RUN_JTI: kv };
    const started = await startRun(env, 200, 1);
    assert.equal(started.status, 201);
    const other = { ...TARGET, source_workflow_path: ".github/workflows/other.yml" };
    // A second, already reported run for another status: the sweep must leave it alone.
    const reported = await worker.fetch(new Request(`${ORIGIN}/remote-run/start`, {
      method: "POST",
      headers: { Authorization: `Bearer ${jwt({ claims: { run_id: "201", run_attempt: "1" } })}`, "Content-Type": "application/json" },
      body: JSON.stringify({ ...other, central_run_id: "201", ttl_seconds: 600 }),
    }), env);
    assert.equal(reported.status, 201);
    assert.equal((await report(env, (await reported.json()).callback_token, "success")).status, 202);
    dispatches.length = 0;

    // Move every token's expiry an hour into the past.
    for (const [key, entry] of kv.data) {
      if (!key.startsWith("remote-run-latest:")) continue;
      const record = { ...JSON.parse(entry.value), exp: Math.floor(Date.now() / 1000) - 3600 };
      kv.data.set(key, { value: JSON.stringify(record), metadata: { ...entry.metadata, exp: record.exp } });
    }

    const sweep = async () => {
      const waits = [];
      await worker.scheduled({ cron: "17 * * * *" }, env, { waitUntil: (p) => waits.push(p) });
      await Promise.all(waits);
    };
    await sweep();
    assert.equal(dispatches.length, 1);
    assert.deepEqual(dispatches[0], {
      target_repository: TARGET.target_repository,
      target_sha: TARGET.target_sha,
      target_check_sha: TARGET.target_check_sha,
      source_workflow_path: TARGET.source_workflow_path,
      provider: "kaggle",
      run_ref: TARGET.run_ref,
      remote_state: "failure",
      remote_description: "No result before the run's token expired.",
      details_url: TARGET.details_url,
      publish_release: "false",
    });
    await sweep();
    assert.equal(dispatches.length, 1, "an expired run is failed once");
  });
});

test("outcome retry sweep runs independently of the remote-run KV binding", async () => {
  await withGitHub(async (dispatches) => {
    const waits = [];
    await worker.scheduled({ cron: "17 * * * *" }, { ...ENV, GH_APP_ID: "1", GH_PRIVATE_KEY: APP_KEY }, { waitUntil: (p) => waits.push(p) });
    assert.equal(waits.length, 2);
    await Promise.all(waits);
    assert.equal(dispatches.length, 0);
  });
});

test("the scheduled sweep does nothing without the KV binding", async () => {
  const waits = [];
  await worker.scheduled({ cron: "17 * * * *" }, ENV, { waitUntil: (p) => waits.push(p) });
  assert.deepEqual(await Promise.all(waits), [[]]);
});

test("APK sharing resolves the latest public release again once the lookup cache expires", async () => {
  const originalFetch = globalThis.fetch;
  const originalNow = Date.now;
  let clock = originalNow();
  Date.now = () => clock;
  const downloads = [
    "https://github.com/HereLiesAz/LeFauxPass/releases/download/3.0.1/app-release.apk",
    "https://github.com/HereLiesAz/LeFauxPass/releases/download/3.0.2/app-release.apk",
  ];
  try {
    for (const download of downloads) {
      clock += RELEASE_LOOKUP_TTL_SECONDS * 1000 + 1;
      globalThis.fetch = async (url, options) => {
        assert.equal(url, "https://api.github.com/repos/HereLiesAz/LeFauxPass/releases/latest");
        assert.equal(options.cache, "no-store");
        assert.equal(options.headers.Authorization, undefined);
        return Response.json({ assets: [
          { name: "app-debug.apk", browser_download_url: download.replace("release.apk", "debug.apk") },
          { name: "older-release.apk", created_at: "2026-01-01T00:00:00Z", browser_download_url: "https://github.com/HereLiesAz/LeFauxPass/releases/download/3.0.1/older-release.apk" },
          { name: "app-release.apk", created_at: "2026-02-01T00:00:00Z", browser_download_url: download },
        ] });
      };
      const response = await worker.fetch(new Request(ORIGIN + "/download/LeFauxPass"), {});
      assert.equal(response.status, 302);
      assert.equal(response.headers.get("Location"), download);
      assert.equal(response.headers.get("Cache-Control"), "no-store");
    }
  } finally {
    globalThis.fetch = originalFetch;
    Date.now = originalNow;
  }
});

test("APK sharing reuses a successful release lookup for 60 s and retries a failed one", async () => {
  const originalFetch = globalThis.fetch;
  const download = "https://github.com/HereLiesAz/LeFauxPass/releases/download/3.0.2/app-release.apk";
  let lookups = 0;
  let answer = () => new Response(null, { status: 403 });
  try {
    globalThis.fetch = async () => { lookups += 1; return answer(); };
    // A refused lookup (quota exhausted) is not kept: the next scan asks GitHub again.
    assert.equal((await worker.fetch(new Request(ORIGIN + "/download/LeFauxPass"), {})).status, 503);
    assert.equal((await worker.fetch(new Request(ORIGIN + "/download/LeFauxPass"), {})).status, 503);
    assert.equal(lookups, 2);
    answer = () => Response.json({ assets: [{ name: "app-release.apk", browser_download_url: download }] });
    for (const path of ["/download/LeFauxPass", "/download/LeFauxPass", "/download/lefauxpass"]) {
      const response = await worker.fetch(new Request(ORIGIN + path), {});
      assert.equal(response.status, 302);
      assert.equal(response.headers.get("Location"), download);
      // The redirect itself stays uncached; only GitHub's answer is reused.
      assert.equal(response.headers.get("Cache-Control"), "no-store");
    }
    assert.equal(lookups, 3, "one GitHub lookup serves every scan within the minute, whatever the casing");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("APK sharing shares a release lookup across isolates through the Cache API", async () => {
  const originalFetch = globalThis.fetch;
  const hadCaches = "caches" in globalThis;
  const originalCaches = globalThis.caches;
  const stored = new Map();
  const download = "https://github.com/HereLiesAz/LeFauxPass/releases/download/3.0.2/app-release.apk";
  let lookups = 0;
  try {
    globalThis.caches = { default: {
      async match(request) { return stored.get(request.url)?.clone(); },
      async put(request, response) { stored.set(request.url, response); },
    } };
    globalThis.fetch = async () => {
      lookups += 1;
      return Response.json({ assets: [{ name: "app-release.apk", browser_download_url: download }], body: "x".repeat(1000) });
    };
    assert.equal((await worker.fetch(new Request(ORIGIN + "/download/LeFauxPass"), {})).status, 302);
    assert.equal(stored.size, 1);
    const [entry] = stored.values();
    assert.equal(entry.headers.get("Cache-Control"), `max-age=${RELEASE_LOOKUP_TTL_SECONDS}`);
    assert.equal((await entry.clone().json()).body, undefined, "only the fields the route reads are cached");
    forgetReleaseLookups(); // another isolate: no memo, same colo cache
    const response = await worker.fetch(new Request(ORIGIN + "/download/LeFauxPass"), {});
    assert.equal(response.status, 302);
    assert.equal(response.headers.get("Location"), download);
    assert.equal(lookups, 1);
    // A cache that throws is a miss, not a failed download.
    forgetReleaseLookups();
    globalThis.caches = { default: { async match() { throw new Error("cache down"); }, async put() { throw new Error("cache down"); } } };
    assert.equal((await worker.fetch(new Request(ORIGIN + "/download/LeFauxPass"), {})).status, 302);
    assert.equal(lookups, 2);
  } finally {
    globalThis.fetch = originalFetch;
    if (hadCaches) globalThis.caches = originalCaches; else delete globalThis.caches;
  }
});

test("APK sharing rejects unavailable, prerelease and off-repository downloads", async () => {
  const originalFetch = globalThis.fetch;
  try {
    // Draft and prerelease fixtures carry an otherwise valid APK, so only their guard rejects them.
    const valid = { name: "app-release.apk", browser_download_url: "https://github.com/HereLiesAz/LeFauxPass/releases/download/3.0.2/app-release.apk" };
    for (const body of [
      { draft: true, assets: [valid] },
      { prerelease: true, assets: [valid] },
      { assets: [] },
      { assets: [{ name: "app.apk", browser_download_url: "https://example.com/app.apk" }] },
    ]) {
      forgetReleaseLookups();
      globalThis.fetch = async () => Response.json(body);
      const response = await worker.fetch(new Request(ORIGIN + "/download/LeFauxPass"), {});
      assert.equal(response.status, 404);
      assert.equal(response.headers.get("Location"), null);
      assert.equal(response.headers.get("Cache-Control"), "no-store");
      assert.match(await response.text(), /Open latest release/);
    }
    globalThis.fetch = async () => new Response(null, { status: 404 });
    assert.equal((await worker.fetch(new Request(ORIGIN + "/download/PrivateApp"), {})).status, 503);
    // A lookup that rejects (network failure) or times out is the same retryable 503, not a 500.
    forgetReleaseLookups();
    globalThis.fetch = async () => { throw new TypeError("network down"); };
    assert.equal((await worker.fetch(new Request(ORIGIN + "/download/LeFauxPass"), {})).status, 503);
    globalThis.fetch = (_url, options) => new Promise((_resolve, reject) => {
      assert.ok(options.signal instanceof AbortSignal, "the lookup has a deadline");
      options.signal.addEventListener("abort", () => reject(options.signal.reason));
      queueMicrotask(() => options.signal.dispatchEvent(new Event("abort")));
    });
    const stalled = await Promise.race([
      worker.fetch(new Request(ORIGIN + "/download/LeFauxPass"), {}),
      new Promise((resolve) => setTimeout(() => resolve(null), 2000)),
    ]);
    assert.notEqual(stalled, null);
    assert.equal(stalled.status, 503);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("APK sharing accepts GitHub's canonical casing and picks the newest of tied uploads", async () => {
  const originalFetch = globalThis.fetch;
  try {
    const base = "https://github.com/HereLiesAz/LeFauxPass/releases/download/3.0.2";
    globalThis.fetch = async (url) => {
      assert.equal(url, "https://api.github.com/repos/HereLiesAz/lefauxpass/releases/latest");
      return Response.json({ assets: [
        { id: 11, name: "LeFauxPass-3.0.2.1.apk", created_at: "2026-02-01T00:00:00Z", browser_download_url: `${base}/LeFauxPass-3.0.2.1.apk` },
        { id: 12, name: "LeFauxPass-3.0.2.2.apk", created_at: "2026-02-01T00:00:00Z", browser_download_url: `${base}/LeFauxPass-3.0.2.2.apk` },
      ] });
    };
    const response = await worker.fetch(new Request(ORIGIN + "/download/lefauxpass"), {});
    assert.equal(response.status, 302);
    assert.equal(response.headers.get("Location"), `${base}/LeFauxPass-3.0.2.2.apk`);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("/webhook gives back its replay claim when the delivery then fails, so a redelivery is not a duplicate", async () => {
  const kv = fakeKv();
  const env = { ...ENV, WEBHOOK_SEEN: kv };
  const body = JSON.stringify({ repository: { full_name: "x/y", id: 1, owner: { id: 2, login: "someone-else" } } });
  const send = () => worker.fetch(webhook(body, { "X-GitHub-Event": "issues", "X-Hub-Signature-256": signBody(body) }), env);
  assert.equal((await send()).status, 403);
  assert.equal(kv.data.size, 0, "the failed delivery's claim is released");
  assert.equal((await send()).status, 403, "the redelivery is processed again, not answered duplicate");
});

test("/test-report is rate limited per client like /crash-report", async () => {
  const seen = new Map();
  const kv = {
    get: async (key) => seen.get(key) ?? null,
    put: async (key, value) => { seen.set(key, value); },
  };
  const send = () => worker.fetch(new Request(`${ORIGIN}/test-report/SphereSLAM`, {
    method: "POST", headers: { "CF-Connecting-IP": "203.0.113.9" }, body: "{}",
  }), { ...ENV, WEBHOOK_SEEN: kv });
  assert.notEqual((await send()).status, 429);
  assert.equal((await send()).status, 429);
});

test("progress subscription checks current public repository and Actions read access and strips bearer",async()=>{
  const {EVENT_CONSUMERS}=await import("../src/event-consumers.js");
  const [repoId,entry]=Object.entries(EVENT_CONSUMERS)[0];
  const repo={id:Number(repoId),full_name:entry.repository,private:false,owner:{id:103241502}};
  const originalFetch=globalThis.fetch;
  const seen=[];let privateRepo=false,deny=false;
  globalThis.fetch=async(url,options)=>{
    assert.equal(options.headers.Authorization,"Bearer fixture-token");
    if(String(url).endsWith("/repositories/"+repoId))return Response.json({...repo,private:privateRepo});
    if(String(url).endsWith("/actions/runs?per_page=1"))return deny?new Response(null,{status:403}):Response.json({workflow_runs:[]});
    throw Error("Unexpected fetch");
  };
  const env={...ENV,WORKFLOW_PROGRESS:{getByName:id=>{
    assert.equal(id,repoId);return {fetch:async request=>{
      seen.push(request);assert.equal(request.headers.get("Authorization"),null);
      assert.equal(new URL(request.url).searchParams.get("after"),"7");
      return Response.json({ok:true});
    }};
  }}};
  const request=()=>new Request(ORIGIN+"/workflow-events/"+repoId+"?after=7",{headers:{Authorization:"Bearer fixture-token"}});
  try{
    assert.equal((await worker.fetch(new Request(ORIGIN+"/workflow-events/"+repoId),env)).status,401);
    assert.equal((await worker.fetch(request(),env)).status,200);
    privateRepo=true;assert.equal((await worker.fetch(request(),env)).status,403);
    privateRepo=false;deny=true;assert.equal((await worker.fetch(request(),env)).status,403);
    assert.equal(seen.length,1);
  }finally{globalThis.fetch=originalFetch;}
});

test("valid signed workflow_job enters the durable progress inbox before the normal ignored-event return",async()=>{
  const {EVENT_CONSUMERS}=await import("../src/event-consumers.js");
  const [repoId,entry]=Object.entries(EVENT_CONSUMERS)[0];
  const calls=[];
  const env={...ENV,WORKFLOW_PROGRESS_INBOX:{getByName:name=>({ingest:async(record,digest)=>calls.push({name,record,digest})})}};
  const event={action:"queued",repository:{id:Number(repoId),full_name:entry.repository,owner:{id:103241502,login:"HereLiesAz"},private:false},
    workflow_job:{id:456,run_id:123,run_attempt:1,name:"Unregistered workflow name",status:"queued"}};
  const body=JSON.stringify(event);
  const response=await worker.fetch(webhook(body,{"X-GitHub-Event":"workflow_job","X-Hub-Signature-256":signBody(body)}),env);
  assert.equal(response.status,202);assert.equal(calls.length,1);
  assert.equal(calls[0].name,repoId+":123");assert.match(calls[0].digest,/^[a-f0-9]{64}$/);
  assert.equal(calls[0].record.status,"queued");
  const wrong=await worker.fetch(webhook(body,{"X-GitHub-Event":"workflow_job","X-Hub-Signature-256":signBody(body+" ")}),env);
  assert.equal(wrong.status,401);assert.equal(calls.length,1);
});
