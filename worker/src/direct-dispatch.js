/**
 * Runnerless counterpart of scripts/dispatch_request.py. The generated deployment
 * catalog contains only validated, active bindings and exact destination input
 * contracts. Signed event data can select a trigger, never an executor or secret.
 */
const CENTRAL = "/repos/HereLiesAz/workflows";
const OWNER_ID = "103241502";
const WORKFLOW_PATH = /^\.github\/workflows\/[^/\\\x00-\x1f]+\.ya?ml$/;
const SHA = /^[0-9a-f]{40}$/;
const ID = /^[1-9][0-9]{0,19}$/;
const equal = (a, b) => String(a).toLowerCase() === String(b).toLowerCase();
const isObject = value => value !== null && typeof value === "object" && !Array.isArray(value);
const patterns = value => typeof value === "string" ? [value] : Array.isArray(value) ? value.map(String) : [];
const str = value => String(value ?? "");
const jsonSize = value => new TextEncoder().encode(JSON.stringify(value)).length;

function escapeRegex(value) { return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }

/** GitHub's filter glob, matching dispatch_request._glob_match rather than a JS fnmatch. */
export function globMatch(value, pattern) {
  const out = [];
  for (let i = 0; i < pattern.length; i++) {
    const c = pattern[i];
    if (c === "*") {
      if (pattern[i + 1] === "*") {
        i++;
        if (pattern[i + 1] === "/") { i++; out.push("(?:.*/)?"); }
        else out.push(".*");
      } else out.push("[^/]*");
    } else if ((c === "?" || c === "+") && out.length) out.push(c);
    else if (c === "[" && pattern.indexOf("]", i + 1) !== -1) {
      const end = pattern.indexOf("]", i + 1);
      out.push("[" + pattern.slice(i + 1, end).replaceAll("\\", "\\\\") + "]");
      i = end;
    } else out.push(escapeRegex(c));
  }
  return new RegExp("^(?:" + out.join("") + ")$(?![\\s\\S])").test(value);
}

function orderedMatch(value, list) {
  let matched = !list.some(p => p && !p.startsWith("!"));
  for (const item of list) {
    if (!item) continue;
    const negative = item.startsWith("!");
    if (globMatch(value, negative ? item.slice(1) : item)) matched = !negative;
  }
  return matched;
}
const anyMatch = (value, list) => list.some(p => p && globMatch(value, p));

export function eventTrigger(on, eventName, event, files) {
  if (typeof on === "string") on = { [on]: null };
  else if (Array.isArray(on)) on = Object.fromEntries(on.map(name => [String(name), null]));
  if (!isObject(on)) return null;
  let trigger = eventName;
  if (!Object.hasOwn(on, trigger) && eventName === "pull_request" && Object.hasOwn(on, "pull_request_target")) {
    trigger = "pull_request_target";
  }
  if (!Object.hasOwn(on, trigger)) return null;
  const spec = on[trigger] ?? {};
  if (!isObject(spec)) return trigger;
  const action = str(event.action);
  const types = patterns(spec.types);
  if (types.length && !types.includes(action)) return null;
  if (!types.length && ["pull_request", "pull_request_target"].includes(trigger) &&
      action && !["opened", "synchronize", "reopened"].includes(action)) return null;
  if (eventName === "push") {
    const ref = str(event.ref);
    const tag = ref.startsWith("refs/tags/");
    const name = ref.replace("refs/heads/", "").replace("refs/tags/", "");
    const include = patterns(spec[tag ? "tags" : "branches"]);
    const other = patterns(spec[tag ? "branches" : "tags"]);
    if (other.length && !include.length) return null;
    if (include.length && !orderedMatch(name, include)) return null;
    if (anyMatch(name, patterns(spec[tag ? "tags-ignore" : "branches-ignore"]))) return null;
  }
  if (eventName === "pull_request") {
    const base = str(event.pull_request?.base?.ref);
    const branches = patterns(spec.branches);
    if (branches.length && !orderedMatch(base, branches)) return null;
    if (anyMatch(base, patterns(spec["branches-ignore"]))) return null;
  }
  if (!(eventName === "push" && str(event.ref).startsWith("refs/tags/")) && files !== null) {
    const include = patterns(spec.paths);
    const ignore = patterns(spec["paths-ignore"]);
    if (include.length && !files.some(path => orderedMatch(path, include))) return null;
    if (ignore.length && files.length && files.every(path => anyMatch(path, ignore))) return null;
  }
  return trigger;
}

export async function changedFiles(api, repository, eventName, event) {
  if (eventName === "push") {
    const commits = Array.isArray(event.commits) ? event.commits : [];
    const all = [...commits, event.head_commit || {}];
    const files = new Set();
    for (const commit of all) for (const field of ["added", "modified", "removed"]) {
      if (Array.isArray(commit?.[field])) for (const path of commit[field]) files.add(str(path));
    }
    const complete = Number.isInteger(event.size) && event.size === commits.length && files.size &&
      all.every(commit => isObject(commit) && ["added", "modified", "removed"].every(key => Array.isArray(commit[key])));
    if (!complete && [event.before, event.after].every(value => SHA.test(value) && !/^0+$/.test(value))) {
      try {
        const compare = await api("/repos/" + repository + "/compare/" + event.before + "..." + event.after + "?per_page=100");
        if (!Array.isArray(compare?.files) || compare.files.length >= 300) return null;
        for (const file of compare.files) {
          if (!isObject(file)) return null;
          for (const key of ["filename", "previous_filename"]) if (typeof file[key] === "string") files.add(file[key]);
        }
      } catch { return null; }
    }
    return [...files].sort();
  }
  if (eventName === "pull_request") {
    const number = event.number || event.pull_request?.number;
    if (!number) return [];
    if (!ID.test(str(number))) throw Error("Invalid pull request number");
    const files = new Set();
    try {
      for (let page = 1; ; page++) {
        const list = await api("/repos/" + repository + "/pulls/" + number + "/files?per_page=100&page=" + page);
        if (!Array.isArray(list)) return null;
        for (const item of list) if (item?.filename) files.add(str(item.filename));
        if (list.length < 100) return [...files].sort();
        if (page >= 30) return null; // GitHub's PR file listing is capped at 3000 files.
      }
    } catch (error) {
      if (error.rateLimited || /rate limit|retry-after|\(429\)/i.test(str(error.message))) return null;
      throw error;
    }
  }
  return [];
}

function trimNoise(value) {
  if (Array.isArray(value)) return value.map(trimNoise);
  if (!isObject(value)) return value;
  const keepRepo = new Set(["id", "name", "full_name", "private", "fork", "default_branch", "owner", "html_url"]);
  return Object.fromEntries(Object.entries(value).filter(([k]) =>
    !["_links", "node_id", "avatar_url", "gravatar_id"].includes(k) && (!k.endsWith("_url") || k === "html_url"))
    .map(([k, v]) => [k, trimNoise(k === "repo" && isObject(v) ?
      Object.fromEntries(Object.entries(v).filter(([key]) => keepRepo.has(key))) : v)]));
}
function cutText(value, cap, key = "") {
  if (Array.isArray(value)) return value.map(item => cutText(item, cap, key));
  if (isObject(value)) return Object.fromEntries(Object.entries(value).map(([k,v]) => [k, cutText(v, cap, k)]));
  if (typeof value === "string" && ["body","message","description","text"].includes(key) && value.length > cap) {
    const result = value.slice(0, cap) + "\n…[truncated by dispatch: " + (value.length - cap) + " characters omitted]";
    if (result.length < value.length) return result;
  }
  return value;
}
function stripFiles(commit) {
  return Object.fromEntries(Object.entries(commit).filter(([key]) => !["added","removed","modified"].includes(key)));
}

export function eventJson(event, limit = 40000) {
  let value = { ...event };
  const fits = () => jsonSize(value) <= limit;
  if (fits()) return JSON.stringify(value);
  if (Array.isArray(value.commits)) {
    value.commits = value.commits.filter(isObject).map(stripFiles);
    while (!fits() && value.commits.length) value.commits = value.commits.slice(0, Math.floor(value.commits.length / 2));
  }
  if (!fits() && isObject(value.head_commit)) value.head_commit = stripFiles(value.head_commit);
  const keep = new Set(["id","name","full_name","login","private","fork","default_branch","owner"]);
  for (const key of ["repository","sender","organization","installation"]) {
    if (fits()) break;
    if (isObject(value[key])) {
      const object = Object.fromEntries(Object.entries(value[key]).filter(([k]) => keep.has(k)));
      if (isObject(object.owner)) object.owner = Object.fromEntries(Object.entries(object.owner).filter(([k]) => ["id","login"].includes(k)));
      value[key] = object;
    }
  }
  if (!fits()) value = trimNoise(value);
  for (let cap = 4000; !fits() && cap >= 125; cap = Math.floor(cap / 2)) value = cutText(value, cap);
  if (!fits()) throw Error("Event exceeds dispatch input limit");
  return JSON.stringify(value);
}

function fitInputs(inputs, event) {
  if (jsonSize(inputs) <= 60000) return inputs;
  if (!Object.hasOwn(inputs, "target_event_json")) throw Error("Dispatch inputs exceed limit");
  let limit = 40000;
  while (limit > 0) {
    inputs.target_event_json = eventJson(event, limit);
    if (jsonSize(inputs) <= 60000) return inputs;
    limit = Math.floor(limit * .8);
  }
  throw Error("Dispatch inputs exceed limit");
}

function entryInputs(request, contract, trigger, vars) {
  for (const field of ["sha", "check_sha", "ref", "repository_owner", "repository_owner_id"]) {
    if (!request[field]) throw Error("Missing dispatch field " + field);
  }
  if (!contract.sha || !WORKFLOW_PATH.test(contract.path) || !WORKFLOW_PATH.test(contract.central) ||
      !Array.isArray(contract.inputs) || contract.inputs.length > 25) throw Error("Invalid generated dispatch contract");
  const candidates = {
    target_repository: request.repository, target_repository_id: str(request.repository_id),
    target_repository_owner: request.repository_owner, target_repository_owner_id: str(request.repository_owner_id),
    target_sha: request.sha, target_check_sha: request.check_sha, target_ref: request.ref,
    target_ref_name: str(request.ref_name), target_ref_type: str(request.ref_type),
    target_head_ref: str(request.head_ref), target_base_ref: str(request.base_ref),
    target_actor: request.actor || "github", target_actor_id: str(request.actor_id),
    target_event_name: trigger, target_event_json: eventJson(request.event || {}),
    target_inputs_json: JSON.stringify(request.inputs || {}), target_vars_json: JSON.stringify(vars || {}),
    target_run_id: request.run_id, target_run_number: str(request.run_number), target_run_attempt: str(request.run_attempt || "1"),
    target_workflow_ref: request.workflow_ref || request.repository + "/" + contract.path + "@" + request.sha,
    target_workflow_name: contract.name, source_workflow_path: contract.path, source_sha256: contract.sha,
  };
  if (contract.repository_name) candidates.target_repository_name = request.repository.split("/").at(-1);
  if (contract.profile !== null) candidates.purpose_profile_json = JSON.stringify(contract.profile);
  const inputs = Object.fromEntries(Object.entries(candidates).filter(([key]) => contract.inputs.includes(key)));
  for (const key of contract.required) if (!Object.hasOwn(inputs, key)) throw Error("Missing declared input " + key);
  return fitInputs(inputs, request.event || {});
}

async function readManifest(api, id) {
  const result = await api(CENTRAL + "/contents/registry/" + id + "/manifest.json?ref=main");
  if (result?.encoding !== "base64" || typeof result.content !== "string") throw Error("Missing registry manifest");
  return { manifest: JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(result.content.replace(/\s/g, "")), c => c.charCodeAt(0)))), sha: result.sha };
}

/** Never use a deployed binding after its authoritative main manifest changes. */
function currentContract(manifest, entry, request) {
  const repo = manifest?.repository || {};
  if (str(repo.id) !== str(request.repository_id) || !equal(repo.full_name, request.repository) ||
      str(repo.owner_id) !== OWNER_ID || !equal(repo.owner_login, "HereLiesAz")) throw Error("Registry identity mismatch");
  const active = Object.entries(manifest.workflows || {}).filter(([, item]) => item?.status === "active");
  if (active.length !== entry.dispatch.length || (repo.default_branch || "main") !== entry.default_branch) return false;
  return entry.dispatch.every(contract => {
    const live = manifest.workflows[contract.path];
    return live?.status === "active" && live.source_sha256 === contract.sha && live.registry_source === contract.source &&
      live.central_workflow === contract.central && live.binding === contract.binding && (live.name || contract.path) === contract.name;
  });
}

function dispatchAction(central, inputs, binding = null, guard = null) {
  return { endpoint: CENTRAL + "/actions/workflows/" + encodeURIComponent(central.split("/").at(-1)) + "/dispatches",
    body: { ref: "main", inputs }, binding, ...(guard ? {guard} : {}) };
}

/** Check saved intent again immediately before dispatch; it may have waited in the FIFO. */
export async function verifyDispatchGuard(action, api) {
  if (!action.guard) return true;
  const tree = await api(CENTRAL + "/git/trees/main?recursive=1");
  if (tree?.truncated || !Array.isArray(tree?.tree)) return false;
  const blobs = new Map(tree.tree.filter(item => item.type === "blob").map(item => [item.path, item.sha]));
  return Object.entries(action.guard).every(([path, sha]) => blobs.get(path) === sha);
}

/** Build the complete per-event dispatch list before issuing any writes. */
export async function planDirect(request, api, consumers) {
  const id = str(request.repository_id);
  const entry = Object.hasOwn(consumers, id) ? consumers[id] : null;
  if (!ID.test(id) || !/^HereLiesAz\/[A-Za-z0-9_.-]+$/i.test(request.repository) ||
      str(request.repository_owner_id) !== OWNER_ID || !equal(request.repository_owner, "HereLiesAz") ||
      !entry || !equal(entry.repository, request.repository)) throw Error("Unregistered repository identity");
  if (!Array.isArray(entry.dispatch)) return null;
  const {manifest, sha: manifestBlob} = await readManifest(api, id);
  if (!currentContract(manifest, entry, request)) return null;
  // Main may change an executor or policy without changing the target manifest.
  // Compare immutable Git blob identities before using the compiled input contract.
  if (entry.contract_blobs) {
    const tree = await api(CENTRAL + "/git/trees/main?recursive=1");
    if (tree?.truncated || !Array.isArray(tree?.tree)) return null;
    const blobs = new Map(tree.tree.filter(item => item.type === "blob").map(item => [item.path, item.sha]));
    if (!manifestBlob || blobs.get("registry/" + id + "/manifest.json") !== manifestBlob ||
        Object.entries(entry.contract_blobs).some(([path, sha]) => blobs.get(path) !== sha) ||
        entry.dispatch.some(contract => blobs.get(contract.source) !== contract.source_blob ||
          blobs.get(contract.central) !== contract.central_blob)) return null;
  }

  const event = request.event || {};
  const files = await changedFiles(api, request.repository, request.event_name, event);
  const actions = [];
  if (request.event_name === "push" && event.ref === "refs/heads/" + entry.default_branch &&
      (files === null || files.some(p => p.startsWith(".github/workflows/") || [".github/workflow-request.yml", "AGENTS.md"].includes(p)))) {
    actions.push(dispatchAction(".github/workflows/sync-repository.yml", { repository: request.repository }));
  }
  let vars = request.vars || {};
  for (const contract of entry.dispatch) {
    const trigger = eventTrigger(contract.on, request.event_name, event, files);
    if (!trigger) continue;
    if (contract.path === ".github/workflows/jules-glee.yml" &&
        (trigger !== "pull_request_target" || event.action !== "opened" || !(event.pull_request?.number || event.number))) continue;
    if (["pull_request","pull_request_target"].includes(trigger)) {
      const head = event.pull_request?.head?.repo;
      if (!head || head.fork === true || !head.full_name || !equal(head.full_name, request.repository)) continue;
    }
    if (contract.vars && !Object.keys(vars).length) {
      try {
        const data = await api("/repos/" + request.repository + "/actions/variables?per_page=100");
        vars = Object.fromEntries((data?.variables || []).filter(item => item?.name).map(item => [item.name, str(item.value)]));
      } catch { vars = {}; }
    }
    const inputs = entryInputs(request, contract, trigger, vars);
    actions.push(dispatchAction(contract.central, inputs, {
      repository: request.repository, repository_id: id, workflow_path: contract.path,
      central_workflow: contract.central, target_sha: request.check_sha || request.sha,
      target_ref: request.ref_name || request.ref,
      target_event_name: trigger, target_action: str(event.action), target_base_ref: str(request.base_ref),
      cancellation_ref: request.ref,
    }, entry.contract_blobs ? {
      ...entry.contract_blobs,
      ["registry/" + id + "/manifest.json"]: manifestBlob,
      [contract.source]: contract.source_blob,
      [contract.central]: contract.central_blob,
    } : null));
  }
  return actions;
}
