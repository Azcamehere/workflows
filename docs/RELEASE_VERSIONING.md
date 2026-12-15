# Central release and version policy

Release/version semantics for centrally managed repositories live in **HereLiesAz/workflows**.

Projects may decide what they build, which files constitute a release, product-specific display names,
and platform-specific packaging. They should not duplicate account-wide release semantics in local
shell code.

## Four-part build identity

Projects that use four-part versions use:

`MAJOR.MINOR.PATCH.BUILD`

The first three components identify the patch line. BUILD identifies one exact CI build.
The canonical allocator (`scripts/version_contract.py`) increments PATCH and BUILD for
each newly allocated build, even when recompiling the same source commit. PATCH resets to
zero when MINOR or MAJOR advances; BUILD never resets. A manually increased counter is
a floor, not a reason to reuse an old number. Related artifacts from the same triggering
event reuse one allocation, so the same build has one version across platforms.

The reusable action:

`.github/actions/four-part-version`

derives the exact build version from a checked-in four-part baseline plus the supplied build number.
It can return the derived version as outputs and optionally export it into the caller environment.

This action formats a version from a caller-supplied build identity; it is not the
canonical counter allocator. Workflows allocating a new canonical build must use the version
contract rather than assume the checked-in PATCH is the next build's patch.
Persisted four-part counters are not reset to zero between releases. On its first allocation
under the new rule, the canonical contract recovers the lifetime build high-water mark
from existing state, exact four-part tags, and product-named release assets (including
assets on rolling releases). A legacy three-part native package version is not a
four-part product version.

## Patch-grouped GitHub Releases

Tags are bare version numbers: no `v` prefix, no `version` word, no app name. For a four-part build
such as `0.9.6.412`:

- immutable exact-build tag: `0.9.6.412`
- grouped GitHub Release/tag: `0.9.6`
- every later `0.9.6.y` build is added to that same `0.9.6` Release; the next patch starts `0.9.7`

The grouped Release is titled `<app> <MAJOR.MINOR.PATCH>` (for example `Guillotine 0.9.6`), where
`<app>` is the profile's `app_name` or the repository name. Android profiles carry no other title
setting: the old `release_title` and `release_title_style` fields were removed, since the grouped
publisher never read them.

The reusable action:

`.github/actions/patch-grouped-release`

owns this behavior. It shares its publisher with `.github/actions/minor-grouped-release`, which
groups under `MAJOR.MINOR` instead and remains available for callers that pin it.

Exact build tags are never moved. The patch tag is created when the patch line is first published and
is not moved later. The GitHub Release attached to the patch tag is an **accumulating release
container**: it may receive additional uniquely named build artifacts and updated notes as new builds
in that patch line ship.

If GitHub rejects a Git transport push while creating the grouped tag (including an
unexplained `[remote rejected] ... (failed)`), the shared publisher first checks for
an **exact** pre-existing tag (not a prefix match to a four-part build tag). If
absent, it creates the same annotated tag via GitHub's Git Database API, then
creates its immutable ref. A concurrent publisher that creates the tag is
accepted; tags are never force-pushed or replaced. An API failure with no tag
present remains a hard release failure. This fallback affects only the grouped
tag; exact-build tags retain their immutable Git-push contract.

Artifact filenames must be collision-safe. The action either requires the four-part version in the
name (as a whole version: `1.2.3.40` does not count as `1.2.3.4`) or injects it before upload, and
refuses two matched files that would publish under one name. An existing release asset is never
replaced by different bytes; all of a build's assets are checked before the first of them is uploaded.

A new grouped release is created together with its first build's assets, so it is never public while
empty. The `prerelease` and `make-latest` inputs are passed to GitHub explicitly on every create and
edit (`--prerelease=true|false`, `--latest=true|false`); a prerelease is never marked Latest. A rerun
of an older build adds its assets but leaves the title and notes a newer build wrote.

A repository with GitHub's **Immutable releases** setting on cannot add assets to a published release,
so only the first build of a group can be published there. A later build of the same group fails before
any tag is created or anything is uploaded, with a message naming the setting; a rerun whose assets are
all already in the release with identical bytes still succeeds. Turn the setting off to group later
builds, or publish them under a new patch version.

## Legacy release migration

Older repositories may already have one GitHub Release object per exact build. During a grouped publication, the centralized action can migrate
the Release objects **of the group being published** (publishing `2.0.0.5` migrates `2.0.0.x`, not
`1.9.9.x`; older lines are migrated only when a build of that line is published again):

1. download each legacy Release's assets;
2. ensure each asset name contains its exact legacy version;
3. upload the asset to the patch-grouped Release idempotently;
4. delete the obsolete legacy **Release object**; and
5. preserve its exact Git tag.

Migration therefore reduces release-list noise without destroying exact-build provenance.

## Shared workflow families

The following generalized release families automatically apply patch grouping when their resolved
version is four-part:

- **Android GitHub Release**
- **Android Play Release** (its built-APK and Play-build GitHub releases)
- **Multi-Platform App Release**
- **Artifact GitHub Release**

Desktop and web builds released through **Multi-Platform App Release** and **Artifact GitHub Release**
share this same four-part contract and patch-grouping behavior with Android, so a product's releases
line up across every platform it ships on.

Profiles that do not resolve to `MAJOR.MINOR.PATCH.BUILD` retain their existing release behavior.
Rolling/latest aliases may still exist when a profile explicitly requires them; they are separate from
the immutable exact-build tag and patch-grouped historical release.

## Project responsibilities

A target repository still owns:

- source version baseline or version-contract inputs;
- build/test commands;
- platform-specific signing;
- artifact selection;
- product-specific artifact names and the release title's app name (`app_name`);
- product changelog content.

The centralized workflow repository owns:

- four-part build derivation;
- immutable exact-build tag rules;
- patch grouping;
- asset collision rules;
- legacy four-part Release migration;
- prerelease/latest release flags when supplied by the profile.

Do not reimplement these rules in a target workflow. If the account-wide policy changes, update the
shared action/family here and let registered repositories consume that policy.

## Android versionCode and default-branch publishing

Every Android release (`android-play-release.yml` and `android-github-release.yml`) takes its
versionCode from one rule, implemented once in `.github/actions/android-version`:

`versionCode = max(versionCode in the target's version.properties, every versionCode Google Play has
ever accepted for the package) + 1`

"Every versionCode Play has accepted" means every release on every track whatever its status
(drafts included) plus every uploaded bundle and APK. There is no offset, multiplier or
version-name encoding. If Play cannot be queried the job fails; it never guesses. The GitHub APK
uses the same rule, so sideloaded and Play builds share one sequence; an app with no Play
credentials uses `version.properties` + 1. The code is passed to Gradle as `-PversionCode` and
`-PversionCodeOverride` (and as `ORG_GRADLE_PROJECT_*`), and after a successful default-branch
publish it is recorded back into `version.properties` (`versionCode`, never lowered) with a
`[skip ci]` commit.

Only the target repository's **default branch** publishes to Play (any track) or records version
state. A build of any other ref, including a dispatch at a feature branch, builds and uploads its
workflow artifacts but publishes nothing and writes nothing back; its version is computed from the
default branch's state.

## Maven library releases

A Maven library's version is the version its consumers pin, so it is `MAJOR.MINOR.PATCH`, one
release per number, never re-published. **Maven Package Publish** (`maven-package-publish.yml`)
runs a whole release when its purpose profile has a `release` object:

1. Read `version_key` (default `version`) from `version_file` (default `version.properties`) at
   the triggering commit; a release runs only from `branch` (default `main`).
2. On a manual dispatch whose `bump_input` is `patch`, `minor` or `major`, write the next value to
   that file and push it to the branch as `Release X.Y.Z [skip ci]`, refusing when the branch has
   moved past the requested commit. That commit is the release commit.
3. If `tag_prefix` + version is already a tag, stop: nothing is published or tagged (a success).
4. Build and publish with `RELEASE_VERSION` set (`publish_command`).
5. Only after a successful publish, create the bare tag on the release commit. Tags are never moved.
6. For each `group:artifact` in `jitpack`, request the tag's POM from JitPack until it is served
   (`jitpack_wait_minutes`, default 30), so JitPack builds the tag now; a failed JitPack build fails
   the run with the tail of its build log.

`runs_on: macos-latest` publishes Kotlin Multiplatform libraries whose iOS klibs only build on
macOS; `setup_android`/`android_packages` install the Android SDK packages the build compiles
against. Such a repository keeps its single version line, so it is listed in
`SELF_VERSIONED_REPOSITORIES` (`scripts/sync_repository.py`) and the sync does not add the
four-part keys to its version file. HereLiesAz/Conveyance is the first such profile.

### Explicit version-line policy

All canonical allocations use continuous patch and lifetime build counters.
A project may set `versionCounterPolicy=continuous` to retain explicit major/minor
management (rather than automatic feature-commit classification) and use BUILD
as its legacy Android code output. Ordinary Android publishers still resolve
their code independently from Play and recorded versionCode. Existing persistence
scope and shared-trigger reuse remain unchanged.

For canonical MCPserved main-push desktop releases, each platform's verified
installer artifact is eligible for publication even if another matrix job fails.
The complete Linux DEB/RPM pair is required whenever Linux is published; empty,
duplicate or mixed-version assets fail validation. Upload still follows a
successful package build and live tunnel test. The overall build remains failed
if any platform fails. Retrying a failed platform can add its verified files to
the same immutable-version history without replacing existing assets. Legacy
rolling and other desktop release modes still require the complete matrix.

## Post-release APK smoke test

`.github/workflows/android-apk-smoke-test.yml` checks an APK after it is published: it finds the
release that holds the asset, compares the download with the expected SHA-256, runs `apksigner verify`,
then installs and launches the app on an emulator and fails if the process is not running afterwards
or left a crash. It takes no credentials because releases served from this repository are public.

Any release workflow can call it with `uses:` and pass `target_repository`, `release_asset` and
`expected_sha256`; `api_level`, `arch`, `target`, `release_tag` and `settle_seconds` are optional. It
can also be run by hand. A failure cannot unpublish the release; it fails the calling run.

`android-github-release.yml` calls it when the purpose profile sets `smoke_test: true`
(`smoke_test_api_level`, `smoke_test_arch` and `smoke_test_target` override the defaults). Only
one repository opts in today. ubuntu runners emulate x86_64: an APK with only arm64 native libraries
cannot install there.
