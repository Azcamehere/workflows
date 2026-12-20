/**
 * Cancel only older duplicates, using immediately issued GitHub force-cancel requests.
 * Missing timing, history, or reliable identity never authorizes killing running work.
 */
const PENDING = new Set(["queued", "pending", "waiting", "requested"]);
const CENTRAL = "hereliesaz/workflows";
const INTERNAL = new Set([
  ".github/workflows/cancel-runs.yml",
  ".github/workflows/ci-status-dashboard.yml",
  ".github/workflows/sync-all-repositories.yml",
  ".github/workflows/sync-registry-changes.yml",
  ".github/workflows/sync-repository.yml",
  ".github/workflows/validate-controller.yml",
  ".github/workflows/version-contract-sync.yml",
]);

const PER_TARGET = new Set([
  ".github/workflows/sync-registry-changes.yml",
  ".github/workflows/sync-repository.yml",
]);

export function duplicateIdentity(repository, run, registered = []) {
  const id = Number(run?.workflow_id);
  if (!Number.isSafeInteger(id) || id <= 0 || !repository?.full_name ||
      !Number.isSafeInteger(Number(repository.id))) return null;
  if (String(repository.full_name).toLowerCase() !== CENTRAL) {
    // A run supersedes only an older run of the same workflow, for the same event, on the same
    // head ref (repository and branch). Without the ref, a pull request's run cancelled
    // every other branch's, and main's. No ref: no reliable identity, nothing is cancelled.
    const branch = String(run.head_branch || "");
    const event = String(run.event || "");
    const head = String(run.head_repository?.full_name || repository.full_name).toLowerCase();
    if (!branch || !event) return null;
    // A manual dispatch carries inputs (prod versus staging, a target, a tag) that the run object
    // does not expose, so two dispatches on one branch are not provably duplicates: cancelling the
    // older would lose a deploy to a different target. No reliable identity, nothing is cancelled.
    if (event === "workflow_dispatch") return null;
    return `${repository.id}:${id}:${event}:${head}:${branch}`;
  }
  const path = String(run.path || "");
  // The gateway carries distinct events. Dropping a queued event loses its dispatch.
  if (path.endsWith("/gateway.yml")) return null;
  // A sync's run-name names its target: syncs of different repositories are not duplicates.
  if (PER_TARGET.has(path)) {
    const title = String(run.display_title || "").trim();
    return title ? `${repository.id}:${id}:${title}` : null;
  }
  if (INTERNAL.has(path)) {
    // A pull request's validation answers for its own branch only: keyed by workflow alone, a
    // newer PR run on one branch cancelled every other branch's (and re-runs of them).
    if (String(run.event || "") !== "pull_request") return `${repository.id}:${id}`;
    const branch = String(run.head_branch || "");
    const head = String(run.head_repository?.full_name || repository.full_name).toLowerCase();
    return branch ? `${repository.id}:${id}:pull_request:${head}:${branch}` : null;
  }

  const title = String(run.display_title || "").trim();
  const web = /^Web Deploy · repository ([0-9]+)$/.exec(title);
  if (web) return `${web[1]}:${id}:web-deploy`;

  const parts = /^([A-Za-z0-9_.-]+) · (.+)$/.exec(title);
  if (!parts) return null;
  const match = registered.find((entry) =>
    String(entry?.repository || "").toLowerCase() ===
      `hereliesaz/${parts[1].toLowerCase()}`);
  if (!match) return null;
  const action = parts[2].replace(/ · [0-9a-f]{7,40}$/i, "").trim().toLowerCase();
  return action ? `${match.id}:${id}:${action}` : null;
}

/**
 * For central executions, use the immutable origin binding, never a shared
 * executor's decorative title. Multiple workflows of one repo can share the
 * same executor and display name (e.g. connector/relay deployment).
 */
export async function boundCentralIdentity(repository, run, registered, readBinding) {
  const path = String(run?.path || "").split("@", 1)[0];
  if (INTERNAL.has(path) || path === ".github/workflows/web-deploy.yml") {
    return duplicateIdentity(repository, { ...run, path }, registered);
  }
  if (path === ".github/workflows/gateway.yml" || path === ".github/workflows/remote-run-result.yml") return null;
  if (!Number.isSafeInteger(Number(run?.id)) || Number(run.id) <= 0) return null;
  const binding = await readBinding(String(run.id));
  if (!binding || String(binding.central_run_id) !== String(run.id) || binding.central_workflow !== path ||
      !registered.some(entry => String(entry.id) === String(binding.repository_id) &&
        String(entry.repository).toLowerCase() === String(binding.repository).toLowerCase())) return null;
  // A run's manual inputs, unique issue/release events, or unknown legacy event
  // cannot be proven superseded by another run on the same ref.
  if (!["push", "pull_request", "pull_request_target"].includes(binding.target_event_name) ||
      !binding.cancellation_ref || !binding.workflow_path) return null;
  return JSON.stringify([binding.repository_id, run.workflow_id, binding.workflow_path,
    binding.target_event_name, binding.cancellation_ref, binding.target_action || "", binding.target_base_ref || ""]);
}

export function historicalAverageMs(runs) {
  const durations = [];
  for (const run of runs) {
    if (run.status !== "completed" || run.conclusion !== "success") continue;
    const start = Date.parse(run.run_started_at || "");
    const end = Date.parse(run.updated_at || "");
    const ms = end - start;
    if (!Number.isFinite(ms) || ms <= 0 || ms > 24 * 3600_000) continue;
    durations.push(ms);
    if (durations.length === 5) break;
  }
  if (durations.length < 3) return null;
  return durations.reduce((sum, ms) => sum + ms, 0) / durations.length;
}

/** api(path, method?, body?, allowEmpty?) is the verified GitHub App API. */
export async function cancelOlderDuplicates(repository, current, api, registered, now = Date.now(),
    identityFor = run => duplicateIdentity(repository, run, registered), refresh = false) {
  const currentId = Number(current?.id);
  const identity = await identityFor(current);
  if (!identity || !Number.isSafeInteger(currentId) || currentId <= 0) {
    return { cancelled: [], skipped: "unidentified" };
  }
  const base = `/repos/${repository.full_name}/actions`;
  const runs = `${base}/workflows/${current.workflow_id}/runs`;
  const history = await api(`${runs}?per_page=100`);
  if (!Array.isArray(history?.workflow_runs)) {
    return { cancelled: [], skipped: "history-unavailable" };
  }
  // On a busy shared workflow an older queued or running duplicate can sit beyond the newest
  // 100 runs, so those two states are also asked for directly. Either lookup failing only
  // narrows what is seen.
  const seen = new Map(history.workflow_runs.map((run) => [Number(run.id), run]));
  for (const status of ["queued", "in_progress", "pending", "waiting", "requested"]) {
    try {
      for (let number = 1; number <= 10; number++) {
        const page = await api(`${runs}?status=${status}&per_page=100${number === 1 ? "" : "&page=" + number}`);
        for (const run of page?.workflow_runs || []) seen.set(Number(run.id), run);
        if ((page?.workflow_runs || []).length < 100) break;
      }
    } catch {
      // The newest page alone still stands.
    }
  }
  const older = [];
  // Check all live candidates before reading successful history; once five valid
  // samples are available, older successes cannot affect the mean.
  const newest = [...seen.values()].sort((a, b) => Number(b.id) - Number(a.id));
  const live = newest.filter(run => PENDING.has(run.status) || run.status === "in_progress");
  const successful = newest.filter(run => run.status === "completed" && run.conclusion === "success");
  let samples = 0;
  for (const run of [...live, ...successful]) {
    if (!Number.isSafeInteger(Number(run.id)) || Number(run.id) >= currentId ||
        (!PENDING.has(run.status) && run.status !== "in_progress" &&
         !(run.status === "completed" && run.conclusion === "success"))) continue;
    try {
      if (run.status === "completed" && samples >= 5) continue;
      if (await identityFor(run) === identity) {
        older.push(run);
        if (run.status === "completed") {
          const ms = Date.parse(run.updated_at || "") - Date.parse(run.run_started_at || "");
          if (Number.isFinite(ms) && ms > 0 && ms <= 24 * 3600_000) samples++;
        }
      }
    } catch {
      // A missing or rate-limited individual binding cannot authorize cancellation,
      // but should not prevent evaluating the other known candidates.
    }
  }
  older.sort((a, b) => Number(b.id) - Number(a.id));
  const average = historicalAverageMs(older);
  const cancelled = [];
  const failures = [];
  const reasonFor = run => {
    if (PENDING.has(run.status)) return "pending";
    const instant = typeof now === "function" ? now() : now;
    if (run.status === "in_progress" && average !== null && Number.isFinite(instant)) {
      const started = Date.parse(run.run_started_at || "");
      const elapsed = instant - started;
      if (Number.isFinite(started) && elapsed >= 0 && elapsed * 2 < average) return "under-halfway";
    }
    return null;
  };
  for (const run of older) {
    let reason = reasonFor(run);
    if (!reason) continue;
    if (refresh) {
      try {
        const fresh = await api(`${base}/runs/${run.id}`);
        if (Number(fresh?.id) !== Number(run.id)) continue;
        reason = reasonFor(fresh);
      } catch { continue; }
      if (!reason) continue;
    }
    try {
      // Do not try the slow /cancel path first, and never sleep before this call.
      await api(`${base}/runs/${run.id}/force-cancel`, "POST", undefined, true);
      cancelled.push({ id: Number(run.id), reason });
    } catch (error) {
      // A cancellation failure must never prevent processing the incoming event.
      failures.push({ id: Number(run.id), reason: String(error?.message || error) });
    }
  }
  return { cancelled, failures, average_ms: average };
}
