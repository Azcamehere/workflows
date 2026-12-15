#!/usr/bin/env python3
"""Regression tests for scripts/audit_workflow_hygiene.py (plain asserts, like the other test_*.py)."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import audit_workflow_hygiene as h

TRACKER = h.TRACKER_MARKER + "\nname: X\non: push\njobs:\n  hand-off:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo x\n"


def wf(trigger: str, run: str, name: str = "W") -> str:
    return f"name: {name}\non: {trigger}\njobs:\n  j:\n    runs-on: ubuntu-latest\n    steps:\n      - run: {run}\n"


def cats(findings, category):
    return [f for f in findings if f["category"] == category]


# --- registry ------------------------------------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    repo = root / "registry" / "1"
    repo.mkdir(parents=True)
    (repo / "a.source.yml").write_text("x", encoding="utf-8")
    (repo / "orphan.source.yml").write_text("x", encoding="utf-8")
    (repo / "policy.json").write_text(json.dumps({"disabled_workflows": [".github/workflows/gone.yml"]}), encoding="utf-8")
    manifest = {"repository": {"full_name": "HereLiesAz/t", "id": 1}, "workflows": {
        ".github/workflows/a.yml": {"status": "active", "central_workflow": ".github/workflows/c.yml", "registry_source": "registry/1/a.source.yml", "source_sha256": "h1"},
        ".github/workflows/b.yml": {"status": "active", "central_workflow": ".github/workflows/c.yml", "registry_source": "registry/1/missing.source.yml", "source_sha256": "h1"},
        ".github/workflows/old.yml": {"status": "obsolete"},
        ".github/workflows/ret.yml": {"status": "retired"},
        ".github/workflows/blk.yml": {"status": "blocked", "blockers": ["why"]},
        ".github/workflows/loc.yml": {"status": "local", "blockers": ["b"], "registry_source": "registry/1/nope.source.yml"},
        ".github/workflows/ci.yml": {"status": "local", "ci": True},
    }}
    (repo / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    out = h.audit_registry(root / "registry", root)
    deleted = cats(out, "deleted")
    assert any(f["path"].endswith("old.yml") and not f["integrity"] for f in deleted), "obsolete entry"
    assert any("missing.source.yml" in f["detail"] and f["integrity"] and f["severity"] == "error" for f in deleted), "dangling active source is an integrity fault"
    assert any("nope.source.yml" in f["detail"] and not f["integrity"] and f["severity"] == "warn" for f in deleted), "dangling local source is only a warning"
    assert any(f["path"].endswith("orphan.source.yml") and f["integrity"] for f in deleted), "orphaned snapshot"
    assert not any(f["path"].endswith("a.source.yml") for f in deleted), "referenced snapshot is not an orphan"
    assert any(f["path"].endswith("ret.yml") for f in cats(out, "legacy")), "retired"
    assert any(f["path"].endswith("loc.yml") for f in cats(out, "legacy")) and not any(f["path"].endswith("ci.yml") for f in out), "stale local vs target CI"
    assert any(f["path"].endswith("blk.yml") for f in cats(out, "disabled")), "blocked"
    assert any(f["path"].endswith("gone.yml") for f in cats(out, "disabled")), "stale policy line"
    dup = cats(out, "duplicate")
    assert any("c.yml" in f["detail"] for f in dup) and any("identical source" in f["detail"] for f in dup), dup

    # A snapshot referenced from another repository's manifest is not an orphan.
    other = root / "registry" / "2"
    other.mkdir()
    (other / "manifest.json").write_text(json.dumps({"repository": {"full_name": "HereLiesAz/o"}, "workflows": {
        ".github/workflows/z.yml": {"status": "active", "registry_source": "registry/1/orphan.source.yml", "source_sha256": "z"}}}), encoding="utf-8")
    shared = h.audit_registry(root / "registry", root)
    assert not any(f["path"].endswith("orphan.source.yml") for f in shared), "shared snapshot"
    only_two = h.audit_registry(root / "registry", root, "2")
    assert not any(f["repository"] == "HereLiesAz/t" for f in only_two), "repository id filter"

# --- live state ----------------------------------------------------------------------------
api = {"workflows": [{"path": ".github/workflows/x.yml", "state": "active"}, {"path": ".github/workflows/d.yml", "state": "deleted"},
                     {"path": ".github/workflows/m.yml", "state": "disabled_manually"}, {"path": ".github/workflows/i.yml", "state": "disabled_inactivity"}]}
live = h.audit_api_workflows(api, "o/r")
assert [f["category"] for f in live] == ["deleted", "disabled", "disabled"], live

# --- files ---------------------------------------------------------------------------------
files = {
    ".github/workflows/build-a.yml": wf("push", "./gradlew build", "A"),
    ".github/workflows/build-b.yml": wf("push", "./gradlew   build", "B"),      # same trigger, same steps, whitespace differs
    ".github/workflows/other.yml": wf("push", "./gradlew test", "C"),
    ".github/workflows/t1.yml": TRACKER,
    ".github/workflows/t2.yml": TRACKER,                                        # trackers never count as duplicates
    ".github/workflows/proxy.yml": "name: P [central proxy]\non: push\njobs:\n  d:\n    runs-on: x\n    steps:\n      - run: echo $WORKFLOWS_GATEWAY_URL\n",
    ".github/workflows/android-release-apk.yml": wf("push", "echo apk", "R"),
    ".github/workflows/jules-triage.yml": wf("push", "echo j", "J"),
    ".github/workflows/same-name.yml": wf("workflow_dispatch", "echo 1", "Same"),
    ".github/workflows/same-name-2.yml": wf("workflow_dispatch", "echo 2", "Same"),
}
res = h.audit_files(files, "o/r")
dups = cats(res, "duplicate")
assert any("build-a.yml" in f["path"] and "build-b.yml" in f["path"] for f in dups), dups
assert not any("other.yml" in f["path"] and "build" in f["path"] for f in dups), "different steps are not duplicates"
assert not any("t1.yml" in f["path"] for f in dups), "trackers excluded"
assert any(f["severity"] == "info" and "same-name" in f["path"] for f in dups), "same display name is informational"
leg = [f["path"] for f in cats(res, "legacy")]
assert ".github/workflows/proxy.yml" in leg and ".github/workflows/android-release-apk.yml" in leg and ".github/workflows/jules-triage.yml" in leg, leg
assert ".github/workflows/t1.yml" not in leg
assert cats(h.audit_files({".github/workflows/bad.yml": "a: [unclosed"}), "legacy"), "unparseable file"
assert cats(h.audit_files({".github/workflows/nojobs.yml": "name: x\non: push\n"}), "legacy"), "file without jobs"
assert not cats(h.audit_files({".github/workflows/ok.yml": wf("push", "echo ok")}), "legacy"), "a valid workflow is clean"
ident = h.audit_files({"a.yml": wf("push", "echo q"), "b.yml": wf("push", "echo q")})
assert len(cats(ident, "duplicate")) == 1, "byte-identical files are reported once"

# --- central purposes ----------------------------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    (d / "a.yml").write_text("# workflow-purpose: Do the  thing\n", encoding="utf-8")
    (d / "b.yml").write_text("# workflow-purpose: do the thing\n", encoding="utf-8")
    (d / "c.yml").write_text("# workflow-purpose: Something else\n", encoding="utf-8")
    cp = h.audit_central_purposes(d)
    assert len(cp) == 1 and "a.yml" in cp[0]["path"] and "b.yml" in cp[0]["path"], cp

# --- output and gating ---------------------------------------------------------------------
assert "No legacy" in h.render_markdown([])
md = h.render_markdown(res + live)
assert "## Duplicate" in md and "## Legacy" in md and "## Deleted" in md and "## Disabled" in md
assert h.should_fail([], "any") is False
integrity = [h.finding("deleted", "error", "p", "d", "a", integrity=True)]
warn = [h.finding("legacy", "warn", "p", "d", "a")]
assert h.should_fail(integrity, "integrity") and not h.should_fail(warn, "integrity")
assert h.should_fail(warn, "any") and not h.should_fail(integrity + warn, "none")

# --- functions: what a workflow does, not how it is wired ---------------------------------
shell = """set -euo pipefail
python - <<'PY'
import json
assert 1
PY
gh release create "$TAG" \\
  --title "x"
echo "multi
apk elements
more"
./gradlew :app:assembleRelease bundleRelease --no-daemon -PfooBar=1 && git push origin HEAD
if [ -f x ]; then npm publish; fi
git config user.name x
VAR=1 curl -fsS https://x | jq .
"""
assert h._command_tokens(shell) == {"curl", "gh release", "git push", "gradle::app:assembleRelease", "gradle:bundleRelease", "python:inline", "npm publish"}, h._command_tokens(shell)

def doc_of(steps: list[str]) -> dict:
    body = "".join(f"      - {s}\n" for s in steps)
    return h._load(f"on: push\njobs:\n  j:\n    runs-on: ubuntu-latest\n    steps:\n{body}")

d = doc_of(["uses: actions/checkout@v4", "uses: actions/setup-java@v4", "uses: softprops/action-gh-release@v2", "run: ./gradlew assembleRelease"])
assert h.function_set(d) == {"uses:softprops/action-gh-release", "gradle:assembleRelease"}, h.function_set(d)  # plumbing actions excluded, pins stripped

centrals = {
    ".github/workflows/small.yml": {"a", "b"},
    ".github/workflows/rel.yml": {"gradle:assembleRelease", "uses:softprops/action-gh-release", "keytool"},
    ".github/workflows/big.yml": {"gradle:assembleRelease", "uses:softprops/action-gh-release", "keytool", "gh api", "curl"},
}
# Covered: the local workflow uses only part of a central one -> duplicate. Tightest fit wins.
assert h.classify_overlap({"gradle:assembleRelease"}, centrals) == ("covered", ".github/workflows/rel.yml", set())
assert h.classify_overlap({"gradle:assembleRelease", "keytool", "uses:softprops/action-gh-release"}, centrals)[:2] == ("covered", ".github/workflows/rel.yml")
# Extends: the local workflow does everything a central one does plus extras -> merge extras, delete local.
kind, path, extras = h.classify_overlap({"gradle:assembleRelease", "uses:softprops/action-gh-release", "keytool", "gh api", "curl", "openssl"}, centrals)
assert (kind, path, extras) == ("extends", ".github/workflows/big.yml", {"openssl"}), (kind, path, extras)
# Covered beats extends; a tiny central workflow is never an "extends" target; unrelated or empty -> nothing.
assert h.classify_overlap({"a"}, centrals)[0] == "covered"
assert h.classify_overlap({"a", "b", "zzz"}, centrals) is None, "central workflows under MIN_EXTENDS are ignored for extends"
assert h.classify_overlap({"unrelated"}, centrals) is None and h.classify_overlap(set(), centrals) is None

partial = h.overlap_finding(".github/workflows/mine.yml", {"gradle:assembleRelease"}, centrals, "o/r")
assert partial["category"] == "duplicate" and "uses only part of it" in partial["detail"] and "Delete this workflow" in partial["action"], partial
exact = h.overlap_finding("m.yml", centrals[".github/workflows/rel.yml"], centrals)
assert "does exactly what it does" in exact["detail"], exact
sup = h.overlap_finding("m.yml", centrals[".github/workflows/big.yml"] | {"openssl", "rsync"}, centrals)
assert "plus 2 extra function(s)" in sup["detail"] and "Add the extras to .github/workflows/big.yml" in sup["action"] and "delete this workflow" in sup["action"], sup

# Through audit_files: a local workflow is compared with every central workflow.
local = "on: push\njobs:\n  j:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n      - run: ./gradlew assembleRelease\n"
res2 = h.audit_files({".github/workflows/r.yml": local, ".github/workflows/t.yml": TRACKER}, "o/r", centrals)
assert any("functionally duplicates" in f["detail"] and f["path"].endswith("r.yml") for f in res2), res2
assert not any(f["path"].endswith("t.yml") for f in res2), "trackers are never compared"

# Through the registry: only local, non-CI entries with a stored snapshot are compared.
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    repo = root / "registry" / "7"
    repo.mkdir(parents=True)
    (repo / "l.source.yml").write_text(local, encoding="utf-8")
    (repo / "c.source.yml").write_text(local, encoding="utf-8")
    (repo / "manifest.json").write_text(json.dumps({"repository": {"full_name": "HereLiesAz/x"}, "workflows": {
        ".github/workflows/l.yml": {"status": "local", "blockers": ["b"], "registry_source": "registry/7/l.source.yml"},
        ".github/workflows/c.yml": {"status": "local", "ci": True, "registry_source": "registry/7/c.source.yml"}}}), encoding="utf-8")
    reg = h.audit_registry(root / "registry", root, None, centrals)
    assert any(f["path"].endswith("l.yml") and "functionally duplicates" in f["detail"] for f in reg), reg
    assert not any(f["path"].endswith("c.yml") and "functionally" in f["detail"] for f in reg), "target CI is never centralised"

# --- partial overlap and the filtering system -----------------------------------------------
import fnmatch  # noqa: F401  (used indirectly through Filters)

flt = h.Filters(ignored_functions=(), min_shared=3, min_ratio=0.5, min_central_size=3, max_prevalence=0.25)
pool = {
    ".github/workflows/p1.yml": {"f1", "f2", "f3", "f4", "u1"},
    ".github/workflows/p2.yml": {"f1", "f2", "f3", "v1", "v2"},
    ".github/workflows/p3.yml": {"x1", "x2", "x3", "x4"},
}
# Partial: three shared functions, neither workflow contains the other.
kind, path, shared = h.classify_overlap({"f1", "f2", "f3", "mine"}, pool, flt)
assert kind == "partial" and path == ".github/workflows/p1.yml" and shared == {"f1", "f2", "f3"}, (kind, path, shared)
# Below the shared-function threshold, or below the ratio: not an overlap.
assert h.classify_overlap({"f1", "f2", "a", "b"}, pool, flt) is None
assert h.classify_overlap({"f1", "f2", "f3"} | {f"z{i}" for i in range(10)}, pool, h.Filters(ignored_functions=(), min_ratio=0.9)) is None
p_find = h.overlap_finding("m.yml", {"f1", "f2", "f3", "mine"}, pool, "o/r", flt)
assert p_find["kind"] == "partial" and p_find["severity"] == "info" and p_find["related"].endswith("p1.yml"), p_find
assert "1 only here" in p_find["detail"] and "accepted" in p_find["action"], p_find

# Functions that appear in many workflows are infrastructure and do not count towards a partial overlap.
crowd = {f".github/workflows/c{i}.yml": {"common1", "common2", "common3", f"own{i}"} for i in range(8)}
assert h.common_functions(crowd.values(), 0.25) == {"common1", "common2", "common3"}
assert h.classify_overlap({"common1", "common2", "common3", "different"}, crowd, flt) is None, "shared only by prevalent functions"
assert h.common_functions([{"a"}, {"a"}], 0.25) == set(), "a tiny pool has no meaningful prevalence"

# Pairwise (local-local / central-central): partial only; subset pairs are left to covered/identical.
padding = {f"pad{i}.yml": {f"pad-fn-{i}-{j}" for j in range(3)} for i in range(10)}  # keeps f1..f3 below the prevalence cut-off
pw = h.pairwise_partial({"a.yml": {"f1", "f2", "f3", "ua"}, "b.yml": {"f1", "f2", "f3", "ub"}, "c.yml": {"f1", "f2", "f3"}, "d.yml": {"q"}, **padding}, flt, "o/r", " (both local)")
assert [f["path"] for f in pw] == ["a.yml, b.yml"], [f["path"] for f in pw]  # c.yml is a subset of both; d.yml shares nothing
assert pw[0]["kind"] == "partial" and "both local" in pw[0]["detail"]

# Ignored (generic) functions never count, even in a subset check.
gen = h.Filters(ignored_functions=("curl", "gh api"))
assert gen.is_ignored_function("curl") and gen.is_ignored_function("gh api") and not gen.is_ignored_function("gh release")
assert h.Filters(ignored_functions=("gh *",)).is_ignored_function("gh release"), "globs are supported"
d_ign = h._load("on: push\njobs:\n  j:\n    runs-on: x\n    steps:\n      - run: curl https://x\n      - run: gh api repos/x\n      - run: gh release create v1\n")
assert h.function_set(d_ign, gen) == {"gh release"} and h.function_set(d_ign, h.Filters(ignored_functions=())) == {"curl", "gh api", "gh release"}
# Only known tools and local scripts are functions; shell prose is not.
prose = "set -e\nnothing to do, skipping\nbreak\n./scripts/build.sh --x\nrsync -a a b\nmytool --go\n"
assert h._command_tokens(prose) == {"script:build.sh", "rsync"}, h._command_tokens(prose)
assert h._command_tokens(prose, ["mytool"]) == {"script:build.sh", "rsync", "mytool"}

# --- policy file ------------------------------------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    pol = Path(tmp) / "p.json"
    assert h.load_filters(Path(tmp) / "missing.json").min_shared == 3, "missing policy = defaults"
    pol.write_text(json.dumps({"ignored_functions": ["x"], "extra_tools": ["mytool"], "thresholds": {"min_shared": 5, "min_ratio": 0.8, "max_prevalence": 0.5},
                               "ignored_workflows": ["o/r:.github/workflows/skip.yml"],
                               "accepted": [{"workflow": "*:.github/workflows/static.yml", "central": ".github/workflows/pages-actions-deploy.yml", "reason": "starter file, replaced by the Pages workflow later"}]}), encoding="utf-8")
    lf = h.load_filters(pol)
    assert (lf.ignored_functions, lf.extra_tools, lf.min_shared, lf.min_ratio, lf.max_prevalence) == (("x",), ("mytool",), 5, 0.8, 0.5)
    for bad, why in (({"nope": 1}, "unknown key"), ({"thresholds": {"min_shared": 0}}, "range"), ({"thresholds": {"min_ratio": 0}}, "range"),
                     ({"thresholds": {"bogus": 1}}, "unknown threshold"), ({"accepted": [{"workflow": "a"}]}, "reason is mandatory"),
                     ({"accepted": [{"workflow": "a", "reason": "  "}]}, "blank reason"), ([], "not an object")):
        pol.write_text(json.dumps(bad), encoding="utf-8")
        try:
            h.load_filters(pol)
        except ValueError:
            continue
        raise AssertionError(f"policy accepted: {why}")
    pol.write_text("{not json", encoding="utf-8")
    try:
        h.load_filters(pol)
        raise AssertionError("invalid JSON accepted")
    except ValueError:
        pass

# --- apply_filters: suppression, accepted overlaps, output filters, ranking -------------------
F = [
    h.finding("duplicate", "warn", ".github/workflows/static.yml", "d", "a", repository="o/r", kind="covered", score=5, related=".github/workflows/pages-actions-deploy.yml"),
    h.finding("duplicate", "warn", ".github/workflows/static.yml", "d", "a", repository="o/r", kind="covered", score=5, related=".github/workflows/other.yml"),
    h.finding("duplicate", "info", ".github/workflows/x.yml", "d", "a", repository="o/r", kind="partial", score=2, related=".github/workflows/y.yml"),
    h.finding("legacy", "warn", ".github/workflows/skip.yml", "d", "a", repository="o/r", kind=""),
    h.finding("deleted", "warn", ".github/workflows/old.yml", "d", "a", repository="p/q", kind=""),
    h.finding("duplicate", "warn", ".github/workflows/z.yml", "d", "a", repository="p/q", kind="extends", score=9, related=".github/workflows/y.yml"),
]
lf2 = h.Filters(ignored_workflows=("o/r:.github/workflows/skip.yml",),
                accepted=({"workflow": "*:.github/workflows/static.yml", "central": ".github/workflows/pages-actions-deploy.yml", "reason": "r"},))
kept, sup = h.apply_filters(F, lf2)
assert sup == 2 and len(kept) == 4, (sup, len(kept))  # one ignored workflow + one accepted pair; the same file vs another central stays
assert [f["kind"] for f in kept][:2] == ["extends", "covered"], "ranked by severity, then score"
assert [f["kind"] for f in h.apply_filters(F, h.Filters(kinds=("partial",)))[0]] == ["partial"]
assert {f["category"] for f in h.apply_filters(F, h.Filters(categories=("legacy", "deleted")))[0]} == {"legacy", "deleted"}
assert all(f["severity"] != "info" for f in h.apply_filters(F, h.Filters(min_severity="warn"))[0])
assert {f["repository"] for f in h.apply_filters(F, h.Filters(repository="p/*"))[0]} == {"p/q"}
assert [f["path"] for f in h.apply_filters(F, h.Filters(path="*/z.yml"))[0]] == [".github/workflows/z.yml"]
assert len(h.apply_filters(F, h.Filters(limit=2))[0]) == 2
# An accepted entry with no 'central' accepts that workflow against any central workflow.
kept_all, sup_all = h.apply_filters(F, h.Filters(accepted=({"workflow": "*:.github/workflows/static.yml", "reason": "r"},)))
assert sup_all == 2

# Integrity faults are never filtered: main() keeps them even when a policy would ignore them.
with tempfile.TemporaryDirectory() as tmp:
    root2 = Path(tmp)
    (root2 / "registry" / "1").mkdir(parents=True)
    (root2 / "registry" / "1" / "manifest.json").write_text(json.dumps({"repository": {"full_name": "o/r"}, "workflows": {
        ".github/workflows/a.yml": {"status": "active", "registry_source": "registry/1/missing.source.yml"}}}), encoding="utf-8")
    pol2 = root2 / "pol.json"
    pol2.write_text(json.dumps({"ignored_workflows": ["*"]}), encoding="utf-8")
    # The dangling source resolves against h.ROOT, where it does not exist: an integrity fault the ignore-all policy cannot hide.
    rc = h.main(["--registry", str(root2 / "registry"), "--policy", str(pol2), "--fail-on", "integrity", "--central-workflows", str(root2)])
    assert rc == 1, "integrity findings are never filtered"
    bad_policy = root2 / "bad.json"
    bad_policy.write_text("{nope", encoding="utf-8")
    assert h.main(["--registry", str(root2 / "registry"), "--policy", str(bad_policy), "--central-workflows", str(root2)]) == 2, "a malformed policy is an error, not a silent default"

# The committed policy must load and stay valid.
committed = h.load_filters(h.ROOT / "policy" / "workflow-hygiene.json")
assert committed.min_shared >= 1 and 0 < committed.min_ratio <= 1 and all(a["reason"].strip() for a in committed.accepted)

# --- the real registry must stay free of integrity faults (the CI gate) ---------------------
assert not [f for f in h.audit_registry(h.ROOT / "registry", h.ROOT) if f["integrity"]], "registry has dangling references or orphaned snapshots"
print("workflow hygiene audit ok")
