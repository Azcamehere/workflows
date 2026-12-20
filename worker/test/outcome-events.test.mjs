import test from "node:test";
import assert from "node:assert/strict";
import { reportCompletedRun, outcomeBadge, archiveParts, mirrorArchive, isOutcomeStorageEvent } from "../src/outcome-events.js";

const central = "HereLiesAz/workflows";
const origin = "HereLiesAz/demo";
const consumers = {123: {repository: origin}};
const workflow = ".github/workflows/ci.yml";
const local = {action: "completed", repository: {id: 123, full_name: origin, private: false},
  workflow_run: {id: 42, run_attempt: 2, path: workflow, status: "completed"}};
const encode = value => ({encoding: "base64", content: Buffer.from(JSON.stringify(value)).toString("base64")});


const ownerId = 999;
const centralRepo = {id: 456, full_name: central, private: false, owner: {id: ownerId}};
const targetRepo = {id: 123, full_name: origin, private: false, owner: {id: ownerId}};
const binding = {central_run_id: "42", central_workflow: ".github/workflows/central-ci.yml",
  workflow_path: workflow, repository: origin, repository_id: "123", target_sha: "a".repeat(40)};
const centralEvent = {action: "completed", repository: centralRepo,
  workflow_run: {...local.workflow_run, path: binding.central_workflow}};
const options = {ownerId, hash: async () => "fixture-hash", appId: 88};

test("central completion rejects unbound, mismatched and private targets before writes", async () => {
  const noWrites = async path => {
    assert.equal(path, "/repos/HereLiesAz/workflows/contents/outcomes/bindings/42.json?ref=ci-status");
    throw Error("GitHub (404)");
  };
  assert.equal(await reportCompletedRun(centralEvent, noWrites, consumers, options), false);
  assert.equal(await reportCompletedRun({...centralEvent, workflow_run: {...centralEvent.workflow_run,
    path: ".github/workflows/workflow-outcome-report.yml"}}, async () => assert.fail("legacy reporter"), consumers, options), false);
  assert.equal(await reportCompletedRun({...centralEvent, repository: {...centralRepo, private: true}},
    async () => assert.fail("private source"), consumers, options), false);
  await assert.rejects(reportCompletedRun(centralEvent, async path => {
    if (path.includes("/outcomes/bindings/")) return encode(binding);
    assert.equal(path, "/repos/HereLiesAz/demo");
    return {...targetRepo, private: true};
  }, consumers, options), /no longer eligible/);
  assert.equal(await reportCompletedRun(centralEvent, async () => encode({...binding, repository: "HereLiesAz/other"}), consumers, options), false);
});

test("local run writes metadata without a new Actions run or log download", async () => {
  const calls = [];
  const event = {...local, repository: targetRepo};
  const exact = {...event.workflow_run, repository: targetRepo, head_repository: targetRepo,
    head_sha: "a".repeat(40), conclusion: "success", created_at: "2026-01-01T00:00:00Z"};
  const api = async (path, method, body) => {
    calls.push([path, method, body]);
    if (path === "/repos/HereLiesAz/demo") return targetRepo;
    if (path.includes("/actions/runs/42/attempts/2")) return exact;
    if (path.includes("/contents/.github/workflows/")) return {encoding: "base64", content: Buffer.from("name: CI").toString("base64")};
    if (method === "PUT") return {};
    throw Error("GitHub (404)");
  };
  assert.equal(await reportCompletedRun(event, api, consumers, {...options,
    downloadArchive: () => assert.fail("local logs already exist"),
    targetApi: () => assert.fail("local check already exists")}), true);
  assert.equal(calls.filter(([, method]) => method === "PUT").length, 1);
  assert.ok(!calls.some(([path]) => path.includes("/dispatches")));
});

test("archives preserve every byte in order and reject oversized downloads without a partial result", async () => {
  const bytes = new Uint8Array([80, 75, 3, 4, 0, 255, 6]);
  const blobs = [];
  const api = async (path, method, body) => {
    assert.equal(path, "/repos/HereLiesAz/demo/git/blobs");
    assert.equal(method, "POST");
    blobs.push(Buffer.from(body.content, "base64"));
    return {sha: String(blobs.length).repeat(40)};
  };
  const result = await archiveParts(new Response(bytes), api, origin, 3, 20);
  assert.equal(result.status, "complete");
  assert.equal(result.bytes, 7);
  assert.deepEqual(result.parts.map(p => p.name), ["logs.zip.part-0001", "logs.zip.part-0002", "logs.zip.part-0003"]);
  assert.deepEqual([...Buffer.concat(blobs)], [...bytes]);
  const overflow = await archiveParts(new Response(bytes), api, origin, 3, 5);
  assert.equal(overflow.status, "unavailable");
  assert.equal(overflow.reason, "archive_size_limit");
  assert.deepEqual(overflow.parts, []);
  await assert.rejects(archiveParts(new Response("not a zip"), api, origin, 3, 20), /other than a ZIP/);
});

test("first mirror creates a data-only orphan ref and atomically commits exact attempt", async () => {
  const calls = [];
  const outcome = {repository: origin, repository_id: "123", workflow_path: workflow,
    execution_repository: central, run_id: "42", attempt: "2", conclusion: "cancelled"};
  const api = async (path, method, body) => {
    calls.push([path, method, body]);
    assert.ok(path.startsWith("/repos/HereLiesAz/demo/"));
    if (path.includes("/git/ref/heads/")) throw Error("GitHub (404)");
    if (path.endsWith("/git/blobs")) return {sha: "b".repeat(40)};
    if (path.endsWith("/git/trees")) return {sha: "c".repeat(40)};
    if (path.endsWith("/git/commits")) return {sha: "d".repeat(40)};
    if (path.endsWith("/git/refs")) return {};
    assert.fail(path);
  };
  const result = await mirrorArchive(api, outcome, async () => new Response(new Uint8Array([80, 75, 3, 4])));
  assert.equal(result.status, "complete");
  const tree = calls.find(([path]) => path.endsWith("/git/trees"))[2];
  assert.deepEqual(tree.tree.map(entry => entry.path), ["runs/42/2/logs.zip", "runs/42/2/outcome.json", "schema.json", "README.md"]);
  assert.equal(JSON.parse(tree.tree[1].content).conclusion, "cancelled");
  const commit = calls.find(([path]) => path.endsWith("/git/commits"))[2];
  assert.deepEqual(commit.parents, []);
  assert.match(commit.message, /\[skip ci\]/);
  assert.deepEqual(calls.at(-1)[2], {ref: "refs/heads/workflow-outcomes", sha: "d".repeat(40)});
  assert.ok(calls.every(([path]) => !path.includes("/dispatches")));
});


test("central event commits original-repository logs before notifying and clears its pending record", async () => {
  const centralCalls = [], targetCalls = [], records = new Map();
  const attemptPath = "/repos/HereLiesAz/workflows/actions/runs/42/attempts/2";
  const pending = "/repos/HereLiesAz/workflows/contents/outcomes/pending/42-2.json";
  const latest = "/repos/HereLiesAz/workflows/contents/outcomes/latest/123/fixture-hash.json";
  const api = async (path, method, body) => {
    centralCalls.push([path, method, body]);
    if (path.includes("/outcomes/bindings/")) return encode(binding);
    if (path === "/repos/HereLiesAz/demo") return targetRepo;
    if (path === attemptPath) return {...centralEvent.workflow_run, repository: centralRepo,
      conclusion: "cancelled", created_at: "2026-01-01T00:00:00Z"};
    if (method === "PUT") {
      assert.ok([pending, latest].includes(path));
      records.set(path, {encoding: "base64", content: body.content, sha: "record-sha"});
      return {};
    }
    if (method === "DELETE") {
      assert.equal(path, pending);
      records.delete(path);
      return {};
    }
    const file = records.get(path.split("?")[0]);
    if (file) return file;
    throw Error("GitHub (404)");
  };
  const targetApi = async (path, method, body) => {
    targetCalls.push([path, method, body]);
    assert.ok(path.startsWith("/repos/HereLiesAz/demo/"));
    if (path.includes("/git/ref/heads/")) throw Error("GitHub (404)");
    if (path.endsWith("/git/blobs")) return {sha: "b".repeat(40)};
    if (path.endsWith("/git/trees")) return {sha: "c".repeat(40)};
    if (path.endsWith("/git/commits")) return {sha: "d".repeat(40)};
    if (path.endsWith("/git/refs")) return {};
    if (path.includes("/commits/") && path.includes("/check-runs?")) return {check_runs: []};
    if (path.endsWith("/check-runs")) {
      assert.ok(targetCalls.some(([p, m]) => p.endsWith("/git/refs") && m === "POST"));
      assert.equal(body.head_sha, "a".repeat(40));
      assert.equal(body.conclusion, "cancelled");
      assert.equal(body.details_url, "https://github.com/HereLiesAz/demo/tree/workflow-outcomes/runs/42/2");
      return {};
    }
    assert.fail(path);
  };
  const relay = [];
  const result = await reportCompletedRun(centralEvent, api, consumers, {...options,
    reportProgress: async outcome => { assert.ok(records.has(pending)); relay.push(outcome.logs_status); },
    targetApi: async (repo, id) => { assert.equal(repo, origin); assert.equal(id, "123"); return targetApi; },
    downloadArchive: async outcome => {
      assert.ok(records.has(pending));
      assert.equal(JSON.parse(Buffer.from(records.get(latest).content, "base64").toString()).logs_status, "pending");
      assert.equal(outcome.execution_repository, central);
      return new Response(new Uint8Array([80, 75, 3, 4]));
    },
  });
  assert.equal(result, true);
  assert.deepEqual(relay, ["complete"]);
  assert.equal(records.has(pending), false);
  assert.equal(JSON.parse(Buffer.from(records.get(latest).content, "base64").toString()).logs_status, "complete");
  assert.ok([...centralCalls, ...targetCalls].every(([path]) => !path.includes("/dispatches")));
});

test("HTTP delivery acknowledges durable metadata before log copy and records a sanitized retry failure", async () => {
  const pending = "/repos/HereLiesAz/workflows/contents/outcomes/pending/42-2.json";
  const latest = "/repos/HereLiesAz/workflows/contents/outcomes/latest/123/fixture-hash.json";
  const records = new Map(), deferred = [];
  const api = async (path, method, body) => {
    if (path.includes("/outcomes/bindings/")) return encode(binding);
    if (path === "/repos/HereLiesAz/demo") return targetRepo;
    if (path.includes("/actions/runs/42/attempts/2")) return {...centralEvent.workflow_run, repository: centralRepo,
      conclusion: "failure", created_at: "2026-01-01T00:00:00Z"};
    if (method === "PUT") {
      records.set(path, {encoding: "base64", content: body.content, sha: "record-sha"});
      return {};
    }
    const file = records.get(path.split("?")[0]);
    if (file) return file;
    throw Error("GitHub (404)");
  };
  let rejectToken;
  const token = new Promise((resolve, reject) => { rejectToken = reject; });
  const recorded = await reportCompletedRun(centralEvent, api, consumers, {...options,
    defer: p => deferred.push(p), targetApi: () => token, downloadArchive: () => assert.fail("no token")});
  assert.equal(recorded, true);
  assert.equal(deferred.length, 1);
  const decode = path => JSON.parse(Buffer.from(records.get(path).content, "base64").toString());
  assert.equal(decode(latest).conclusion, "failure");
  assert.equal(decode(latest).logs_status, "pending");
  assert.ok(records.has(pending));
  rejectToken(Error("GitHub App token creation failed (422): sensitive detail"));
  await Promise.all(deferred);
  assert.deepEqual(decode(pending).last_failure, {stage: "mint_origin_token", http_status: 422, type: "operation_failed"});
  assert.ok(!JSON.stringify(decode(pending)).includes("sensitive detail"));
});

test("storage ref never routes push, creation or deletion into Actions", () => {
  assert.equal(isOutcomeStorageEvent("push", {ref: "refs/heads/workflow-outcomes"}), true);
  assert.equal(isOutcomeStorageEvent("create", {ref: "workflow-outcomes", ref_type: "branch"}), true);
  assert.equal(isOutcomeStorageEvent("delete", {ref: "workflow-outcomes", ref_type: "branch"}), true);
  assert.equal(isOutcomeStorageEvent("push", {ref: "refs/heads/main"}), false);
  assert.equal(isOutcomeStorageEvent("create", {ref: "workflow-outcomes", ref_type: "tag"}), false);
});

test("badge returns whitelisted metadata, exact attempt link and no private data", async () => {
  const publicRepo = {id: 123, full_name: origin, private: false, owner: {id: 999}};
  const record = {repository: origin, repository_id: "123", workflow_path: workflow,
    execution_repository: central, run_id: "42", attempt: "2", conclusion: "failure",
    logs_status: "complete", log: "do not expose"};
  const api = async path => path === "/repos/" + origin ? publicRepo : encode(record);
  const url = new URL("https://example.test/outcome/123?workflow=" + encodeURIComponent(workflow));
  const hash = async () => "fixture-hash";
  const svg = await outcomeBadge(url, "123", api, consumers, hash, 999);
  assert.match(await svg.text(), /outcome: failure/);
  url.searchParams.set("view", "json");
  const json = await (await outcomeBadge(url, "123", api, consumers, hash, 999)).json();
  assert.equal(json.run_url, "https://github.com/HereLiesAz/workflows/actions/runs/42/attempts/2");
  assert.equal(Object.hasOwn(json, "log"), false);
  url.searchParams.set("view", "run");
  const redirect = await outcomeBadge(url, "123", api, consumers, hash, 999);
  assert.equal(json.logs_url, "https://github.com/HereLiesAz/demo/tree/workflow-outcomes/runs/42/2");
  assert.equal(redirect.headers.get("location"), json.logs_url);
  const denied = await outcomeBadge(url, "123", async path => {
    assert.equal(path, "/repos/" + origin);
    return {...publicRepo, private: true};
  }, consumers, hash, 999);
  assert.equal(denied.status, 404);
});
