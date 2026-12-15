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
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable

from ruamel.yaml import YAML

ROOT = Path(__file__).resolve().parents[1]
TRACKER_MARKER = "# central-run-tracker: HereLiesAz/workflows"
LEGACY_NAME_PATTERNS = (
    re.compile(r"^\.github/workflows/jules-[^/]*\.ya?ml$"),
    re.compile(r"^\.github/workflows/android-release-(apk|aab)\.ya?ml$"),
)
DISABLED_API_STATES = {"disabled_manually", "disabled_inactivity", "disabled_fork"}
Finding = dict[str, Any]


def finding(category: str, severity: str, path: str, detail: str, action: str, *, repository: str = "", integrity: bool = False) -> Finding:
    return {"category": category, "severity": severity, "repository": repository, "path": path,
            "detail": detail, "action": action, "integrity": integrity}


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


def _command_tokens(script: str) -> set[str]:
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
            if not re.fullmatch(r"[a-z0-9][a-z0-9._+-]*", name) or name in PLUMBING_COMMANDS:
                continue  # not an executable name (heredoc leftovers, shell syntax, VARS) or plumbing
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


def function_set(doc: Any) -> set[str]:
    """The substantive functions a parsed workflow performs."""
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
                out |= _command_tokens(step["run"])
    return out


def central_function_sets(workflow_dir: Path) -> dict[str, set[str]]:
    sets: dict[str, set[str]] = {}
    for wf in sorted(workflow_dir.glob("*.y*ml")):
        text = wf.read_text(encoding="utf-8")
        fns = function_set(_load(text))
        if fns:
            sets[f".github/workflows/{wf.name}"] = fns
    return sets


def classify_overlap(local: set[str], centrals: dict[str, set[str]]) -> tuple[str, str, set[str]] | None:
    """Compare one local workflow's functions with every central workflow.

    * ``covered``: the central workflow performs every function the local one does (the local one may
      use only part of it, or all of it). Tightest fit wins.
    * ``extends``: the local workflow performs every function of the central one *plus extras*.
      Largest central subset wins; its missing functions are returned.
    Returns (kind, central_path, extras) or None. Covered beats extends: central already does the job.
    """
    if not local:
        return None
    covering = sorted(((len(fns), path) for path, fns in centrals.items() if local <= fns))
    if covering:
        return "covered", covering[0][1], set()
    inside = sorted(((-len(fns), path) for path, fns in centrals.items() if len(fns) >= MIN_EXTENDS and fns < local))
    if inside:
        path = inside[0][1]
        return "extends", path, local - centrals[path]
    return None


def overlap_finding(path: str, local: set[str], centrals: dict[str, set[str]], repository: str = "") -> Finding | None:
    hit = classify_overlap(local, centrals)
    if not hit:
        return None
    kind, central, extras = hit
    if kind == "covered":
        full = local == centrals[central]
        return finding("duplicate", "warn", path,
                       f"functionally duplicates {central}: it " + ("does exactly what it does" if full else f"uses only part of it ({len(local)} of its {len(centrals[central])} functions)"),
                       f"Delete this workflow and request {Path(central).stem} in .github/workflow-request.yml.", repository=repository)
    shown = ", ".join(sorted(extras)[:6]) + (" …" if len(extras) > 6 else "")
    return finding("duplicate", "warn", path,
                   f"does everything {central} does, plus {len(extras)} extra function(s): {shown}",
                   f"Add the extras to {central} (generalised, behind a profile), then delete this workflow.", repository=repository)


# --- registry -------------------------------------------------------------------------------

def audit_manifest(manifest: dict[str, Any], repo_dir: Path, root: Path = ROOT, global_refs: set[str] | None = None,
                   centrals: dict[str, set[str]] | None = None) -> list[Finding]:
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
            hit = overlap_finding(path, function_set(_load((root / source).read_text(encoding="utf-8"))), centrals, repo)
            if hit:
                out.append(hit)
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
                "Keep one binding; fold the others into its trigger contract or profile.", repository=repo))
    for digest, paths in sorted(by_hash.items()):
        if len(paths) > 1:
            out.append(finding("duplicate", "warn", ", ".join(paths), f"identical source (sha256 {digest[:12]})", "Remove all but one.", repository=repo))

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


def audit_registry(registry: Path, root: Path = ROOT, repository_id: str | None = None, centrals: dict[str, set[str]] | None = None) -> list[Finding]:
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
        out.extend(audit_manifest(manifest, manifest_path.parent, root, global_refs, centrals))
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

def audit_files(files: dict[str, str], repository: str = "", centrals: dict[str, set[str]] | None = None) -> list[Finding]:
    """`files` maps repo-relative path -> text. Trackers are skipped for duplicate analysis."""
    out: list[Finding] = []
    sig: dict[str, list[str]] = defaultdict(list)
    names: dict[str, list[str]] = defaultdict(list)
    raw: dict[str, list[str]] = defaultdict(list)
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
        if centrals:
            hit = overlap_finding(path, function_set(doc), centrals, repository)
            if hit:
                out.append(hit)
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
                out.append(finding("duplicate", "warn", ", ".join(paths), f"functionally duplicate ({why})", "Keep one.", repository=repository))
    for name, paths in names.items():
        if len(paths) > 1 and tuple(paths) not in seen:
            out.append(finding("duplicate", "info", ", ".join(paths), f"share the display name {name!r}", "Rename or merge.", repository=repository))
    return out


def audit_central_purposes(workflow_dir: Path) -> list[Finding]:
    """Two central workflows declaring the same `# workflow-purpose:` are probable duplicates."""
    by_purpose: dict[str, list[str]] = defaultdict(list)
    for wf in sorted(workflow_dir.glob("*.y*ml")):
        m = re.search(r"(?m)^# workflow-purpose:\s*(\S.*)$", wf.read_text(encoding="utf-8"))
        if m:
            by_purpose[re.sub(r"\s+", " ", m.group(1)).strip().lower()].append(f".github/workflows/{wf.name}")
    return [finding("duplicate", "warn", ", ".join(paths), f"same declared purpose: {purpose[:80]}", "Merge into one generalized workflow.")
            for purpose, paths in sorted(by_purpose.items()) if len(paths) > 1]


# --- output ---------------------------------------------------------------------------------

def render_markdown(findings: Iterable[Finding]) -> str:
    items = list(findings)
    if not items:
        return "# Workflow hygiene\n\nNo legacy, disabled, deleted or duplicate workflows found.\n"
    lines = ["# Workflow hygiene", "", f"{len(items)} finding(s).", ""]
    for cat in ("deleted", "disabled", "legacy", "duplicate"):
        group = [f for f in items if f["category"] == cat]
        if not group:
            continue
        lines += [f"## {cat.capitalize()} ({len(group)})", "", "| Severity | Repository | Workflow | Detail | Action |", "| --- | --- | --- | --- | --- |"]
        for f in group:
            cells = [f["severity"], f["repository"] or "-", f"`{f['path']}`", f["detail"], f["action"]]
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
    ap.add_argument("--central", action="store_true", help="also audit this repository's own workflows for duplicate purposes")
    ap.add_argument("--json-out", type=Path)
    ap.add_argument("--md-out", type=Path)
    ap.add_argument("--fail-on", choices=("none", "integrity", "any"), default="none")
    args = ap.parse_args(argv)

    centrals = central_function_sets(args.central_workflows)
    findings = audit_registry(args.registry, ROOT, args.repository_id, centrals)
    if args.target_dir:
        wf_dir = args.target_dir / ".github" / "workflows"
        files = {p.relative_to(args.target_dir).as_posix(): p.read_text(encoding="utf-8", errors="replace") for p in sorted(wf_dir.glob("*.y*ml"))} if wf_dir.is_dir() else {}
        findings += audit_files(files, args.repository, centrals)
    if args.workflows_json:
        findings += audit_api_workflows(json.loads(args.workflows_json.read_text(encoding="utf-8")), args.repository)
    if args.central:
        findings += audit_central_purposes(ROOT / ".github" / "workflows")

    report = render_markdown(findings)
    if args.json_out:
        args.json_out.write_text(json.dumps({"findings": findings}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if args.md_out:
        args.md_out.write_text(report, encoding="utf-8")
    counts = {c: sum(1 for f in findings if f["category"] == c) for c in ("legacy", "disabled", "deleted", "duplicate")}
    print(json.dumps({"total": len(findings), **counts, "integrity": sum(1 for f in findings if f["integrity"])}, sort_keys=True))
    if should_fail(findings, args.fail_on):
        print(f"workflow hygiene failed (--fail-on {args.fail_on})", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
