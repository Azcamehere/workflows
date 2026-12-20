import assert from "node:assert/strict";
import test from "node:test";
import { duplicateIdentity, historicalAverageMs, cancelOlderDuplicates } from "../src/smart-cancel.js";

const repo = { id: 42, full_name: "HereLiesAz/demo" };
const central = { id: 12, full_name: "HereLiesAz/workflows" };
const stamp = (minutes) => new Date(Date.parse("2026-01-01T12:00:00Z") + minutes * 60_000).toISOString();
const run = (id, status, elapsed = null, extra = {}) => ({
  id, workflow_id: 14, status, event: "pull_request", head_branch: "feature",
  run_started_at: elapsed === null ? null : stamp(-elapsed),
  updated_at: stamp(0),
  ...extra,
});
const passed = (id, elapsed) => run(id, "completed", elapsed, { conclusion: "success" });
const registered = [{ id: 42, repository: "HereLiesAz/demo" }, { id: 43, repository: "HereLiesAz/other" }];

test("same local workflow, event and head ref across commits is one action", () => {
  const a = duplicateIdentity(repo, run(100, "queued"), registered);
  assert.equal(a, "42:14:pull_request:hereliesaz/demo:feature");
  assert.equal(duplicateIdentity(repo, run(101, "queued"), registered), a);
  assert.notEqual(duplicateIdentity(repo, run(100, "queued", null, { workflow_id: 15 }), registered), a);
  assert.equal(duplicateIdentity(repo, { workflow_id: null, event: "push", head_branch: "main" }, registered), null);
});

test("other branches, events and fork heads are not duplicates; no ref is no identity", () => {
  const a = duplicateIdentity(repo, run(100, "queued"), registered);
  assert.notEqual(duplicateIdentity(repo, run(100, "queued", null, { head_branch: "other" }), registered), a);
  assert.notEqual(duplicateIdentity(repo, run(100, "queued", null, { event: "push" }), registered), a);
  assert.notEqual(duplicateIdentity(repo, run(100, "queued", null,
    { head_repository: { full_name: "someone/demo" } }), registered), a);
  assert.equal(duplicateIdentity(repo, run(100, "queued", null, { head_branch: null }), registered), null);
  assert.equal(duplicateIdentity(repo, run(100, "queued", null, { event: undefined }), registered), null);
});

test("a new run never cancels another branch's queued or early running run", async () => {
  const history = [
    run(99, "queued", null, { head_branch: "other" }),
    run(98, "in_progress", 1, { head_branch: "main", event: "push" }),
    passed(90, 10), passed(89, 20), passed(88, 30),
  ];
  const calls = [];
  const api = async (path) => {
    calls.push(path);
    return path.endsWith("?per_page=100") ? { workflow_runs: history } : null;
  };
  const result = await cancelOlderDuplicates(repo, run(100, "queued"), api, registered, Date.parse(stamp(0)));
  assert.deepEqual(result.cancelled, []);
  assert.equal(calls.filter((s) => s.includes("/force-cancel")).length, 0);
});

test("central runs preserve target repository, action, and ignore decorative SHA", () => {
  const common = { workflow_id: 14, path: ".github/workflows/ci-validation.yml" };
  const a = { ...common, display_title: "demo · Android CI · " + "a".repeat(40) };
  const b = { ...common, display_title: "demo · Android CI · " + "b".repeat(40) };
  const other = { ...common, display_title: "other · Android CI · " + "a".repeat(40) };
  assert.equal(duplicateIdentity(central, a, registered), duplicateIdentity(central, b, registered));
  assert.notEqual(duplicateIdentity(central, a, registered), duplicateIdentity(central, other, registered));
  assert.equal(duplicateIdentity(central, { ...common, display_title: "unregistered · Android CI" }, registered), null);
  assert.equal(duplicateIdentity(central, { ...a, path: ".github/workflows/gateway.yml" }, registered), null);
  assert.equal(duplicateIdentity(central, { ...common, display_title: "Web Deploy · repository 42" }, registered), "42:14:web-deploy");
});

test("historical mean uses completed successes, not queued duration or failures", () => {
  assert.equal(historicalAverageMs([passed(8, 10), passed(7, 20), passed(6, 30)]), 1_200_000);
  assert.equal(historicalAverageMs([passed(8, 10), run(7, "completed", 1, { conclusion: "failure" })]), null);
  assert.equal(historicalAverageMs([passed(8, 10), passed(7, 20), run(6, "completed")]), null);
});

test("force-cancels pending, early running; preserves halfway, late and completed", async () => {
  const history = [
    run(99, "queued"), run(98, "pending"),
    run(97, "in_progress", 9), run(96, "in_progress", 10),
    run(95, "in_progress", 13), run(94, "completed", 1),
    passed(90, 10), passed(89, 20), passed(88, 30),
    run(87, "queued", null, { workflow_id: 15 }),
    run(110, "queued"), // newer run: never cancel
  ];
  const calls = [];
  const api = async (path, method) => {
    calls.push({ path, method });
    return path.endsWith("?per_page=100") ? { workflow_runs: history } : null;
  };
  const result = await cancelOlderDuplicates(repo, run(100, "queued"), api, registered, Date.parse(stamp(0)));
  assert.deepEqual(result.cancelled, [
    { id: 99, reason: "pending" },
    { id: 98, reason: "pending" },
    { id: 97, reason: "under-halfway" },
  ]);
  assert.deepEqual(calls.filter((x) => x.path.includes("force-cancel")).map((x) => x.path), [99, 98, 97].map((id) =>
    `/repos/HereLiesAz/demo/actions/runs/${id}/force-cancel`));
  assert.ok(calls.filter((x) => x.path.includes("force-cancel")).every((x) => x.method === "POST"));
});

test("missing or unusable success history preserves running work but clears pending", async () => {
  const calls = [];
  const api = async (path) => {
    calls.push(path);
    return path.endsWith("?per_page=100") ? {
      workflow_runs: [run(9, "in_progress", 1), run(8, "queued"), passed(7, 1)]
    } : null;
  };
  const result = await cancelOlderDuplicates(repo, run(10, "queued"), api, registered, Date.parse(stamp(0)));
  assert.deepEqual(result.cancelled, [{ id: 8, reason: "pending" }]);
  assert.equal(result.average_ms, null);
  assert.equal(calls.filter((s) => s.includes("/force-cancel")).length, 1);
});

test("invalid timestamps, unreliable identity, missing API history never kill running work", async () => {
  const missing = async () => ({ workflow_runs: [run(9, "in_progress", null), passed(8, 1), passed(7, 1), passed(6, 1)] });
  assert.deepEqual((await cancelOlderDuplicates(repo, run(10, "queued"), missing, registered)).cancelled, []);
  const absent = await cancelOlderDuplicates(repo, run(10, "queued"), async () => null, registered);
  assert.equal(absent.skipped, "history-unavailable");
  const unknown = await cancelOlderDuplicates(central, { ...run(10, "queued"), display_title: "other format" }, async () => { throw Error("should not call"); }, registered);
  assert.equal(unknown.skipped, "unidentified");
});

test("failed force-cancel is reported but does not block other duplicates", async () => {
  const api = async (path) => {
    if (path.endsWith("?per_page=100")) return { workflow_runs: [run(9, "queued"), run(8, "queued")] };
    if (path.includes("/runs/9/")) throw Error("conflict");
    return null;
  };
  const result = await cancelOlderDuplicates(repo, run(10, "queued"), api, registered);
  assert.deepEqual(result.cancelled, [{ id: 8, reason: "pending" }]);
  assert.equal(result.failures[0].id, 9);
});

test("syncs of different targets are not duplicates; the same target's are", () => {
  const sync = { workflow_id: 14, path: ".github/workflows/sync-repository.yml" };
  const a = duplicateIdentity(central, { ...sync, display_title: "sync · HereLiesAz/demo" }, registered);
  assert.equal(a, duplicateIdentity(central, { ...sync, display_title: "sync · HereLiesAz/demo" }, registered));
  assert.notEqual(a, duplicateIdentity(central, { ...sync, display_title: "sync · HereLiesAz/other" }, registered));
  const reg = { workflow_id: 15, path: ".github/workflows/sync-registry-changes.yml" };
  assert.notEqual(
    duplicateIdentity(central, { ...reg, display_title: "registry-sync · HereLiesAz/demo" }, registered),
    duplicateIdentity(central, { ...reg, display_title: "registry-sync · HereLiesAz/other" }, registered));
  assert.equal(duplicateIdentity(central, { ...sync, display_title: "" }, registered), null);
});

test("an older queued duplicate beyond the newest 100 runs is still found and cancelled", async () => {
  const newest = Array.from({ length: 100 }, (_, i) => run(1000 - i, "completed", 1, { conclusion: "failure" }));
  const calls = [];
  const api = async (path) => {
    calls.push(path);
    if (path.includes("status=queued")) return { workflow_runs: [run(5, "queued")] };
    if (path.includes("status=in_progress")) throw Error("rate limited");
    if (path.endsWith("?per_page=100")) return { workflow_runs: newest };
    return null;
  };
  const result = await cancelOlderDuplicates(repo, run(1001, "queued"), api, registered, Date.parse(stamp(0)));
  assert.deepEqual(result.cancelled, [{ id: 5, reason: "pending" }]);
  assert.ok(calls.some((p) => p.endsWith("/runs/5/force-cancel")));
});

test("central internal pull-request runs are duplicates only on the same branch", () => {
  const validate = (branch, event = "pull_request") => ({ workflow_id: 9, event, head_branch: branch,
    path: ".github/workflows/validate-controller.yml" });
  const a = duplicateIdentity(central, validate("feature-a"), registered);
  assert.equal(a, "12:9:pull_request:hereliesaz/workflows:feature-a");
  assert.equal(duplicateIdentity(central, validate("feature-a"), registered), a);
  assert.notEqual(duplicateIdentity(central, validate("feature-b"), registered), a);
  assert.equal(duplicateIdentity(central, validate(""), registered), null);
  // Pushes to main still collapse to the newest run.
  assert.equal(duplicateIdentity(central, validate("main", "push"), registered), "12:9");
});

test("manual dispatches carry unseen inputs, so they are never duplicates of each other", async () => {
  const dispatch = (id, status) => run(id, status, null, { event: "workflow_dispatch", head_branch: "main" });
  assert.equal(duplicateIdentity(repo, dispatch(100, "queued"), registered), null);
  const calls = [];
  const api = async (path, method) => {
    calls.push(`${method || "GET"} ${path}`);
    return { workflow_runs: [dispatch(99, "queued")] };
  };
  const result = await cancelOlderDuplicates(repo, dispatch(100, "queued"), api, registered);
  assert.deepEqual(result.cancelled, []);
  assert.ok(calls.every((c) => !c.startsWith("POST")), "nothing force-cancelled");
});

test("bound central identities distinguish two source workflows sharing a deployment executor and title", async () => {
  const { boundCentralIdentity } = await import("../src/smart-cancel.js");
  const workflow = { id: 100, workflow_id: 14, path: ".github/workflows/cloudflare-worker-deploy.yml",
    display_title: "demo · Cloudflare Worker Deploy" };
  const binding = { central_run_id: "100", repository_id: "42", repository: "HereLiesAz/demo",
    central_workflow: workflow.path, workflow_path: ".github/workflows/connector.yml",
    target_event_name: "push", target_ref: "main", cancellation_ref: "refs/heads/main", target_action: "", target_base_ref: "" };
  const key = await boundCentralIdentity(central, workflow, registered, async () => binding);
  assert.equal(key, '["42",14,".github/workflows/connector.yml","push","refs/heads/main","",""]');
  assert.notEqual(key, await boundCentralIdentity(central, workflow, registered,
    async () => ({...binding, workflow_path:".github/workflows/relay.yml"})));
  assert.notEqual(key, await boundCentralIdentity(central, workflow, registered,
    async () => ({...binding, cancellation_ref:"refs/heads/feature"})));
  assert.equal(await boundCentralIdentity(central, workflow, registered, async () => null), null);
});

test("a full-ref binding prevents a same-named tag cancelling a branch", async () => {
  const { boundCentralIdentity } = await import("../src/smart-cancel.js");
  const workflow = { id: 100, workflow_id: 14, path: ".github/workflows/android-play-release.yml" };
  const binding = { central_run_id: "100", repository_id: "42", repository: "HereLiesAz/demo",
    central_workflow: workflow.path, workflow_path: workflow.path,
    target_event_name: "push", target_ref: "release", cancellation_ref: "refs/heads/release" };
  assert.notEqual(await boundCentralIdentity(central, workflow, registered, async()=>binding),
    await boundCentralIdentity(central, workflow, registered, async()=>({...binding,cancellation_ref:"refs/tags/release"})));
});
