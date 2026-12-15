#!/usr/bin/env python3
"""Regression tests for the reusable APK smoke test and its use in android-github-release.yml.

`android-apk-smoke-test.yml` downloads a published release APK, compares it with the expected hash,
verifies its signature, then installs and launches it on an emulator. It is reusable by any release
workflow. In android-github-release it must stay opt-in (profile key `smoke_test`), run only after a
successful release, and fail the run's target status. Every third-party action must be pinned to a
commit SHA.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from ruamel.yaml import YAML

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from semantic_catalog import PURPOSE_PROFILES  # noqa: E402

REUSABLE = ".github/workflows/android-apk-smoke-test.yml"
yaml = YAML(typ="safe")
reusable = yaml.load((ROOT / REUSABLE).read_text(encoding="utf-8"))
release = yaml.load((ROOT / ".github/workflows/android-github-release.yml").read_text(encoding="utf-8"))

# --- the reusable workflow ---------------------------------------------------------------------
text = (ROOT / REUSABLE).read_text(encoding="utf-8")
assert text.startswith("# workflow-policy: generalized-v1\n"), "must follow the generalized workflow policy"
assert "# workflow-purpose:" in text
assert "secrets." not in text, "a published release is public; the smoke test needs no secret"

triggers = reusable.get(True) or reusable.get("on")
assert set(triggers) == {"workflow_call", "workflow_dispatch"}, "reusable and runnable by hand"
call_inputs = triggers["workflow_call"]["inputs"]
for required in ("target_repository", "release_asset"):
    assert call_inputs[required]["required"] is True, f"{required} must be required"
for optional in ("release_tag", "expected_sha256", "api_level", "arch", "target", "settle_seconds"):
    assert call_inputs[optional]["required"] is False, f"{optional} must be optional"
assert triggers["workflow_dispatch"]["inputs"]["target_repository"]["required"] is True
assert set(triggers["workflow_call"]["outputs"]) == {"package", "release_tag"}
assert reusable["permissions"] == {"contents": "read"}

smoke = reusable["jobs"]["smoke"]
steps = {s.get("name"): s for s in smoke["steps"]}
order = [s.get("name") for s in smoke["steps"]]
for name in (
    "Validate inputs",
    "Download the published release APK",
    "Verify the published APK signature",
    "Enable KVM for the emulator",
    "Write the launch script",
    "Install and launch on an emulator",
    "Upload emulator log",
):
    assert name in steps, f"missing smoke step: {name}"
assert order.index("Validate inputs") < order.index("Download the published release APK") \
    < order.index("Verify the published APK signature") < order.index("Install and launch on an emulator"), \
    "validate, download, verify, then install"

download = steps["Download the published release APK"]["run"]
assert "EXPECTED_SHA256" in download and "differs from the expected APK" in download, "downloaded bytes must match"
assert "gh release download" in download
verify = steps["Verify the published APK signature"]["run"]
assert "apksigner" in verify and " verify " in verify, "apksigner verify is required"
assert "aapt2" in verify and "dump packagename" in verify, "the package name comes from the APK itself"

for step in smoke["steps"]:
    uses = step.get("uses")
    if uses:
        assert re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", uses), f"{uses} must be pinned to a commit SHA"
emulator = steps["Install and launch on an emulator"]
assert emulator["uses"].startswith("ReactiveCircus/android-emulator-runner@")
assert emulator["with"]["script"] == "bash smoke/launch.sh"
assert emulator["with"]["api-level"] == "${{ inputs.api_level }}", "emulator settings come from the caller"

# Inputs reach the shell only through env, never interpolated into a script body.
for step in smoke["steps"]:
    assert "${{ inputs." not in str(step.get("run") or ""), f"{step.get('name')}: expression inside a run script"

validate = steps["Validate inputs"]["run"]
with tempfile.TemporaryDirectory() as tmp:
    harness = Path(tmp) / "validate.sh"
    harness.write_text(validate + "\n", encoding="utf-8")

    def validates(**env: str) -> bool:
        base = {"TARGET_REPOSITORY": "owner/app", "RELEASE_ASSET": "App-1.2.3.4-release.apk",
                "EXPECTED_SHA256": "", "SETTLE_SECONDS": "15", "PATH": "/usr/bin:/bin"}
        base.update(env)
        return subprocess.run(["bash", str(harness)], env=base, capture_output=True).returncode == 0

    assert validates()
    assert validates(EXPECTED_SHA256="a" * 64)
    assert not validates(TARGET_REPOSITORY="owner/app;rm -rf /")
    assert not validates(TARGET_REPOSITORY="no-owner")
    assert not validates(RELEASE_ASSET="../evil.apk")
    assert not validates(RELEASE_ASSET="notanapk.zip")
    assert not validates(EXPECTED_SHA256="ABC")
    assert not validates(SETTLE_SECONDS="0")
    assert not validates(SETTLE_SECONDS="301")

heredoc = re.search(r"<<'SMOKE'\n(.*?)\n\s*SMOKE\n?", steps["Write the launch script"]["run"], re.S)
assert heredoc, "launch script heredoc missing"
script = "\n".join(line.strip() for line in heredoc.group(1).splitlines())
for needle in ("adb install", "monkey -p", "pidof", "logcat -d -b crash", "SETTLE_SECONDS"):
    assert needle in script, f"launch script must use {needle}"
with tempfile.TemporaryDirectory() as tmp:
    launch = Path(tmp) / "launch.sh"
    launch.write_text(script + "\n", encoding="utf-8")
    assert subprocess.run(["bash", "-n", str(launch)]).returncode == 0, "launch script must parse"

if shutil.which("jq"):
    lookup = re.search(r"jq -r --arg asset \"\$RELEASE_ASSET\" '([^']+)'", download)
    assert lookup, "release lookup filter missing"
    releases = json.dumps([
        {"tag_name": "1.2.4", "assets": [{"name": "App-1.2.4.5-release.apk"}]},
        {"tag_name": "1.2.3", "assets": [{"name": "App-1.2.3.4-release.apk"}, {"name": "notes.txt"}]},
        {"tag_name": "1.2.2", "assets": []},
        {"tag_name": "draft-no-assets"},
    ])
    for asset, expected in (("App-1.2.3.4-release.apk", "1.2.3"), ("App-1.2.4.5-release.apk", "1.2.4"), ("missing.apk", "")):
        found = subprocess.run(
            ["jq", "-r", "--arg", "asset", asset, lookup.group(1)], input=releases, text=True, capture_output=True, check=True
        ).stdout.strip()
        assert found == expected, f"{asset}: expected {expected!r}, found {found!r}"

# --- its use in android-github-release ---------------------------------------------------------
jobs = release["jobs"]
call = jobs["release_smoke_test"]
assert call["uses"] == "./" + REUSABLE, "android-github-release must call the reusable workflow"
assert call["needs"] == "build_and_release", "smoke test must wait for the release job"
assert "needs.build_and_release.result == 'success'" in call["if"], "run only after a successful release"
assert "purpose_profile_json).smoke_test == true" in call["if"], "opt-in through the purpose profile"
assert call["permissions"] == {"contents": "read"}
assert set(call["with"]) >= {"target_repository", "release_asset", "expected_sha256"}
assert "release_smoke_test" in jobs["central_check_finish"]["needs"], "a failed smoke test must fail the target status"

outputs = jobs["build_and_release"]["outputs"]
assert {"asset", "version", "sha256"} <= set(outputs), "the release job must hand the asset, version and built hash on"
staged = [s for s in jobs["build_and_release"]["steps"] if s.get("id") == "staged"]
assert len(staged) == 1 and "sha256sum" in staged[0]["run"] and "basename" in staged[0]["run"], \
    "the built APK's hash and file name must be recorded"

# --- opt-in scope ------------------------------------------------------------------------------
enabled = {key[:12] for key, profile in PURPOSE_PROFILES.items() if profile.get("smoke_test")}
assert enabled == {"28da03bee809"}, f"only one repository opts in today, found {sorted(enabled)}"

print("android release smoke test contract ok")
