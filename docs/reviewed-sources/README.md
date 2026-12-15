# Reviewed target sources

Each file here is the exact text of a workflow a target repository installs so the central controller can bind it. Admission is by sha256 of the file (`scripts/semantic_catalog.py`, `SEMANTIC_WORKFLOWS[...].source_hashes`, with the run profile in `PURPOSE_PROFILES`). The trigger in the file is the contract; the central workflow does the work, and sync replaces the target file with a tracker.

| File | Target | Central workflow |
| --- | --- | --- |
| `otherwise-publish-npm.yml` | `HereLiesAz/otherwise` | `node-package-publish.yml` |
| `otherwise-publish-pypi.yml` | `HereLiesAz/otherwise` | `python-package-publish.yml` |
| `otherwise-publish-kotlin.yml` | `HereLiesAz/otherwise` | `maven-package-publish.yml` |
| `infinite-prompts-desktop-release.yml` | `HereLiesAz/infinite-prompts` | `multi-platform-app-release.yml` |
| `rifling-android-github-release.yml` | `HereLiesAz/rifling` | `android-github-release.yml` |

Changing a file here changes its hash: update the catalog in the same pull request.

## python-package-publish

Builds each directory in the profile's `package_dirs` (dependencies first) with `python -m build`, checks it with `twine check`, and uploads with `--skip-existing` so a retry is safe. Upload uses PyPI trusted publishing only: the run's OIDC identity is exchanged for a short-lived upload token, so no long-lived PyPI token exists. On pypi.org, each project needs a trusted publisher naming this repository, the workflow file `python-package-publish.yml`, and the environment named after the target repository (for `HereLiesAz/otherwise`: `otherwise`). For a project that does not exist yet, register a pending publisher.

## Rifling Android GitHub Release

Manual release trigger only. The existing central Android GitHub Release executor allocates the version, builds :app:assembleRelease with JDK 21 and Android SDK 37, injects signing arguments and publishes the APK using the shared patch-grouped release contract. The target-named central environment must provide KEYSTORE_RAW, KEYSTORE_PASSWORD, KEY_ALIAS and KEY_PASSWORD. Signing credential presence and a successful release have not yet been verified. Install the exact reviewed source in the target only after catalog admission, then run the normal repository sync dry run and real sync.

## Infinite Prompts desktop release

The exact reviewed trigger uses the existing multi-platform executor, with canonical shared Android/desktop version allocation and patch-grouped release. The standalone desktop project builds with the repository's Android Gradle wrapper using `-p desktop`, tests before packaging on Linux, Windows, and both macOS architectures, and passes the full allocated version to `versionNameOverride`. Partial builds do not publish. Native launch and signing/device acceptance still require the target repository's release review; catalog admission does not establish that a package has passed.
