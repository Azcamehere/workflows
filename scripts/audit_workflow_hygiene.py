#!/usr/bin/env python3
"""Audit workflows for legacy, disabled, deleted and functionally duplicate entries.

Read-only. Four inputs, each optional and independent:

* the central registry (``registry/<repository-id>/manifest.json`` and its source snapshots);
* a target repository's checked-out ``.github/workflows`` files (parsed as data, never run);
* the target's ``GET /repos/{r}/actions/workflows`` JSON (live state: deleted, disabled_*);
* this repository's own ``.github/workflows`` (central self-audit).

Findings carry a category (legacy | disabled | deleted | duplicate), a severity, whether the
problem is an *integrity* fault (a dangling reference or an orphaned snapshot: objectively wrong,
safe to gate CI on) and a suggested action. ``--fail-on integrity`` gates on those only;
``--fail-on any`` gates on every finding.
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import re
import sys
from dataclasses import dataclass, field
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable

from ruamel.yaml import YAML

try:
    from . import workflow_effects as fx
except ImportError:
    import workflow_effects as fx

ROOT = Path(__file__).resolve().parents[1]
TRACKER_MARKER = "# central-run-tracker: HereLiesAz/workflows"
LEGACY_NAME_PATTERNS = (
    re.compile(r"^\.github/workflows/jules-[^/]*\.ya?ml$"),
    re.compile(r"^\.github/workflows/android-release-(apk|aab)\.ya?ml$"),
)
DISABLED_API_STATES = {"disabled_manually", "disabled_inactivity", "disabled_fork"}
Finding = dict[str, Any]


def finding(category: str, severity: str, path: str, detail: str, action: str, *, repository: str = "", integrity: bool = False,
            kind: str = "", score: float = 0.0, related: str = "") -> Finding:
    return {"category": category, "severity": severity, "repository": repository, "path": path,
            "detail": detail, "action": action, "integrity": integrity, "kind": kind, "score": round(score, 3), "related": related}


# --- filtering ------------------------------------------------------------------------------
# Overlap analysis is noisy by nature: plenty of unrelated workflows share a few generic commands.
# Three layers keep it useful:
#   1. function filters   - generic functions (`curl`, `gh api`) never count towards an overlap;
#   2. thresholds         - an overlap needs enough shared functions and enough of the smaller workflow;
#   3. accepted overlaps  - a reviewed pair, with a mandatory reason, is suppressed (and counted).
# Output filters (category / kind / severity / repository / path / limit) then narrow what is shown.
# Policy lives in policy/workflow-hygiene.json; CLI flags override it.

DEFAULT_IGNORED_FUNCTIONS = ("curl", "python:inline", "gh api", "git push", "node", "bash", "sh")
SEVERITY_RANK = {"info": 0, "warn": 1, "error": 2}


@dataclass
class Filters:
    ignored_functions: tuple[str, ...] = DEFAULT_IGNORED_FUNCTIONS
    min_shared: int = 3          # functions two workflows must share to count as partially overlapping
    min_ratio: float = 0.5       # shared / size of the smaller workflow
    min_central_size: int = 3    # central workflows smaller than this are never an `extends` target
    max_prevalence: float = 0.25 # a function in more than this share of workflows is infrastructure, not a duplication signal
    extra_tools: tuple[str, ...] = ()
    output_depth: int = 2           # build.apk.release -> build.apk: how coarse "the same sort of output" is
    min_output_kinds: int = 2       # output kinds two workflows must share to be called similar
    min_output_similarity: float = 0.6  # shared / all kinds across both (Jaccard)
    trace: bool = False             # also run safe scripts against recording shims and observe their effects
    ignored_workflows: tuple[str, ...] = ()
    accepted: tuple[dict[str, str], ...] = ()
    # output filters
    categories: tuple[str, ...] = ()
    kinds: tuple[str, ...] = ()
    min_severity: str = "info"
    repository: str = ""
    path: str = ""
    limit: int = 0

    def is_ignored_function(self, fn: str) -> bool:
        return any(fnmatch.fnmatchcase(fn, pattern) for pattern in self.ignored_functions)


def load_filters(path: Path | None) -> Filters:
    """Read policy/workflow-hygiene.json. Missing file = defaults; a malformed one raises ValueError."""
    if path is None or not path.is_file():
        return Filters()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: not valid JSON: {exc}") from exc
    if not isinstance(raw, dict):
        raise ValueError(f"{path}: must be a JSON object")
    unknown = set(raw) - {"ignored_functions", "extra_tools", "thresholds", "ignored_workflows", "accepted"}
    if unknown:
        raise ValueError(f"{path}: unknown key(s) {sorted(unknown)}")
    thresholds = raw.get("thresholds") or {}
    bad = set(thresholds) - {"min_shared", "min_ratio", "min_central_size", "max_prevalence", "output_depth", "min_output_kinds", "min_output_similarity"}
    if bad:
        raise ValueError(f"{path}: unknown threshold(s) {sorted(bad)}")
    accepted = raw.get("accepted") or []
    for i, entry in enumerate(accepted):
        if not isinstance(entry, dict) or not str(entry.get("workflow", "")).strip() or not str(entry.get("reason", "")).strip():
            raise ValueError(f"{path}: accepted[{i}] needs a non-empty 'workflow' and a non-empty 'reason'")
    f = Filters(
        ignored_functions=tuple(raw.get("ignored_functions", DEFAULT_IGNORED_FUNCTIONS)),
        extra_tools=tuple(raw.get("extra_tools") or ()),
        ignored_workflows=tuple(raw.get("ignored_workflows") or ()),
        accepted=tuple({k: str(v) for k, v in e.items()} for e in accepted),
    )
    for key in ("min_shared", "min_ratio", "min_central_size", "max_prevalence", "output_depth", "min_output_kinds", "min_output_similarity"):
        if key in thresholds:
            setattr(f, key, type(getattr(f, key))(thresholds[key]))
    if f.min_shared < 1 or not 0 < f.min_ratio <= 1 or f.min_central_size < 1 or not 0 < f.max_prevalence <= 1 or f.output_depth < 1 or f.min_output_kinds < 1 or not 0 < f.min_output_similarity <= 1:
        raise ValueError(f"{path}: thresholds out of range (min_shared >= 1, 0 < min_ratio <= 1, min_central_size >= 1, 0 < max_prevalence <= 1, output_depth >= 1, min_output_kinds >= 1, 0 < min_output_similarity <= 1)")
    return f


def _matches(pattern: str, *candidates: str) -> bool:
    return any(fnmatch.fnmatchcase(c, pattern) for c in candidates if c)


def apply_filters(findings: list[Finding], filters: Filters) -> tuple[list[Finding], int]:
    """Drop ignored workflows and accepted overlaps, then apply output filters. Returns (kept, suppressed)."""
    kept: list[Finding] = []
    suppressed = 0
    for f in findings:
        keys = [f"{f['repository']}:{p}" if f["repository"] else p for p in f["path"].split(", ")] + f["path"].split(", ")
        if any(_matches(pat, *keys) for pat in filters.ignored_workflows):
            suppressed += 1
            continue
        if any(_matches(a["workflow"], *keys) and (not a.get("central") or _matches(a["central"], f["related"])) for a in filters.accepted):
            suppressed += 1
            continue
        if filters.categories and f["category"] not in filters.categories:
            continue
        if filters.kinds and f["kind"] not in filters.kinds:
            continue
        if SEVERITY_RANK.get(f["severity"], 0) < SEVERITY_RANK[filters.min_severity]:
            continue
        if filters.repository and not _matches(filters.repository, f["repository"]):
            continue
        if filters.path and not any(_matches(filters.path, p) for p in f["path"].split(", ")):
            continue
        kept.append(f)
    kept.sort(key=lambda f: (-SEVERITY_RANK.get(f["severity"], 0), -f["score"], f["category"], f["repository"], f["path"]))
    return (kept[: filters.limit] if filters.limit else kept), suppressed


def _load(text: str) -> Any:
    try:
        return YAML(typ="safe").load(text)
    except Exception:
        return None


def _trigger_key(doc: Any) -> str:
    on = doc.get("on", doc.get(True)) if isinstance(doc, dict) else None  # YAML 1.1 reads `on:` as True
    return json.dumps(on, sort_keys=True, default=str)


def _step_signature(doc: Any) -> str:
    """What a workflow *does*: its trigger plus the ordered `uses`/`run` of every step, whitespace-normalised."""
    parts: list[str] = [_trigger_key(doc)]
    jobs = doc.get("jobs") if isinstance(doc, dict) else None
    if isinstance(jobs, dict):
        for job_id in sorted(jobs):
            job = jobs[job_id]
            if not isinstance(job, dict):
                continue
            if "uses" in job:
                parts.append(f"job-uses:{job['uses']}")
            for step in job.get("steps") or []:
                if isinstance(step, dict):
                    for key in ("uses", "run"):
                        if key in step:
                            parts.append(f"{key}:{re.sub(r'\s+', ' ', str(step[key])).strip()}")
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()


# --- functions ------------------------------------------------------------------------------
#
# A workflow's *functions* are what it does, independent of when it runs or how it is set up:
# the third-party/local actions it calls and the substantive commands its scripts run. Setup
# plumbing (checkout, toolchains, caches, artifact hand-off, shell builtins, text munging) is
# excluded, otherwise every workflow would "overlap" every other.

PLUMBING_ACTIONS = ("actions/checkout", "actions/setup-", "actions/cache", "actions/upload-artifact", "actions/download-artifact", "gradle/actions/setup-gradle")
PLUMBING_COMMANDS = {
    "echo", "printf", "set", "cd", "export", "exit", "test", "[", "[[", "if", "then", "else", "elif", "fi", "for", "do", "done", "while",
    "case", "esac", "true", "false", "mkdir", "rm", "cp", "mv", "cat", "chmod", "ls", "pwd", "sleep", "read", "local", "return", "source",
    ".", "unset", "trap", "shift", "wait", "tee", "jq", "grep", "sed", "awk", "cut", "sort", "head", "tail", "tr", "wc", "xargs", "find",
    "basename", "dirname", "date", "env", "id", "sha256sum", "base64", "tar", "unzip", "zip", "touch", "ln", "readlink", "realpath",
    "command", "which", "type", "printenv", "uname", "nproc", "df", "du", "mktemp", "cmp", "diff", "yes", "seq", "expr", "let",
}
# Bare words are only functions when they are known tools; anything else on a script line is shell
# prose or syntax. Local scripts (./x.sh, scripts/y.py) always count. Extend with policy "extra_tools".
KNOWN_TOOLS = {
    "gradlew", "gradle", "gh", "git", "npm", "pnpm", "yarn", "npx", "docker", "cargo", "rustup", "pip", "pip3", "python", "python3", "uv", "poetry",
    "twine", "kubectl", "helm", "terraform", "aws", "gcloud", "firebase", "wrangler", "bundle", "fastlane", "rsync", "scp", "ssh", "sftp", "curl",
    "wget", "make", "cmake", "go", "java", "javac", "mvn", "keytool", "jarsigner", "apksigner", "zipalign", "openssl", "gpg", "sdkmanager",
    "adb", "bundletool", "flutter", "dart", "node", "deno", "bun", "jpackage", "cosign", "syft", "trivy", "ruff", "pytest", "tsc", "vite",
    "webpack", "eslint", "prettier", "playwright", "cdk", "pulumi", "ansible", "7z", "hub", "slack", "convert", "ffmpeg",
}
CONTROL_WORDS = {"if", "then", "else", "elif", "do", "while", "until", "!", "time"}
MIN_EXTENDS = 3  # a central workflow this small matches anything; do not ask for merges into it
GIT_SUBSTANTIVE = {"push", "tag", "commit", "merge", "rebase", "cherry-pick"}
MULTIPLEXERS = {"gh", "npm", "pnpm", "yarn", "docker", "cargo", "pip", "pip3", "kubectl", "aws", "gcloud", "firebase", "wrangler", "npx", "bundle", "fastlane"}
_SPLIT = re.compile(r"\s*(?:&&|\|\||;|\|)\s*")


_HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")


def _code_lines(script: str) -> list[str]:
    """Shell lines that are commands: heredoc bodies and the inside of multi-line quotes are dropped."""
    out: list[str] = []
    script = re.sub(r"\\\n\s*", " ", script)  # join line continuations
    terminators: list[str] = []
    quote = ""
    for raw in script.splitlines():
        line = raw.strip()
        if terminators:
            if line == terminators[0]:
                terminators.pop(0)
            continue
        if quote:
            if quote in raw.replace("\\" + quote, ""):
                quote = ""
            continue
        for m in _HEREDOC.finditer(line):
            terminators.append(m.group(2))
        # an odd number of unescaped quotes opens a multi-line string
        for ch in ("'", '"'):
            if len(re.findall(r"(?<!\\)" + ch, line)) % 2 == 1:
                quote = ch
        if line and not line.startswith("#"):
            out.append(line)
    return out


def _command_tokens(script: str, extra_tools: Iterable[str] = ()) -> set[str]:
    known = KNOWN_TOOLS | set(extra_tools)
    tokens: set[str] = set()
    for line in _code_lines(script):
        for part in _SPLIT.split(line):
            words = part.strip().split()
            while words and (re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=\S*", words[0]) or words[0] in CONTROL_WORDS):
                words.pop(0)  # leading VAR=value assignments and `then` / `do` / `!` keywords
            if not words:
                continue
            head = words[0].lstrip("(").lstrip("{").strip()
            name = head.rsplit("/", 1)[-1]
            is_script = "/" in head.strip("(){") and re.search(r"\.(sh|py|js|mjs|ts|rb|pl)$", name) is not None
            if is_script:
                tokens.add(f"script:{name}")
                continue
            if not re.fullmatch(r"[a-z0-9][a-z0-9._+-]*", name) or name in PLUMBING_COMMANDS or name not in known:
                continue  # not a known tool: shell prose, syntax, heredoc leftovers or plumbing
            rest = [w for w in words[1:] if not w.startswith("-") and not w.startswith("$")]
            if name in ("gradlew", "gradle"):
                tokens.update(f"gradle:{w}" for w in rest if re.fullmatch(r":?[A-Za-z][\w:.-]*", w))
            elif name == "git":
                if rest and rest[0] in GIT_SUBSTANTIVE:
                    tokens.add(f"git {rest[0]}")
            elif name in MULTIPLEXERS:
                tokens.add(f"{name} {rest[0]}" if rest else name)
            elif name in ("python", "python3"):
                tokens.add(f"python:{rest[0].rsplit('/', 1)[-1]}" if rest and rest[0].endswith(".py") else "python:inline")
            else:
                tokens.add(name)
    return tokens


def function_set(doc: Any, filters: Filters | None = None) -> set[str]:
    """The substantive functions a parsed workflow performs, minus the filter's ignored (generic) ones."""
    out: set[str] = set()
    jobs = doc.get("jobs") if isinstance(doc, dict) else None
    if not isinstance(jobs, dict):
        return out
    for job in jobs.values():
        if not isinstance(job, dict):
            continue
        if isinstance(job.get("uses"), str):
            out.add("uses:" + job["uses"].split("@", 1)[0])
        for step in job.get("steps") or []:
            if not isinstance(step, dict):
                continue
            use = step.get("uses")
            if isinstance(use, str):
                action = use.split("@", 1)[0]
                if not action.startswith(PLUMBING_ACTIONS):
                    out.add("uses:" + action)
            if isinstance(step.get("run"), str):
                out |= _command_tokens(step["run"], (filters or Filters()).extra_tools)
    flt = filters or Filters()
    return {fn for fn in out if not flt.is_ignored_function(fn)}


def central_function_sets(workflow_dir: Path, filters: Filters | None = None) -> dict[str, set[str]]:
    sets: dict[str, set[str]] = {}
    for wf in sorted(workflow_dir.glob("*.y*ml")):
        text = wf.read_text(encoding="utf-8")
        fns = function_set(_load(text), filters)
        if fns:
            sets[f".github/workflows/{wf.name}"] = fns
    return sets


def common_functions(pool: Iterable[set[str]], max_prevalence: float) -> set[str]:
    """Functions present in more than `max_prevalence` of the workflows: infrastructure, not duplication."""
    sets = [x for x in pool if x]
    if len(sets) < 4:  # too small a pool for prevalence to mean anything
        return set()
    counts: dict[str, int] = defaultdict(int)
    for fns in sets:
        for fn in fns:
            counts[fn] += 1
    return {fn for fn, n in counts.items() if n / len(sets) > max_prevalence}


def classify_overlap(local: set[str], centrals: dict[str, set[str]], filters: Filters | None = None) -> tuple[str, str, set[str]] | None:
    """Compare one workflow's functions with every central workflow.

    * ``covered``: the central workflow performs every function the local one does (the local one may
      use only part of it, or all of it). Tightest fit wins.
    * ``extends``: the local workflow performs every function of the central one *plus extras*.
      Largest central subset wins; its missing functions are returned.
    * ``partial``: some functions match but neither has all of the other's. Needs at least
      ``min_shared`` shared functions making up ``min_ratio`` of the smaller workflow; the biggest
      overlap wins and the shared functions are returned.
    Returns (kind, central_path, functions) or None. Covered beats extends beats partial.
    """
    flt = filters or Filters()
    if not local:
        return None
    covering = sorted(((len(fns), path) for path, fns in centrals.items() if local <= fns))
    if covering:
        return "covered", covering[0][1], set()
    inside = sorted(((-len(fns), path) for path, fns in centrals.items() if len(fns) >= flt.min_central_size and fns < local))
    if inside:
        path = inside[0][1]
        return "extends", path, local - centrals[path]
    common = common_functions(centrals.values(), flt.max_prevalence)
    mine = local - common
    best: tuple[int, float, str] | None = None
    for path, fns in sorted(centrals.items()):
        theirs = fns - common
        shared = len(mine & theirs)
        if shared < flt.min_shared:
            continue
        ratio = shared / min(len(mine), len(theirs))
        if ratio >= flt.min_ratio and (best is None or (shared, ratio) > best[:2]):
            best = (shared, ratio, path)
    if best:
        return "partial", best[2], mine & (centrals[best[2]] - common)
    return None


def _fmt(fns: Iterable[str], limit: int = 6) -> str:
    items = sorted(fns)
    return ", ".join(items[:limit]) + (" …" if len(items) > limit else "")


def overlap_finding(path: str, local: set[str], centrals: dict[str, set[str]], repository: str = "", filters: Filters | None = None) -> Finding | None:
    hit = classify_overlap(local, centrals, filters)
    if not hit:
        return None
    kind, central, fns = hit
    if kind == "covered":
        full = local == centrals[central]
        return finding("duplicate", "warn", path,
                       f"functionally duplicates {central}: it " + ("does exactly what it does" if full else f"uses only part of it ({len(local)} of its {len(centrals[central])} functions)"),
                       f"Delete this workflow and request {Path(central).stem} in .github/workflow-request.yml.",
                       repository=repository, kind="covered", score=len(local) / len(centrals[central]) * 10 + len(local), related=central)
    if kind == "extends":
        return finding("duplicate", "warn", path,
                       f"does everything {central} does, plus {len(fns)} extra function(s): {_fmt(fns)}",
                       f"Add the extras to {central} (generalised, behind a profile), then delete this workflow.",
                       repository=repository, kind="extends", score=len(centrals[central]) + len(fns), related=central)
    other = centrals[central]
    ratio = len(fns) / min(len(local), len(other))
    return finding("duplicate", "info", path,
                   f"partially duplicates {central}: shares {len(fns)} function(s) ({ratio:.0%} of the smaller): {_fmt(fns)}; "
                   f"{len(local - other)} only here, {len(other - local)} only there",
                   "Move the shared functions into one workflow (or call the central one) and keep only the unique parts here, "
                   "or record the overlap under 'accepted' in policy/workflow-hygiene.json with a reason.",
                   repository=repository, kind="partial", score=len(fns) * ratio, related=central)


def pairwise_partial(sets: dict[str, set[str]], filters: Filters, repository: str = "", label: str = "") -> list[Finding]:
    """Partial overlap between two workflows of the same collection (local-local, or central-central)."""
    out: list[Finding] = []
    names = sorted(sets)
    common = common_functions(sets.values(), filters.max_prevalence)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if sets[a] <= sets[b] or sets[b] <= sets[a]:
                continue  # a subset relation is reported as covered/identical instead
            sa, sb = sets[a] - common, sets[b] - common
            shared = sa & sb
            if len(shared) < filters.min_shared or not sa or not sb:
                continue
            ratio = len(shared) / min(len(sa), len(sb))
            if ratio < filters.min_ratio:
                continue
            out.append(finding("duplicate", "info", f"{a}, {b}",
                               f"partially duplicate each other{label}: share {len(shared)} function(s) ({ratio:.0%} of the smaller): {_fmt(shared)}; "
                               f"{len(sa - sb)} only in the first, {len(sb - sa)} only in the second",
                               "Factor the shared functions into one generalised workflow, or record the overlap under 'accepted' in policy/workflow-hygiene.json with a reason.",
                               repository=repository, kind="partial", score=len(shared) * ratio, related=b))
    return out


# --- same sort of output ----------------------------------------------------------------------------
#
# Function sets compare *how* workflows are written. Output kinds compare *what they produce*, so a
# release action, `gh release create` and a raw curl to the Releases API all count as the same sort
# of output. Similarity, not equality: two workflows need not do exactly the same thing.

def output_kinds_of(doc: Any, filters: Filters | None = None) -> set[str]:
    flt = filters or Filters()
    return fx.output_kinds(fx.effects_of(doc, flt.trace), flt.output_depth)


def central_output_sets(workflow_dir: Path, filters: Filters | None = None) -> dict[str, set[str]]:
    sets: dict[str, set[str]] = {}
    for wf in sorted(workflow_dir.glob("*.y*ml")):
        kinds = output_kinds_of(_load(wf.read_text(encoding="utf-8")), filters)
        if kinds:
            sets[f".github/workflows/{wf.name}"] = kinds
    return sets


def similarity(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


def similar_output_finding(path: str, kinds: set[str], centrals: dict[str, set[str]], repository: str = "", filters: Filters | None = None) -> Finding | None:
    flt = filters or Filters()
    common = common_functions(centrals.values(), flt.max_prevalence)
    mine = kinds - common
    best: tuple[float, int, str] | None = None
    for central, theirs_all in sorted(centrals.items()):
        theirs = theirs_all - common
        shared = len(mine & theirs)
        sim = similarity(mine, theirs)
        if shared >= flt.min_output_kinds and sim >= flt.min_output_similarity and (best is None or (sim, shared) > best[:2]):
            best = (sim, shared, central)
    if not best:
        return None
    sim, shared, central = best
    theirs = centrals[central] - common
    return finding(
        "duplicate", "warn" if sim >= 0.8 else "info", path,
        f"makes the same sort of output as {central} ({sim:.0%} similar): both produce {_fmt(mine & theirs)}; "
        f"only here: {_fmt(mine - theirs) or 'nothing'}; only there: {_fmt(theirs - mine) or 'nothing'}",
        f"Use {Path(central).stem} (with a profile) instead of a bespoke workflow; add anything unique to it, then delete this one.",
        repository=repository, kind="similar-output", score=sim * shared, related=central)


def pairwise_similar_output(sets: dict[str, set[str]], filters: Filters, repository: str = "", label: str = "") -> list[Finding]:
    out: list[Finding] = []
    names = sorted(sets)
    common = common_functions(sets.values(), filters.max_prevalence)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            sa, sb = sets[a] - common, sets[b] - common
            shared = sa & sb
            sim = similarity(sa, sb)
            if len(shared) < filters.min_output_kinds or sim < filters.min_output_similarity:
                continue
            out.append(finding("duplicate", "warn" if sim >= 0.8 else "info", f"{a}, {b}",
                               f"make the same sort of output{label} ({sim:.0%} similar): both produce {_fmt(shared)}; only in the first: {_fmt(sa - sb) or 'nothing'}; only in the second: {_fmt(sb - sa) or 'nothing'}",
                               "Merge into one generalised workflow, or record the overlap under 'accepted' in policy/workflow-hygiene.json with a reason.",
                               repository=repository, kind="similar-output", score=sim * len(shared), related=b))
    return out


def combine_overlaps(by_function: Finding | None, by_output: Finding | None) -> list[Finding]:
    """Exact coverage by commands wins. Otherwise similarity of output subsumes a partial command overlap on the same central workflow."""
    if by_function and by_function["kind"] in ("covered", "extends"):
        return [by_function]
    if by_output and (not by_function or by_function["related"] == by_output["related"]):
        return [by_output]
    return [f for f in (by_function, by_output) if f]


# --- registry -------------------------------------------------------------------------------

def audit_manifest(manifest: dict[str, Any], repo_dir: Path, root: Path = ROOT, global_refs: set[str] | None = None,
                   centrals: dict[str, set[str]] | None = None, filters: Filters | None = None,
                   central_outputs: dict[str, set[str]] | None = None) -> list[Finding]:
    repo = (manifest.get("repository") or {}).get("full_name", repo_dir.name)
    out: list[Finding] = []
    workflows: dict[str, Any] = manifest.get("workflows") or {}
    referenced: set[str] = set()
    by_central: dict[str, list[tuple[str, dict[str, Any]]]] = defaultdict(list)
    by_hash: dict[str, list[str]] = defaultdict(list)

    for path, entry in sorted(workflows.items()):
        status = entry.get("status")
        source = entry.get("registry_source")
        if source:
            referenced.add(source)
            if not (root / source).is_file():
                # Only an active entry executes from its snapshot, so only that is an integrity fault.
                active = status == "active"
                out.append(finding("deleted", "error" if active else "warn", path, f"registry source {source} is missing", "Remove the entry or restore its snapshot.", repository=repo, integrity=active))
        if status == "obsolete":
            out.append(finding("deleted", "warn", path, "workflow file no longer exists in the repository", "Remove the registry entry and its snapshot.", repository=repo))
        elif status == "retired":
            out.append(finding("legacy", "info", path, "retired workflow kept as a never-re-register marker", "Purge once nothing can reintroduce it.", repository=repo))
        elif status in ("blocked", "disabled"):
            out.append(finding("disabled", "warn", path, f"entry is {status}: {entry.get('blockers') or entry.get('reason') or 'no reason recorded'}", "Fix the blocker or remove the entry.", repository=repo))
        elif status == "local" and not entry.get("ci"):
            out.append(finding("legacy", "info", path, f"still runs locally: {entry.get('blockers') or entry.get('reason') or 'no blocker recorded'}", "Resolve the blocker and centralise it.", repository=repo))
        if status == "local" and not entry.get("ci") and centrals and source and (root / source).is_file():
            doc = _load((root / source).read_text(encoding="utf-8"))
            out.extend(combine_overlaps(
                overlap_finding(path, function_set(doc, filters), centrals, repo, filters),
                similar_output_finding(path, output_kinds_of(doc, filters), central_outputs or {}, repo, filters) if central_outputs else None))
        if status == "active":
            if entry.get("central_workflow"):
                by_central[entry["central_workflow"]].append((path, entry))
            if entry.get("source_sha256"):
                by_hash[entry["source_sha256"]].append(path)

    for central, items in sorted(by_central.items()):
        if len(items) > 1:
            same = len({e.get("source_sha256") for _, e in items}) == 1
            out.append(finding(
                "duplicate", "warn", ", ".join(p for p, _ in items),
                f"{len(items)} active workflows are bound to {central}" + (" with identical source" if same else " with different sources"),
                "Keep one binding; fold the others into its trigger contract or profile.", repository=repo, kind="bound-twice"))
    for digest, paths in sorted(by_hash.items()):
        if len(paths) > 1:
            out.append(finding("duplicate", "warn", ", ".join(paths), f"identical source (sha256 {digest[:12]})", "Remove all but one.", repository=repo, kind="identical-source"))

    for snap in sorted(repo_dir.glob("*.source.yml")):
        rel = snap.relative_to(root).as_posix()
        if rel not in referenced and rel not in (global_refs or set()):
            out.append(finding("deleted", "error", rel, "source snapshot is not referenced by any manifest entry", "Delete the orphaned snapshot.", repository=repo, integrity=True))

    policy = repo_dir / "policy.json"
    if policy.is_file():
        try:
            disabled = json.loads(policy.read_text(encoding="utf-8")).get("disabled_workflows") or []
        except json.JSONDecodeError:
            disabled = []
        for path in disabled:
            if path not in workflows:
                out.append(finding("disabled", "info", path, "listed in policy.json disabled_workflows but has no manifest entry", "Drop the stale policy line.", repository=repo))
    return out


def audit_registry(registry: Path, root: Path = ROOT, repository_id: str | None = None, centrals: dict[str, set[str]] | None = None,
                   filters: Filters | None = None, central_outputs: dict[str, set[str]] | None = None) -> list[Finding]:
    out: list[Finding] = []
    manifests: list[tuple[Path, dict[str, Any]]] = []
    for manifest_path in sorted(registry.glob("*/manifest.json")):
        try:
            manifests.append((manifest_path, json.loads(manifest_path.read_text(encoding="utf-8"))))
        except json.JSONDecodeError as exc:
            out.append(finding("deleted", "error", manifest_path.relative_to(root).as_posix(), f"manifest is not valid JSON: {exc}", "Repair or remove it.", integrity=True))
    # Snapshots may be shared: an entry in one manifest can reference a file under another's directory.
    global_refs = {e["registry_source"] for _, m in manifests for e in (m.get("workflows") or {}).values() if e.get("registry_source")}
    for manifest_path, manifest in manifests:
        if repository_id and manifest_path.parent.name != str(repository_id):
            continue
        out.extend(audit_manifest(manifest, manifest_path.parent, root, global_refs, centrals, filters, central_outputs))
    return out


# --- live repository state ------------------------------------------------------------------

def audit_api_workflows(payload: dict[str, Any] | list[Any], repository: str = "") -> list[Finding]:
    items = payload.get("workflows", []) if isinstance(payload, dict) else payload
    out: list[Finding] = []
    for wf in items:
        state, path = wf.get("state"), wf.get("path", wf.get("name", "?"))
        if state == "deleted":
            out.append(finding("deleted", "warn", path, "GitHub lists this workflow as deleted (its file is gone but runs remain)", "Delete its old runs; nothing to restore.", repository=repository))
        elif state in DISABLED_API_STATES:
            out.append(finding("disabled", "warn", path, f"workflow is {state}", "Re-enable it or delete the file.", repository=repository))
    return out


# --- workflow files -------------------------------------------------------------------------

def audit_files(files: dict[str, str], repository: str = "", centrals: dict[str, set[str]] | None = None, filters: Filters | None = None,
                central_outputs: dict[str, set[str]] | None = None) -> list[Finding]:
    """`files` maps repo-relative path -> text. Trackers are skipped for duplicate analysis."""
    out: list[Finding] = []
    sig: dict[str, list[str]] = defaultdict(list)
    names: dict[str, list[str]] = defaultdict(list)
    raw: dict[str, list[str]] = defaultdict(list)
    local_sets: dict[str, set[str]] = {}
    local_kinds: dict[str, set[str]] = {}
    for path, text in sorted(files.items()):
        is_tracker = TRACKER_MARKER in text
        if not is_tracker and ("WORKFLOWS_GATEWAY_URL" in text or "[central proxy]" in text):
            out.append(finding("legacy", "warn", path, "dispatching central proxy; trackers replaced these", "Re-run the repository sync so it becomes a tracker.", repository=repository))
        for pattern in LEGACY_NAME_PATTERNS:
            if pattern.match(path):
                out.append(finding("legacy", "warn", path, "legacy workflow name superseded by the shared Android/Jules policy", "Delete it.", repository=repository))
                break
        if is_tracker:
            continue
        doc = _load(text)
        if not isinstance(doc, dict) or not isinstance(doc.get("jobs"), dict) or ("on" not in doc and True not in doc):
            out.append(finding("legacy", "warn", path, "not a valid workflow (unparseable, or missing `on` or `jobs`)", "Repair or delete it.", repository=repository))
            continue
        fns = function_set(doc, filters)
        local_sets[path] = fns
        kinds = output_kinds_of(doc, filters)
        local_kinds[path] = kinds
        if centrals or central_outputs:
            out.extend(combine_overlaps(
                overlap_finding(path, fns, centrals, repository, filters) if centrals else None,
                similar_output_finding(path, kinds, central_outputs or {}, repository, filters) if central_outputs else None))
        sig[_step_signature(doc)].append(path)
        if doc.get("name"):
            names[str(doc["name"])].append(path)
        raw[hashlib.sha256(text.encode()).hexdigest()].append(path)
    seen: set[tuple[str, ...]] = set()
    for groups, why in ((raw, "byte-identical"), (sig, "same trigger and same steps")):
        for paths in groups.values():
            key = tuple(paths)
            if len(paths) > 1 and key not in seen:
                seen.add(key)
                out.append(finding("duplicate", "warn", ", ".join(paths), f"functionally duplicate ({why})", "Keep one.", repository=repository, kind="identical-steps"))
    flt = filters or Filters()
    pairs_out = pairwise_similar_output(local_kinds, flt, repository, " (both local)")
    taken = {f["path"] for f in pairs_out}
    out.extend(pairs_out)
    out.extend(f for f in pairwise_partial(local_sets, flt, repository, " (both local)") if f["path"] not in taken)
    for name, paths in names.items():
        if len(paths) > 1 and tuple(paths) not in seen:
            out.append(finding("duplicate", "info", ", ".join(paths), f"share the display name {name!r}", "Rename or merge.", repository=repository, kind="same-name"))
    return out


def audit_central_overlaps(centrals: dict[str, set[str]], filters: Filters, central_outputs: dict[str, set[str]] | None = None) -> list[Finding]:
    """Central workflows that duplicate each other, by command overlap or by the sort of output they make."""
    similar = pairwise_similar_output(central_outputs or {}, filters, "", " (both central)")
    taken = {f["path"] for f in similar}
    return similar + [f for f in pairwise_partial(centrals, filters, "", " (both central)") if f["path"] not in taken]


def audit_central_purposes(workflow_dir: Path) -> list[Finding]:
    """Two central workflows declaring the same `# workflow-purpose:` are probable duplicates."""
    by_purpose: dict[str, list[str]] = defaultdict(list)
    for wf in sorted(workflow_dir.glob("*.y*ml")):
        m = re.search(r"(?m)^# workflow-purpose:\s*(\S.*)$", wf.read_text(encoding="utf-8"))
        if m:
            by_purpose[re.sub(r"\s+", " ", m.group(1)).strip().lower()].append(f".github/workflows/{wf.name}")
    return [finding("duplicate", "warn", ", ".join(paths), f"same declared purpose: {purpose[:80]}", "Merge into one generalized workflow.", kind="same-purpose", related="")
            for purpose, paths in sorted(by_purpose.items()) if len(paths) > 1]


# --- output ---------------------------------------------------------------------------------

def render_markdown(findings: Iterable[Finding], suppressed: int = 0) -> str:
    items = list(findings)
    note = f" {suppressed} accepted or ignored by policy/workflow-hygiene.json." if suppressed else ""
    if not items:
        return f"# Workflow hygiene\n\nNo legacy, disabled, deleted or duplicate workflows found.{note}\n"
    lines = ["# Workflow hygiene", "", f"{len(items)} finding(s).{note}", ""]
    for cat in ("deleted", "disabled", "legacy", "duplicate"):
        group = [f for f in items if f["category"] == cat]
        if not group:
            continue
        lines += [f"## {cat.capitalize()} ({len(group)})", "", "| Severity | Kind | Repository | Workflow | Detail | Action |", "| --- | --- | --- | --- | --- | --- |"]
        for f in group:
            cells = [f["severity"], f["kind"] or "-", f["repository"] or "-", f"`{f['path']}`", f["detail"], f["action"]]
            lines.append("| " + " | ".join(c.replace("|", "\\|") for c in cells) + " |")
        lines.append("")
    return "\n".join(lines) + "\n"


def should_fail(findings: Iterable[Finding], fail_on: str) -> bool:
    items = list(findings)
    if fail_on == "integrity":
        return any(f["integrity"] for f in items)
    if fail_on == "any":
        return bool(items)
    return False


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--registry", type=Path, default=ROOT / "registry")
    ap.add_argument("--repository-id", help="limit the registry audit to one repository id")
    ap.add_argument("--repository", default="", help="owner/name, for labelling")
    ap.add_argument("--target-dir", type=Path, help="checked-out target repository")
    ap.add_argument("--workflows-json", type=Path, help="output of `gh api repos/R/actions/workflows --paginate`")
    ap.add_argument("--central-workflows", type=Path, default=ROOT / ".github" / "workflows", help="centralised workflows to compare local ones against")
    ap.add_argument("--central", action="store_true", help="also audit this repository's own workflows (same purpose, partial overlap)")
    ap.add_argument("--json-out", type=Path)
    ap.add_argument("--md-out", type=Path)
    ap.add_argument("--fail-on", choices=("none", "integrity", "any"), default="none")
    flt = ap.add_argument_group("filtering", "policy/workflow-hygiene.json sets the defaults; these flags override it")
    flt.add_argument("--policy", type=Path, default=ROOT / "policy" / "workflow-hygiene.json")
    flt.add_argument("--ignore-function", action="append", default=[], metavar="GLOB", help="generic function that never counts towards an overlap (repeatable)")
    flt.add_argument("--trace", action="store_true", help="also run each safe script against recording shims and observe its effects (never runs scripts that look unsafe)")
    flt.add_argument("--output-depth", type=int, help="how coarse a 'sort of output' is (2: build.apk.release -> build.apk)")
    flt.add_argument("--min-output-similarity", type=float, help="shared output kinds as a fraction of all kinds across both workflows, in (0, 1]")
    flt.add_argument("--min-shared", type=int, help="functions two workflows must share to partially overlap")
    flt.add_argument("--min-ratio", type=float, help="shared functions as a fraction of the smaller workflow (0-1]")
    flt.add_argument("--category", action="append", default=[], choices=("legacy", "disabled", "deleted", "duplicate"))
    flt.add_argument("--kind", action="append", default=[], help="covered, extends, partial, similar-output, identical-source, identical-steps, bound-twice, same-name, same-purpose")
    flt.add_argument("--min-severity", choices=tuple(SEVERITY_RANK), default="info")
    flt.add_argument("--only-repository", default="", metavar="GLOB")
    flt.add_argument("--only-path", default="", metavar="GLOB")
    flt.add_argument("--limit", type=int, default=0, help="show only the N highest-ranked findings")
    args = ap.parse_args(argv)

    try:
        filters = load_filters(args.policy)
    except ValueError as exc:
        print(f"policy error: {exc}", file=sys.stderr)
        return 2
    if args.ignore_function:
        filters.ignored_functions = tuple(filters.ignored_functions) + tuple(args.ignore_function)
    filters.trace = filters.trace or args.trace
    if args.output_depth is not None:
        filters.output_depth = args.output_depth
    if args.min_output_similarity is not None:
        filters.min_output_similarity = args.min_output_similarity
    if args.min_shared is not None:
        filters.min_shared = args.min_shared
    if args.min_ratio is not None:
        filters.min_ratio = args.min_ratio
    filters.categories, filters.kinds = tuple(args.category), tuple(args.kind)
    filters.min_severity, filters.repository, filters.path, filters.limit = args.min_severity, args.only_repository, args.only_path, args.limit

    centrals = central_function_sets(args.central_workflows, filters)
    central_outputs = central_output_sets(args.central_workflows, filters)
    findings = audit_registry(args.registry, ROOT, args.repository_id, centrals, filters, central_outputs)
    if args.target_dir:
        wf_dir = args.target_dir / ".github" / "workflows"
        files = {p.relative_to(args.target_dir).as_posix(): p.read_text(encoding="utf-8", errors="replace") for p in sorted(wf_dir.glob("*.y*ml"))} if wf_dir.is_dir() else {}
        findings += audit_files(files, args.repository, centrals, filters, central_outputs)
    if args.workflows_json:
        findings += audit_api_workflows(json.loads(args.workflows_json.read_text(encoding="utf-8")), args.repository)
    if args.central:
        findings += audit_central_purposes(ROOT / ".github" / "workflows")
        findings += audit_central_overlaps(centrals, filters, central_outputs)

    # Integrity faults are objective and are never filtered away, whatever the policy says.
    integrity = [f for f in findings if f["integrity"]]
    shown, suppressed = apply_filters([f for f in findings if not f["integrity"]], filters)
    shown = integrity + shown

    report = render_markdown(shown, suppressed)
    if args.json_out:
        args.json_out.write_text(json.dumps({"findings": shown, "suppressed": suppressed}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if args.md_out:
        args.md_out.write_text(report, encoding="utf-8")
    counts = {c: sum(1 for f in shown if f["category"] == c) for c in ("legacy", "disabled", "deleted", "duplicate")}
    print(json.dumps({"total": len(shown), **counts, "integrity": len(integrity), "suppressed": suppressed}, sort_keys=True))
    if should_fail(shown, args.fail_on):
        print(f"workflow hygiene failed (--fail-on {args.fail_on})", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
