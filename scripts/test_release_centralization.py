#!/usr/bin/env python3
from __future__ import annotations

import re
from pathlib import Path

from sync_repository import TRACKER_MARKER, _build_target_run_tracker, build_proxy, compile_central, load_yaml
from shared_workflow_library import semantic_family_slug

def expression(body: str) -> str:
    return '${' + '{ ' + body + ' }}'

source = '''
name: release
on:
  push:
    tags: ['v*']
  workflow_dispatch:
permissions:
  contents: write
jobs:
  release:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: '20'
      - name: Publish release
        uses: softprops/action-gh-release@v2
        with:
          files: '*.azp'
'''

compiled = compile_central(
    source,
    {'full_name': 'HereLiesAz/fixture', 'private': False},
    '.github/workflows/release.yml',
    'release',
)
doc = load_yaml(compiled)
release = doc['jobs']['release']
assert release['permissions']['contents'] == 'write', release.get('permissions')

release_step = next(
    step for step in release['steps']
    if isinstance(step, dict)
    and str(step.get('uses') or '').startswith('softprops/action-gh-release@')
)
assert release_step['with']['repository'] == expression('inputs.target_repository')
assert release_step['with']['token'] == expression('secrets.GH_TOKEN')
assert release_step['with']['tag_name'] == expression('inputs.target_ref_name')
assert any(
    isinstance(step, dict)
    and step.get('name') == 'Validate target release ref'
    for step in release['steps']
)

family = semantic_family_slug(
    'release',
    '.github/workflows/release.yml',
    compiled,
)
assert family == 'node-release', family

tracker_source = '''
name: Release AAB to Play
on:
  push:
    branches: [main]
    paths-ignore:
      - version.properties
  workflow_dispatch:
    inputs:
      publish:
        default: true
jobs:
  release:
    runs-on: ubuntu-latest
    steps:
      - run: echo centralized
'''
tracker_proxy = build_proxy(
    tracker_source,
    '.github/workflows/release-aab.yml',
    '09adb91f6846d345ebb261ae428ad9412bfbfac6fe1d1192a726b84546b46928',
    'Release AAB to Play',
)
tracker = _build_target_run_tracker(
    tracker_proxy,
    '.github/workflows/release-aab.yml',
    Path('.github/workflows/android-play-release.yml').read_text(encoding='utf-8'),
)
tracker_doc = load_yaml(tracker)
assert TRACKER_MARKER in tracker
assert tracker_doc['name'] == 'Release AAB to Play'
assert 'push' in tracker_doc['on']
assert 'workflow_dispatch' in tracker_doc['on']
assert tracker_doc['permissions'] == {}
assert 'central-dispatch' not in tracker_doc['jobs']
# One short hand-off job: never polls, never holds a runner while the central run waits.
assert list(tracker_doc['jobs']) == ['central'], list(tracker_doc['jobs'])
handoff = tracker_doc['jobs']['central']
assert handoff['timeout-minutes'] <= 2
handoff_run = handoff['steps'][0]['run']
assert 'sleep' not in handoff_run and 'gh api' not in handoff_run
assert 'curl ' not in handoff_run and 'dispatches' not in handoff_run
assert handoff['steps'][0]['env']['STATUS_CONTEXT'] == '.github/workflows/release-aab.yml', handoff['steps'][0]['env']

# The Play publisher is inline in the one central workflow; mapping resolution is the shared action it calls.
# There is no second publisher: the old google-play-publish action duplicated this workflow.
assert not Path('.github/actions/google-play-publish').exists()
play_workflow = Path('.github/workflows/android-play-release.yml').read_text(encoding='utf-8')
play_contract = "\n".join(
    Path(path).read_text(encoding='utf-8')
    for path in (
        '.github/workflows/android-play-release.yml',
        '.github/actions/resolve-android-mapping/action.yml',
        '.github/actions/resolve-android-mapping/resolve.sh',
    )
)
assert re.search(r"uses: HereLiesAz/workflows/\.github/actions/resolve-android-mapping@[0-9a-f]{40} # main", play_contract)
assert "google-play-publish" not in play_workflow
assert "Publish bundle to configured Play tracks" in play_workflow

# A job's repository-named environment can override GH_TOKEN, even when the reusable
# version-contract job successfully checks out exactly the same commit. The build job
# must use a separately minted installation token for target-repository operations.
# This fixture checks the actual YAML structure, not reconstructed shell expressions.
play_jobs = load_yaml(play_workflow)['jobs']
publish_job = play_jobs['build_and_publish']
assert publish_job['permissions']['actions'] == 'read'
publish_steps = publish_job['steps']
token_step = next(step for step in publish_steps if step.get('name') == 'Mint target repository token')
assert token_step['uses'].startswith('actions/create-github-app-token@')
assert token_step['with']['owner'] == expression('inputs.target_repository_owner')
assert token_step['with']['repositories'] == expression('inputs.target_repository_name')
assert token_step['with']['app-id'] == expression('secrets.GH_APP_ID')
assert token_step['with']['private-key'] == expression('secrets.GH_PRIVATE_KEY')
checkout = next(step for step in publish_steps if step.get('name') == 'Checkout repository')
assert publish_steps.index(token_step) < publish_steps.index(checkout)
assert checkout['with']['ref'] == expression('inputs.target_sha')
assert checkout['with']['token'] == expression('steps.target-token.outputs.token')
assert checkout['with']['persist-credentials'] is False
queue = next(step for step in publish_steps if step.get('name') == 'Wait for earlier Play publish for this repository')
assert queue['env']['GH_TOKEN'] == expression('github.token')
guard = next(step for step in publish_steps if step.get('name') == 'Guard Play publish to default branch')
assert guard['env']['GH_TOKEN'] == expression('steps.target-token.outputs.token')
bundle = next(step for step in publish_steps if step.get('name') == 'Build signed AAB')
assert bundle['env']['GH_TOKEN'] == expression('secrets.GH_TOKEN')  # GitHub Packages has different credentials

assert "HTTP_TIMEOUT_SECONDS=120" in play_contract
assert "httplib2.Http(timeout=HTTP_TIMEOUT_SECONDS)" in play_contract
assert "timeout 1800 python" in play_contract  # hard wall-clock cap on the whole publish step
# The AAB upload observably needs more than 120s against Play's upload
# endpoint (measured: a 445MB bundle timed out three times in a row at
# 120s while the same file hit GitHub's blob storage in ~14s). It gets its
# own generous timeout and a single attempt at that layer; the outer
# edit-retry loop still retries the whole edit (fresh upload included).
assert "UPLOAD_TIMEOUT_SECONDS=600" in play_contract
assert "httplib2.Http(timeout=UPLOAD_TIMEOUT_SECONDS)" in play_contract
assert "upload_svc.edits().bundles().upload(" in play_contract
assert "return execute(request, retries=1)" in play_contract
assert "resumable=False" in play_contract
assert "RedirectMissingLocation" in play_contract
assert "next_chunk(num_retries=REQUEST_RETRIES)" not in play_contract
assert "except transient as exc:" in play_contract
assert "return request.execute(num_retries=retries)" in play_contract
assert "MediaFileUpload(aab,mimetype='application/octet-stream')).execute()" not in play_contract
assert "Resolve required mapping.txt" in play_contract
assert "Upload mapping.txt artifact" in play_contract
assert "Play publishing requires a nonempty R8/ProGuard mapping.txt" in play_contract
assert "mapping-file: ${{ env.MAPPING_FILE }}" in play_contract
assert "MAPPING_FILE: ${{ steps.mapping.outputs.path }}" in play_contract
assert "deobfuscationfiles().upload" in play_contract
assert "Required mapping.txt is missing or empty" in play_contract
# Play's deobfuscationFiles endpoint rejects text/plain outright (400 "Media type
# 'text/plain' is not supported."); the mapping.txt upload must use octet-stream,
# same as the AAB upload, or every publish attempt fails identically and forever.
assert "media_body=MediaFileUpload(mapping,mimetype='application/octet-stream')" in play_contract
assert "media_body=MediaFileUpload(mapping,mimetype='text/plain')" not in play_contract
# A 4xx HttpError is normally deterministic, not transient: retrying it just
# re-uploads the whole AAB from scratch for a request that can never succeed.
# Only 429/5xx and real transport failures should trigger a retry — except a
# 400 "not completed yet" from edits.commit, a real observed eventual-consistency
# race on Play's backend right after bundles().upload(), which is worth retrying.
assert "def is_retriable(exc):" in play_contract
assert "not is_retriable(exc):" in play_contract
assert "'not completed yet'," in play_contract
# Play invalidates an open edit when another edit for the app is committed or it
# times out ("This edit has expired" / "This Edit has been deleted"); each attempt
# opens a fresh edit, so these 400s are retried instead of failing the release.
assert "'edit has expired'," in play_contract
assert "'Edit has been deleted'," in play_contract
# beta/production are best-effort; internal/alpha still fail the release.
assert "OPTIONAL_TRACKS=('beta', 'production')" in play_workflow
assert "def assign_track(edit, spec, code):" in play_workflow
assert "def is_upgrade_path_error(exc):" in play_workflow
assert "DRAFT_FALLBACK: ${{ fromJSON(inputs.purpose_profile_json || '{}').live_rollout_draft_fallback == true }}" in play_workflow
assert "RELEASE_NOTES_DIR: ${{ env.RELEASE_NOTES_DIR }}" in play_workflow
assert "PLAY_NOTES_LIMIT=500" in play_workflow

for play_path, required in {
    ".github/workflows/android-play-release.yml": (
        "Upload mapping.txt artifact",
        "Publish bundle to configured Play tracks",
        "deobfuscationfiles().upload",
        "release['releaseNotes']=release_notes",
    ),
}.items():
    text = Path(play_path).read_text(encoding="utf-8")
    for token in required:
        assert token in text, f"{play_path} missing required Play mapping contract: {token}"

android_github_release = Path(
    ".github/workflows/android-github-release.yml"
).read_text(encoding="utf-8")
assert "Upload mapping.txt as workflow artifact" in android_github_release
assert "mapping_asset" not in android_github_release
assert "MAPPING_ASSET" not in android_github_release
assert 'release-files/$(basename "$MAPPING' not in android_github_release


multi_platform_release = Path(
    '.github/workflows/multi-platform-app-release.yml'
).read_text(encoding='utf-8')
assert 'workflow_call:' in multi_platform_release
assert 'reuse_existing_tag="$(jq -r \'.reuse_existing_tag // false\'' in multi_platform_release
assert 'Keeping stable grouped-release tag $TAG' in multi_platform_release
assert "migrate_build_releases" in multi_platform_release
assert 'gh release delete "$legacy_tag" --repo "$TARGET_REPOSITORY" --yes' in multi_platform_release
assert 'legacy_asset_count=' in multi_platform_release
assert 'Downloaded $downloaded_count of $legacy_asset_count assets' in multi_platform_release
assert 'Source run SHA $run_sha does not match target SHA $TARGET_SHA' in multi_platform_release
assert '--prerelease="$prerelease"' in multi_platform_release
assert 'git tag -fa "$TAG"' in multi_platform_release  # retained only for explicit force_tag profiles
# Body templates name $VERSION (Azphalt's does), so every step that renders one exports it.
_mp_release_steps = {
    step.get("name"): step
    for step in load_yaml(multi_platform_release)["jobs"]["release"]["steps"]
}
for _name in ("Select release grouping policy", "Update rolling release alias"):
    assert "envsubst" in _mp_release_steps[_name]["run"], _name
    assert _mp_release_steps[_name]["env"]["VERSION"] == "${{ needs.prepare.outputs.version }}", _name



# Graffux publishes only via the shared release workflows. The archived original
# release-aab source is retained for history, but its binding must never be routed.
import json as _json
from semantic_catalog import PURPOSE_PROFILES as _PURPOSE_PROFILES

_graffux_manifest = _json.loads(
    Path("registry/1305186158/manifest.json").read_text(encoding="utf-8")
)
_graffux_flows = _graffux_manifest["workflows"]
assert _graffux_flows[".github/workflows/release-aab.yml"]["status"] == "retired"
assert "central_workflow" not in _graffux_flows[".github/workflows/release-aab.yml"]
assert _graffux_flows[".github/workflows/android-play-release.yml"]["status"] == "active"
assert _graffux_flows[".github/workflows/android-github-release.yml"]["status"] == "active"
assert not Path(".github/workflows/graffux-release-aab.yml").exists()

for _path in (".github/workflows/android-play-release.yml", ".github/workflows/android-github-release.yml"):
    _wf = Path(_path).read_text(encoding="utf-8")
    assert "require_google_services // false" in _wf
    assert "The target-named central environment is missing GOOGLE_SERVICES" in _wf
    assert "GOOGLE_SERVICES must contain a Firebase client with a nonempty Google App ID for $expected_package" in _wf
    assert "client_info.android_client_info.package_name == $package" in _wf

for _path in (".github/workflows/android-play-release.yml", ".github/workflows/android-github-release.yml"):
    _source = next(v for k, v in _graffux_flows.items() if k == _path)
    _profile = _PURPOSE_PROFILES[_source["source_sha256"]]
    assert _profile["google_services"] == "raw"
    assert _profile["require_google_services"] is True
    assert _profile["package_name"] == "com.hereliesaz.graffux"

print('release centralization regression test passed')

# Every active binding gets a tracker; other entries get none.
import sync_repository as _sync
import sync_repository_catalog as _core


class _FakeGitHub:
    def __init__(self, files):
        self.files = files

    def get_file(self, full_name, path, ref=None):
        key = (full_name, path)
        if key not in self.files:
            raise _core.ApiError(f"GET {path} -> 404: Not Found")
        return self.files[key], "sha"


_staged = {'.github/workflows/release-aab.yml': (None, 'remove proxy')}
_sync._stage_trackers(
    _FakeGitHub({
        (_core.CENTRAL_REPOSITORY, 'registry/1/release.source.yml'): tracker_source,
        (_core.CENTRAL_REPOSITORY, '.github/workflows/android-play-release.yml'): play_workflow,
    }),
    {'workflows': {
        '.github/workflows/release-aab.yml': {
            'status': 'active',
            'central_workflow': '.github/workflows/android-play-release.yml',
            'registry_source': 'registry/1/release.source.yml',
            'source_sha256': '09adb91f6846d345ebb261ae428ad9412bfbfac6fe1d1192a726b84546b46928',
            'name': 'Release AAB to Play',
        },
        '.github/workflows/ci.yml': {'status': 'obsolete', 'central_workflow': '.github/workflows/ci-validation.yml'},
    }},
    _staged,
)
assert list(_staged) == ['.github/workflows/release-aab.yml'], _staged
_restored = _staged['.github/workflows/release-aab.yml'][0]
assert _restored is not None and TRACKER_MARKER in _restored
assert list(load_yaml(_restored)['jobs']) == ['central']


# A retired workflow never gets a tracker, and its file is staged for removal wherever it reappears.
_retired_staged = {}
_sync._stage_trackers(
    _FakeGitHub({}),
    {'workflows': {'.github/workflows/release-aab.yml': {'status': 'retired', 'central_workflow': '.github/workflows/x.yml', 'registry_source': 'r', 'source_sha256': 's'}}},
    _retired_staged,
)
assert _retired_staged == {}, _retired_staged
_sync._stage_retired_removals(
    {'workflows': {
        '.github/workflows/release-aab.yml': {'status': 'retired'},
        '.github/workflows/android-play-release.yml': {'status': 'active'},
        '.github/workflows/old.yml': {'status': 'obsolete'},
    }},
    _retired_staged,
)
assert list(_retired_staged) == ['.github/workflows/release-aab.yml'], _retired_staged
assert _retired_staged['.github/workflows/release-aab.yml'][0] is None


# Hosted ARCore API authorization is passed only to opted-in release builds.
from semantic_catalog import PURPOSE_PROFILES as _PURPOSE_PROFILES

# The contact-review app has no Firebase or ARCore build inputs. Do not require
# credentials from a different application's profile.
_cleanunderwear_profile = _PURPOSE_PROFILES["8480e31ce0d826d69298f8fe2d1ba17d4c5860bd8384a80c1bd0ec625ba61e7c"]
assert _cleanunderwear_profile["google_services"] == "none"
assert not _cleanunderwear_profile.get("arcore_local_properties")
assert not _cleanunderwear_profile.get("arcore_manifest_api_key")
assert _cleanunderwear_profile["signing"] == "raw-jks"
assert _cleanunderwear_profile["inject_signing_args"] is True

_CUEDETAT_RELEASE_PROFILES = (
    "c99c3eed02d6deb557eaba891c904d3fcdabde1c27a518dee8c7e8e422b92b98",
    "cfe3be78c9ec54d03bd41fc0798ba444749746cb398380dd4e160d40e7c3d88b",
)
for _hash in _CUEDETAT_RELEASE_PROFILES:
    assert _PURPOSE_PROFILES[_hash]["arcore_manifest_api_key"] is True
    assert _PURPOSE_PROFILES[_hash].get("arcore_local_properties") is not True

_arcore_expression = expression(
    "fromJSON(inputs.purpose_profile_json || '{}').arcore_manifest_api_key == true && secrets.ARCORE_API_KEY || ''"
)
for _path, _job_name, _step_name in (
    (".github/workflows/android-play-release.yml", "build_and_publish", "Build signed AAB"),
    (".github/workflows/android-github-release.yml", "build_and_release", "Build signed release APK"),
):
    _workflow = load_yaml(Path(_path).read_text(encoding="utf-8"))
    _build_job = _workflow["jobs"][_job_name]
    assert _build_job["environment"] == expression("inputs.target_repository_name")
    _build_step = next(s for s in _build_job["steps"] if s.get("name") == _step_name)
    assert _build_step["env"]["ARCORE_API_KEY"] == _arcore_expression
    assert "ARCORE_API_KEY" not in _build_step["run"]

pages_source = '''
name: bake
on:
  workflow_dispatch:
jobs:
  bake:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Deploy to art-data
        uses: peaceiris/actions-gh-pages@373f7f263a76c20808c831209c920827a82a2847
        with:
          github_token: ${{ secrets.GITHUB_TOKEN }}
          publish_dir: ./public/data
          publish_branch: art-data
          keep_files: true
'''
pages_doc = load_yaml(compile_central(
    pages_source,
    {'full_name': 'HereLiesAz/fixture', 'private': False},
    '.github/workflows/bake.yml',
    'bake',
))
pages_step = next(
    step for step in pages_doc['jobs']['bake']['steps']
    if isinstance(step, dict)
    and str(step.get('uses') or '').startswith('peaceiris/actions-gh-pages@')
)
assert pages_step['with']['external_repository'] == expression('inputs.target_repository')
assert pages_step['with']['personal_token'] == expression('secrets.GH_TOKEN')
assert 'github_token' not in pages_step['with']
assert pages_step['with']['publish_branch'] == 'art-data'
# The publish must stay additive: flipping keep_files would wipe art-data.
assert pages_step['with']['keep_files'] is True
assert pages_step['with']['publish_dir'] == './public/data'
assert 'secrets.GITHUB_TOKEN' not in _json.dumps(pages_doc['jobs']['bake'])

# An explicit external_repository is never clobbered.
_explicit = load_yaml(compile_central(
    pages_source.replace(
        'github_token: ${{ secrets.GITHUB_TOKEN }}',
        'github_token: ${{ secrets.GITHUB_TOKEN }}\n          external_repository: Other/target',
    ),
    {'full_name': 'HereLiesAz/fixture', 'private': False},
    '.github/workflows/bake.yml',
    'bake',
))
_explicit_step = next(
    step for step in _explicit['jobs']['bake']['steps']
    if isinstance(step, dict)
    and str(step.get('uses') or '').startswith('peaceiris/actions-gh-pages@')
)
assert _explicit_step['with']['external_repository'] == 'Other/target'
assert 'personal_token' not in _explicit_step['with']

# contents: write is dropped only when the personal-token publish was its sole use.
_with_perm = pages_source.replace('jobs:', 'permissions:\n  contents: write\njobs:')
_perm_doc = load_yaml(compile_central(
    _with_perm, {'full_name': 'HereLiesAz/fixture', 'private': False}, '.github/workflows/bake.yml', 'bake',
))
assert _perm_doc['jobs']['bake']['permissions']['contents'] == 'read'
_push_doc = load_yaml(compile_central(
    _with_perm.replace(
        '      - name: Deploy to art-data',
        '      - name: Tag\n        run: git push origin HEAD:refs/tags/x\n      - name: Deploy to art-data',
    ),
    {'full_name': 'HereLiesAz/fixture', 'private': False}, '.github/workflows/bake.yml', 'bake',
))
assert _push_doc['jobs']['bake']['permissions']['contents'] == 'write'

# A release launched from a stale trigger SHA must bump the new branch head,
# not replay an already-published version and collide with the existing tag.
import os as _os
import subprocess as _subprocess
import tempfile as _tempfile
import textwrap as _textwrap
from semantic_catalog import PURPOSE_PROFILES as _RELEASE_PROFILES

_azphalt_command = _RELEASE_PROFILES["2150463fc5eba564d0d1a6069b40aef1f36333d8a30d0f2cd0ec8938000a802b"]["prepare_command"]
with _tempfile.TemporaryDirectory(prefix="azphalt-release-race-") as _tmp:
    _root = Path(_tmp)
    _remote = _root / "remote.git"
    _seed = _root / "seed"
    _trigger = _root / "trigger"
    _racer = _root / "racer"
    _output = _root / "outputs.txt"
    _bin = _root / "bin"
    _bin.mkdir()
    def _git(*args: str, cwd: Path | None = None) -> str:
        return _subprocess.check_output(["git", *args], cwd=cwd, text=True, stderr=_subprocess.PIPE).strip()

    _git("init", "--bare", "--initial-branch=main", str(_remote))
    _git("clone", str(_remote), str(_seed))
    _git("config", "user.name", "Test", cwd=_seed)
    _git("config", "user.email", "test@example.invalid", cwd=_seed)
    (_seed / "tools").mkdir()
    # The version tool is a fixture; the assertions below are independently fixed
    # expected release versions, rather than reproducing the test command's logic.
    (_seed / "tools/version.mjs").write_text(_textwrap.dedent("""\
        import {readFileSync, writeFileSync} from "node:fs";
        const p="version.properties";
        const parts=readFileSync(p,"utf8").trim().split(".").map(Number);
        parts[2]++; parts[3]++;
        writeFileSync(p,parts.join(".")+"\\n");
        console.log(parts.join("."));
        """))
    (_seed / "version.properties").write_text("0.25.5.50\n")
    _git("add", ".", cwd=_seed)
    _git("commit", "-m", "seed", cwd=_seed)
    _git("push", "origin", "main", cwd=_seed)
    _git("clone", str(_remote), str(_trigger))
    _git("clone", str(_remote), str(_racer))
    _git("config", "user.name", "Test", cwd=_racer)
    _git("config", "user.email", "test@example.invalid", cwd=_racer)
    (_racer / "version.properties").write_text("0.25.6.51\n")
    _git("add", "version.properties", cwd=_racer)
    _git("commit", "-m", "earlier release", cwd=_racer)
    _git("tag", "v0.25.6.51", cwd=_racer)
    _git("push", "origin", "main", "v0.25.6.51", cwd=_racer)
    (_bin / "gh").write_text("#!/bin/sh\n[ \"$1\" = auth ] && [ \"$2\" = setup-git ]\n")
    (_bin / "gh").chmod(0o755)
    _env = {**_os.environ, "TARGET_REF_NAME": "main", "GITHUB_OUTPUT": str(_output),
            "PATH": str(_bin) + _os.pathsep + _os.environ["PATH"]}
    _subprocess.run(["bash", "-eo", "pipefail", "-c", _azphalt_command],
                    cwd=_trigger, env=_env, check=True, capture_output=True, text=True)
    assert _git("--git-dir=" + str(_remote), "show", "main:version.properties") == "0.25.7.52"
    assert _git("--git-dir=" + str(_remote), "tag", "--list") == "v0.25.6.51\nv0.25.7.52"
    assert "version=0.25.7.52" in _output.read_text()
print("azphalt release stale-trigger race regression ok")

# The checked-in compiled bake publishes additively to the source repository's art-data
# and keeps its gates; edits to the generated file that drop any of these must fail here.
_bake = load_yaml(Path('.github/workflows/hereliesaz-github-io-theater-bake.yml').read_text(encoding='utf-8'))
_bake_steps = _bake['jobs']['bake']['steps']
_bake_publish = next(
    s for s in _bake_steps if str(s.get('uses') or '').startswith('peaceiris/actions-gh-pages@')
)
assert _bake_publish['with']['keep_files'] is True
assert _bake_publish['with']['publish_branch'] == 'art-data'
assert _bake_publish['with']['external_repository'] == expression('inputs.target_repository')
assert 'github_token' not in _bake_publish['with']
_bake_runs = '\n'.join(str(s.get('run') or '') for s in _bake_steps)
assert 'scripts/theater_baker.py' in _bake_runs
assert 'scripts/pareidolia_index.py' in _bake_runs
assert 'scripts/validate_output.py' in _bake_runs
_names = [s.get('name') for s in _bake_steps]
assert _names.index(next(n for n in _names if n and 'alidate' in n)) < _names.index(_bake_publish.get('name'))
_names = [s.get('name') for s in _bake_steps]
assert _names.index('Refuse to shrink the published corpus') < _names.index(_bake_publish.get('name'))
assert 'check_no_shrink.py' in _bake_runs
assert 'steps.seed.outcome' in _json.dumps(_bake_steps)          # a failed seed is fatal once art-data exists
assert 'DEFAULT_IDS' not in _json.dumps(_bake)                    # blank ids use --pending, not a stale list
assert '--pending 20' in _bake_runs
for _step in _bake_steps:
    _uses = str(_step.get('uses') or '')
    if _uses:
        assert '@' in _uses and len(_uses.split('@')[1].split()[0]) == 40, f'unpinned action: {_uses}'
print('bake publish contract ok')

# The target version catalog, not the central repository, owns dependency versions.
_aive_play_profile = _PURPOSE_PROFILES["241b4583d7885007973042f4012d5599162d3846fda0fe5daf018446ab496e76"]
assert {item["repository"]: item["catalog_version"] for item in _aive_play_profile["extra_checkouts"]} == {
    "HereLiesAz/conveyance-h2g2": "conveyance-h2g2",
    "HereLiesAz/Conveyance": "conveyance",
}
assert all("ref" not in item for item in _aive_play_profile["extra_checkouts"])
_aive_live = load_yaml(Path(".github/workflows/aive-live-runtime-verification.yml").read_text(encoding="utf-8"))
_aive_live_steps = _aive_live["jobs"]["verify-live-runtime"]["steps"]
_aive_resolver = next(s for s in _aive_live_steps if s.get("id") == "vendor-versions")
for _repo, _key in (("HereLiesAz/conveyance-h2g2", "conveyance-h2g2"), ("HereLiesAz/Conveyance", "conveyance")):
    _checkout = next(s for s in _aive_live_steps if s.get("with", {}).get("repository") == _repo)
    assert _checkout["with"]["ref"] == expression("steps.vendor-versions.outputs." + _key)
    assert _aive_live_steps.index(_aive_resolver) < _aive_live_steps.index(_checkout)
assert "gradle/libs.versions.toml" in _aive_resolver["run"]
_play_resolver = next(s for s in publish_job["steps"] if s.get("name") == "Check out additional build dependencies")
assert "gradle/libs.versions.toml" in _play_resolver["run"]
assert "git ls-remote" in _play_resolver["run"]
print("aive catalog dependency contract ok")

# The Aive Play run consumes two immutable composite-build pins. Verify that only
# its checked-out copies change and that the patch preserves unrelated repositories.
import subprocess as _subprocess
import tempfile as _tempfile

_aive_patch_steps = [
    step for step in publish_job["steps"]
    if step.get("name") == "Resolve Aive pinned build plugins from Maven Central"
]
assert len(_aive_patch_steps) == 1
_aive_patch_step = _aive_patch_steps[0]
assert _aive_patch_step["if"] == expression("inputs.target_repository_name == 'aive'")
_aive_patch_run = _aive_patch_step["run"]
_aive_patch_match = re.search(r"python3 - <<'PY'\n(.*?)\nPY", _aive_patch_run, re.S)
assert _aive_patch_match, "Aive composite-build repository patch missing"
_aive_patch_python = _aive_patch_match.group(1)
_aive_pinned_paths = (
    "vendor/conveyance-h2g2/settings.gradle.kts",
    "vendor/conveyance-h2g2/vendor/Conveyance/settings.gradle.kts",
)
_steps = [step.get("name") for step in publish_job["steps"]]
assert _steps.index("Check out additional build dependencies") < _steps.index(
    "Resolve Aive pinned build plugins from Maven Central"
) < _steps.index("Apply canonical version to checkout")
with _tempfile.TemporaryDirectory() as _tempdir:
    _root = Path(_tempdir)
    _old_settings = (
        'pluginManagement {\n'
        '    repositories {\n'
        '        gradlePluginPortal()\n'
        '        google()\n'
        '        mavenCentral()\n'
        '        maven("https://maven.pkg.jetbrains.space/public/p/compose/dev")\n'
        '    }\n'
        '}\n'
    )
    _new_settings = (
        'pluginManagement {\n'
        '    repositories {\n'
        '        mavenCentral()\n'
        '        google()\n'
        '        gradlePluginPortal()\n'
        '        maven("https://maven.pkg.jetbrains.space/public/p/compose/dev")\n'
        '    }\n'
        '}\n'
    )
    for _relative in _aive_pinned_paths:
        _path = _root / _relative
        _path.parent.mkdir(parents=True, exist_ok=True)
        _path.write_text(_old_settings, encoding="utf-8")
    _completed = _subprocess.run(
        ["python3", "-c", _aive_patch_python],
        cwd=_root, capture_output=True, text=True, check=False,
    )
    assert _completed.returncode == 0, _completed.stderr
    for _relative in _aive_pinned_paths:
        assert (_root / _relative).read_text(encoding="utf-8") == _new_settings
    # Reject drift in the nested pinned layout rather than modifying an unknown checkout.
    (_root / _aive_pinned_paths[0]).write_text(_old_settings, encoding="utf-8")
    (_root / _aive_pinned_paths[1]).write_text("pluginManagement {}\n", encoding="utf-8")
    _completed = _subprocess.run(
        ["python3", "-c", _aive_patch_python],
        cwd=_root, capture_output=True, text=True, check=False,
    )
    assert _completed.returncode != 0
    assert "Unexpected plugin repositories" in _completed.stderr
print("aive pinned included-build plugin repository contract ok")

# QuicLoc's centrally registered release paths must preserve its two original
# trigger modes and avoid silently publishing an incomplete base-module APK.
# Check the checked-in source bytes, source hash, and central profile as one
# contract; these are independent, literal expectations.
import hashlib as _hashlib
import json as _json

_quicloc_manifest = _json.loads(Path("registry/1177478037/manifest.json").read_text(encoding="utf-8"))
assert _quicloc_manifest["repository"]["full_name"] == "HereLiesAz/QuicLoc"
_quicloc_sources = {
    ".github/workflows/android-github-release.yml": (
        "406ccaf4c0bda72c474888723e92296231db69a7f0b58052336064fa6295d417",
        ".github/workflows/android-github-release.yml",
    ),
    ".github/workflows/android-play-release.yml": (
        "ac44188d4c7565cc56dbd79c4923ba865a3fbe72084b9c6f661beb3a008e5325",
        ".github/workflows/android-play-release.yml",
    ),
}
for _source_path, (_expected_hash, _expected_executor) in _quicloc_sources.items():
    _entry = _quicloc_manifest["workflows"][_source_path]
    assert _entry["status"] == "active" and _entry["binding"] == "curated"
    assert _entry["source_sha256"] == _expected_hash
    # The synchronizer regenerates source filenames; the manifest, not a
    # historical filename, is the registry authority.
    _expected_file = _entry["registry_source"]
    _source_file = Path(_expected_file)
    assert _source_file.parent == Path("registry/1177478037")
    assert _source_file.name.startswith(Path(_source_path).stem + "-")
    assert _source_file.name.endswith(".source.yml")
    assert _entry["central_workflow"] == _expected_executor
    _text = _source_file.read_text(encoding="utf-8")
    assert _hashlib.sha256(_text.encode("utf-8")).hexdigest() == _expected_hash
    _source = load_yaml(_text)
    assert "workflow_dispatch" in _source["on"]
    assert _source["jobs"]["hand-off"]["steps"]
    _profile = _RELEASE_PROFILES[_expected_hash]
    assert _profile["android_version_file"] == "app/version.properties"
    assert _profile["external_versioning"] is True
    assert _profile["project_keystore_action"] is True
    assert _profile["signing_env_prefix"] == "QUICLOC"
    assert "bundleRelease" in _profile["build_command"]
    assert "QUICLOC_REQUIRE_SIGNING=true" in _profile["build_command"]
    assert "VERSION_D" in _profile["build_command"]
assert load_yaml(Path(_quicloc_manifest["workflows"][".github/workflows/android-play-release.yml"]["registry_source"]).read_text())["on"]["push"]["branches"] == ["main"]
assert load_yaml(Path(_quicloc_manifest["workflows"][".github/workflows/android-github-release.yml"]["registry_source"]).read_text())["on"]["push"]["tags"] == ["v*"]
assert _quicloc_manifest["workflows"][".github/workflows/release-play.yml"]["status"] == "retired"
_quicloc_play = _RELEASE_PROFILES["ac44188d4c7565cc56dbd79c4923ba865a3fbe72084b9c6f661beb3a008e5325"]
assert _quicloc_play["package_name"] == "com.hereliesaz.quicloc"
assert _quicloc_play["publish_on_push"] is True
assert [(x["track"], x["status"]) for x in _quicloc_play["tracks"]] == [
    ("internal", "completed"), ("alpha", "draft"),
    ("beta", "draft"), ("production", "draft"),
]
_quicloc_github = _RELEASE_PROFILES["406ccaf4c0bda72c474888723e92296231db69a7f0b58052336064fa6295d417"]
assert _quicloc_github["universal_apk_from_aab"] is True
assert _quicloc_github["aab_path"] == "app/build/outputs/bundle/release/app-release.aab"
assert _quicloc_github["artifact_glob"] == "app/build/outputs/universal/release/*.apk"
assert _quicloc_github["test_command"] == "./gradlew testDebugUnitTest --no-daemon --stacktrace"
assert not Path(".github/workflows/quicloc-release-play.yml").exists(), "no separate QuicLoc Play executor"
print("QuicLoc central release bindings and fused-APK profile ok")

# Exercise the actual rolling release's asset-staging shell on two colliding
# NOTICE files and one APK. Old behaviour passed duplicate release-asset names
# to 'gh release upload --clobber', deleting an asset twice and yielding HTTP 404.
_multi_doc = load_yaml(multi_platform_release)
_rolling_step = next(
    step for step in _multi_doc["jobs"]["release"]["steps"]
    if step.get("name") == "Update rolling release alias"
)
_rolling_run = _rolling_step["run"]
assert 'gh release upload "$rolling" "${assets[@]}" --repo "$TARGET_REPOSITORY" --clobber' in _rolling_run
assert 'Rolling release upload failed after three attempts' in _rolling_run
_roll_setup = _rolling_run.split("body_template=", 1)[0]
with _tempfile.TemporaryDirectory(prefix="rolling-assets-regression-") as _tmp:
    _root = Path(_tmp)
    for _relative, _data in (
        ("macos/release/NOTICE", "mac license"),
        ("linux/release/NOTICE", "linux license"),
        ("android/QuicLoc.apk", "signed APK"),
    ):
        _dest = _root / "artifacts" / _relative
        _dest.parent.mkdir(parents=True, exist_ok=True)
        _dest.write_text(_data, encoding="utf-8")
    _subprocess.run(
        ["bash", "-euo", "pipefail", "-c", _roll_setup],
        cwd=_root, env={**_os.environ, "PROFILE_JSON": '{"rolling_tag":"latest"}'},
        text=True, check=True, capture_output=True,
    )
    _staged = {
        file.name: file.read_text(encoding="utf-8")
        for file in (_root / "rolling-assets").iterdir()
    }
    assert _staged == {
        "macos__release__NOTICE": "mac license",
        "linux__release__NOTICE": "linux license",
        "QuicLoc.apk": "signed APK",
    }, _staged
print("rolling release duplicate asset regression ok")

# Changesets' version command is an error when there are no pending .md files.
# Pre-versioned packages still need the publish path on a retry; version should
# run only when a real changeset exists.
_node_doc = load_yaml(Path(".github/workflows/node-package-publish.yml").read_text())
_node_step = next(step for step in _node_doc["jobs"]["publish"]["steps"] if step.get("name") == "Publish packages")
_node_run = _node_step["run"]
assert 'bash -eo pipefail -c "$publish_cmd"' in _node_run
_cs_start = _node_run.index("if [ -d .changeset ]")
_cs_shell = _node_run[_cs_start:_node_run.index("if ! git diff", _cs_start)]
with _tempfile.TemporaryDirectory(prefix="changesets-regression-") as _tmp:
    _root = Path(_tmp)
    (_root / ".changeset").mkdir()
    (_root / ".changeset" / "README.md").write_text("Documentation", encoding="utf-8")
    _env = {**_os.environ, "version_cmd": "exit 91"}
    _without = _subprocess.run(["bash", "-euo", "pipefail", "-c", _cs_shell], cwd=_root, env=_env, capture_output=True)
    assert _without.returncode == 0, "README-only Changesets directory must not fail the publish"
    (_root / ".changeset" / "patch.md").write_text("pending release", encoding="utf-8")
    _with = _subprocess.run(["bash", "-euo", "pipefail", "-c", _cs_shell], cwd=_root, env=_env, capture_output=True)
    assert _with.returncode == 91, "an unreleased change must run the real version command"
print("Changesets no-pending-changes regression ok")

# The central Play build must use Aive's approved vendor pair, not an older API.
from semantic_catalog import purpose_profile_for_source

aive_profile = purpose_profile_for_source("241b4583d7885007973042f4012d5599162d3846fda0fe5daf018446ab496e76")
assert {item["repository"]: item["catalog_version"] for item in aive_profile["extra_checkouts"]} == {
    "HereLiesAz/conveyance-h2g2": "conveyance-h2g2",
    "HereLiesAz/Conveyance": "conveyance",
}

# Stencil Artist uses the same central publisher as other Android apps, never a second executor.
_stencil_entry = _json.loads(Path("registry/1467921409/manifest.json").read_text(encoding="utf-8"))["workflows"][".github/workflows/android-play-release.yml"]
assert _stencil_entry["status"] == "active" and _stencil_entry["binding"] == "curated"
assert _stencil_entry["central_workflow"] == ".github/workflows/android-play-release.yml"
_stencil_source = Path(_stencil_entry["registry_source"]).read_text(encoding="utf-8")
assert _hashlib.sha256(_stencil_source.encode("utf-8")).hexdigest() == "d290efe171c9d2fe5a8ed1fe2ee00c4a1447fad0f60cfe7ff26f6a9788a989c5" == _stencil_entry["source_sha256"]
assert load_yaml(_stencil_source)["on"]["push"]["branches"] == ["main"]
assert "workflow_dispatch" in load_yaml(_stencil_source)["on"]
_stencil_profile = _RELEASE_PROFILES[_stencil_entry["source_sha256"]]
assert _stencil_profile["package_name"] == "com.hereliesaz.stencil_artist"
assert _stencil_profile["version_arg"] == "versionCode"
assert _stencil_profile["signing"] == "raw-jks" and _stencil_profile["inject_signing_args"] is True
assert _stencil_profile["build_command"] == "./gradlew :androidApp:bundleRelease -PstencilPlayRelease=true --no-daemon --stacktrace"
assert _stencil_profile["aab_glob"] == "androidApp/build/outputs/bundle/release/*.aab"
assert _stencil_profile["mapping_file"] == "androidApp/build/outputs/mapping/release/mapping.txt"
assert _stencil_profile["publish_on_push"] is True and _stencil_profile["publish_default"] is True
assert _stencil_profile["tracks"] == [{"track": "internal", "status": "completed"}, {"track": "alpha", "status": "completed"}]

# MCPserved's 0.x public identity must never be rewritten to satisfy native packaging.
_desktop_doc = load_yaml(Path(".github/workflows/desktop-package.yml").read_text(encoding="utf-8"))
_desktop_steps = _desktop_doc["jobs"]["package"]["steps"]
_desktop_resolve = next(s["run"] for s in _desktop_steps if s.get("name") == "Resolve desktop package version")
with _tempfile.TemporaryDirectory(prefix="mcpserved-version-") as _tmp:
    _root = Path(_tmp)
    # All OS lanes consume the single allocation from the existing start job.
    _allocator = next(s for s in _desktop_doc["jobs"]["central_check_start"]["steps"] if s.get("name") == "Allocate shared MCPserved version")
    assert "/.github/actions/version-contract@" in _allocator["uses"]
    assert _allocator["with"]["trigger_id"] == expression("inputs.target_event_name == 'push' && inputs.target_ref_name == 'main' && inputs.target_sha || inputs.target_run_id")
    for _allocated in ("0.9.1.13", "0.9.2.14", "0.10.0.15", "0.10.1.16", "2.1.100.10000"):
        _env_file = _root / "env"
        _env_file.write_text("", encoding="utf-8")
        _env = {**_os.environ, "PROFILE_JSON": '{"version_mode":"mcpserved"}', "TARGET_INPUTS_JSON": "{}", "TARGET_REF_TYPE": "branch", "TARGET_REF_NAME": "main", "MCPSERVED_CANONICAL_VERSION": _allocated, "GITHUB_ENV": str(_env_file)}
        _subprocess.run(["bash", "-c", _desktop_resolve], cwd=_root, env=_env, check=True)
        assert _env_file.read_text(encoding="utf-8") == f"DESKTOP_VERSION={_allocated}\n"
    _env_file.write_text("")
    _missing = _subprocess.run(["bash", "-c", _desktop_resolve], cwd=_root, env={**_env, "MCPSERVED_CANONICAL_VERSION": ""}, capture_output=True)
    assert _missing.returncode != 0, "missing shared version must not fall back to stale properties"
    _rename = next(s["run"] for s in _desktop_steps if s.get("name") == "Name MCPserved installers by public product version")
    (_root / "dist").mkdir()
    for _name in ("mcpserved_0.9.0.2_amd64.deb", "mcpserved-0.9.0.2-1.x86_64.rpm"):
        (_root / "dist" / _name).write_bytes(b"installer")
    _subprocess.run(["bash", "-c", _rename], cwd=_root, env={**_env, "RUNNER_OS": "Linux", "DESKTOP_VERSION": "0.9.0.2"}, check=True)
    assert sorted(p.name for p in (_root / "dist").iterdir()) == ["MCPserved-0.9.0.2-linux.deb", "MCPserved-0.9.0.2-linux.rpm"]
print("MCPserved desktop public version regression ok")


# ExtrusionExtraction prereleases are one complete, immutable native matrix.
# Verify actual profile, release-job isolation, and publishing gates.
_ee_profile = _PURPOSE_PROFILES["15b3989d7767c0ada488f03be48277293081de805c15290490d0795e1244d9ed"]
assert _ee_profile["release_mode"] == "extrusion-preview"
_ee_matrix = _ee_profile["matrix"]["include"]
assert {lane["artifact"] for lane in _ee_matrix} == {
    "native-linux-deb", "native-windows-msi", "native-macos-arm64-dmg",
    "native-macos-x86_64-dmg", "native-android-release-unsigned-apk",
}
_ee_linux = next(lane for lane in _ee_matrix if lane["artifact"] == "native-linux-deb")
assert _ee_linux["os"] == "ubuntu-24.04"
assert "ldd -v build/skintokens/host-install/common/libskintokens.so" in _ee_linux["build"]
_ee_android = next(lane for lane in _ee_matrix if lane["artifact"].endswith("-apk"))
assert ":androidApp:assembleRelease" in _ee_android["build"]
assert "eeReleaseVersionCode" in _ee_android["build"]
assert "assembleDebug" not in _ee_android["build"]
assert _ee_android["path"].endswith("*-unsigned.apk")
_ee_jobs = load_yaml(Path(".github/workflows/desktop-package.yml").read_text(encoding="utf-8"))["jobs"]
_ee_release = _ee_jobs["release"]
assert set(_ee_release["needs"]) == {"central_check_start", "package"}
assert "needs.package.result == 'success'" in _ee_release["if"]
_ee_steps = {step.get("name"): step for step in _ee_release["steps"]}
_ee_sign = _ee_steps["Stage and sign ExtrusionExtraction prerelease"]
_ee_publish = _ee_steps["Publish immutable ExtrusionExtraction prerelease"]
assert _ee_release["environment"] == expression("inputs.target_repository_name")
assert list(_ee_steps).index(_ee_sign["name"]) < list(_ee_steps).index(_ee_publish["name"])
assert "extrusion-preview" in _ee_sign["if"]
assert _ee_publish["if"] == expression("steps.extrusion-current.outputs.publish == 'true'")
assert "release_mode != 'extrusion-preview'" in _ee_steps["Publish desktop installers"]["if"]
assert "zipalign" in _ee_sign["run"] and "apksigner" in _ee_sign["run"]
assert "SHA256SUMS-${TAG#v}.txt" in _ee_sign["run"]
assert "stage_one native-linux-deb tar.gz colab-linux-x86_64" in _ee_sign["run"]
assert "expected_files=7" in _ee_sign["run"]
_ee_linux = next(lane for lane in _ee_profile["matrix"]["include"] if lane["artifact"] == "native-linux-deb")
assert "colab-worker-linux-x86_64.tar.gz" in _ee_linux["path"]
assert "bash scripts/package_colab_worker.sh" in _ee_linux["build"]
assert "if [ -f scripts/package_colab_worker.sh ]" in _ee_linux["build"]
assert "./gradlew -p webApp jsBrowserDistribution jsBrowserTest" in _ee_linux["build"]
assert "if [ -f webApp/build.gradle.kts ]" in _ee_linux["build"]
assert "Missing required Android signing secret" in _ee_sign["run"]
assert _ee_publish["uses"] == "./central-publisher/.github/actions/minor-grouped-release"
assert _ee_publish["with"]["migrate-legacy-build-releases"] == "false"
assert _ee_publish["with"]["asset-name-mode"] == "require-version"
assert _ee_publish["with"]["tag-prefix"] == "v"
assert _ee_publish["with"]["prerelease"] == "true"
assert _ee_publish["with"]["make-latest"] == "false"
assert _ee_publish["with"]["build-version"] == expression("steps.target.outputs.build_version")
assert "git/ref/heads/main" in _ee_steps["Check current ExtrusionExtraction source"]["run"]
# Parse the exact shell scripts and exercise the release selector with independent
# version and immutable Git fixtures. No GitHub writes or real credentials.
for _step in (_ee_steps["Resolve release target"], _ee_sign, _ee_steps["Check current ExtrusionExtraction source"]):
    _subprocess.run(["bash", "-n"], input=_step["run"], text=True, check=True)
with _tempfile.TemporaryDirectory() as _dir:
    _root = Path(_dir)
    _subprocess.run(["git", "init", "-q", str(_root)], check=True)
    (_root / "version.properties").write_text("versionMajor=0\nversionMinor=7\nversionPatch=3\n", encoding="utf-8")
    _subprocess.run(["git", "-C", str(_root), "add", "version.properties"], check=True)
    _subprocess.run(["git", "-C", str(_root), "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "fixture"], check=True)
    _sha = _subprocess.check_output(["git", "-C", str(_root), "rev-parse", "HEAD"], text=True).strip()
    _out = _root / "output"
    _env = {**_os.environ, "PROFILE_JSON": '{"release_mode":"extrusion-preview"}',
            "TARGET_REPOSITORY":"HereLiesAz/ExtrusionExtraction", "TARGET_REPOSITORY_ID":"1471718709",
            "TARGET_REF_TYPE":"branch", "TARGET_REF_NAME":"main", "TARGET_EVENT_NAME":"push",
            "TARGET_SHA":_sha, "GITHUB_RUN_NUMBER":"42", "GITHUB_OUTPUT":str(_out)}
    _resolve = _ee_steps["Resolve release target"]["run"]
    _subprocess.run(["bash","-c",_resolve], cwd=_root, env=_env, check=True)
    assert _out.read_text().splitlines() == [
        "should=true", "tag=v0.7.3.42", "build_version=0.7.3.42", "standalone=true", "prerelease=true"]
    _out.write_text("")
    _subprocess.run(["bash","-c",_resolve], cwd=_root, env={**_env,"TARGET_REF_NAME":"other"}, check=True)
    assert "should=false\n" in _out.read_text()
    for _bad in ({"TARGET_REPOSITORY_ID":"1"}, {"TARGET_SHA":"0"*40}):
        _out.write_text("")
        assert _subprocess.run(["bash","-c",_resolve], cwd=_root, env={**_env,**_bad}).returncode != 0
        assert _out.read_text() == ""
print("ExtrusionExtraction prerelease selection and shell contracts ok")

# Both multiplatform library submissions use the existing central Maven executor.
from semantic_catalog import reviewed_override_for_source as _reviewed_maven_override
for _source_hash in ("7cb4966f3c65cc1ad094c9d7357912b4a804331f538fd349abc13d7017b4093b", "998889580873f8e8b9c8a87a9af03e19bcbbed0660d90ec3205e1b2830e3ba5c"):
    assert _reviewed_maven_override(_source_hash) == ".github/workflows/maven-package-publish.yml"
    _profile = _PURPOSE_PROFILES[_source_hash]
    assert _profile["publication_version_input"] is True
    assert "desktopTest" in _profile["publish_command"]
    assert "publishAllPublicationsToGitHubPackagesRepository" in _profile["publish_command"]
_maven_jobs = load_yaml(Path(".github/workflows/maven-package-publish.yml").read_text(encoding="utf-8"))["jobs"]
_maven_steps = _maven_jobs["publish"]["steps"]
assert [s.get("name") for s in _maven_steps].index("Validate requested Maven release version") < [s.get("name") for s in _maven_steps].index("Publish package")
print("multiplatform Maven central admission contract ok")

# Conveyance's whole release (bump, macOS publish, tag, JitPack) runs on the shared Maven executor.
# The resolve step's shell runs against a git fixture and a stub `gh`: no GitHub writes.
import json as _mjson
import os as _mos
import subprocess as _msub
import tempfile as _mtemp
_CONVEYANCE_RELEASE = "fcb626db662fd8d35363e93aabc259e7cbefefabb3a5529ffca0dbff68df19b9"
assert _reviewed_maven_override(_CONVEYANCE_RELEASE) == ".github/workflows/maven-package-publish.yml"
_crp = _PURPOSE_PROFILES[_CONVEYANCE_RELEASE]
assert _crp["runs_on"] == "macos-latest" and _crp["setup_android"] is True
assert _crp["release"]["bump_input"] == "bump" and _crp["release"]["tag_prefix"] == ""
assert len(_crp["release"]["jitpack"]) == 3
assert "publication_version_input" not in _crp
import sync_repository as _msync
assert "hereliesaz/conveyance" in _msync.SELF_VERSIONED_REPOSITORIES
_mpublish = _maven_jobs["publish"]
assert _mpublish["runs-on"] == expression("fromJSON(inputs.purpose_profile_json).runs_on || 'ubuntu-latest'")
_mnames = [s.get("name") for s in _maven_steps]
assert _mnames.index("Resolve release version") < _mnames.index("Publish package") < _mnames.index("Tag the released commit") < _mnames.index("Build the tag on JitPack")
_mby = {s.get("name"): s for s in _maven_steps}
for _mname in ("Build before publish", "Publish package", "Tag the released commit", "Build the tag on JitPack", "Set up Android SDK"):
    assert "steps.release.outputs.skip != 'true'" in _mby[_mname]["if"], _mname
    if "run" in _mby[_mname]:
        _msub.run(["bash", "-n"], input=_mby[_mname]["run"], text=True, check=True)
assert "steps.release.outputs.version" in _mby["Publish package"]["env"]["RELEASE_VERSION"]
_mresolve = _mby["Resolve release version"]["run"]
_msub.run(["bash", "-n"], input=_mresolve, text=True, check=True)
with _mtemp.TemporaryDirectory() as _mdir:
    _mroot = Path(_mdir) / "repo"
    _mbin = Path(_mdir) / "bin"
    _mbin.mkdir()
    _mroot.mkdir()
    # Stub gh: tag 0.5.4 exists, nothing else does; the branch head is $STUB_HEAD.
    (_mbin / "gh").write_text(
        '#!/bin/bash\n'
        'case "$*" in\n'
        '  *git/ref/tags/0.5.4*) echo "{}" ;;\n'
        '  *git/ref/heads/*) echo "$STUB_HEAD" ;;\n'
        '  *) exit 1 ;;\n'
        'esac\n', encoding="utf-8")
    (_mbin / "gh").chmod(0o755)
    _msub.run(["git", "init", "-q", str(_mroot)], check=True)
    (_mroot / "version.properties").write_text("# comment\nversion=0.5.5\n", encoding="utf-8")
    _msub.run(["git", "-C", str(_mroot), "add", "."], check=True)
    _msub.run(["git", "-C", str(_mroot), "-c", "user.name=f", "-c", "user.email=f@example.invalid", "commit", "-qm", "fixture"], check=True)
    _msha = _msub.check_output(["git", "-C", str(_mroot), "rev-parse", "HEAD"], text=True).strip()

    def _mrun(**overrides):
        out = Path(_mdir) / "out"
        out.write_text("")
        env = {**_mos.environ, "PATH": f"{_mbin}:{_mos.environ['PATH']}", "PROFILE_JSON": _mjson.dumps(_crp),
               "TARGET_REPOSITORY": "HereLiesAz/Conveyance", "TARGET_SHA": _msha, "TARGET_REF": "refs/heads/main",
               "TARGET_EVENT_NAME": "push", "TARGET_INPUTS_JSON": "{}", "STUB_HEAD": _msha,
               "RUNNER_TEMP": _mdir, "GITHUB_OUTPUT": str(out), **overrides}
        code = _msub.run(["bash", "-c", _mresolve], cwd=_mroot, env=env, capture_output=True, text=True).returncode
        return code, dict(line.split("=", 1) for line in out.read_text().splitlines())

    assert _mrun() == (0, {"version": "0.5.5", "tag": "0.5.5", "sha": _msha, "skip": "false"})
    # A dispatch with bump none releases the file as it is.
    assert _mrun(TARGET_EVENT_NAME="workflow_dispatch", TARGET_INPUTS_JSON='{"bump":"none"}')[1]["version"] == "0.5.5"
    # Not the release branch: refused before anything is decided.
    assert _mrun(TARGET_REF="refs/heads/feature")[0] != 0
    # A bump after the branch moved is refused before any commit.
    assert _mrun(TARGET_EVENT_NAME="workflow_dispatch", TARGET_INPUTS_JSON='{"bump":"patch"}', STUB_HEAD="0" * 40)[0] != 0
    assert _msub.check_output(["git", "-C", str(_mroot), "rev-parse", "HEAD"], text=True).strip() == _msha
    # An already tagged version is skipped, never published again.
    (_mroot / "version.properties").write_text("version=0.5.4\n", encoding="utf-8")
    assert _mrun() == (0, {"version": "0.5.4", "tag": "0.5.4", "sha": _msha, "skip": "true"})
    (_mroot / "version.properties").write_text("version=0.5\n", encoding="utf-8")
    assert _mrun()[0] != 0
# The final target status POST in a generated executor retries: three tries with
# backoff, failing after the third (the pending status before it only warns).
import os as _sos, subprocess as _ssub, tempfile as _stmp
_finish_step = doc['jobs']['central_check_finish']['steps'][0]
assert _finish_step['name'] == 'Complete target status', _finish_step
with _stmp.TemporaryDirectory() as _sdir:
    _sbin = Path(_sdir) / 'bin'
    _sbin.mkdir()
    _scount = Path(_sdir) / 'count'
    _ssleeps = Path(_sdir) / 'sleeps'
    (_sbin / 'gh').write_text(
        '#!/bin/bash\n'
        'cat >/dev/null\n'
        'n=$(( $(cat "$COUNT" 2>/dev/null || echo 0) + 1 )); echo "$n" > "$COUNT"\n'
        '[[ $n -gt $FAIL_TIMES ]] || { echo "HTTP 403: API rate limit exceeded" >&2; exit 1; }\n'
        'echo "{}"\n',
        encoding='utf-8',
    )
    (_sbin / 'sleep').write_text('#!/bin/bash\necho "$1" >> "$SLEEPS"\n', encoding='utf-8')
    for _tool in ('gh', 'sleep'):
        (_sbin / _tool).chmod(0o755)

    def _status_run(fail_times: int) -> tuple[int, int, list[str]]:
        for _f in (_scount, _ssleeps):
            _f.unlink(missing_ok=True)
        _env = dict(_sos.environ, PATH=f"{_sbin}:{_sos.environ['PATH']}", COUNT=str(_scount), SLEEPS=str(_ssleeps),
                    FAIL_TIMES=str(fail_times), FAILED='false', STATUS_CONTEXT='ctx', DETAILS_URL='https://example.invalid/run',
                    TARGET_REPOSITORY='HereLiesAz/fixture', TARGET_CHECK_SHA='0' * 40)
        _proc = _ssub.run(['bash', '-c', _finish_step['run']], env=_env, capture_output=True, text=True)
        _sl = _ssleeps.read_text().split() if _ssleeps.exists() else []
        return _proc.returncode, int(_scount.read_text()), _sl

    assert _status_run(0) == (0, 1, []), _status_run(0)
    assert _status_run(2) == (0, 3, ['5', '10']), _status_run(2)
    assert _status_run(3) == (1, 3, ['5', '10']), _status_run(3)
print("Conveyance central release profile and resolve step ok")

# An exact reviewed desktop trigger uses the existing multi-platform release executor;
# no new workflow or extra version allocator is necessary.
import hashlib as _iphash
from semantic_catalog import reviewed_override_for_source as _ipoverride, purpose_profile_for_source as _ipprofile
_ip_source = Path("docs/reviewed-sources/infinite-prompts-desktop-release.yml").read_bytes()
_ip_digest = _iphash.sha256(_ip_source).hexdigest()
assert _ip_digest == "68f16ede7baf6728a658467baaf49a6b21c696ed26c6e5b17eacd377252b7f2e"
assert _ipoverride(_ip_digest) == ".github/workflows/multi-platform-app-release.yml"
_ip_profile = _ipprofile(_ip_digest)
assert _ip_profile["version_contract"] is True
assert _ip_profile["allow_partial"] is False
assert _ip_profile["release_name_prefix"] == "Infinite Prompts"
assert set(row["os"] for row in _ip_profile["matrix"]["include"]) == {"ubuntu-latest", "macos-latest", "macos-15-intel", "windows-latest"}
for _ip_row in _ip_profile["matrix"]["include"]:
    assert "-p desktop test package" in _ip_row["build"]
    assert "-PversionNameOverride=" in _ip_row["build"]
    assert _ip_row["artifact_path"] == "dist/*"
print("Infinite Prompts reviewed desktop release contract ok")

# Firebase-consuming Lexorcist builds must use the environment's complete JSON
# rather than expanding a template whose APP_ID is unavailable.
for _lex_hash in ("53349028cffc368ccfbe136de8b8172f2e630bef5f3af7b03bb82d928e79060c", "9499cb9e58121ffdd6224419428fbbe547aea333580b565b3992d3459af0f53d"):
    _lex_profile = _PURPOSE_PROFILES[_lex_hash]
    assert _lex_profile["google_services"] == "raw"
    assert _lex_profile["require_google_services"] is True
    assert _lex_profile["package_name"] == "com.hereliesaz.lexorcist"
    assert _lex_profile["inject_signing_args"] is True
# Execute the actual jq validation expression against an independent fixture.
import json as _fj, subprocess as _fs, re as _fr
for _firebase_path in (".github/workflows/android-github-release.yml", ".github/workflows/android-play-release.yml"):
    _firebase_text = Path(_firebase_path).read_text(encoding="utf-8")
    _firebase_filter = _fr.search(r"jq -e --arg package \"\$expected_package\" '([^']+)'", _firebase_text).group(1)
    for _firebase_package, _app_id, _expected in (
        ("com.hereliesaz.lexorcist", "1:123:android:abc", True),
        ("com.hereliesaz.lexorcist", "", False),
        ("com.hereliesaz.lexorcist", None, False),
        ("com.example.other", "1:123:android:abc", False),
    ):
        _firebase_doc = {"client": [{"client_info": {"android_client_info": {"package_name": _firebase_package}, "mobilesdk_app_id": _app_id}}]}
        _firebase_run = _fs.run(["jq", "-e", "--arg", "package", "com.hereliesaz.lexorcist", _firebase_filter], input=_fj.dumps(_firebase_doc), text=True, capture_output=True)
        assert (_firebase_run.returncode == 0) is _expected, _firebase_run.stderr
print("Firebase configuration contract ok")
