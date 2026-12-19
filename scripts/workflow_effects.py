#!/usr/bin/env python3
"""What a workflow *produces*, independent of how it is written.

Two workflows can be written completely differently (a release action, `gh release create`, a raw
`curl` to the Releases API) and still produce the same sort of output. This module maps every way
of doing something onto a canonical, hierarchical **effect** (`build.apk.release`, `release.publish`,
`deploy.pages`), and coarsens effects into **output kinds** (`build.apk`, `release`, `deploy.pages`)
so workflows can be compared by the sort of output they make, not by exact steps.

Two sources feed it, both producing the same (tool, args) invocations:

* static  - parse `run:` scripts and `uses:` actions (always available);
* trace   - actually run each script against recording shims in a throwaway sandbox and observe
            what it invoked. This sees through loops, variables and indirection the static parser
            cannot read. Opt-in, and scripts that look unsafe are refused (never run).
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Iterable

Invocation = tuple[str, list[str]]

# --- shell parsing (shared with the hygiene audit) -----------------------------------------------

_HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
SPLIT = re.compile(r"\s*(?:&&|\|\||;|\|)\s*")
CONTROL_WORDS = {"if", "then", "else", "elif", "do", "while", "until", "!", "time"}


def code_lines(script: str) -> list[str]:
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
        for ch in ("'", '"'):
            if len(re.findall(r"(?<!\\)" + ch, line)) % 2 == 1:
                quote = ch
        if line and not line.startswith("#"):
            out.append(line)
    return out


def static_invocations(script: str) -> list[Invocation]:
    """(tool, args) for every simple command, best effort. Variables stay unexpanded."""
    out: list[Invocation] = []
    for line in code_lines(script):
        for part in SPLIT.split(line):
            words = part.strip().split()
            while words and (re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=\S*", words[0]) or words[0] in CONTROL_WORDS):
                words.pop(0)
            if not words:
                continue
            head = words[0].lstrip("({").strip()
            if head:
                out.append((head.rsplit("/", 1)[-1], [w.strip("\"'") for w in words[1:]]))
    return out


# --- effect catalog ---------------------------------------------------------------------------------

ACTION_EFFECTS: dict[str, set[str]] = {
    "softprops/action-gh-release": {"release.publish"},
    "ncipollo/release-action": {"release.publish"},
    "actions/create-release": {"release.publish"},
    "actions/upload-pages-artifact": {"deploy.pages"},
    "actions/deploy-pages": {"deploy.pages"},
    "peaceiris/actions-gh-pages": {"deploy.pages"},
    "jamesives/github-pages-deploy-action": {"deploy.pages"},
    "r0adkll/upload-google-play": {"publish.play"},
    "pypa/gh-action-pypi-publish": {"publish.pypi"},
    "docker/build-push-action": {"publish.docker"},
    "cloudflare/wrangler-action": {"deploy.cloudflare"},
    "firebaseextended/action-hosting-deploy": {"deploy.firebase"},
    "github/codeql-action/analyze": {"scan.codeql"},
    "actions/dependency-review-action": {"scan.dependencies"},
    "peter-evans/create-pull-request": {"pr.create"},
    "actions/create-github-app-token": {"auth.github-app"},
    "gradle/actions/wrapper-validation": {"verify.gradle-wrapper"},
}

# (method-insensitive regex on the route/URL, effect) for mutating GitHub/Google/registry calls.
ROUTE_EFFECTS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"uploads\.github\.com|(?:^|/)repos/\S+?/releases"), "release.publish"),
    (re.compile(r"/statuses/"), "report.status"),
    (re.compile(r"/check-runs"), "report.check"),
    (re.compile(r"/dispatches|/actions/workflows/[^/\s]+/dispatches"), "workflow.dispatch"),
    (re.compile(r"(?:^|/)repos/\S+?/pulls"), "pr.create"),
    (re.compile(r"/issues/\d+/comments|/issues/\$\{?\w+\}?/comments"), "report.comment"),
    (re.compile(r"androidpublisher\.googleapis\.com"), "publish.play"),
    (re.compile(r"registry\.npmjs\.org"), "publish.npm"),
    (re.compile(r"(?:^|/)repos/\S+?/pages"), "deploy.pages"),
    (re.compile(r"/git/refs|/git/tags"), "git.tag"),
    (re.compile(r"/contents/"), "git.commit"),
]
MUTATING = {"POST", "PUT", "PATCH", "DELETE"}
_GRADLE = [
    (re.compile(r"^(:?[\w-]+:)?assemble\w*Release$"), "build.apk.release"),
    (re.compile(r"^(:?[\w-]+:)?assemble\w*Debug$"), "build.apk.debug"),
    (re.compile(r"^(:?[\w-]+:)?(bundle\w*Release|bundle)$"), "build.aab.release"),
    (re.compile(r"^(:?[\w-]+:)?package\w*(Deb|Dmg|Msi|Exe|DistributionForCurrentOS)\w*$"), "build.desktop.installer"),
    (re.compile(r"^(:?[\w-]+:)?\w*wasmJs\w*Distribution$|^(:?[\w-]+:)?\w*jsBrowserDistribution$"), "build.web.site"),
    (re.compile(r"^(:?[\w-]+:)?(test\w*|connected\w*|check)$"), "verify.test"),
    (re.compile(r"^(:?[\w-]+:)?lint\w*$"), "verify.lint"),
    (re.compile(r"^(:?[\w-]+:)?(publish\w*|upload\w*)$"), "publish.maven"),
    (re.compile(r"^(:?[\w-]+:)?build$"), "build.all"),
]


def route_effect(method: str, text: str) -> set[str]:
    if method.upper() not in MUTATING:
        return set()
    for pattern, effect in ROUTE_EFFECTS:
        if pattern.search(text):
            return {effect}
    host = re.search(r"https?://([^/\s]+)", text)
    return {f"api.write.{host.group(1)}" if host else "api.write"}


def effects_from_invocation(tool: str, args: list[str]) -> set[str]:
    """Canonical effects of one command, however it was spelled."""
    tool = tool.lower()
    pos = [a for a in args if not a.startswith("-")]
    flags = " ".join(a for a in args if a.startswith("-"))
    sub = pos[0] if pos else ""
    if tool == "gh":
        if sub == "release":
            return {"release.publish"}
        if sub == "pr":
            return {"pr.create"} if "create" in pos else set()
        if sub == "workflow" and "run" in pos:
            return {"workflow.dispatch"}
        if sub == "api":
            m = re.search(r"(?:-X|--method)[ =]?(\w+)", " ".join(args))
            method = m.group(1) if m else ("POST" if re.search(r"(^| )(-f|-F|--field|--raw-field|--input)\b", " ".join(args)) else "GET")
            route = next((a for a in args if re.match(r"^(/?repos/|/?orgs/|/?user\b|/?search/|https?://)", a)), "")
            return route_effect(method, route)
        return set()
    if tool == "curl":
        method = "GET"
        m = re.search(r"(?:-X|--request)[ =]?(\w+)", " ".join(args))
        if m:
            method = m.group(1)
        elif re.search(r"(^| )(-d|--data\S*|-F|--form|-T|--upload-file)\b", " ".join(args)):
            method = "POST"
        url = next((a for a in args if a.startswith("http")), "")
        return route_effect(method, url)
    if tool == "git":
        return {f"git.{sub}"} if sub in ("tag", "commit", "push", "merge") else set()
    if tool in ("gradlew", "gradle"):
        out: set[str] = set()
        for task in pos:
            for pattern, effect in _GRADLE:
                if pattern.match(task):
                    out.add(effect)
                    break
        return out
    if tool in ("npm", "pnpm", "yarn"):
        if sub == "publish":
            return {"publish.npm"}
        if sub == "run" and len(pos) > 1 and "build" in pos[1] or sub == "build":
            return {"build.web.site"}
        return set()
    if tool == "twine":
        return {"publish.pypi"}
    if tool == "docker":
        return {"publish.docker"} if sub == "push" else ({"build.container"} if sub == "build" else set())
    if tool == "cargo":
        return {"publish.crates"} if sub == "publish" else ({"build.rust"} if sub == "build" else set())
    if tool == "mvn":
        return {"publish.maven"} if sub == "deploy" else set()
    if tool == "wrangler":
        return {"deploy.cloudflare"}
    if tool == "firebase":
        return {"deploy.firebase"}
    if tool in ("rsync", "scp", "sftp"):
        return {"deploy.ssh"}
    if tool in ("kubectl", "helm"):
        return {"deploy.kubernetes"}
    if tool == "aws":
        return {"deploy.s3"} if sub == "s3" else set()
    if tool == "fastlane":
        return {"publish.play"} if "supply" in pos else set()
    if tool == "keytool":
        return {"sign.keystore"}
    if tool in ("jarsigner", "apksigner", "zipalign"):
        return {"sign.android"}
    if tool == "jpackage":
        return {"build.desktop.installer"}
    return set()


def static_effects(doc: Any) -> set[str]:
    out: set[str] = set()
    jobs = doc.get("jobs") if isinstance(doc, dict) else None
    if not isinstance(jobs, dict):
        return out
    for job in jobs.values():
        if not isinstance(job, dict):
            continue
        for step in job.get("steps") or []:
            if not isinstance(step, dict):
                continue
            use = step.get("uses")
            if isinstance(use, str):
                action = use.split("@", 1)[0].lower()
                out |= ACTION_EFFECTS.get(action, set())
                out |= next((e for a, e in ACTION_EFFECTS.items() if action.startswith(a + "/")), set())
            run = step.get("run")
            if isinstance(run, str):
                for tool, args in static_invocations(run):
                    out |= effects_from_invocation(tool, args)
    return out


def output_kinds(effects: Iterable[str], depth: int = 2) -> set[str]:
    """Coarsen effects to the sort of output they make: build.apk.release -> build.apk (depth 2)."""
    return {".".join(e.split(".")[:depth]) for e in effects}


# --- trace mode: run it, watch what it does -------------------------------------------------------------

SHIMMED = (
    "gh git curl wget gradlew gradle npm pnpm yarn npx docker cargo twine mvn wrangler firebase rsync scp sftp ssh kubectl helm aws gcloud "
    "fastlane keytool jarsigner apksigner zipalign openssl jpackage pip pip3 uv python python3 node make go java sdkmanager adb flutter dart "
    "rustup bundle"
).split()
UNSAFE = re.compile(
    r"(?m)"
    # any absolute path other than /dev/null (a script can only touch the sandbox: relative paths and $VARS), nested shells, eval/exec,
    # privilege escalation, raw sockets, destructive tools, fork bombs, and re-pointing PATH away from the shims
    r"(?<![\w$.\-:/})])/(?!dev/null\b)[\w.~*-]|\s/(?=\s|$)"
    r"|(^|[\s;&|(])(eval|exec|sudo|su|nc|ncat|dd|mkfs|shutdown|reboot|kill|killall|chroot|nohup)\b"
    r"|(ba)?sh\s+-c\b|python3?\s+-[cm]\b|:\(\)\s*\{|\bexport\s+PATH=|\bsource\s+\S"
)
_SHIM = '#!/bin/sh\n{ printf \'%s\' "$(basename "$0")"; for a in "$@"; do printf \'\\037%s\' "$a"; done; printf \'\\036\'; } >> "$TRACE_FILE"\ncase "$(basename "$0")" in gh) [ "$1" = api ] && echo "{}";; esac\nexit 0\n'


def is_safe_to_trace(script: str) -> bool:
    """Conservative: refuse anything that could escape the shims (absolute paths, eval, nested shells, ...)."""
    if UNSAFE.search(script) or len(script) > 20000:
        return False
    return subprocess.run(["bash", "-n"], input=script, text=True, capture_output=True).returncode == 0


def trace_invocations(script: str, timeout: int = 10) -> list[Invocation] | None:
    """Run `script` under recording shims and return what it invoked, or None if it was refused/failed to run.

    Isolation: throwaway cwd, PATH = shims + system utilities, every network/deploy tool replaced by a shim
    that only appends to a trace file, no network namespace when `unshare` allows it, CPU and time limits.
    Refused scripts are never executed.
    """
    if not is_safe_to_trace(script):
        return None
    with tempfile.TemporaryDirectory(prefix="wf-trace-") as tmp:
        root = Path(tmp)
        shims = root / "shims"
        shims.mkdir()
        for name in SHIMMED:
            f = shims / name
            f.write_text(_SHIM, encoding="utf-8")
            f.chmod(0o755)
        work = root / "work"
        work.mkdir()
        shutil.copy(shims / "gh", work / "gradlew")  # `./gradlew` resolves relative to the checkout
        (work / "gradlew").chmod(0o755)
        trace = root / "trace"
        trace.touch()
        env = {
            "PATH": f"{shims}:/usr/bin:/bin", "HOME": str(root), "TRACE_FILE": str(trace), "CI": "true", "GITHUB_ACTIONS": "true",
            "GITHUB_OUTPUT": str(root / "out"), "GITHUB_ENV": str(root / "env"), "GITHUB_PATH": str(root / "path"), "GITHUB_STEP_SUMMARY": str(root / "sum"),
            "GITHUB_REPOSITORY": "o/r", "GITHUB_SHA": "0" * 40, "GITHUB_REF": "refs/heads/main", "GITHUB_REF_NAME": "main", "GITHUB_WORKSPACE": str(work),
            "RUNNER_TEMP": str(root), "GH_TOKEN": "trace", "GITHUB_TOKEN": "trace",
        }
        cmd = ["bash", "-e", "-c", f"ulimit -t {timeout}; {script}"]
        if shutil.which("unshare") and subprocess.run(["unshare", "-rn", "true"], capture_output=True).returncode == 0:
            cmd = ["unshare", "-rn", *cmd]
        try:
            subprocess.run(cmd, cwd=work, env=env, capture_output=True, text=True, timeout=timeout)  # a non-zero exit still leaves a useful trace
        except subprocess.TimeoutExpired:
            pass
        records = [r for r in trace.read_text(encoding="utf-8", errors="replace").split("\x1e") if r]
    out: list[Invocation] = []
    for r in records:
        tool, *args = r.split("\x1f")
        out.append((tool, args))
    return out


def trace_effects(script: str) -> set[str] | None:
    inv = trace_invocations(script)
    if inv is None:
        return None
    effects: set[str] = set()
    for tool, args in inv:
        effects |= effects_from_invocation(tool, args)
    return effects


def effects_of(doc: Any, trace: bool = False) -> set[str]:
    """Static effects, plus (trace=True) what each safe `run:` script actually does when executed."""
    out = static_effects(doc)
    if trace and isinstance(doc, dict) and isinstance(doc.get("jobs"), dict):
        for job in doc["jobs"].values():
            for step in (job.get("steps") or []) if isinstance(job, dict) else []:
                if isinstance(step, dict) and isinstance(step.get("run"), str):
                    out |= trace_effects(step["run"]) or set()
    return out
