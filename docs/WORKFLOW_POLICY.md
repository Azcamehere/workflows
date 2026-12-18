# Generalized workflow policy

New GitHub Actions implementations for repositories owned by HereLiesAz are centralized in this repository.

## Scope

Only **public** repositories owned by HereLiesAz are registered, synced, and served by the gateway.
`sync-all-repositories.yml` excludes private repositories from discovery, and `sync_repository.py`
refuses to sync one directly even when targeted by hand. A private repository stays entirely off the
shared catalog; make it public first if it needs centralized workflows.

One narrow exception does not change that: the Worker's `/web-deploy` route builds a single commit
of a private repository when someone whose token can push to it asks, through `web-deploy.yml`, and
publishes only the build output. The repository is never registered, synced or given a webhook. See
[Web deploy (IDEaz)](../README.md#web-deploy-ideaz).

## Admission rules

A new target-repository workflow file is rejected by repository synchronization unless that workflow path is already registered. New capabilities must be submitted here first.

**Exception: CI.** A target repository may add its own CI at any time; declaring it with the `HereLiesAz/workflows/.github/actions/ci-report` action is enough. It is registered `local` with `ci: true`, runs in the target, and reports progress to the `ci-status` branch. See [CI runs in its own repository](../README.md#ci-runs-in-its-own-repository).

**Reviewed repository-bound workflows.** The controller can admit a reviewed workflow for a specific repository, path, and Git blob. When the workflow requires the target repository's own Actions environment, such as a GitHub Pages deployment, sync records it as local.

A reusable implementation that must run in the target's own context is kept here and called from such an admitted caller; the reviewed caller text lives in `docs/callers/`. See [Pinned assets and GitHub Pages](PINNED_ASSETS_PAGES.md).

A new workflow added to `.github/workflows/` in this repository must:

1. declare `# workflow-policy: generalized-v1`;
2. declare a generic `# workflow-purpose:`;
3. expose a required `target_repository` workflow-dispatch input;
4. avoid hard-coded target repository names and HereLiesAz package/application IDs;
5. parameterize repository-specific paths, branches, package/application identifiers, release names, and artifacts;
6. reuse names from `policy/workflow-policy.json` whenever an existing secret satisfies the requirement;
7. declare every referenced secret as `# required-secret: NAME | purpose`;
8. add a `policy_secret_preflight` job that reports a missing required secret by **name and purpose** before the actual work begins.

Existing workflow paths present when the policy was introduced are listed in `grandfathered_workflows`. They continue to work unchanged; the policy is not a cleanup excuse.

## Submission paths

- Use the **Generalized workflow submission** issue form for a new capability request.
- Use `templates/generalized-workflow.yml` when implementing it.
- Use `templates/repository-workflow-request.yml` in repository templates and new repositories to show the available menu without copying executable workflow implementations.

## Secret catalog

`policy/workflow-policy.json#secret_catalog` contains secret **names and purposes only**. It never contains secret values.

When no existing secret provides the required authority, add the new name and its purpose to that catalog and make the workflow fail explicitly if the secret is absent.


## Release and version policy

Release workflows are subject to the same centralization rule as build/test workflows.

When a project uses `MAJOR.MINOR.PATCH.BUILD` versions:

- allocate the BUILD number through the canonical version contract (`.github/actions/version-contract`; Android also uses `.github/actions/android-version`). `.github/actions/four-part-version` only formats a version from a checked-in baseline and a caller-supplied build number; it is not the allocator;
- use `.github/actions/patch-grouped-release` for Git tags and GitHub Release publication;
- keep exact four-part tags immutable;
- group build artifacts under the three-part patch Release (`MAJOR.MINOR.PATCH`);
- keep the full four-part version in asset names;
- never use clobber semantics to replace different bytes under an existing grouped asset name; and
- preserve exact-build tags when legacy one-build-per-Release objects are migrated.

Google Play publication goes through one workflow: the central `.github/workflows/android-play-release.yml`.
It builds and signs the App Bundle from the app's purpose profile, uploads it with its R8 `mapping.txt`
(resolved by `.github/actions/resolve-android-mapping`, which fails when none exists), releases to the
profile's tracks, and attaches optional localized "What's new" notes (`release_notes_dir`). Every Android
app publishes to Play by binding to that workflow; there is no separate Play publishing action, and
target workflows never upload to Play themselves or through third-party upload actions.

The central publisher's target-environment build job mints a **repository-scoped GitHub App
installation token** for source checkout and target-repository GitHub operations. Its version-contract
job runs outside that environment; using `secrets.GH_TOKEN` for both can silently select different
credentials because environment secrets override repository secrets. The central Play queue uses
the runner's own `github.token` (Actions read permission), while Gradle's GitHub Packages
dependencies keep their separate configured package credential. Play signing and service-account
credentials remain in the target-specific environment.

On a validated central `android-play-release.yml` publisher repair, the controller
examines recent failed Play statuses for active registered public repositories. It
replays **only failures at the source checkout step** through the existing gateway,
pinned to the current default-branch commit. Generated version-only `[skip ci]`
commits may intervene; a newer real code change, pending/successful Play status,
stale failure, or failure later in the release pipeline prevents replay. This
limits recovery to cases where the failed run never reached signing or Play.
The recovery script's own first merge also triggers this check. No new target
workflow or independent Play publisher is introduced.



Generalized Android, multi-platform, and artifact release families apply this automatically when the
resolved version is four-part. Non-four-part profiles retain their existing release behavior.

A target workflow may contain artifact-building logic that is genuinely target-specific, but it must
not duplicate central tag/grouping/version policy merely for convenience. See
[`RELEASE_VERSIONING.md`](RELEASE_VERSIONING.md).


## Workflow hygiene audit

`workflow-hygiene-audit.yml` (manual, read-only) takes a target repository and reports four kinds of finding.
`scripts/audit_workflow_hygiene.py` does the work and also runs in `validate-controller.yml`.

~~~
Category   Examples
---------  ----------------------------------------------------------------------------------------
legacy     retired entries; stale `local` entries; dispatching central proxies; legacy file names
disabled   `blocked`/`disabled` entries; GitHub `disabled_*` states; stale `disabled_workflows` lines
deleted    `obsolete` entries; GitHub `deleted` state; snapshots nothing references; dangling sources
duplicate  one central workflow bound twice; identical sources; same trigger and same steps; same purpose
~~~

Run it by hand with the target's immutable id and sha. `fail_on` is `none` (report), `integrity`
(fail only on dangling `active` sources and unreferenced snapshots) or `any`.

CI gates on **integrity** findings in the central registry only, so a deleted workflow can never leave
a dangling reference or an orphaned snapshot behind. The other categories are advisory by design:
retired entries are deliberate markers, and a `local` entry may be waiting on a real blocker.

A snapshot counts as referenced when any manifest entry, in any repository, names it.

### What "functionally duplicate" means

A workflow's **functions** are what it does, not when it runs or how it is set up: the actions it
calls and the substantive commands its scripts run (`gh release`, `gradle:bundleRelease`, `npm publish`,
`keytool`, …). Setup plumbing (checkout, toolchains, caches, artifact hand-off), shell builtins and text
munging are ignored, as are heredoc bodies and multi-line strings. Each local workflow's function set is
compared with every centralised workflow's:

~~~
Local vs central                         Finding                                   What to do
---------------------------------------  ----------------------------------------  -----------------------------------------------
local ⊆ central (uses all or only part)  functionally duplicates <central>         delete the local one; request the central one
local ⊋ central (central ≥ 3 functions)  does everything <central> does, plus      add the extras to <central> (generalised,
                                         N extras                                  behind a profile), then delete the local one
~~~

Covered beats extends: if a central workflow already performs everything the local one does, the local
one is a duplicate even if it uses only a fraction of it. Ties go to the tightest central fit; for
extends, to the central workflow with the most functions. A central workflow under three functions is never
an extends target, because it would match almost anything. Target CI (`ci: true`) and trackers are never
compared. Local entries in the registry are compared through their stored snapshots.

A third kind covers **partial** duplication: some functions match but neither workflow contains the
other. It needs at least `min_shared` shared functions making up `min_ratio` of the smaller workflow, and
it is also checked between two local workflows of one repository and between two central workflows
(`--central`). Partial findings are `info`: they ask for a decision, not an automatic merge.

### The same sort of output

Commands compare *how* workflows are written. A second comparison looks at *what they produce*, so a
release action, `gh release create` and a raw `curl` to the Releases API all count as the same sort of
output. `scripts/workflow_effects.py` maps every spelling to one canonical, hierarchical **effect**
(`release.publish`, `build.apk.release`, `deploy.pages`, `publish.npm`, …) and coarsens effects to
**output kinds** (`build.apk`, `release.publish`, `deploy.pages`). It is a similarity, not an equality:
two workflows need not do exactly the same thing.

~~~
Setting (policy thresholds)  Default  Meaning
---------------------------  -------  ----------------------------------------------------------------
output_depth                 2        how coarse a "sort of output" is: 2 = build.apk, 1 = build
min_output_kinds             2        output kinds two workflows must share
min_output_similarity        0.6      shared kinds / all kinds across both (Jaccard); >= 0.8 is a warning
~~~

Findings have kind `similar-output` and name what both produce, what only each side produces, and what
to do. Exact command coverage (`covered`, `extends`) outranks it, and it subsumes a `partial` finding
against the same central workflow. Output kinds present in many workflows are ignored by the same
prevalence cut-off as functions.

**Trace mode** (`--trace`, or `trace` in a policy) also *runs* each `run:` script against recording shims
and compares what it actually invoked. That sees through loops, variables and wrapper functions the static
parser cannot read. Scripts are only run inside a throwaway directory whose PATH holds shims for every
network and deploy tool; a script is refused, and never run, if it names any absolute path other than
`/dev/null`, nests a shell, uses `eval`/`exec`/`sudo`, re-points `PATH`, or fails `bash -n`. Refused
scripts fall back to the static comparison.

### Filtering

Overlap analysis is noisy by nature, so it is filtered in layers. `policy/workflow-hygiene.json` holds
the defaults, and CLI flags override them.

~~~
Layer                  Mechanism
---------------------  --------------------------------------------------------------------------------
what counts            only known tools and local scripts are functions (`extra_tools` adds more);
                       `ignored_functions` (globs, e.g. "curl", "gh api") never count
automatic              a function present in more than `max_prevalence` (25%) of the workflows is
                       infrastructure and is ignored for partial overlap
thresholds             `min_shared` (3), `min_ratio` (0.5), `min_central_size` (3, extends only)
reviewed decisions     `accepted`: {workflow, central?, reason}; the reason is mandatory. Suppressed
                       findings are counted in the report, never silently lost
ignored                `ignored_workflows`: globs against `path` or `owner/repo:path`
output                 --category, --kind, --min-severity, --only-repository, --only-path, --limit;
                       results are ranked by severity, then score
~~~

Integrity findings (dangling `active` sources, unreferenced snapshots) bypass every filter, and a
malformed policy file is an error rather than a silent fallback to defaults.

This is a structural heuristic, so these findings are advisory: read the extras before merging them.
