#!/usr/bin/env python3
"""Pin the hardened properties of the registered workflow sources (GLEE slice 7b, D4-D13).

The registry copy under registry/<repository-id>/ is the canonical original source; the central
executor is compiled from it by the synchronizer. These checks fail if a hardening is reverted, and
if a registered source and its manifest hash drift apart (an edited source with a stale hash would
break the catalog's reviewed-source bindings).
"""
from __future__ import annotations

import glob
import hashlib
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

PINNED_RELEASE_ACTION = "softprops/action-gh-release@efb35369e0ad2afab669f228072c1b0d510eae64"
OLLAMA_SHA256 = "41fb93ff8be35e4d2d22bafd1c42b487efb15b766076d976766bd1ee4db3f8e2"


def read(relative: str) -> str:
    with open(ROOT / relative, encoding="utf-8", newline="") as handle:
        return handle.read()


def registry_glob(pattern: str) -> list[str]:
    return sorted(str(Path(p).relative_to(ROOT)) for p in glob.glob(str(ROOT / "registry" / "*" / pattern)))


class SignAzpSources(unittest.TestCase):
    """D4 and D5: signing fails closed, and runs a pinned package without install scripts."""

    def test_every_sign_source_is_hardened(self):
        paths = registry_glob("sign-azp-*.source.yml")
        self.assertGreater(len(paths), 100)
        for path in paths:
            text = read(path)
            self.assertIn('[ -z "$AZP_PRIVATE_KEY" ]', text, path)
            self.assertNotRegex(text, r'AZP_PRIVATE_KEY not set[^\n]*exit 0', path)
            self.assertRegex(text, r'AZP_PRIVATE_KEY[^\n]*; exit 1; fi', path)
            self.assertIn("npm install --no-audit --no-fund --ignore-scripts @azphalt/azp@0.7.0", text, path)
            self.assertNotRegex(text, r"npm install[^\n]*@azphalt/azp(?!@0\.7\.0)", path)
            for line in text.splitlines():
                if "gh release upload" in line:
                    self.assertNotIn("|| true", line, path)


class CentralSignAzpWorkflow(unittest.TestCase):
    """D4 and D5 on the compiled purpose-level workflow, which must match its registered sources."""

    path = ".github/workflows/azp-sign-release.yml"

    def setUp(self):
        from ruamel.yaml import YAML

        doc = YAML(typ="safe").load(read(self.path))
        self.job = doc["jobs"]["sign"]
        self.step = next(s for s in self.job["steps"] if s.get("name") == "Sign released .azp assets")
        self.run = self.step["run"]

    def test_shared_azphalt_signing_identity(self):
        self.assertEqual(self.job["environment"], "azphalt")
        self.assertEqual(self.step["env"]["AZPHALT_PACKAGE_SIGNING_KEY"],
                         "${{ secrets.AZPHALT_PACKAGE_SIGNING_KEY }}")

    def test_missing_signing_key_fails(self):
        self.assertIn('[ -z "$AZPHALT_PACKAGE_SIGNING_KEY" ]', self.run)
        self.assertNotIn("not set - skipping", self.run)
        self.assertRegex(self.run, r'AZPHALT_PACKAGE_SIGNING_KEY[^\n]*; exit 1; fi')

    def test_package_is_pinned_without_install_scripts(self):
        self.assertIn("npm install --no-audit --no-fund --ignore-scripts @azphalt/azp@0.7.0", self.run)
        self.assertNotRegex(self.run, r"npm install[^\n]*@azphalt/azp(?!@0\.7\.0)")

    def test_upload_failure_is_not_masked(self):
        uploads = [line for line in self.run.splitlines() if "gh release upload" in line]
        self.assertEqual(len(uploads), 1)
        self.assertNotIn("|| true", uploads[0])

    def test_matches_registered_source_sign_step(self):
        source = read("registry/1302008960/sign-azp-fcd21605.source.yml")
        for needle in ("npm install --no-audit --no-fund --ignore-scripts @azphalt/azp@0.7.0",
                       "refusing to leave .azp assets unsigned"):
            self.assertIn(needle, source)
            self.assertIn(needle, self.run)


class LiveRuntimeVerification(unittest.TestCase):
    """D7: the Ollama install is a pinned, checksum-verified tarball, never curl | sh."""

    text = read("registry/1031039591/live-runtime-verification-914e86e3.source.yml")

    def test_no_piped_installer(self):
        self.assertNotRegex(self.text, r"curl[^\n]*\|\s*(?:sudo\s+)?(?:ba)?sh")
        self.assertNotIn("ollama.com/install.sh", self.text)

    def test_tarball_is_pinned_and_verified_before_extraction(self):
        self.assertIn("ollama_version=v0.13.5", self.text)
        self.assertIn(f"ollama_sha256={OLLAMA_SHA256}", self.text)
        self.assertIn("ollama-linux-amd64.tgz", self.text)
        self.assertLess(self.text.index("sha256sum --check --strict"), self.text.index("tar -C /usr/local -xzf"))


class CleanUnderwearAndroidCi(unittest.TestCase):
    """D8: the PR-code build job keeps no token on disk; the tag push authenticates per command."""

    path = "registry/1220715027/android-ci-3798bddf.source.yml"

    def setUp(self):
        from ruamel.yaml import YAML

        self.doc = YAML(typ="safe").load(read(self.path))
        self.job = self.doc["jobs"]["build-and-release"]

    def test_checkout_does_not_persist_a_token(self):
        checkouts = [s for s in self.job["steps"] if str(s.get("uses", "")).startswith("actions/checkout@")]
        self.assertEqual(len(checkouts), 1)
        self.assertIs(checkouts[0]["with"]["persist-credentials"], False)

    def test_tag_push_authenticates_per_command(self):
        runs = "\n".join(str(s.get("run", "")) for s in self.job["steps"])
        self.assertIn("GIT_CONFIG_COUNT=1", runs)
        self.assertIn("http.https://github.com/.extraheader", runs)
        self.assertRegex(runs, r"GIT_CONFIG_VALUE_0=[^\n]*\\\n\s+git push origin")
        self.assertNotRegex(runs, r"(?m)^\s*git config[^\n]*extraheader")

    def test_synchronizer_does_not_override_it(self):
        import repository_workflow_mode as mode

        step_checkout = {"uses": "actions/checkout@v4", "with": {"persist-credentials": False}}
        own_auth = {"run": 'GIT_CONFIG_KEY_0="http.https://github.com/.extraheader" git push origin tag'}
        job = {"steps": [dict(step_checkout, **{"with": dict(step_checkout["with"])}), own_auth]}
        mode._enable_target_git_push_credentials(job)
        self.assertIs(job["steps"][0]["with"]["persist-credentials"], False)

        plain = {"steps": [dict(step_checkout, **{"with": dict(step_checkout["with"])}), {"run": "git push origin tag"}]}
        mode._enable_target_git_push_credentials(plain)
        self.assertIs(plain["steps"][0]["with"]["persist-credentials"], True)


class PublishAdminStaging(unittest.TestCase):
    """D10: the staging diff lists only what staging changed, not what main gained since."""

    def test_diff_is_three_dot(self):
        text = read("registry/1148736516/publish_admin_staging-b67d7468.source.yml")
        self.assertIn('"origin/main...origin/admin-staging"', text)
        self.assertNotRegex(text, r'"origin/main",\s*"origin/admin-staging"')


class AzphaltRegistrySync(unittest.TestCase):
    """D11: PR-body diffs use the checked-out commit and never mask a diff failure."""

    text = read("registry/1296954472/registry-sync-9340fed1.source.yml")

    def test_diffs_use_the_checked_out_commit(self):
        self.assertNotIn("origin/${GITHUB_REF_NAME}", self.text)
        self.assertEqual(self.text.count('"${GITHUB_SHA}...$branch"'), 2)

    def test_diff_errors_are_not_masked(self):
        for line in self.text.splitlines():
            if "git diff" in line and "GITHUB_SHA" in line:
                self.assertNotIn("|| true", line)
        self.assertNotRegex(self.text, r"sed 's#\.\*/##' \|\| true")
        self.assertNotRegex(self.text, r"git diff[^\n]*\|\s*grep[^\n]*no lockfile field changes")


class ManifestHashes(unittest.TestCase):
    """An edited source must carry its new hash in the manifest and in the semantic catalog."""

    def test_manifest_hash_matches_registered_source(self):
        checked = 0
        for manifest_path in sorted((ROOT / "registry").glob("*/manifest.json")):
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            for workflow, entry in (manifest.get("workflows") or {}).items():
                source = entry.get("registry_source")
                if not source or not (ROOT / source).is_file():
                    continue
                digest = hashlib.sha256((ROOT / source).read_bytes()).hexdigest()
                self.assertEqual(digest, entry.get("source_sha256"), f"{manifest_path}:{workflow}")
                checked += 1
        self.assertGreater(checked, 1000)

    def test_sign_azp_hashes_stay_bound_to_the_curated_workflow(self):
        from semantic_catalog import SEMANTIC_WORKFLOWS, semantic_override_for_source

        rule = SEMANTIC_WORKFLOWS[".github/workflows/azp-sign-release.yml"]
        self.assertIn(rule["canonical_hash"], rule["source_hashes"])
        hashes = {hashlib.sha256((ROOT / p).read_bytes()).hexdigest()
                  for p in registry_glob("sign-azp-*.source.yml")
                  if "1305373490" not in p}  # retired azphalt-whisper source is kept only as history
        self.assertEqual(len(hashes), 2)
        for digest in hashes:
            self.assertEqual(semantic_override_for_source(digest), ".github/workflows/azp-sign-release.yml")


class RepositoryScopedManifest(unittest.TestCase):
    """The audit rejects shared-variant bindings, so the synchronizer must never store one."""

    def manifest(self):
        return {
            "repository": {"full_name": "HereLiesAz/azphalt"},
            "workflows": {
                ".github/workflows/ci.yml": {"status": "active", "binding": "shared-variant", "central_workflow": ".github/workflows/azphalt-ci.yml", "shared_variant": "abc"},
                ".github/workflows/codeql.yml": {"status": "active", "binding": "curated", "central_workflow": ".github/workflows/codeql-scan.yml"},
                ".github/workflows/old.yml": {"status": "obsolete", "binding": "shared-variant", "central_workflow": ".github/workflows/azphalt-old.yml"},
            },
        }

    def test_own_central_workflows_become_repository_bindings(self):
        import json
        import repository_workflow_mode as mode

        out = json.loads(mode.scope_manifest_text(json.dumps(self.manifest())))
        ci = out["workflows"][".github/workflows/ci.yml"]
        self.assertEqual(ci["binding"], "repository")
        self.assertNotIn("shared_variant", ci)
        self.assertEqual(out["workflows"][".github/workflows/codeql.yml"]["binding"], "curated")
        self.assertEqual(out["workflows"][".github/workflows/old.yml"]["binding"], "shared-variant")

    def test_scoped_manifest_and_non_manifests_are_left_alone(self):
        import json
        import repository_workflow_mode as mode

        done = mode.scope_manifest_text(json.dumps(self.manifest()))
        self.assertEqual(mode.scope_manifest_text(done), done)
        self.assertEqual(mode.scope_manifest_text("not json"), "not json")
        self.assertEqual(mode.scope_manifest_text("[]"), "[]")

    def test_sync_hooks_the_manifest_write(self):
        self.assertIn("scope_manifest_text(content, repository)", read("scripts/sync_repository.py"))


if __name__ == "__main__":
    unittest.main()
