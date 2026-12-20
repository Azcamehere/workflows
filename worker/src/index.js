import { DurableObject, WorkerEntrypoint } from "cloudflare:workers";
import { applyReport, applyWebhookEvent, ciWorkflowForEvent, reportFromClaims, updateLedger } from "./ci-status.js";
import { receiveCrashReport } from "./crash-report.js";
import { claimOnce, releaseOnce } from "./once.js";
import { receiveTestReport } from "./test-report.js";
import { EVENT_CONSUMERS } from "./event-consumers.js";
import { pushDropReason, pushFilesKnown, pushWithFiles, quietBranchDropReason, routingDropReason, webhookDropReason } from "./event-filter.js";
import { createRemoteRunToken, markRemoteRunJtiUsed, markRemoteRunReported, recordRemoteRunStart, remoteRunJtiIsFresh, remoteRunSupersededBy, newRemoteRunJti, normalizeRemoteRunState, sanitizeStatusDescription, sweepExpiredRemoteRuns, verifyRemoteRunToken, REMOTE_RUN_EXPIRED_DESCRIPTION } from "./remote-run.js";
import { receiveWebDeploy } from "./web-deploy.js";
import { boundCentralIdentity, cancelOlderDuplicates, duplicateIdentity } from "./smart-cancel.js";
import { GatewayQueue } from "./gateway-queue.js";
import { planDirect, verifyDispatchGuard } from "./direct-dispatch.js";
import { lifecycleRecord, validOrigin, ProgressInbox, ProgressStream } from "./workflow-progress.js";
import { latestPublicRelease } from "./release-lookup.js";
import { readCentralBinding, recordDirectBinding, reportCompletedRun, reportCentralAttempt, retryPendingOutcomes, isOutcomeStorageEvent, outcomeBadge } from "./outcome-events.js";

const GITHUB_ISSUER = "https://token.actions.githubusercontent.com";
const GITHUB_JWKS = "https://token.actions.githubusercontent.com/.well-known/jwks";
const EXPECTED_AUDIENCE = "hereliesaz-workflows";
const OWNER_LOGIN = "HereLiesAz";
// /download/<repository> gives up on a GitHub release lookup after this long (the route then answers 503).
const DOWNLOAD_LOOKUP_TIMEOUT_MS = 8000;
const OWNER_ID = "103241502";
const CENTRAL_REPOSITORY = "HereLiesAz/workflows";
const GATEWAY_WORKFLOW = "gateway.yml";
const API_VERSION = "2026-03-10";
const MAX_REQUEST_JSON_BYTES = 5 * 1024 * 1024;
// Remote-run callback tokens: the remote compute reports once, when it finishes, so the token is
// short-lived (it used to default to 12 h and cap at 24 h). Raise a run's ttl_seconds up to the cap
// for a longer job.
const REMOTE_RUN_DEFAULT_TTL_SECONDS = 4 * 3600;
const REMOTE_RUN_MAX_TTL_SECONDS = 8 * 3600;
const MAX_WORKFLOW_DISPATCH_INPUT_CHARS = 60000;
const IGNORED_WEBHOOK_EVENTS = new Set(["check_run", "check_suite", "workflow_job", "status"]);

let jwksCache;
let jwksCacheExpiresAt = 0;
let githubInstallationTokenCache = "";
let githubInstallationTokenExpiresAt = 0;
let azphaltPublishTokenCache = "";
let azphaltPublishTokenExpiresAt = 0;
let nolawalletIdTokenCache = "";
let nolawalletIdTokenExpiresAt = 0;
// GitHub API traffic uses short-lived App installation tokens, never DISPATCH_TOKEN.

/**
 * Tokens for other Workers on this account, over a service binding — never over HTTP, so nothing on
 * the public internet can ask for one. Each method mints a short-lived installation token narrowed to
 * one repository and the permissions its caller needs, so the caller holds no GitHub secret of its own.
 */
export class RepositoryTokens extends WorkerEntrypoint {
  /**
   * For azphalt-store's `POST /packages` (HereLiesAz/azphalt apps/storefront-worker/src/publish.ts):
   * it writes a submission branch and opens a review pull request on HereLiesAz/azphalt.
   */
  async azphaltPublishToken() {
    const now = Math.floor(Date.now() / 1000);
    if (!azphaltPublishTokenCache || now >= azphaltPublishTokenExpiresAt - 300) {
      const minted = await mintInstallationToken(this.env, {
        repositories: ["azphalt"],
        permissions: { contents: "write", pull_requests: "write" },
      });
      azphaltPublishTokenCache = minted.token;
      azphaltPublishTokenExpiresAt = minted.expiresAt;
    }
    return {
      token: azphaltPublishTokenCache,
      expiresAt: new Date(azphaltPublishTokenExpiresAt * 1000).toISOString(),
    };
  }

  /**
   * For the NoLAWallet ID renderer Worker. It writes pending inputs/results and dispatches
   * render-id inside the private HereLiesAz/NoLAWallet-id repository.
   */
  async nolawalletIdToken() {
    const now = Math.floor(Date.now() / 1000);
    if (!nolawalletIdTokenCache || now >= nolawalletIdTokenExpiresAt - 300) {
      const minted = await mintInstallationToken(this.env, {
        repositories: ["NoLAWallet-id"],
        permissions: { contents: "write" },
      });
      nolawalletIdTokenCache = minted.token;
      nolawalletIdTokenExpiresAt = minted.expiresAt;
    }
    return {
      token: nolawalletIdTokenCache,
      expiresAt: new Date(nolawalletIdTokenExpiresAt * 1000).toISOString(),
    };
  }
}

/** Only the signed webhook handler holds this per-repository service binding. */
export class RepositoryGatewayQueue extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    const api = (path, method, body) => githubApi(env, path, method, body);
    this.queue = new GatewayQueue(ctx.storage, {
      plan: async encoded => {
        const compressed = Uint8Array.from(atob(encoded), c => c.charCodeAt(0));
        const stream = new Blob([compressed]).stream().pipeThrough(new DecompressionStream("gzip"));
        const request = JSON.parse(await new Response(stream).text());
        const actions = await planDirect(request, api, EVENT_CONSUMERS);
        if (actions !== null) return actions;
        // During registry deployment lag, the old authoritative main dispatcher
        // remains the compatibility path. Never use stale deployed bindings.
        return [{ endpoint: `/repos/${CENTRAL_REPOSITORY}/actions/workflows/${GATEWAY_WORKFLOW}/dispatches`,
          body: gatewayDispatchBody(request, encoded), binding: null, fallback: true }];
      },
      validate: action => verifyDispatchGuard(action, api),
      dispatch: action => api(action.endpoint, "POST", action.body),
      pollRun: runId => api(`/repos/${CENTRAL_REPOSITORY}/actions/runs/${runId}`),
      bind: async (runId, binding) => {
        const run = await recordDirectBinding(runId, binding, api, EVENT_CONSUMERS, outcomeOptions(env, ctx));
        // The requested webhook can arrive before the binding. Evaluate again
        // after recording it, without relying on another Actions lifecycle event.
        if (run && run.status !== "completed") {
          ctx.waitUntil((async () => {
            try {
              const central = await api(`/repos/${CENTRAL_REPOSITORY}`);
              await applySmartCancellation(env, central, run);
            } catch (error) { console.error("Direct run cancellation unavailable", error); }
          })());
        }
      },
    });
  }
  enqueue(encoded, digest) { return this.queue.enqueue(encoded, digest); }
  alarm() { return this.queue.alarm(); }
}

/** Public lifecycle events are partitioned by verified origin, never a run title. */
export class WorkflowProgressInbox extends DurableObject {
  constructor(ctx, env) {
    super(ctx,env);
    const api=(path,method,body)=>githubApi(env,path,method,body);
    const eligible=async origin=>{
      try {
        const repo=await api("/repos/"+origin.repository);
        return String(repo.id)===origin.repository_id&&repo.private===false&&String(repo.owner?.id)===OWNER_ID&&
          String(repo.full_name).toLowerCase()===origin.repository.toLowerCase();
      }catch(error){if(/\(404\)/.test(error.message))return false;throw error;}
    };
    this.inbox=new ProgressInbox(ctx.storage,{
      resolve:async record=>{
        let run;
        try{run=await api("/repos/"+record.execution_repository+"/actions/runs/"+record.run_id);}
        catch(error){if(/\(404\)/.test(error.message))return null;throw error;}
        const central=record.execution_repository.toLowerCase()===CENTRAL_REPOSITORY.toLowerCase();
        const binding=central?await readCentralBinding(record.run_id,api):null;
        const origin=validOrigin(record,run,binding,EVENT_CONSUMERS);
        if(!origin)return null;
        if(!central){
          // An active tracker is not the actual executor. Read the exact source at
          // the run's trusted commit before excluding it; never identify by title.
          let source=null;
          if(/^[0-9a-f]{40}$/.test(origin.sha)){
            try{
              const file=await api("/repos/"+origin.repository+"/contents/"+origin.workflow_path.split("/").map(encodeURIComponent).join("/")+"?ref="+origin.sha);
              if(file.encoding==="base64")source=new TextDecoder().decode(Uint8Array.from(atob(file.content.replace(/\s/g,"")),c=>c.charCodeAt(0)));
            }catch(error){if(!/\(404\)/.test(error.message))throw error;}
          }
          if(source?.split("\n").slice(0,16).includes("# central-run-tracker: HereLiesAz/workflows"))return {ignore:true};
          if(source===null){
            const registered=EVENT_CONSUMERS[origin.repository_id];
            if(registered?.dispatch?.some(item=>item.path===origin.workflow_path))return {ignore:true};
          }
        }
        return origin;
      },
      verify:eligible,
      publish:(repoId,event,digest)=>env.WORKFLOW_PROGRESS.getByName(repoId).publish(event,digest),
    });
  }
  ingest(event,digest){return this.inbox.ingest(event,digest);}
  alarm(){return this.inbox.alarm();}
}

/** Only the Worker handles subscriber authentication; the binding is private. */
export class WorkflowProgressStream extends DurableObject {
  constructor(ctx,env){
    super(ctx,env);
    this.stream=new ProgressStream(ctx.storage,()=>ctx.getWebSockets());
  }
  publish(event,digest){return this.stream.publish(event,digest);}
  async fetch(request){
    const url=new URL(request.url);
    const after=Number(url.searchParams.get("after")||"0");
    if(!Number.isSafeInteger(after)||after<0)return json({ok:false,error:"Invalid cursor"},400);
    if(request.headers.get("Upgrade")?.toLowerCase()!=="websocket"){
      return json({ok:true,...await this.stream.serial(()=>this.stream.replay(after))});
    }
    const {0:client,1:server}=new WebSocketPair();
    if(!await this.stream.connect(server,after,()=>this.ctx.acceptWebSocket(server))){
      return json({ok:false,error:"Too many subscriptions"},429);
    }
    return new Response(null,{status:101,webSocket:client});
  }
  webSocketMessage(socket,message){
    if(message==="ping"){try{socket.send("pong");}catch{}}
    else socket.close(1008,"Read-only reporting stream");
  }
  webSocketClose(){}
  webSocketError(socket){try{socket.close(1011,"Reconnect with last cursor");}catch{}}
  alarm(){return this.stream.expire();}
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);

    if (request.method === "GET" && url.pathname === "/health") {
      return json({ ok: true, service: "HereLiesAz/workflows gateway", mode: env.GATEWAY_QUEUE ? "runnerless-webhook-routing" : "webhook-central", progress_relay: !!(env.WORKFLOW_PROGRESS && env.WORKFLOW_PROGRESS_INBOX) });
    }

    try {
      const progressRoute = url.pathname.match(/^\/workflow-events\/([1-9][0-9]{0,19})$/);
      if(request.method==="GET"&&progressRoute)return await receiveProgressSubscription(request,env,progressRoute[1]);
      const outcomeRoute = url.pathname.match(/^\/outcome\/([1-9][0-9]{0,19})$/);
      if (request.method === "GET" && outcomeRoute) {
        return await outcomeBadge(url, outcomeRoute[1],
          (path, method, body) => githubApi(env, path, method, body),
          EVENT_CONSUMERS, sha256Hex, OWNER_ID);
      }
      const downloadRoute = url.pathname.match(/^\/download\/([A-Za-z0-9_.-]{1,100})$/);
      if (request.method === "GET" && downloadRoute) {
        const repository = `${OWNER_LOGIN}/${downloadRoute[1]}`;
        const unavailable = () => new Response(
          `<p>Couldn’t start the download.</p><a href="https://github.com/${repository}/releases/latest">Open latest release</a>`,
          { status: 503, headers: { "Cache-Control": "no-store", "Content-Type": "text/html; charset=utf-8" } },
        );
        // GitHub's public endpoint, so this public route cannot reveal private assets. A successful
        // lookup is reused for 60 s (release-lookup.js) to spare the unauthenticated quota; a slow,
        // unreachable or refused lookup is the same retryable 503 as a non-OK answer.
        const release = await latestPublicRelease(repository, { timeoutMs: DOWNLOAD_LOOKUP_TIMEOUT_MS });
        if (!release) return unavailable();
        // GitHub answers with the repository's canonical casing whatever casing the link used, and
        // repository names are case-insensitive, so only the owner/name part is compared that way.
        const prefix = `https://github.com/${repository}/releases/download/`.toLowerCase();
        const asset = !release?.draft && !release?.prerelease && [...(release?.assets || [])]
          // Newest upload first; the asset id breaks a created_at tie (ids grow with uploads).
          .sort((a, b) => ((Date.parse(b.created_at) || 0) - (Date.parse(a.created_at) || 0)) ||
            ((Number(b.id) || 0) - (Number(a.id) || 0)))
          .find((item) =>
          typeof item.name === "string" && /\.apk$/i.test(item.name) && !/debug/i.test(item.name) &&
          typeof item.browser_download_url === "string" &&
          item.browser_download_url.slice(0, prefix.length).toLowerCase() === prefix
        );
        if (!asset) return new Response(
          `<p>No release APK is available.</p><a href="https://github.com/${repository}/releases/latest">Open latest release</a>`,
          { status: 404, headers: { "Cache-Control": "no-store", "Content-Type": "text/html; charset=utf-8" } },
        );
        return new Response(null, {
          status: 302,
          headers: { Location: asset.browser_download_url, "Cache-Control": "no-store" },
        });
      }
      if (request.method === "GET" && url.pathname === "/repositories") {
        return await scrapePublicRepositories(url);
      }
      if (request.method === "POST" && url.pathname === "/register") {
        return await registerRepositoryWebhook(request, env, url);
      }
      if (request.method === "POST" && url.pathname === "/webhook") {
        return await receiveRepositoryWebhook(request, env, ctx);
      }
      const crashRoute = url.pathname.match(/^\/crash-report\/([A-Za-z0-9_.-]{1,100})$/);
      if (request.method === "POST" && crashRoute) {
        // The report keys are public constants ("spam filter, not a secret"), and each new
        // stack signature files a GitHub issue through the shared App token. With a
        // WEBHOOK_SEEN KV bound, allow one report per client per 10 s window.
        const client = request.headers.get("CF-Connecting-IP") || "unknown";
        if (!(await claimOnce(env.WEBHOOK_SEEN, `crash:${client}:${Math.floor(Date.now() / 10000)}`, 60))) {
          return json({ ok: false, error: "Too many crash reports; try again shortly" }, 429);
        }
        return await receiveCrashReport(request, crashRoute[1], (path, method, body) =>
          githubApi(env, path, method, body));
      }
      const testRoute = url.pathname.match(/^\/test-report\/([A-Za-z0-9_.-]{1,100})$/);
      if (request.method === "POST" && testRoute) {
        // Same public-key reasoning as /crash-report: each new build opens an issue and each run a
        // comment through the shared App token, so bound the rate per client.
        const client = request.headers.get("CF-Connecting-IP") || "unknown";
        if (!(await claimOnce(env.WEBHOOK_SEEN, `test:${client}:${Math.floor(Date.now() / 2000)}`, 60))) {
          return json({ ok: false, error: "Too many test reports; try again shortly" }, 429);
        }
        return await receiveTestReport(request, testRoute[1], (path, method, body) =>
          githubApi(env, path, method, body));
      }
      if (request.method === "POST" && url.pathname === "/outcome/complete") {
        return await receiveOutcomeCompletion(request, env, ctx);
      }
      if (request.method === "POST" && url.pathname === "/ci-report") {
        return await receiveCiReport(request, env);
      }
      if (request.method === "POST" && url.pathname === "/remote-run/start") {
        return await issueRemoteRunCallback(request, env, url);
      }
      if (request.method === "POST" && url.pathname === "/remote-run/callback") {
        return await receiveRemoteRunCallback(request, env);
      }
      if (request.method === "POST" && url.pathname === "/web-deploy") {
        return await receiveWebDeploy(request, {
          appApi: (path, method, body, allowEmpty) => githubApi(env, path, method, body, allowEmpty),
          callerApi: callerGitHubApi,
        });
      }
      if (request.method === "POST" && url.pathname === "/dispatch") {
        return await receiveLegacyOidcDispatch(request, env);
      }
      return new Response("Not found", { status: 404 });
    } catch (error) {
      if (error instanceof HttpError) {
        return json({ ok: false, error: error.message }, error.status);
      }
      console.error(error);
      return json({ ok: false, error: "Internal gateway error" }, 500);
    }
  },

  async scheduled(controller, env, ctx) {
    ctx.waitUntil(sweepRemoteRuns(env).catch((error) => console.error("remote-run sweep failed", error)));
    // A deployment without GitHub App credentials cannot mirror outcomes. Keep the
    // remote-run sweep independent and avoid a guaranteed failed API request.
    if (env.GH_APP_ID && env.GH_PRIVATE_KEY) {
      ctx.waitUntil(retryPendingOutcomes((path, method, body) => githubApi(env, path, method, body), EVENT_CONSUMERS, outcomeOptions(env)).catch(error => console.error("outcome retry sweep failed", error)));
    }
  },
};

// Full scan is intentional: GitHub's profile ordering is not a stable creation cursor.
async function scrapePublicRepositories() {
  const repositories = [];
  const seen = new Set();
  let pageUrl = `https://github.com/${OWNER_LOGIN}?tab=repositories&q=&type=public&language=&sort=`;
  let pagesScanned = 0;

  while (pageUrl && pagesScanned < 50) {
    pagesScanned += 1;
    const response = await fetch(pageUrl, {
      headers: {
        "Accept": "text/html,application/xhtml+xml",
        "User-Agent": "HereLiesAz-workflows-public-repository-discovery",
      },
      cf: { cacheTtl: 300, cacheEverything: true },
    });
    if (!response.ok) {
      throw new HttpError(502, `GitHub public repository page failed (${response.status})`);
    }

    let foundOnPage = 0;
    let nextHref = "";
    const currentPage = pagesScanned;
    const rewriter = new HTMLRewriter().on("a[href]", {
      element(element) {
        const href = element.getAttribute("href") || "";

        if (href.includes("tab=repositories") && href.includes("type=public") && /[?&]page=\d+/.test(href)) {
          try {
            const candidate = new URL(href, "https://github.com");
            const candidatePage = Number(candidate.searchParams.get("page") || "0");
            if (candidatePage === currentPage + 1) nextHref = candidate.toString();
          } catch {}
        }

        const match = href.match(/^\/HereLiesAz\/([A-Za-z0-9_.-]+)$/i);
        if (!match) return;
        const name = match[1];
        if (name.toLowerCase() === "workflows") return;
        const fullName = `${OWNER_LOGIN}/${name}`;

        if (!seen.has(fullName)) {
          seen.add(fullName);
          repositories.push(fullName);
          foundOnPage += 1;
        }
      },
    });
    await rewriter.transform(response).text();

    if (foundOnPage === 0) break;
    pageUrl = nextHref;
  }

  if (repositories.length === 0) {
    throw new HttpError(502, "GitHub public repository scrape returned no repositories");
  }

  return json({
    ok: true,
    owner: OWNER_LOGIN,
    repositories,
    count: repositories.length,
    pages_scanned: pagesScanned,
    source: "github-public-html-full-scan",
  });
}

async function registerRepositoryWebhook(request, env, url) {
  requireDispatchToken(env);

  const bearer = request.headers.get("Authorization") || "";
  const match = bearer.match(/^Bearer\s+(.+)$/i);
  if (!match) throw new HttpError(401, "Missing central Actions OIDC bearer token");

  const claims = await verifyGitHubOidc(match[1]);
  if (String(claims.repository || "").toLowerCase() !== CENTRAL_REPOSITORY.toLowerCase()) {
    throw new HttpError(403, "Only HereLiesAz/workflows may register repository webhooks");
  }
  if (String(claims.repository_owner_id || "") !== OWNER_ID) {
    throw new HttpError(403, "Central workflow owner mismatch");
  }

  const body = await readJsonBody(request);
  const repository = String(body.repository || "");
  const repositoryId = String(body.repository_id || "");
  if (!/^HereLiesAz\/[A-Za-z0-9_.-]+$/.test(repository)) {
    throw new HttpError(400, "repository is required");
  }

  const repo = await githubApi(env, `/repos/${repository}`);
  if (repositoryId && String(repo.id) !== repositoryId) throw new HttpError(409, "Repository ID mismatch");
  if (String(repo.owner?.id) !== OWNER_ID ||
      String(repo.owner?.login || "").toLowerCase() !== OWNER_LOGIN.toLowerCase()) {
    throw new HttpError(403, "Repository is not owned by HereLiesAz");
  }

  const webhookUrl = `${url.origin}/webhook`;
  const secret = await derivedWebhookSecret(env);
  const hooks = await githubApi(env, `/repos/${repository}/hooks?per_page=100`);
  const existing = Array.isArray(hooks)
    ? hooks.find((hook) => String(hook?.config?.url || "") === webhookUrl)
    : undefined;

  const payload = {
    name: "web",
    active: true,
    events: ["*"],
    config: {
      url: webhookUrl,
      content_type: "json",
      insecure_ssl: "0",
      secret,
    },
  };

  let hook;
  if (existing?.id) {
    hook = await githubApi(env, `/repos/${repository}/hooks/${existing.id}`, "PATCH", payload);
  } else {
    hook = await githubApi(env, `/repos/${repository}/hooks`, "POST", payload);
  }

  return json({
    ok: true,
    repository,
    repository_id: String(repo.id),
    hook_id: hook?.id,
    webhook_url: webhookUrl,
    events: ["*"],
  }, existing ? 200 : 201);
}

async function receiveRepositoryWebhook(request, env, ctx) {
  requireDispatchToken(env);
  const rawBody = await readRawBody(request);
  const signature = request.headers.get("X-Hub-Signature-256") || "";
  if (!signature.startsWith("sha256=")) throw new HttpError(401, "Missing GitHub webhook signature");

  const valid = await verifyWebhookSignature(env, rawBody, signature.slice("sha256=".length));
  if (!valid) throw new HttpError(401, "Invalid GitHub webhook signature");

  const eventName = request.headers.get("X-GitHub-Event") || "";
  const delivery = request.headers.get("X-GitHub-Delivery") || crypto.randomUUID();
  // The replay key comes from the signed body, never from a header the signature does not cover.
  const replayKey = await sha256Hex(rawBody);
  if (!eventName) throw new HttpError(400, "Missing X-GitHub-Event");

  let event;
  try {
    event = JSON.parse(rawBody);
  } catch {
    throw new HttpError(400, "Webhook body is not valid JSON");
  }

  if (eventName === "ping") {
    return json({ ok: true, pong: true, zen: event.zen || "" });
  }

  // A validly signed delivery can be replayed by anyone who captured it, and each replay
  // would dispatch the same (possibly paid) central run again. With a WEBHOOK_SEEN KV
  // namespace bound, a signed body is accepted once per day; without one, behaviour is
  // unchanged. The key is the body's digest, never the X-GitHub-Delivery header: the signature
  // covers the body only, so a replay could otherwise change or drop the header to get a fresh key.
  const claimKey = `body:${replayKey}`;
  if (!(await claimOnce(env.WEBHOOK_SEEN, claimKey, 86400))) {
    return json({ ok: true, duplicate: true, delivery });
  }
  // A claim for a delivery that then failed to dispatch is released, so a redelivery is not "duplicate".
  try {
    return await routeWebhook(env, eventName, event, delivery, ctx, replayKey);
  } catch (error) {
    await releaseOnce(env.WEBHOOK_SEEN, claimKey);
    throw error;
  }
}

const NULL_SHA = /^0+$/;

// A merge commit's delivery lists no changed paths, so the router cannot tell a docs merge from a
// workflow change and forwards every one. Ask the compare API once, and only for those pushes;
// any failure, or a diff too large to list in one page, forwards as before.
async function mergePushDropReason(env, repository, event) {
  if (event.deleted === true || pushFilesKnown(event)) return null;
  const { before, after } = event;
  if (typeof before !== "string" || typeof after !== "string" || NULL_SHA.test(before) || NULL_SHA.test(after)) return null;
  try {
    const compare = await githubApi(env, `/repos/${repository.full_name}/compare/${before}...${after}?per_page=100`);
    const files = Array.isArray(compare?.files) ? compare.files : null;
    if (!files || files.length === 0 || files.length >= 100) return null;
    const paths = files.flatMap(file => [file.filename, file.previous_filename]).filter(Boolean);
    return routingDropReason(repository.id, "push", pushWithFiles(event, paths));
  } catch (error) {
    console.error("merge push compare unavailable; forwarding", error);
    return null;
  }
}

async function applySmartCancellation(env, repository, run) {
  const registered = Object.entries(EVENT_CONSUMERS).map(([id, entry]) => ({ id, repository: entry.repository }));
  const api = (path, method, body, allowEmpty) => githubApi(env, path, method, body, allowEmpty);
  // Central shared executors must use their origin binding rather than a
  // coincidentally identical title. For local work the existing ref key applies.
  const resolver = String(repository.full_name).toLowerCase() === CENTRAL_REPOSITORY.toLowerCase()
    ? candidate => {
        // A recognized title may rule out a different repository, but it is
        // never sufficient to authorize a shared-executor cancellation.
        const left = duplicateIdentity(repository, run, registered)?.split(":")[0];
        const right = duplicateIdentity(repository, candidate, registered)?.split(":")[0];
        if (left && right && left !== right) return null;
        return boundCentralIdentity(repository, candidate, registered, id => readCentralBinding(id, api));
      }
    : undefined;
  const decision = await cancelOlderDuplicates(repository, run, api, registered, Date.now, resolver, true);
  if (decision.cancelled?.length || decision.failures?.length) console.log("Workflow duplicate cancellation:", JSON.stringify(decision));
  return decision;
}

async function routeWebhook(env, eventName, event, delivery, ctx, replayKey) {
  let progressError=null;
  if(env.WORKFLOW_PROGRESS_INBOX){
    const record=lifecycleRecord(eventName,event);
    if(record&&(Object.hasOwn(EVENT_CONSUMERS,record.execution_repository_id)||
        record.execution_repository.toLowerCase()===CENTRAL_REPOSITORY.toLowerCase())){
      try{
        await env.WORKFLOW_PROGRESS_INBOX.getByName(record.execution_repository_id+":"+record.run_id).ingest(record,replayKey);
      }catch(error){progressError=error;console.error("Workflow progress inbox unavailable",record.run_id);}
    }
  }

  // Target-repository CI runs locally; its run/job lifecycle is recorded on the ci-status ledger.
  // Recording never decides routing: a workflow_run some central workflow consumes still flows on.
  let ciRecorded = false;
  if (eventName === "workflow_run" || eventName === "workflow_job") {
    try {
      ciRecorded = await recordCiWebhook(env, eventName, event);
    } catch (error) {
      console.error("ci-status record failed", error);
    }
    if (ciRecorded && eventName === "workflow_job") {
      if(progressError)throw progressError;
      return json({ ok: true, recorded: "ci-status", repository: event.repository.full_name, event_name: eventName }, 202);
    }
  }

  // These GitHub lifecycle events currently have no registered workflow
  // consumers. Dropping them here prevents check/job activity from recursively
  // creating gateway runs that can never dispatch anything.
  if (IGNORED_WEBHOOK_EVENTS.has(eventName)) {
    if(progressError)throw progressError;
    return json({ ok: true, ignored: true, event_name: eventName, reason: "No registered workflow consumes this event" }, 202);
  }

  const repository = event.repository;
  if (!repository?.full_name || repository?.id === undefined) {
    return json({ ok: true, ignored: true, reason: "Webhook event has no repository" }, 202);
  }
  if (String(repository.owner?.id) !== OWNER_ID ||
      String(repository.owner?.login || "").toLowerCase() !== OWNER_LOGIN.toLowerCase()) {
    throw new HttpError(403, "Webhook repository is not owned by HereLiesAz");
  }

  if (isOutcomeStorageEvent(eventName, event)) {
    return json({ok: true, ignored: true, reason: "Workflow outcome data branch"}, 202);
  }

  // Completion delivery is independent of the normal workflow trigger router.
  // The signed owner gate above is mandatory; the reporter also revalidates the run.
  let outcomeRecorded = false;
  let outcomeError = null;
  if (eventName === "workflow_run" && event.action === "completed") {
    try {
      outcomeRecorded = await reportCompletedRun(event,
        (path, method, body) => githubApi(env, path, method, body), EVENT_CONSUMERS, outcomeOptions(env, ctx));
    } catch (error) {
      outcomeError = error;
      console.error("Workflow outcome delivery failed", error);
    }
  }

  // All registered target workflows and recognized central executions share this
  // cancellation policy. Keep webhook routing independent of API/cancel failures.
  if (eventName === "workflow_run" && ["requested", "in_progress"].includes(event.action) &&
      (Object.prototype.hasOwnProperty.call(EVENT_CONSUMERS, String(repository.id)) ||
       String(repository.full_name).toLowerCase() === CENTRAL_REPOSITORY.toLowerCase())) {
    try {
      await applySmartCancellation(env, repository, event.workflow_run);
    } catch (error) {
      console.error("Workflow duplicate cancellation unavailable; allowing existing runs to finish", error);
    }
  }

  // Forward only events some active registered workflow of this repository is triggered by
  // (plus push, which can request a re-sync). Everything else, e.g. workflow_run, would start a
  // gateway run that can never dispatch anything. See scripts/generate_event_consumers.py.
  const dropReason = webhookDropReason(repository.id, eventName) ||
    (eventName === "push" ? pushDropReason(event) : null) ||
    (eventName === "push" ? quietBranchDropReason(repository.id, event) : null) ||
    routingDropReason(repository.id, eventName, event) ||
    (eventName === "push" ? await mergePushDropReason(env, repository, event) : null);
  if (dropReason) {
    // No normal consumer will be lost by failing this delivery. Release the replay
    // claim so GitHub redelivery can retry the reporter without replaying a build.
    if (outcomeError) throw outcomeError;
    if (progressError) throw progressError;
    return json({
      ok: true,
      ignored: true,
      ...(ciRecorded ? { recorded: "ci-status" } : {}),
      ...(outcomeRecorded ? { outcome_reporter: "recorded" } : {}),
      repository: repository.full_name,
      event_name: eventName,
      reason: dropReason,
    }, 202);
  }

  const context = await normalizeWebhookContext(env, eventName, event);
  const sender = event.sender || {};
  const body = {
    repository: repository.full_name,
    repository_id: String(repository.id),
    repository_owner: repository.owner.login,
    repository_owner_id: String(repository.owner.id),
    sha: context.sha,
    check_sha: context.checkSha,
    ref: context.ref,
    ref_name: context.refName,
    ref_type: context.refType,
    head_ref: context.headRef,
    base_ref: context.baseRef,
    actor: String(sender.login || "github"),
    actor_id: sender.id === undefined ? "" : String(sender.id),
    event_name: eventName,
    event,
    inputs: {},
    vars: {},
    run_id: `webhook-${delivery}`,
    run_number: "",
    run_attempt: "1",
    workflow_ref: "",
    workflow_name: "",
    source_workflow_path: "",
    source_sha256: "",
    webhook_delivery: delivery,
  };

  if (env.GATEWAY_QUEUE) {
    // Acknowledge only after the complete verified envelope is durably accepted.
    const encoded = await gatewayEnvelope(body);
    await env.GATEWAY_QUEUE.getByName(String(repository.id)).enqueue(encoded, replayKey);
    if(progressError)throw progressError;
  } else {
    // Backwards compatibility for environments not yet migrated to the binding.
    if(progressError)throw progressError;
    await dispatchGateway(env, body);
  }
  return json({
    ok: true,
    repository: body.repository,
    event_name: eventName,
    delivery,
    ...(outcomeRecorded ? { outcome_reporter: "recorded" } : {}),
    ...(outcomeError ? { outcome_reporter: "delivery_failed" } : {}),
  }, 202);
}

/**
 * Record a workflow_run / workflow_job of a registered CI workflow on the ci-status ledger.
 * Returns true when recorded, false when the event is not from a registered CI workflow.
 * Ownership is checked here because this runs before the general check.
 */
async function recordCiWebhook(env, eventName, event) {
  const repository = event.repository;
  if (!repository || String(repository.owner?.id) !== OWNER_ID) return false;
  const consumer = Object.prototype.hasOwnProperty.call(EVENT_CONSUMERS, String(repository.id))
    ? EVENT_CONSUMERS[String(repository.id)]
    : null;
  const workflow = ciWorkflowForEvent(consumer, eventName, event);
  if (!workflow) return false;
  await updateLedger(
    (path, method, body) => githubApi(env, path, method, body),
    CENTRAL_REPOSITORY,
    repository.id,
    (ledger) => applyWebhookEvent(ledger, repository, workflow, eventName, event),
  );
  return true;
}

/** Optional explicit report from a target CI step (.github/actions/ci-report), OIDC-authenticated. */
async function receiveCiReport(request, env) {
  const bearer = request.headers.get("Authorization") || "";
  const match = bearer.match(/^Bearer\s+(.+)$/i);
  if (!match) throw new HttpError(401, "Missing OIDC bearer token");
  const claims = await verifyGitHubOidc(match[1]);
  let body;
  try {
    body = JSON.parse(await readRawBody(request));
  } catch {
    throw new HttpError(400, "Request body is not valid JSON");
  }
  let report;
  try {
    report = reportFromClaims(claims, body, OWNER_ID);
  } catch (error) {
    throw new HttpError(403, error.message);
  }
  await updateLedger(
    (path, method, payload) => githubApi(env, path, method, payload),
    CENTRAL_REPOSITORY,
    report.repository.id,
    (ledger) => applyReport(ledger, report),
  );
  return json({ ok: true, recorded: "ci-status", repository: report.repository.full_name, workflow: report.workflow.path }, 202);
}

async function normalizeWebhookContext(env, eventName, event) {
  const repository = event.repository;
  const defaultBranch = String(repository.default_branch || "main");

  if (eventName === "push") {
    const ref = String(event.ref || "");
    const sha = String(event.after || event.head_commit?.id || event.before || "");
    const zero = /^0{40}$/.test(sha);
    const resolvedSha = zero ? await defaultBranchSha(env, repository.full_name, defaultBranch) : sha;
    const refName = ref.replace(/^refs\/(heads|tags)\//, "");
    const refType = ref.startsWith("refs/tags/") ? "tag" : "branch";
    return {
      sha: resolvedSha,
      checkSha: resolvedSha,
      ref,
      refName,
      refType,
      headRef: "",
      baseRef: "",
    };
  }

  if (event.pull_request) {
    const pr = event.pull_request;
    const sha = String(pr.head?.sha || "");
    const headRef = String(pr.head?.ref || "");
    const baseRef = String(pr.base?.ref || "");
    return {
      sha,
      checkSha: sha,
      ref: headRef ? `refs/heads/${headRef}` : `refs/pull/${pr.number || event.number || ""}/head`,
      refName: headRef,
      refType: "branch",
      headRef,
      baseRef,
    };
  }

  if (eventName === "create" || eventName === "delete") {
    const refType = String(event.ref_type || "branch");
    const refName = String(event.ref || defaultBranch);
    const sha = await defaultBranchSha(env, repository.full_name, defaultBranch);
    return {
      sha,
      checkSha: sha,
      ref: `refs/${refType === "tag" ? "tags" : "heads"}/${refName}`,
      refName,
      refType,
      headRef: "",
      baseRef: "",
    };
  }

  const sha = await defaultBranchSha(env, repository.full_name, defaultBranch);
  return {
    sha,
    checkSha: sha,
    ref: `refs/heads/${defaultBranch}`,
    refName: defaultBranch,
    refType: "branch",
    headRef: "",
    baseRef: "",
  };
}

async function defaultBranchSha(env, repository, branch) {
  const commit = await githubApi(env, `/repos/${repository}/commits/${encodeURIComponent(branch)}`);
  const sha = String(commit?.sha || "");
  if (!sha) throw new HttpError(502, `Could not resolve ${repository}:${branch}`);
  return sha;
}

async function issueRemoteRunCallback(request, env, url) {
  requireDispatchToken(env);

  const bearer = request.headers.get("Authorization") || "";
  const match = bearer.match(/^Bearer\s+(.+)$/i);
  if (!match) throw new HttpError(401, "Missing central Actions OIDC bearer token");

  const claims = await verifyGitHubOidc(match[1]);
  if (String(claims.repository || "").toLowerCase() !== CENTRAL_REPOSITORY.toLowerCase()) {
    throw new HttpError(403, "Only HereLiesAz/workflows may issue remote-run callbacks");
  }
  if (String(claims.repository_owner_id || "") !== OWNER_ID) {
    throw new HttpError(403, "Central workflow owner mismatch");
  }
  const workflowRef = String(claims.workflow_ref || "");
  if (!workflowRef.startsWith(`${CENTRAL_REPOSITORY}/.github/workflows/ci-validation.yml@`)) {
    throw new HttpError(403, "Remote-run callbacks may only be issued by CI Validation");
  }

  const body = await readJsonBody(request);
  const targetRepository = String(body.target_repository || "");
  const targetSha = String(body.target_sha || "");
  const targetCheckSha = String(body.target_check_sha || "");
  const sourceWorkflowPath = String(body.source_workflow_path || "");
  const provider = String(body.provider || "").toLowerCase();
  const runRef = String(body.run_ref || "");
  const detailsUrl = String(body.details_url || "");
  const centralRunId = String(body.central_run_id || "");
  const publishRelease = body.publish_release === true;
  const requestedTtl = Number(body.ttl_seconds || REMOTE_RUN_DEFAULT_TTL_SECONDS);
  if (!Number.isFinite(requestedTtl)) throw new HttpError(400, "ttl_seconds is invalid");
  const ttl = Math.max(300, Math.min(Math.trunc(requestedTtl), REMOTE_RUN_MAX_TTL_SECONDS));

  if (!/^HereLiesAz\/[A-Za-z0-9_.-]+$/.test(targetRepository)) {
    throw new HttpError(400, "target_repository is invalid");
  }
  if (!/^[a-f0-9]{40}$/i.test(targetSha) || !/^[a-f0-9]{40}$/i.test(targetCheckSha)) {
    throw new HttpError(400, "target SHA is invalid");
  }
  if (!/^\.github\/workflows\/[^/]+\.ya?ml$/.test(sourceWorkflowPath)) {
    throw new HttpError(400, "source_workflow_path is invalid");
  }
  if (!/^[a-z0-9_.-]{1,40}$/.test(provider)) {
    throw new HttpError(400, "provider is invalid");
  }
  if (!runRef || runRef.length > 200) {
    throw new HttpError(400, "run_ref is invalid");
  }
  if (detailsUrl) {
    let parsed;
    try {
      parsed = new URL(detailsUrl);
    } catch {
      throw new HttpError(400, "details_url is invalid");
    }
    if (parsed.protocol !== "https:") throw new HttpError(400, "details_url must use HTTPS");
  }
  if (!/^\d+$/.test(centralRunId)) {
    throw new HttpError(400, "central_run_id is invalid");
  }
  // The run and attempt that order this token against later runs for the same status come from
  // the verified OIDC token where it carries them, not from the request body.
  const oidcRunId = String(claims.run_id || "");
  if (oidcRunId && oidcRunId !== centralRunId) {
    throw new HttpError(400, "central_run_id does not match the caller's run");
  }
  const runAttempt = /^[1-9]\d{0,5}$/.test(String(claims.run_attempt || "")) ? Number(claims.run_attempt) : 1;

  const repo = await githubApi(env, `/repos/${targetRepository}`);
  if (String(repo.owner?.id) !== OWNER_ID ||
      String(repo.owner?.login || "").toLowerCase() !== OWNER_LOGIN.toLowerCase()) {
    throw new HttpError(403, "Target repository is not owned by HereLiesAz");
  }

  const now = Math.floor(Date.now() / 1000);
  const tokenClaims = {
    kind: "remote-compute",
    jti: newRemoteRunJti(),
    provider,
    iat: now,
    exp: now + ttl,
    target_repository: targetRepository,
    target_sha: targetSha,
    target_check_sha: targetCheckSha,
    source_workflow_path: sourceWorkflowPath,
    run_ref: runRef,
    central_run_id: centralRunId,
    run_attempt: runAttempt,
    details_url: detailsUrl,
    publish_release: publishRelease,
  };
  // Recorded before the token exists: a callback from any earlier run for this status is refused
  // from now on, and the sweep fails this one if its token expires with no result.
  const newer = await recordRemoteRunStart(env.REMOTE_RUN_JTI, tokenClaims, now);
  if (newer) {
    throw new HttpError(409, `A later central run (${newer.central_run_id} attempt ${newer.run_attempt}) already started for this status`);
  }
  const token = await createRemoteRunToken(env.DISPATCH_TOKEN, tokenClaims);

  return json({
    ok: true,
    callback_url: `${url.origin}/remote-run/callback`,
    callback_token: token,
    expires_at: new Date((now + ttl) * 1000).toISOString(),
  }, 201);
}

async function dispatchRemoteRunResult(env, run, state, description) {
  await githubApi(
    env,
    `/repos/${CENTRAL_REPOSITORY}/actions/workflows/remote-run-result.yml/dispatches`,
    "POST",
    {
      ref: "main",
      inputs: {
        target_repository: run.target_repository,
        target_sha: run.target_sha,
        target_check_sha: run.target_check_sha,
        source_workflow_path: run.source_workflow_path,
        provider: run.provider,
        run_ref: run.run_ref,
        remote_state: state,
        remote_description: description,
        details_url: run.details_url,
        publish_release: run.publish_release === true ? "true" : "false",
      },
    },
    true,
  );
}

// Hourly (the cron in wrangler.jsonc): a remote run whose kernel died never calls back, so its
// commit status would stay pending forever. Fail every run still pending after its token expired.
async function sweepRemoteRuns(env, now = Math.floor(Date.now() / 1000)) {
  if (!env.REMOTE_RUN_JTI) return [];
  return sweepExpiredRemoteRuns(env.REMOTE_RUN_JTI, (record) => dispatchRemoteRunResult(
    env,
    { ...record, publish_release: false },
    "failure",
    REMOTE_RUN_EXPIRED_DESCRIPTION,
  ), now);
}

async function receiveRemoteRunCallback(request, env) {
  requireDispatchToken(env);

  const bearer = request.headers.get("Authorization") || "";
  const match = bearer.match(/^Bearer\s+(.+)$/i);
  if (!match) throw new HttpError(401, "Missing remote-run callback token");

  let claims;
  try {
    claims = await verifyRemoteRunToken(env.DISPATCH_TOKEN, match[1]);
  } catch (error) {
    throw new HttpError(401, error instanceof Error ? error.message : "Invalid remote-run callback token");
  }
  if (claims.kind !== "remote-compute") throw new HttpError(400, "Unsupported remote-run kind");
  if (!claims.provider || !claims.run_ref) throw new HttpError(400, "Remote-run token is missing provider identity");
  // Checked now, recorded only after the finalizer was dispatched: a malformed first request or a
  // transient GitHub failure must not burn the only token the runner has, so its retry can succeed.
  if (!(await remoteRunJtiIsFresh(env.REMOTE_RUN_JTI, claims))) {
    throw new HttpError(409, "Remote-run callback token was already used");
  }
  // A rerun or retry for the same status replaced this run: its late result must not overwrite the
  // newer run's status (or cancel the newer finalizer through the shared concurrency group).
  const newer = await remoteRunSupersededBy(env.REMOTE_RUN_JTI, claims);
  if (newer) {
    throw new HttpError(409, `Remote run was superseded by central run ${newer.central_run_id} attempt ${newer.run_attempt}`);
  }

  const body = await readJsonBody(request);
  let state;
  try {
    state = normalizeRemoteRunState(body.state);
  } catch (error) {
    throw new HttpError(400, error instanceof Error ? error.message : "Invalid remote-run state");
  }

  const fallback = state === "success"
    ? `${claims.provider} remote run ${claims.run_ref} completed.`
    : `${claims.provider} remote run ${claims.run_ref} failed.`;
  const description = sanitizeStatusDescription(body.description, fallback);

  await dispatchRemoteRunResult(env, claims, state, description);
  // Reported first: the finalizer is already dispatched, so the sweep must stop treating this run
  // as pending before anything else can fail. If the later single-use write fails, the runner's
  // retry just dispatches the same result again; the other order let a failed second write leave
  // the record pending and the sweep then dispatch a failure over this success.
  await markRemoteRunReported(env.REMOTE_RUN_JTI, claims);
  await markRemoteRunJtiUsed(env.REMOTE_RUN_JTI, claims);

  return json({
    ok: true,
    target_repository: claims.target_repository,
    target_sha: claims.target_sha,
    provider: claims.provider,
    run_ref: claims.run_ref,
    state,
    finalizer_dispatched: true,
  }, 202);
}

async function receiveLegacyOidcDispatch(request, env) {
  requireDispatchToken(env);

  const bearer = request.headers.get("Authorization") || "";
  const match = bearer.match(/^Bearer\s+(.+)$/i);
  if (!match) throw new HttpError(401, "Missing OIDC bearer token");

  const claims = await verifyGitHubOidc(match[1]);
  const rawBody = await readRawBody(request);

  let body;
  try {
    body = JSON.parse(rawBody);
  } catch {
    throw new HttpError(400, "Request body is not valid JSON");
  }

  validateLegacyDispatch(body, claims);
  await dispatchGateway(env, body);
  return json({
    ok: true,
    repository: body.repository,
    repository_id: String(body.repository_id),
    source_workflow_path: body.source_workflow_path,
    legacy_proxy: true,
  }, 202);
}

async function gatewayEnvelope(body) {
  const encoded = await gzipBase64Utf8(JSON.stringify(body));
  if (encoded.length > MAX_WORKFLOW_DISPATCH_INPUT_CHARS) {
    throw new HttpError(413, "Compressed dispatch payload is too large for workflow_dispatch");
  }
  return encoded;
}

function gatewayDispatchBody(body, encoded) {
  return {
    ref: "main",
    inputs: {
      repository: body.repository,
      repository_id: String(body.repository_id),
      request_b64: encoded,
      event_label: [body.event_name, body.event?.action].filter(Boolean).join("/").slice(0, 100),
    },
  };
}

async function dispatchGateway(env, body) {
  const requestB64 = await gatewayEnvelope(body);
  const response = await githubApi(
    env,
    `/repos/${CENTRAL_REPOSITORY}/actions/workflows/${GATEWAY_WORKFLOW}/dispatches`,
    "POST",
    gatewayDispatchBody(body, requestB64),
    true,
  );
  return response;
}

function validateLegacyDispatch(body, claims) {
  const required = [
    "repository", "repository_id", "repository_owner", "repository_owner_id",
    "sha", "check_sha", "ref", "actor", "event_name", "run_id",
    "workflow_ref", "workflow_name", "source_workflow_path", "source_sha256",
  ];

  for (const key of required) {
    if (body[key] === undefined || body[key] === null || String(body[key]).length === 0) {
      throw new HttpError(400, `Missing field: ${key}`);
    }
  }

  if (String(claims.repository_owner_id) !== OWNER_ID ||
      String(claims.repository_owner || "").toLowerCase() !== OWNER_LOGIN.toLowerCase()) {
    throw new HttpError(403, "OIDC repository owner is not HereLiesAz");
  }
  if (String(body.repository_owner_id) !== OWNER_ID ||
      String(body.repository_owner).toLowerCase() !== OWNER_LOGIN.toLowerCase()) {
    throw new HttpError(403, "Request repository owner is not HereLiesAz");
  }

  for (const key of ["repository", "repository_id", "sha", "ref", "event_name", "actor"]) {
    exactClaim(body, claims, key);
  }

  const expectedCheckSha = body.event?.pull_request?.head?.sha || body.sha;
  if (String(body.check_sha) !== String(expectedCheckSha)) {
    throw new HttpError(403, "check_sha does not match the GitHub event");
  }

  if (!/^\.github\/workflows\/[^/]+\.ya?ml$/.test(String(body.source_workflow_path))) {
    throw new HttpError(400, "source_workflow_path must name a top-level GitHub workflow file");
  }
  if (!/^[a-f0-9]{64}$/i.test(String(body.source_sha256))) {
    throw new HttpError(400, "source_sha256 is invalid");
  }

  const workflowRef = String(claims.workflow_ref || "");
  const expectedPrefix = `${body.repository}/${body.source_workflow_path}@`;
  if (!workflowRef.startsWith(expectedPrefix)) {
    throw new HttpError(403, "OIDC workflow_ref does not match the claimed source workflow");
  }
}

function exactClaim(body, claims, key) {
  if (claims[key] === undefined || String(body[key]) !== String(claims[key])) {
    throw new HttpError(403, `OIDC ${key} does not match request body`);
  }
}

async function readRawBody(request) {
  const declared = Number(request.headers.get("content-length"));
  if (Number.isFinite(declared) && declared > MAX_REQUEST_JSON_BYTES) {
    throw new HttpError(413, "Request payload is too large");
  }
  if (!request.body) return "";
  // Read with a cap: a missing or lying Content-Length must not make the isolate buffer the whole body
  // (this runs before the webhook signature is checked).
  const reader = request.body.getReader();
  const chunks = [];
  let total = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    total += value.byteLength;
    if (total > MAX_REQUEST_JSON_BYTES) {
      await reader.cancel().catch(() => {});
      throw new HttpError(413, "Request payload is too large");
    }
    chunks.push(value);
  }
  const bytes = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return new TextDecoder().decode(bytes);
}

async function readJsonBody(request) {
  const raw = await readRawBody(request);
  try {
    return JSON.parse(raw);
  } catch {
    throw new HttpError(400, "Request body is not valid JSON");
  }
}

function requireDispatchToken(env) {
  if (!env.DISPATCH_TOKEN) {
    throw new HttpError(500, "Worker DISPATCH_TOKEN is not configured");
  }
}


/** Outcome writes use a single-repository App token; log downloads use only the
 * trusted controller's credential and never forward it across GitHub's redirect.
 */
function outcomeOptions(env, ctx = null) {
  return {
    hash: sha256Hex, ownerId: OWNER_ID, appId: env.GH_APP_ID,
    ...(env.WORKFLOW_PROGRESS ? {reportProgress: async outcome => {
      const event={type:"logs",kind:"central",repository:outcome.repository,repository_id:outcome.repository_id,
        workflow_path:outcome.workflow_path,execution_repository:CENTRAL_REPOSITORY,run_id:outcome.run_id,
        attempt:outcome.attempt,sha:outcome.target_sha,ref:outcome.target_ref,conclusion:outcome.conclusion,
        archive_status:outcome.logs_status,archive_url:"https://github.com/"+outcome.repository+"/tree/workflow-outcomes/runs/"+outcome.run_id+"/"+outcome.attempt};
      await env.WORKFLOW_PROGRESS.getByName(outcome.repository_id).publish(event,await sha256Hex("logs:"+outcome.repository_id+":"+outcome.run_id+":"+outcome.attempt+":"+outcome.logs_status));
    }} : {}),
    ...(ctx ? {defer: promise => ctx.waitUntil(promise)} : {}),
    async targetApi(repository, repositoryId) {
      const id = Number(repositoryId);
      if (!Number.isSafeInteger(id) || String(id) !== String(repositoryId)) throw Error("Invalid original repository ID");
      const minted = await mintInstallationToken(env, {
        repository_ids: [id], permissions: {contents: "write", checks: "write"},
      });
      const prefix = "/repos/" + repository + "/";
      return (path, method, body) => {
        if (!path.startsWith(prefix)) throw Error("Outcome write outside original repository");
        return githubApi(env, path, method, body, false, minted.token);
      };
    },
    async downloadArchive(outcome) {
      const token = await githubInstallationToken(env);
      const path = "/repos/" + CENTRAL_REPOSITORY + "/actions/runs/" + outcome.run_id + "/attempts/" + outcome.attempt + "/logs";
      let location = new URL("https://api.github.com" + path);
      let response = await fetch(location, {
        redirect: "manual", headers: {Authorization: "Bearer " + token,
          Accept: "application/vnd.github+json", "X-GitHub-Api-Version": API_VERSION,
          "User-Agent": "HereLiesAz-workflows-cloudflare-gateway"},
      });
      const redirect = status => [301, 302, 303, 307, 308].includes(status);
      for (let hops = 0; redirect(response.status); hops++) {
        if (hops >= 4) throw Error("Too many GitHub log archive redirects");
        const next = response.headers.get("location");
        if (!next) throw Error("Missing GitHub log archive redirect");
        location = new URL(next, location);
        if (location.protocol !== "https:" || location.username || location.password) throw Error("Invalid GitHub log archive redirect");
        await response.body?.cancel().catch(() => {});
        // The API credential is never forwarded, even if storage redirects again.
        response = await fetch(location, {redirect: "manual"});
      }
      return response;
    },
  };
}

/** Close the fast-completion race from the already-running gateway, without a new job. */
async function receiveOutcomeCompletion(request, env, ctx) {
  const bearer = (request.headers.get("Authorization") || "").match(/^Bearer\s+(.+)$/i);
  if (!bearer) throw new HttpError(401, "Missing central gateway OIDC bearer token");
  const claims = await verifyGitHubOidc(bearer[1]);
  if (String(claims.repository || "").toLowerCase() !== CENTRAL_REPOSITORY.toLowerCase() ||
      String(claims.repository_owner_id || "") !== OWNER_ID ||
      claims.workflow_ref !== CENTRAL_REPOSITORY + "/.github/workflows/gateway.yml@refs/heads/main") {
    throw new HttpError(403, "Only the main central gateway may request completion repair");
  }
  const body = await readJsonBody(request);
  if (!/^[1-9][0-9]{0,19}$/.test(String(body.run_id)) ||
      !/^[1-9][0-9]{0,19}$/.test(String(body.attempt))) throw new HttpError(400, "Invalid run attempt");
  const recorded = await reportCentralAttempt(String(body.run_id), String(body.attempt),
    (path, method, payload) => githubApi(env, path, method, payload), EVENT_CONSUMERS, outcomeOptions(env, ctx));
  return json({ok: true, recorded}, 202);
}

async function githubApi(env, path, method = "GET", body = undefined, allowEmpty = false, scopedToken = null) {
  const token = scopedToken || await githubInstallationToken(env);
  const response = await fetch(`https://api.github.com${path}`, {
    method,
    headers: {
      "Accept": "application/vnd.github+json",
      "Authorization": `Bearer ${token}`,
      "Content-Type": "application/json",
      "User-Agent": "HereLiesAz-workflows-cloudflare-gateway",
      "X-GitHub-Api-Version": API_VERSION,
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });

  if (!response.ok) {
    const detail = await response.text();
    if (response.status === 401 && !scopedToken) {
      githubInstallationTokenCache = "";
      githubInstallationTokenExpiresAt = 0;
    }
    // GitHub's body can carry App-side detail; keep it in the Worker log, not in the response.
    // The status stays in the message: ci-status.js branches on "(404)", "(409)" and "(422)".
    console.error(`GitHub API ${method} ${path.split("?")[0]} failed (${response.status}): ${detail.slice(0, 2000)}`);
    const error = new HttpError(502, `GitHub API failed (${response.status})`);
    // GitHub primary and secondary throttles can use either 403 or 429.
    error.rateLimited = response.status === 429 || (response.status === 403 &&
      (response.headers.get("retry-after") !== null || response.headers.get("x-ratelimit-remaining") === "0" ||
       /rate limit|secondary rate/i.test(detail)));
    if (error.rateLimited) {
      const retry = Number(response.headers.get("retry-after") || 0) * 1000;
      const reset = response.headers.get("x-ratelimit-remaining") === "0"
        ? Number(response.headers.get("x-ratelimit-reset") || 0) * 1000 - Date.now() : 0;
      error.retryAfterMs = Math.max(60000, Number.isFinite(retry) ? retry : 0, Number.isFinite(reset) ? reset : 0);
    }
    throw error;
  }
  if (response.status === 204 || allowEmpty) return null;
  return response.json();
}

/** Authenticate a read-only stream against current GitHub repository and Actions access. */
async function receiveProgressSubscription(request,env,repositoryId){
  if(!env.WORKFLOW_PROGRESS)throw new HttpError(503,"Workflow progress relay unavailable");
  const match=(request.headers.get("Authorization")||"").match(/^Bearer\s+([^\s]+)$/i);
  if(!match)throw new HttpError(401,"GitHub bearer token required");
  const token=match[1];
  const result=await callerGitHubApi(token,"/repositories/"+repositoryId);
  const repo=result.body;
  if(result.status===401)throw new HttpError(401,"GitHub token rejected");
  if(result.status!==200||!repo||String(repo.id)!==repositoryId||repo.private!==false||
      String(repo.owner?.id)!==OWNER_ID||!/^HereLiesAz\/[A-Za-z0-9_.-]+$/i.test(repo.full_name))throw new HttpError(403,"Repository unavailable");
  const registered=EVENT_CONSUMERS[repositoryId];
  if(repo.full_name.toLowerCase()!==CENTRAL_REPOSITORY.toLowerCase()&&
      (!registered||registered.repository.toLowerCase()!==repo.full_name.toLowerCase()))throw new HttpError(403,"Repository not registered");
  const access=await callerGitHubApi(token,"/repos/"+repo.full_name+"/actions/runs?per_page=1");
  if(access.status!==200)throw new HttpError(403,"GitHub Actions read access required");
  const url=new URL(request.url);
  const internal=new URL("https://progress.internal/replay");
  if(url.searchParams.has("after"))internal.searchParams.set("after",url.searchParams.get("after"));
  // Never send the caller's bearer token into durable storage or a WebSocket attachment.
  const headers={};
  if(request.headers.get("Upgrade")?.toLowerCase()==="websocket"){
    headers.Upgrade="websocket";
    for(const header of ["Sec-WebSocket-Key","Sec-WebSocket-Version","Connection"]){
      const value=request.headers.get(header);if(value)headers[header]=value;
    }
  }
  return env.WORKFLOW_PROGRESS.getByName(repositoryId).fetch(new Request(internal,{headers}));
}

// GitHub as the caller of /web-deploy sees it. Returns the status instead of throwing, so the
// route can tell a bad token from a repository the token cannot reach (and read its write probe).
async function callerGitHubApi(token, path, method = "GET", payload) {
  const response = await fetch(`https://api.github.com${path}`, {
    method,
    headers: {
      "Accept": "application/vnd.github+json",
      "Authorization": `Bearer ${token}`,
      "User-Agent": "HereLiesAz-workflows-cloudflare-gateway",
      "X-GitHub-Api-Version": API_VERSION,
      ...(payload === undefined ? {} : { "Content-Type": "application/json" }),
    },
    ...(payload === undefined ? {} : { body: JSON.stringify(payload) }),
  });
  const body = response.ok ? await response.json() : null;
  return { status: response.status, body };
}

async function githubInstallationToken(env) {
  const now = Math.floor(Date.now() / 1000);
  if (githubInstallationTokenCache && now < githubInstallationTokenExpiresAt - 120) {
    return githubInstallationTokenCache;
  }

  const minted = await mintInstallationToken(env);
  githubInstallationTokenCache = minted.token;
  githubInstallationTokenExpiresAt = minted.expiresAt;
  return minted.token;
}

/**
 * Mint an installation token for the App's installation on OWNER_LOGIN. `request` is the body of
 * GitHub's access-token call: empty for the installation's full access, or `repositories` and
 * `permissions` to narrow it (never wider than the App's own grant — GitHub refuses that with 422).
 */
async function mintInstallationToken(env, request = {}) {
  requireGitHubAppCredentials(env);

  const appJwt = await createGitHubAppJwt(env);
  const installationsResponse = await fetch("https://api.github.com/app/installations?per_page=100", {
    headers: {
      "Accept": "application/vnd.github+json",
      "Authorization": `Bearer ${appJwt}`,
      "User-Agent": "HereLiesAz-workflows-cloudflare-gateway",
      "X-GitHub-Api-Version": API_VERSION,
    },
  });
  if (!installationsResponse.ok) {
    const detail = await installationsResponse.text();
    throw new HttpError(502, `GitHub App installation lookup failed (${installationsResponse.status}): ${detail}`);
  }

  const installations = await installationsResponse.json();
  const installation = Array.isArray(installations)
    ? installations.find((item) =>
        String(item?.account?.id) === OWNER_ID &&
        String(item?.account?.login || "").toLowerCase() === OWNER_LOGIN.toLowerCase())
    : undefined;
  if (!installation?.id) {
    throw new HttpError(502, `GitHub App is not installed on ${OWNER_LOGIN}`);
  }

  const tokenResponse = await fetch(
    `https://api.github.com/app/installations/${installation.id}/access_tokens`,
    {
      method: "POST",
      headers: {
        "Accept": "application/vnd.github+json",
        "Authorization": `Bearer ${appJwt}`,
        "Content-Type": "application/json",
        "User-Agent": "HereLiesAz-workflows-cloudflare-gateway",
        "X-GitHub-Api-Version": API_VERSION,
      },
      body: JSON.stringify(request),
    },
  );
  if (!tokenResponse.ok) {
    const detail = await tokenResponse.text();
    throw new HttpError(502, `GitHub App token creation failed (${tokenResponse.status}): ${detail}`);
  }

  const payload = await tokenResponse.json();
  const token = String(payload?.token || "");
  const expiresAt = Date.parse(String(payload?.expires_at || ""));
  if (!token || !Number.isFinite(expiresAt)) {
    throw new HttpError(502, "GitHub App returned an invalid installation token");
  }

  return { token, expiresAt: Math.floor(expiresAt / 1000) };
}

function requireGitHubAppCredentials(env) {
  if (!env.GH_APP_ID) throw new HttpError(500, "Worker GH_APP_ID is not configured");
  if (!env.GH_PRIVATE_KEY) throw new HttpError(500, "Worker GH_PRIVATE_KEY is not configured");
}

async function createGitHubAppJwt(env) {
  const now = Math.floor(Date.now() / 1000);
  const header = base64UrlEncodeUtf8(JSON.stringify({ alg: "RS256", typ: "JWT" }));
  const payload = base64UrlEncodeUtf8(JSON.stringify({
    iat: now - 60,
    exp: now + 9 * 60,
    iss: String(env.GH_APP_ID),
  }));
  const signingInput = `${header}.${payload}`;
  const key = await importGitHubPrivateKey(String(env.GH_PRIVATE_KEY));
  const signature = await crypto.subtle.sign(
    { name: "RSASSA-PKCS1-v1_5" },
    key,
    new TextEncoder().encode(signingInput),
  );
  return `${signingInput}.${base64UrlEncodeBytes(new Uint8Array(signature))}`;
}

async function importGitHubPrivateKey(pem) {
  const normalized = pem.replace(/\\n/g, "\n").trim();
  let der;
  if (normalized.includes("-----BEGIN PRIVATE KEY-----")) {
    der = pemBodyToBytes(normalized, "PRIVATE KEY");
  } else if (normalized.includes("-----BEGIN RSA PRIVATE KEY-----")) {
    const pkcs1 = pemBodyToBytes(normalized, "RSA PRIVATE KEY");
    der = wrapPkcs1RsaPrivateKeyAsPkcs8(pkcs1);
  } else {
    throw new HttpError(500, "GH_PRIVATE_KEY must contain a PKCS#8 or RSA private-key PEM");
  }

  try {
    return await crypto.subtle.importKey(
      "pkcs8",
      der,
      { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" },
      false,
      ["sign"],
    );
  } catch {
    throw new HttpError(500, "GH_PRIVATE_KEY could not be imported as an RSA private key");
  }
}

function pemBodyToBytes(pem, label) {
  const body = pem
    .replace(`-----BEGIN ${label}-----`, "")
    .replace(`-----END ${label}-----`, "")
    .replace(/\s+/g, "");
  if (!body) throw new HttpError(500, `GH_PRIVATE_KEY ${label} PEM is empty`);
  const binary = atob(body);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i);
  return bytes;
}

function wrapPkcs1RsaPrivateKeyAsPkcs8(pkcs1) {
  // PrivateKeyInfo ::= SEQUENCE {
  //   version INTEGER 0,
  //   privateKeyAlgorithm rsaEncryption,
  //   privateKey OCTET STRING (PKCS#1 RSAPrivateKey)
  // }
  const version = new Uint8Array([0x02, 0x01, 0x00]);
  const algorithm = new Uint8Array([
    0x30, 0x0d,
    0x06, 0x09, 0x2a, 0x86, 0x48, 0x86, 0xf7, 0x0d, 0x01, 0x01, 0x01,
    0x05, 0x00,
  ]);
  const privateKey = derEncode(0x04, pkcs1);
  return derEncode(0x30, concatBytes(version, algorithm, privateKey));
}

function derEncode(tag, value) {
  const length = value.length;
  let lengthBytes;
  if (length < 0x80) {
    lengthBytes = new Uint8Array([length]);
  } else {
    const parts = [];
    let remaining = length;
    while (remaining > 0) {
      parts.unshift(remaining & 0xff);
      remaining >>>= 8;
    }
    lengthBytes = new Uint8Array([0x80 | parts.length, ...parts]);
  }
  return concatBytes(new Uint8Array([tag]), lengthBytes, value);
}

function concatBytes(...arrays) {
  const length = arrays.reduce((sum, item) => sum + item.length, 0);
  const out = new Uint8Array(length);
  let offset = 0;
  for (const item of arrays) {
    out.set(item, offset);
    offset += item.length;
  }
  return out;
}

function base64UrlEncodeUtf8(value) {
  return base64UrlEncodeBytes(new TextEncoder().encode(value));
}

function base64UrlEncodeBytes(bytes) {
  let binary = "";
  const chunkSize = 0x8000;
  for (let i = 0; i < bytes.length; i += chunkSize) {
    binary += String.fromCharCode(...bytes.subarray(i, Math.min(i + chunkSize, bytes.length)));
  }
  return btoa(binary).replace(/=/g, "").replace(/\+/g, "-").replace(/\//g, "_");
}

async function derivedWebhookSecret(env) {
  const key = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(env.DISPATCH_TOKEN),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );
  const signature = await crypto.subtle.sign(
    "HMAC",
    key,
    new TextEncoder().encode("HereLiesAz/workflows:webhook-signing:v1"),
  );
  return bytesToHex(new Uint8Array(signature));
}

async function verifyWebhookSignature(env, rawBody, suppliedHex) {
  if (!/^[0-9a-f]{64}$/i.test(suppliedHex)) return false;
  const secret = await derivedWebhookSecret(env);
  const key = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["verify"],
  );
  const supplied = hexToBytes(suppliedHex);
  return crypto.subtle.verify(
    "HMAC",
    key,
    supplied,
    new TextEncoder().encode(rawBody),
  );
}

function bytesToHex(bytes) {
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

async function sha256Hex(text) {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(digest)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}

function hexToBytes(hex) {
  const out = new Uint8Array(hex.length / 2);
  for (let i = 0; i < out.length; i += 1) out[i] = parseInt(hex.slice(i * 2, i * 2 + 2), 16);
  return out;
}

async function verifyGitHubOidc(token) {
  const parts = token.split(".");
  if (parts.length !== 3) throw new HttpError(401, "Malformed OIDC token");

  let header;
  let claims;
  try {
    header = JSON.parse(new TextDecoder().decode(base64UrlDecode(parts[0])));
    claims = JSON.parse(new TextDecoder().decode(base64UrlDecode(parts[1])));
  } catch {
    throw new HttpError(401, "Malformed OIDC token payload");
  }

  if (header.alg !== "RS256" || !header.kid) throw new HttpError(401, "Unsupported OIDC signing key");
  if (claims.iss !== GITHUB_ISSUER) throw new HttpError(401, "Unexpected OIDC issuer");

  const audiences = Array.isArray(claims.aud) ? claims.aud : [claims.aud];
  if (!audiences.includes(EXPECTED_AUDIENCE)) throw new HttpError(401, "Unexpected OIDC audience");

  const now = Math.floor(Date.now() / 1000);
  if (!Number.isFinite(claims.exp) || claims.exp < now - 30) throw new HttpError(401, "Expired OIDC token");
  if (claims.nbf !== undefined && Number(claims.nbf) > now + 30) throw new HttpError(401, "OIDC token is not valid yet");

  let jwks = await getJwks();
  let jwk = jwks.keys.find((key) => key.kid === header.kid && key.kty === "RSA");
  if (!jwk) {
    jwksCacheExpiresAt = 0;
    jwks = await getJwks();
    jwk = jwks.keys.find((key) => key.kid === header.kid && key.kty === "RSA");
  }
  if (!jwk) throw new HttpError(401, "Unknown GitHub OIDC signing key");

  const key = await crypto.subtle.importKey(
    "jwk", jwk, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"],
  );
  const signed = new TextEncoder().encode(`${parts[0]}.${parts[1]}`);
  const signature = base64UrlDecode(parts[2]);
  const valid = await crypto.subtle.verify("RSASSA-PKCS1-v1_5", key, signature, signed);
  if (!valid) throw new HttpError(401, "Invalid GitHub OIDC signature");
  return claims;
}

async function getJwks() {
  const now = Date.now();
  if (jwksCache && now < jwksCacheExpiresAt) return jwksCache;

  const response = await fetch(GITHUB_JWKS, {
    headers: { "Accept": "application/json" },
    cf: { cacheTtl: 3600, cacheEverything: true },
  });
  if (!response.ok) throw new HttpError(502, "Could not load GitHub OIDC signing keys");
  jwksCache = await response.json();
  jwksCacheExpiresAt = now + 60 * 60 * 1000;
  return jwksCache;
}

function base64UrlDecode(value) {
  const normalized = value.replace(/-/g, "+").replace(/_/g, "/");
  const padded = normalized + "=".repeat((4 - (normalized.length % 4)) % 4);
  const binary = atob(padded);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i);
  return bytes;
}

async function gzipBase64Utf8(value) {
  const bytes = new TextEncoder().encode(value);
  const compressedStream = new Blob([bytes]).stream().pipeThrough(new CompressionStream("gzip"));
  const compressed = new Uint8Array(await new Response(compressedStream).arrayBuffer());
  return base64EncodeBytes(compressed);
}

function base64EncodeBytes(bytes) {
  let binary = "";
  const chunkSize = 0x8000;
  for (let i = 0; i < bytes.length; i += chunkSize) {
    const chunk = bytes.subarray(i, Math.min(i + chunkSize, bytes.length));
    binary += String.fromCharCode(...chunk);
  }
  return btoa(binary);
}

function json(value, status = 200) {
  return new Response(JSON.stringify(value), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store" },
  });
}

class HttpError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}
