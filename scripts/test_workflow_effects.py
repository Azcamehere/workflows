#!/usr/bin/env python3
"""Output-based tests: workflows written completely differently still count as making the same sort of output."""
from __future__ import annotations

import tempfile
from pathlib import Path

import audit_workflow_hygiene as h
import workflow_effects as w


def doc(*steps: str, on: str = "push") -> dict:
    body = "".join(f"      - {s}\n" for s in steps)
    return h._load(f"on: {on}\njobs:\n  j:\n    runs-on: ubuntu-latest\n    steps:\n{body}")


# --- one effect, many spellings ---------------------------------------------------------------
release_spellings = [
    ("gh", ["release", "create", "v1", "app.apk"]),
    ("gh", ["api", "-X", "POST", "repos/o/r/releases", "-f", "tag_name=v1"]),
    ("curl", ["-X", "POST", "-H", "Authorization: x", "https://api.github.com/repos/o/r/releases", "-d", "{}"]),
    ("curl", ["--data", "{}", "https://uploads.github.com/repos/o/r/releases/1/assets?name=a.apk"]),
]
for tool, args in release_spellings:
    assert w.effects_from_invocation(tool, args) == {"release.publish"}, (tool, args)
assert w.effects_from_invocation("curl", ["https://api.github.com/repos/o/r/releases"]) == set(), "a GET is a read, not an effect"
assert w.effects_from_invocation("gh", ["api", "repos/o/r/releases"]) == set()
assert w.static_effects(doc("uses: softprops/action-gh-release@v2")) == {"release.publish"}
assert w.static_effects(doc("uses: ncipollo/release-action@v1")) == {"release.publish"}
assert w.effects_from_invocation("gradlew", [":app:bundleRelease"]) == {"build.aab.release"}
assert w.effects_from_invocation("./gradlew".rsplit("/", 1)[-1], ["assembleFossRelease", "--no-daemon"]) == {"build.apk.release"}
assert w.effects_from_invocation("npm", ["publish"]) == {"publish.npm"} and w.effects_from_invocation("twine", ["upload", "dist/*"]) == {"publish.pypi"}
assert w.effects_from_invocation("git", ["config", "user.name", "x"]) == set(), "plumbing is not an effect"

# --- coarsening: the *sort* of output -----------------------------------------------------------
fx = {"build.apk.release", "build.apk.debug", "build.aab.release", "release.publish", "deploy.pages"}
assert w.output_kinds(fx, 2) == {"build.apk", "build.aab", "release.publish", "deploy.pages"}
assert w.output_kinds(fx, 1) == {"build", "release", "deploy"}

# --- trace mode: run it against shims and watch what it does -------------------------------------
indirect = 'TOOL=gh\nfor f in a b c; do $TOOL release upload v1 "$f.apk"; done\n./gradlew assembleRelease\n'
assert w.static_effects(doc(f"run: |\n          {indirect.replace(chr(10), chr(10) + '          ')}")) == {"build.apk.release"}, "static cannot see through $TOOL"
assert w.trace_effects(indirect) == {"build.apk.release", "release.publish"}, w.trace_effects(indirect)
inv = w.trace_invocations('for f in a b; do gh release upload v1 "$f.apk"; done')
assert inv == [("gh", ["release", "upload", "v1", "a.apk"]), ("gh", ["release", "upload", "v1", "b.apk"])], inv
assert w.trace_effects("if [ -z \"${NOPE:-}\" ]; then curl -X POST https://api.github.com/repos/o/r/releases -d '{}'; fi") == {"release.publish"}
# Differently written scripts, same observed output.
a = 'gh release create v1 a.apk b.apk\n./gradlew :app:assembleRelease\n'
b = 'files="a.apk b.apk"\nrun() { "$@"; }\nrun ./gradlew :app:assembleRelease\nrun curl -X POST https://api.github.com/repos/o/r/releases -d "{}"\n'
assert w.trace_effects(a) == w.trace_effects(b) == {"build.apk.release", "release.publish"}
assert w.trace_effects("npm publish") == {"publish.npm"}

# --- safety: scripts that could escape the shims are refused and never run ------------------------
marker = Path(tempfile.gettempdir()) / "wf-trace-should-not-exist"
marker.unlink(missing_ok=True)
for unsafe in (f"touch {marker}", "/usr/bin/curl http://x", "eval 'gh release create v1'", "bash -c 'gh release create v1'", "sh -c 'ls'",
               "python3 -c 'print(1)'", "echo x > /etc/hosts", "rm -rf /", "export PATH=/usr/bin:$PATH; gh release create v1", "sudo true", "kill -9 1",
               ":(){ :|:& };:", "if then"):
    assert not w.is_safe_to_trace(unsafe), unsafe
    assert w.trace_invocations(unsafe) is None, unsafe
assert not marker.exists(), "a refused script must never execute"
assert w.is_safe_to_trace("gh release create v1 && ./gradlew assembleRelease")
assert w.trace_effects("exit 1") == set(), "a failing script still yields a (possibly empty) trace"

# --- the audit: uniquely written workflows that make the same sort of output are duplicates ---------
central_release = """name: Central release
on: workflow_dispatch
jobs:
  j:
    runs-on: ubuntu-latest
    steps:
      - uses: softprops/action-gh-release@v2
      - run: ./gradlew assembleRelease
      - uses: actions/upload-pages-artifact@v3
"""
mine = """name: My release
on: push
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - run: |
          cd app && ./gradlew :app:assembleFossRelease --no-daemon
          curl -sS -X POST -H "Authorization: Bearer $T" https://api.github.com/repos/$R/releases -d '{"tag_name":"v1"}'
          gh api -X POST repos/$R/statuses/$SHA -f state=success
"""
unrelated = "on: push\njobs:\n  j:\n    runs-on: x\n    steps:\n      - run: npm publish\n"
with tempfile.TemporaryDirectory() as tmp:
    cdir = Path(tmp)
    (cdir / "central-release.yml").write_text(central_release, encoding="utf-8")
    for i in range(6):  # a pool big enough for prevalence to mean something, none of which makes this sort of output
        (cdir / f"other{i}.yml").write_text(f"on: push\njobs:\n  j:\n    runs-on: x\n    steps:\n      - run: kubectl apply -f k{i}.yaml\n      - run: wrangler deploy --name n{i}\n", encoding="utf-8")
    flt = h.Filters(ignored_functions=h.DEFAULT_IGNORED_FUNCTIONS)
    centrals = h.central_function_sets(cdir, flt)
    outputs = h.central_output_sets(cdir, flt)
    assert outputs[".github/workflows/central-release.yml"] == {"release.publish", "build.apk", "deploy.pages"}, outputs

    # {release, build.apk, report.status} vs {release, build.apk, deploy.pages}: 2 shared of 4 kinds = 50% similar.
    # That is under the default 60% bar, so by default it is (deliberately) not reported ...
    assert not [f for f in h.audit_files({".github/workflows/mine.yml": mine}, "o/r", centrals, flt, outputs) if f["kind"] == "similar-output"]
    # ... and a lower bar reports it as a nudge, not a warning, naming what each side makes that the other does not.
    loose = h.Filters(ignored_functions=flt.ignored_functions, min_output_similarity=0.5)
    res = h.audit_files({".github/workflows/mine.yml": mine}, "o/r", centrals, loose, outputs)
    sim = [f for f in res if f["kind"] == "similar-output"]
    assert len(sim) == 1 and sim[0]["related"] == ".github/workflows/central-release.yml", res
    assert "build.apk" in sim[0]["detail"] and "release.publish" in sim[0]["detail"] and "only here: report.status" in sim[0]["detail"] and "only there: deploy.pages" in sim[0]["detail"], sim[0]["detail"]
    assert sim[0]["severity"] == "info", "50% similar is a nudge, not a warning"
    assert not [f for f in res if f["kind"] in ("covered", "extends", "partial")], "no command overlap: output similarity is what found it"

    # Nothing in common: no finding.
    assert not h.audit_files({".github/workflows/u.yml": unrelated}, "o/r", centrals, flt, outputs)
    # Coarser output kinds change the verdict deliberately: at depth 1, {release, build, report} vs {release, build, deploy} is 50%.
    coarse = h.Filters(ignored_functions=flt.ignored_functions, output_depth=1, min_output_similarity=0.5)
    coarse_out = h.central_output_sets(cdir, coarse)
    assert coarse_out[".github/workflows/central-release.yml"] == {"release", "build", "deploy"}
    assert any(f["kind"] == "similar-output" for f in h.audit_files({".github/workflows/mine.yml": mine}, "o/r", centrals, coarse, coarse_out))

    # Same output, written with an entirely different mechanism: still similar, and 100% similar -> warn.
    twin = "on: push\njobs:\n  j:\n    runs-on: x\n    steps:\n      - run: ./gradlew assembleRelease\n      - uses: ncipollo/release-action@v1\n      - uses: peaceiris/actions-gh-pages@v4\n"
    t = [f for f in h.audit_files({".github/workflows/twin.yml": twin}, "o/r", centrals, flt, outputs) if f["kind"] == "similar-output"]
    assert len(t) == 1 and t[0]["severity"] == "warn" and "100% similar" in t[0]["detail"], t

    # Local-local: two uniquely written local workflows making the same sort of output.
    pair = h.audit_files({".github/workflows/a.yml": mine, ".github/workflows/b.yml": twin.replace("peaceiris/actions-gh-pages@v4", "softprops/action-gh-release@v2")}, "o/r", None, flt, None)
    assert any(f["kind"] == "similar-output" and "both local" in f["detail"] for f in pair), pair

    # Trace mode feeds the same comparison: an indirection static parsing cannot read is still seen.
    hidden = "on: push\njobs:\n  j:\n    runs-on: x\n    steps:\n      - run: |\n          T=gh\n          $T release create v1\n          ./gradlew assembleRelease\n          $T api -X POST repos/o/r/pages\n"
    hidden_doc = h._load(hidden)
    static_kinds = h.output_kinds_of(hidden_doc, flt)
    assert static_kinds == {"build.apk"}, "static parsing cannot see through $T"
    assert h.similar_output_finding("h.yml", static_kinds, outputs, "o/r", flt) is None
    traced = h.Filters(ignored_functions=flt.ignored_functions, trace=True)
    traced_kinds = h.output_kinds_of(hidden_doc, traced)
    assert traced_kinds == {"build.apk", "release.publish", "deploy.pages"}, traced_kinds
    seen = h.similar_output_finding("h.yml", traced_kinds, outputs, "o/r", traced)
    assert seen and seen["kind"] == "similar-output" and seen["severity"] == "warn" and "100% similar" in seen["detail"], seen
    # In the full audit the command-level finding (covered) outranks the output-level one, by design.
    full = h.audit_files({".github/workflows/h.yml": hidden}, "o/r", centrals, traced, outputs)
    assert [f["kind"] for f in full] == ["covered"], full

# combine_overlaps: exact command coverage wins; output similarity subsumes a partial overlap on the same central workflow.
cov = h.finding("duplicate", "warn", "p", "d", "a", kind="covered", related="c1")
par = h.finding("duplicate", "info", "p", "d", "a", kind="partial", related="c1")
sim1 = h.finding("duplicate", "info", "p", "d", "a", kind="similar-output", related="c1")
sim2 = h.finding("duplicate", "info", "p", "d", "a", kind="similar-output", related="c2")
assert h.combine_overlaps(cov, sim1) == [cov] and h.combine_overlaps(par, sim1) == [sim1]
assert h.combine_overlaps(par, sim2) == [par, sim2] and h.combine_overlaps(None, sim1) == [sim1] and h.combine_overlaps(None, None) == []

# policy: the new thresholds load and are range-checked.
with tempfile.TemporaryDirectory() as tmp:
    import json
    pol = Path(tmp) / "p.json"
    pol.write_text(json.dumps({"thresholds": {"output_depth": 1, "min_output_kinds": 3, "min_output_similarity": 0.75}}), encoding="utf-8")
    lf = h.load_filters(pol)
    assert (lf.output_depth, lf.min_output_kinds, lf.min_output_similarity) == (1, 3, 0.75)
    for bad in ({"output_depth": 0}, {"min_output_kinds": 0}, {"min_output_similarity": 0}, {"min_output_similarity": 1.5}):
        pol.write_text(json.dumps({"thresholds": bad}), encoding="utf-8")
        try:
            h.load_filters(pol)
        except ValueError:
            continue
        raise AssertionError(f"accepted {bad}")
print("workflow effects ok")
