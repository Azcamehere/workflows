#!/usr/bin/env python3
from __future__ import annotations

from sync_repository import sync_repository


class PrivateRepositoryGitHub:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def repo(self, repository: str) -> dict:
        self.calls.append(("repo", repository))
        return {
            "id": 999999999,
            "full_name": repository,
            "default_branch": "main",
            "private": True,
        }

    def __getattr__(self, name: str):
        raise AssertionError(
            f"private repository exclusion failed before unexpected GitHub call: {name}"
        )


gh = PrivateRepositoryGitHub()
repository = "HereLiesAz/private-fixture"

try:
    sync_repository(gh, repository, worker_url="", dry_run=True)
except RuntimeError as exc:
    message = str(exc)
    assert "private repositories are excluded from central sync" in message, message
else:
    raise AssertionError("private repository was accepted by central sync")

assert gh.calls == [("repo", repository)], gh.calls
print("private repository exclusion regression test passed")

# Exercise the actual registration loop: an inaccessible repo fails the aggregate run, but
# a later eligible repo is still synced. Dry-run must not request an OIDC token or register.
import json
import os
import subprocess
import tempfile
from pathlib import Path
from sync_repository_catalog import load_yaml

root = Path(__file__).resolve().parents[1]
workflow = load_yaml((root / ".github/workflows/sync-repository.yml").read_text())
registration = next(step["run"] for step in workflow["jobs"]["sync"]["steps"] if step.get("name") == "Register webhooks and sync")
with tempfile.TemporaryDirectory() as temp:
    work = Path(temp)
    binary = work / "bin"
    binary.mkdir()
    (binary / "gh").write_text("""#!/bin/bash
if [[ "$2" == repos/HereLiesAz/missing ]]; then
  echo 'gh: Not Found (HTTP 404)' >&2
  exit 1
fi
echo 1234
""")
    (binary / "curl").write_text("#!/bin/bash\necho unexpected-network >&2\nexit 91\n")
    (binary / "python").write_text('#!/bin/bash\nprintf "%s\\n" "$*" >> "$TRACE"\n')
    for stub in binary.iterdir():
        stub.chmod(0o755)
    env = dict(os.environ, PATH=str(binary) + ":" + os.environ["PATH"],
               TARGETS=json.dumps(["HereLiesAz/missing", "HereLiesAz/available"]),
               DRY_RUN="true", INPUT_REPOSITORY="", WORKER_URL="https://example.invalid",
               RUNNER_TEMP=temp, GITHUB_STEP_SUMMARY=str(work / "summary"), TRACE=str(work / "trace"))
    proc = subprocess.run(["bash", "-c", registration], cwd=work, env=env, capture_output=True, text=True)
    assert proc.returncode == 1, proc.stdout + proc.stderr
    summary = (work / "summary").read_text()
    assert "missing: repository unavailable" in summary and "✅ HereLiesAz/available" in summary, summary
    trace = (work / "trace").read_text()
    assert "available" in trace and "missing" not in trace, trace
    assert "unexpected-network" not in proc.stderr, proc.stderr
print("registration failure isolation regression test passed")
