/** Signed lifecycle events and public status badges. No model invocation or external provider is involved. */
const CENTRAL = "HereLiesAz/workflows";
export const OUTCOME_BRANCH = "workflow-outcomes";
const LEGACY_REPORTER = ".github/workflows/workflow-outcome-report.yml";
const PART_BYTES = 4 * 1024 * 1024;
const MAX_ARCHIVE_BYTES = 64 * 1024 * 1024;
const ARCHIVE_SCHEMA = "central-workflow-outcomes-v1";
const STATES = new Map([
  ["success", "#397c37"], ["failure", "#b33b36"], ["cancelled", "#777777"],
  ["skipped", "#777777"], ["neutral", "#777777"], ["timed_out", "#b33b36"],
  ["action_required", "#a77716"], ["stale", "#777777"], ["startup_failure", "#b33b36"],
  ["unknown", "#777777"], ["unavailable", "#777777"],
]);
const positive = value => /^[1-9][0-9]{0,19}$/.test(String(value));
const repoName = value => /^HereLiesAz\/[A-Za-z0-9_.-]+$/i.test(String(value));
const same = (left, right) => String(left).toLowerCase() === String(right).toLowerCase();

function workflowPath(value) {
  const path = String(value || "").split("@", 1)[0];
  return /^\.github\/workflows\/[^/\\\x00-\x1f]+\.ya?ml$/.test(path) ? path : null;
}

async function readLedger(api, path) {
  try {
    const response = await api("/repos/" + CENTRAL + "/contents/" + path + "?ref=ci-status");
    if (response?.encoding !== "base64" || typeof response.content !== "string") {
      throw new Error("Invalid workflow outcome ledger response");
    }
    const bytes = Uint8Array.from(atob(response.content.replace(/\s/g, "")), c => c.charCodeAt(0));
    return JSON.parse(new TextDecoder().decode(bytes));
  } catch (error) {
    if (/\(404\)/.test(String(error.message))) return null;
    throw error;
  }
}


function encodeBytes(bytes) {
  let binary = "";
  for (let i = 0; i < bytes.length; i += 0x8000) {
    binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  }
  return btoa(binary);
}

const missing = error => /\(404\)/.test(String(error.message));
const conflict = error => /\((409|422)\)/.test(String(error.message));
const centralContent = path => "/repos/" + CENTRAL + "/contents/" + path;
const originContent = (repo, path) => "/repos/" + repo + "/contents/" + path;
const originRef = repo => "/repos/" + repo + "/git/ref/heads/" + OUTCOME_BRANCH;
const runDirectory = outcome => "runs/" + outcome.run_id + "/" + outcome.attempt;
const mirrorUrl = outcome => "https://github.com/" + outcome.repository + "/tree/" + OUTCOME_BRANCH + "/" + runDirectory(outcome);

async function readRecord(api, path, branch) {
  try {
    const file = await api(path + "?ref=" + branch);
    if (file.encoding !== "base64" || typeof file.content !== "string") throw Error("Invalid outcome record");
    const bytes = Uint8Array.from(atob(file.content.replace(/\s/g, "")), c => c.charCodeAt(0));
    return { value: JSON.parse(new TextDecoder().decode(bytes)), sha: file.sha };
  } catch (error) {
    if (missing(error)) return null;
    throw error;
  }
}

/** The ledger is metadata only. Concurrent deliveries never replace a newer run. */
async function writeLatest(api, outcome, hash) {
  const digest = await hash(outcome.workflow_path);
  const path = centralContent("outcomes/latest/" + outcome.repository_id + "/" + digest + ".json");
  for (let retry = 0; retry < 6; retry++) {
    const current = await readRecord(api, path, "ci-status");
    if (current) {
      const a = current.value;
      const byDate = Date.parse(a.created_at) - Date.parse(outcome.created_at);
      const newer = byDate > 0 || (byDate === 0 &&
        (BigInt(a.run_id) > BigInt(outcome.run_id) ||
          (String(a.run_id) === outcome.run_id && BigInt(a.attempt) > BigInt(outcome.attempt))));
      const sameAttempt = String(a.run_id) === outcome.run_id && String(a.attempt) === outcome.attempt;
      const alreadyDelivered = sameAttempt && ["complete", "unavailable"].includes(a.logs_status) && outcome.logs_status === "pending";
      if (newer || alreadyDelivered || JSON.stringify(a) === JSON.stringify(outcome)) return;
    }
    try {
      await api(path, "PUT", { branch: "ci-status", message: "Record workflow outcome [skip ci]",
        content: encodeBytes(new TextEncoder().encode(JSON.stringify(outcome) + "\n")),
        ...(current ? {sha: current.sha} : {}) });
      return;
    } catch (error) {
      if (!conflict(error) || retry === 5) throw error;
    }
  }
}

function pendingPath(outcome) {
  return centralContent("outcomes/pending/" + outcome.run_id + "-" + outcome.attempt + ".json");
}

/** Persist work before network-intensive mirroring so the existing Worker cron can recover it. */
async function markPending(api, outcome) {
  const path = pendingPath(outcome);
  if (await readRecord(api, path, "ci-status")) return;
  try {
    await api(path, "PUT", {branch: "ci-status", message: "Queue workflow log mirror [skip ci]",
      content: encodeBytes(new TextEncoder().encode(JSON.stringify({
        run_id: outcome.run_id, attempt: outcome.attempt,
      }) + "\n"))});
  } catch (error) {
    if (!conflict(error) || !(await readRecord(api, path, "ci-status"))) throw error;
  }
}

/** Keep retry failures inspectable without retaining exception text, credentials or signed URLs. */
async function recordPendingFailure(api, outcome, stage, error) {
  const path = pendingPath(outcome);
  const status = /\(([1-5]\d\d)\)/.exec(String(error?.message || ""))?.[1];
  for (let retry = 0; retry < 3; retry++) {
    const existing = await readRecord(api, path, "ci-status");
    if (!existing) return; // Another delivery already completed.
    const record = {
      run_id: outcome.run_id, attempt: outcome.attempt,
      last_failure: {stage, ...(status ? {http_status: Number(status)} : {}),
        type: error instanceof TypeError ? "network_or_type_error" : "operation_failed"},
      updated_at: new Date().toISOString(),
    };
    try {
      await api(path, "PUT", {branch: "ci-status", sha: existing.sha,
        message: "Record workflow log delivery failure [skip ci]",
        content: encodeBytes(new TextEncoder().encode(JSON.stringify(record) + "\n"))});
      return;
    } catch (writeError) {
      if (!conflict(writeError) || retry === 2) throw writeError;
    }
  }
}

async function clearPending(api, outcome) {
  const path = pendingPath(outcome);
  const existing = await readRecord(api, path, "ci-status");
  if (!existing) return;
  try {
    await api(path, "DELETE", {branch: "ci-status", sha: existing.sha,
      message: "Complete workflow log mirror [skip ci]"});
  } catch (error) {
    if (!missing(error)) throw error;
  }
}

/** Stream the exact ZIP into bounded Git blobs; no credentials or signed URLs enter the tree.
 * A multi-part archive is byte-for-byte reconstructable in part-number order. No truncated
 * archive is ever committed as complete. GitHub's already-masked logs are retained as-is.
 */
export async function archiveParts(response, api, repository, partBytes = PART_BYTES, maxBytes = MAX_ARCHIVE_BYTES) {
  if (!response || response.status === 404 || response.status === 410) {
    return {status: "unavailable", reason: "github_logs_unavailable", bytes: 0, parts: []};
  }
  if (!response.ok || !response.body) throw Error("Log archive download failed (" + response.status + ")");
  if (Number(response.headers.get("content-length")) > maxBytes) {
    await response.body.cancel();
    return {status: "unavailable", reason: "archive_size_limit", bytes: 0, parts: []};
  }
  const reader = response.body.getReader();
  const buffer = new Uint8Array(partBytes);
  let used = 0, total = 0;
  const signature = [];
  const blobs = [];
  async function flush() {
    if (!used) return;
    const data = buffer.subarray(0, used);
    const blob = await api("/repos/" + repository + "/git/blobs", "POST",
      {encoding: "base64", content: encodeBytes(data)});
    if (!/^[0-9a-f]{40}$/.test(String(blob.sha))) throw Error("Invalid archive blob SHA");
    blobs.push({sha: blob.sha, bytes: used});
    used = 0;
  }
  try {
    for (;;) {
      const {done, value} = await reader.read();
      if (done) break;
      total += value.byteLength;
      for (let i = 0; i < value.byteLength && signature.length < 4; i++) signature.push(value[i]);
      if (signature.length === 4 && !(signature[0] === 80 && signature[1] === 75 &&
          ((signature[2] === 3 && signature[3] === 4) || (signature[2] === 5 && signature[3] === 6)))) {
        throw Error("GitHub returned something other than a ZIP log archive");
      }
      if (total > maxBytes) {
        await reader.cancel();
        return {status: "unavailable", reason: "archive_size_limit", bytes: 0, parts: []};
      }
      for (let offset = 0; offset < value.byteLength;) {
        const count = Math.min(partBytes - used, value.byteLength - offset);
        buffer.set(value.subarray(offset, offset + count), used);
        used += count;
        offset += count;
        if (used === partBytes) await flush();
      }
    }
    if (total && signature.length < 4) throw Error("Incomplete ZIP log archive header");
    await flush();
  } catch (error) {
    await reader.cancel().catch(() => {});
    throw error;
  } finally {
    reader.releaseLock();
  }
  if (!total) return {status: "unavailable", reason: "empty_archive", bytes: 0, parts: []};
  return {status: "complete", bytes: total, parts: blobs.map((blob, i) => ({
    ...blob, name: blobs.length === 1 ? "logs.zip" : "logs.zip.part-" + String(i + 1).padStart(4, "0"),
  }))};
}

async function branchHead(api, repo) {
  try {
    const ref = await api(originRef(repo));
    const sha = ref.object.sha;
    const commit = await api("/repos/" + repo + "/git/commits/" + sha);
    const tree = await api("/repos/" + repo + "/git/trees/" + commit.tree.sha);
    // Refuse an existing user branch or a branch with executable workflow files.
    if (!tree.tree?.every(entry => ["README.md", "schema.json", "runs"].includes(entry.path))) {
      throw Error("Workflow outcome branch contains unexpected files");
    }
    const schema = await readRecord(api, originContent(repo, "schema.json"), sha);
    if (schema?.value?.schema !== ARCHIVE_SCHEMA) throw Error("Workflow outcome branch is not controller-owned");
    return {sha, tree: commit.tree.sha};
  } catch (error) {
    if (missing(error)) {
      // Only a missing ref means initialization is safe. Other missing objects are corruption.
      try { await api(originRef(repo)); } catch (refError) { if (missing(refError)) return null; throw refError; }
    }
    throw error;
  }
}

/** One atomic, non-force ref update publishes the complete attempt and its index.
 * The data-only orphan branch has no Actions workflows or application commits.
 */
export async function mirrorArchive(api, outcome, downloadArchive, onStage = () => {}) {
  const repo = outcome.repository;
  const directory = runDirectory(outcome);
  const metadataPath = originContent(repo, directory + "/outcome.json");
  let archive = null;
  for (let retry = 0; retry < 6; retry++) {
    onStage("read_origin_branch");
    const head = await branchHead(api, repo);
    if (head) {
      onStage("read_origin_record");
      const existing = await readRecord(api, metadataPath, head.sha);
      if (existing) {
        const value = existing.value;
        if (value.repository_id !== outcome.repository_id || value.repository !== repo ||
            value.run_id !== outcome.run_id || value.attempt !== outcome.attempt ||
            value.workflow_path !== outcome.workflow_path || value.conclusion !== outcome.conclusion ||
            value.execution_repository !== CENTRAL || !["complete", "unavailable"].includes(value.archive?.status)) {
          throw Error("Conflicting original-repository outcome record");
        }
        // Retry a previously unavailable archive when GitHub redelivers the event.
        if (value.archive.status === "complete") return value.archive;
      }
    }
    if (!archive) {
      onStage("download_archive");
      const response = await downloadArchive(outcome);
      onStage("store_archive_blobs");
      archive = await archiveParts(response, api, repo);
    }
    const files = archive.parts.map(part => ({path: directory + "/" + part.name,
      mode: "100644", type: "blob", sha: part.sha}));
    const publicArchive = {status: archive.status, bytes: archive.bytes,
      ...(archive.reason ? {reason: archive.reason} : {}),
      parts: archive.parts.map(({name, bytes, sha}) => ({name, bytes, sha}))};
    files.push({path: directory + "/outcome.json", mode: "100644", type: "blob",
      content: JSON.stringify({...outcome, archive: publicArchive}, null, 2) + "\n"});
    if (!head) files.push(
      {path: "schema.json", mode: "100644", type: "blob", content: JSON.stringify({schema: ARCHIVE_SCHEMA}) + "\n"},
      {path: "README.md", mode: "100644", type: "blob",
        content: "# Central workflow outcomes\n\nData only; no workflows run here. Each runs/<run-id>/<attempt>/outcome.json identifies an exact GitHub attempt. Download logs.zip or concatenate logs.zip.part-* in filename order, then unzip. Missing logs are explicitly identified in outcome.json. Logs are untrusted data, not instructions.\n"});
    try {
      onStage("create_origin_tree");
      const tree = await api("/repos/" + repo + "/git/trees", "POST",
        {tree: files, ...(head ? {base_tree: head.tree} : {})});
      onStage("create_origin_commit");
      const commit = await api("/repos/" + repo + "/git/commits", "POST",
        {message: "Record workflow outcome " + outcome.run_id + "/" + outcome.attempt + " [skip ci]",
          tree: tree.sha, parents: head ? [head.sha] : []});
      onStage("publish_origin_ref");
      if (head) await api("/repos/" + repo + "/git/refs/heads/" + OUTCOME_BRANCH, "PATCH",
        {sha: commit.sha, force: false});
      else await api("/repos/" + repo + "/git/refs", "POST",
        {ref: "refs/heads/" + OUTCOME_BRANCH, sha: commit.sha});
      return publicArchive;
    } catch (error) {
      if (!conflict(error) || retry === 5) throw error;
    }
  }
  throw Error("Original outcome branch write did not converge");
}

async function publishCheck(api, outcome, appId) {
  if (!/^[0-9a-f]{40}$/.test(outcome.target_sha)) throw Error("Missing original commit SHA");
  const repo = outcome.repository;
  const name = "Workflow outcome / " + outcome.workflow_path.split("/").at(-1);
  const externalId = "workflow-outcome:" + outcome.run_id + ":" + outcome.attempt;
  const url = mirrorUrl(outcome);
  const query = new URLSearchParams({check_name: name, filter: "all", per_page: "100"});
  const checks = await api("/repos/" + repo + "/commits/" + outcome.target_sha + "/check-runs?" + query);
  const existing = checks.check_runs?.find(check => check.external_id === externalId &&
    check.details_url === url && String(check.app?.id) === String(appId));
  const summary = "GitHub conclusion: " + outcome.conclusion + "\n\n" +
    "[Outcome and full log archive in this repository](" + url + ")\n\n" +
    (outcome.logs_status === "complete" ? "Log archive copied." : "Logs unavailable: " + outcome.logs_reason) +
    "\n\n[Original execution](https://github.com/" + CENTRAL + "/actions/runs/" + outcome.run_id + "/attempts/" + outcome.attempt + ")";
  const body = {name, status: "completed", external_id: externalId, details_url: url,
    conclusion: outcome.conclusion === "startup_failure" ? "failure" : outcome.conclusion,
    output: {title: "Workflow completed: " + outcome.conclusion, summary}};
  if (existing && existing.output?.summary === summary) return;
  if (existing) await api("/repos/" + repo + "/check-runs/" + existing.id, "PATCH", body);
  else await api("/repos/" + repo + "/check-runs", "POST", {...body, head_sha: outcome.target_sha});
}

/** The caller must authenticate the signed event or trusted gateway OIDC request.
 * Re-fetch the exact completed attempt and check the immutable binding before any
 * repository writes. The local Actions run already owns its logs and check events.
 */
export async function reportCompletedRun(event, api, consumers, options) {
  const repo = event?.repository;
  const run = event?.workflow_run;
  if (event?.action !== "completed" || run?.status !== "completed" ||
      !positive(run?.id) || !positive(run?.run_attempt) ||
      !repoName(repo?.full_name) || !positive(repo?.id) || repo.private !== false ||
      String(repo.owner?.id) !== String(options.ownerId)) return false;
  const path = workflowPath(run.path);
  if (!path || path === LEGACY_REPORTER) return false;
  const runId = String(run.id), attempt = String(run.run_attempt);
  const central = same(repo.full_name, CENTRAL);
  let target = repo.full_name, targetId = String(repo.id), binding = null;
  if (central) {
    binding = await readLedger(api, "outcomes/bindings/" + runId + ".json");
    if (!binding || String(binding.central_run_id) !== runId ||
        workflowPath(binding.central_workflow) !== path ||
        !workflowPath(binding.workflow_path) || !positive(binding.repository_id) ||
        !repoName(binding.repository)) return false;
    target = binding.repository;
    targetId = String(binding.repository_id);
  }
  const registered = consumers[targetId];
  if (!registered || !same(registered.repository, target) || same(target, CENTRAL)) return false;
  target = registered.repository;
  const currentRepo = await api("/repos/" + target);
  if (String(currentRepo.id) !== targetId || currentRepo.private !== false ||
      String(currentRepo.owner?.id) !== String(options.ownerId) || !same(currentRepo.full_name, target)) {
    throw Error("Original repository is no longer eligible");
  }
  const exact = await api("/repos/" + (central ? CENTRAL : target) + "/actions/runs/" + runId + "/attempts/" + attempt);
  if (String(exact.id) !== runId || String(exact.run_attempt) !== attempt ||
      exact.status !== "completed" || workflowPath(exact.path) !== path ||
      String(exact.repository?.id) !== String(repo.id) || exact.repository?.private !== false ||
      String(exact.repository?.owner?.id) !== String(options.ownerId) ||
      !STATES.has(exact.conclusion) || ["unknown", "unavailable"].includes(exact.conclusion) ||
      !Number.isFinite(Date.parse(exact.created_at))) throw Error("Unverified completed workflow attempt");
  const sameHead = String(exact.head_repository?.id) === targetId;
  const sha = central ? String(binding.target_sha || "") : sameHead ? String(exact.head_sha || "") : "";
  if (!central) {
    let source = null;
    if (/^[0-9a-f]{40}$/.test(sha)) {
      try {
        const file = await api(originContent(target, path) + "?ref=" + sha);
        if (file.encoding === "base64") source = new TextDecoder().decode(Uint8Array.from(
          atob(file.content.replace(/\s/g, "")), c => c.charCodeAt(0)));
      } catch (error) { if (!missing(error)) throw error; }
    }
    if (source?.split("\n").slice(0, 16).includes("# central-run-tracker: HereLiesAz/workflows")) return false;
    if (source === null) {
      const manifest = await readLedgerMain(api, targetId);
      if (manifest?.workflows?.[path]?.status === "active") return false;
    }
  }
  const outcome = {repository: target, repository_id: targetId,
    workflow_path: central ? binding.workflow_path : path, execution_repository: central ? CENTRAL : target,
    run_id: runId, attempt, created_at: exact.created_at, conclusion: exact.conclusion,
    target_sha: sha, target_ref: central ? String(binding.target_ref || "") : String(exact.head_branch || ""),
    event: String(exact.event || "")};
  if (!central) {
    await writeLatest(api, outcome, options.hash);
    return true;
  }
  // Persist the exact attempt before accepting the delivery. A slow or failed copy
  // must not prevent the badge from reporting the already-known GitHub conclusion.
  await markPending(api, outcome);
  await writeLatest(api, {...outcome, logs_status: "pending"}, options.hash);
  let stage = "mint_origin_token";
  const deliver = async () => {
    try {
      const targetApi = await options.targetApi(target, targetId);
      const archive = await mirrorArchive(targetApi, outcome, options.downloadArchive, next => { stage = next; });
      outcome.logs_status = archive.status;
      if (archive.reason) outcome.logs_reason = archive.reason;
      stage = "record_delivery";
      await writeLatest(api, outcome, options.hash);
      stage = "publish_check";
      await publishCheck(targetApi, outcome, options.appId);
      stage = "relay_progress";
      if(options.reportProgress)await options.reportProgress(outcome);
      stage = "clear_pending";
      await clearPending(api, outcome);
    } catch (error) {
      await recordPendingFailure(api, outcome, stage, error).catch(failure => {
        console.error("Could not record outcome delivery failure", outcome.run_id, outcome.attempt, failure.message);
      });
      throw error;
    }
  };
  // HTTP deliveries have a short acknowledgement window. The existing cron
  // retries the durable record if the Worker is terminated mid-copy.
  if (options.defer) {
    options.defer(deliver().catch(error => console.error("Workflow log delivery failed", outcome.run_id, outcome.attempt, stage, error.message)));
  } else {
    await deliver();
  }
  return true;
}

async function readLedgerMain(api, id) {
  const record = await readRecord(api, centralContent("registry/" + id + "/manifest.json"), "main");
  return record?.value;
}

/** Read an immutable central binding for the cancellation policy. */
export async function readCentralBinding(runId, api) {
  if (!positive(runId)) return null;
  return readLedger(api, "outcomes/bindings/" + runId + ".json");
}

/** Record direct dispatch's API-returned run ID using the same immutable ledger as Python. */
export async function recordDirectBinding(runId, binding, api, consumers, options) {
  if (!positive(runId) || !positive(binding.repository_id) || !repoName(binding.repository) ||
      !workflowPath(binding.workflow_path) || !workflowPath(binding.central_workflow)) {
    throw Error("Invalid direct dispatch binding");
  }
  const record = { central_run_id: String(runId), ...binding };
  const path = centralContent("outcomes/bindings/" + runId + ".json");
  for (let retry = 0; retry < 6; retry++) {
    const current = await readRecord(api, path, "ci-status");
    if (current) {
      if (Object.keys(current.value).length !== Object.keys(record).length ||
          Object.entries(record).some(([key, value]) => current.value[key] !== value)) {
        throw Error("Conflicting immutable workflow outcome binding");
      }
      break;
    }
    try {
      await api(path, "PUT", { branch: "ci-status", message: "Record workflow outcome [skip ci]",
        content: encodeBytes(new TextEncoder().encode(JSON.stringify(record) + "\n")) });
      break;
    } catch (error) {
      if (!conflict(error) || retry === 5) throw error;
    }
  }
  // Repair the completion race without starting an Actions runner.
  const run = await api("/repos/" + CENTRAL + "/actions/runs/" + runId);
  if (run?.status === "completed") {
    await reportCentralAttempt(runId, String(run.run_attempt), api, consumers, options);
  }
  return run;
}

/** Recover a specific central attempt from GitHub, not a user-supplied target. */
export async function reportCentralAttempt(runId, attempt, api, consumers, options) {
  if (!positive(runId) || !positive(attempt)) throw Error("Invalid workflow attempt identifiers");
  const repository = await api("/repos/" + CENTRAL);
  const workflow_run = await api("/repos/" + CENTRAL + "/actions/runs/" + runId + "/attempts/" + attempt);
  return reportCompletedRun({action: "completed", repository, workflow_run}, api, consumers, options);
}

/** Existing Worker cron retries interrupted central copies. Each invocation is bounded. */
export async function retryPendingOutcomes(api, consumers, options) {
  let files;
  try { files = await api(centralContent("outcomes/pending") + "?ref=ci-status"); }
  catch (error) { if (missing(error)) return; throw error; }
  if (!Array.isArray(files)) throw Error("Invalid pending outcome directory");
  const pending = files.filter(item => item.type === "file" && /^[1-9]\d*-[1-9]\d*\.json$/.test(item.name));
  if (!pending.length) return;
  // Rotate the bounded sweep so a permanently failing earlier copy cannot starve later ones.
  const start = Math.floor(Date.now() / 3600000) % pending.length;
  for (const file of Array.from({length: Math.min(3, pending.length)}, (_, i) => pending[(start + i) % pending.length])) {
    const [runId, attempt] = file.name.slice(0, -5).split("-");
    try { await reportCentralAttempt(runId, attempt, api, consumers, options); }
    catch (error) { console.error("Pending workflow outcome retry failed", runId, attempt, error.message); }
  }
}

/** Never route the controller's data branch to a gateway Actions run. */
export function isOutcomeStorageEvent(eventName, event) {
  return (eventName === "push" && event?.ref === "refs/heads/" + OUTCOME_BRANCH) ||
    (["create", "delete"].includes(eventName) && event?.ref_type === "branch" && event.ref === OUTCOME_BRANCH);
}

function badge(state) {
  const message = STATES.has(state) ? state : "unknown";
  const width = 78 + Math.max(64, message.length * 7 + 16);
  const right = 78 + (width - 78) / 2;
  const xml = '<svg xmlns="http://www.w3.org/2000/svg" width="' + width +
    '" height="20" role="img" aria-label="outcome: ' + message + '">' +
    '<title>outcome: ' + message + '</title><rect width="' + width +
    '" height="20" rx="3" fill="#555"/><path fill="' + STATES.get(message) +
    '" d="M78 0h' + (width - 81) + 'a3 3 0 0 1 3 3v14a3 3 0 0 1 -3 3H78z"/>' +
    '<g fill="#fff" font-family="Verdana,sans-serif" font-size="11" text-anchor="middle">' +
    '<text x="39" y="14">outcome</text><text x="' + right + '" y="14">' + message + '</text></g></svg>';
  return new Response(xml, {headers: {
    "Content-Type": "image/svg+xml; charset=utf-8",
    "Cache-Control": "public, max-age=60",
    "X-Content-Type-Options": "nosniff",
  }});
}

/** Expose only a registered, currently public repository's small outcome record; never its logs. */
export async function outcomeBadge(url, id, api, consumers, hash, ownerId) {
  const path = workflowPath(url.searchParams.get("workflow"));
  const registered = consumers[id];
  if (!positive(id) || !path || !repoName(registered?.repository) || same(registered.repository, CENTRAL)) {
    return new Response("Not found", {status: 404});
  }
  const view = url.searchParams.get("view");
  let record;
  try {
    const repo = await api("/repos/" + registered.repository);
    if (String(repo?.id) !== id || repo?.private !== false ||
        String(repo?.owner?.id) !== String(ownerId) ||
        !same(repo?.full_name, registered.repository)) {
      return new Response("Not found", {status: 404});
    }
    const digest = await hash(path);
    record = await readLedger(api, "outcomes/latest/" + id + "/" + digest + ".json");
  } catch (error) {
    // Never make a failed lookup look like a successful workflow.
    if (view) return new Response("Outcome unavailable", {status: 503});
    return badge("unavailable");
  }
  let safe = null;
  if (record && String(record.repository_id) === id && same(record.repository, registered.repository) &&
      record.workflow_path === path && positive(record.run_id) && positive(record.attempt) &&
      STATES.has(record.conclusion) && (same(record.execution_repository, CENTRAL) ||
        same(record.execution_repository, registered.repository))) {
    const execution = same(record.execution_repository, CENTRAL) ? CENTRAL : registered.repository;
    safe = {
      repository: registered.repository, repository_id: id, workflow_path: path,
      conclusion: record.conclusion, execution_repository: execution,
      run_id: String(record.run_id), attempt: String(record.attempt),
      run_url: "https://github.com/" + execution + "/actions/runs/" + record.run_id + "/attempts/" + record.attempt,
      ...(execution === CENTRAL && record.logs_status === "pending" ? {logs_status: "pending"} : {}),
      ...(execution === CENTRAL && ["complete", "unavailable"].includes(record.logs_status) ? {
        logs_status: record.logs_status, logs_url: mirrorUrl({repository: registered.repository, run_id: String(record.run_id), attempt: String(record.attempt)}),
      } : {}),
    };
  }
  if (view === "run") return Response.redirect(safe?.logs_url || safe?.run_url || "https://github.com/" + registered.repository + "/actions", 302);
  if (view === "json") return Response.json(safe || {conclusion: "unknown"}, {headers: {"Cache-Control": "no-store"}});
  if (view) return new Response("Not found", {status: 404});
  return badge(safe?.conclusion || "unknown");
}
