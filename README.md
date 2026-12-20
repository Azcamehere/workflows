# Dedicated secondary workflow executor

This fork supplies overflow capacity for reviewed CodeQL scans only. **It is not a controller or a registry.** The [primary repository](https://github.com/HereLiesAz/workflows) owns routing, releases, signing, deployment and credential issuance. See the authoritative [commissioning and recovery instructions](https://github.com/HereLiesAz/workflows/blob/main/docs/SECONDARY_EXECUTOR.md).

- Only `.github/workflows/codeql-scan.yml` may run; the other inherited workflow files are preserved under `.github/disabled-workflows/`.
- Do not sync or merge the entire upstream main branch into this fork. Update only the reviewed CodeQL workflow blob by a dedicated commit; a stale or changed blob makes the Worker use primary instead.
- Do not copy primary secrets. The signed secondary lifecycle webhook and scoped OIDC tokens use the primary controller's authority, and the Worker reports to the original repository's [outcome and progress records](https://github.com/HereLiesAz/workflows/blob/main/docs/WORKFLOW_OUTCOMES.md).

The following inherited README is a historical upstream snapshot, not instructions to operate this executor. Follow the current primary documentation instead.

---

# workflows

Central shared workflow catalog and secure execution gateway for repositories owned by `HereLiesAz`.

This repository exists to reuse **workflow implementations as well as credentials**. Centrally managed target repositories do not need controller-generated workflow files. Repository events arrive through one signed GitHub webhook, the gateway matches those events against the registered original `on:` contracts, and canonical implementations execute here. Workflows that are not yet safe to centralize remain local only until their blocker is resolved.

## Architecture

```text
Target repository event
        │
        ▼
GitHub repository webhook (HMAC signed)
        │
        ▼
Cloudflare Worker · workflows.hereliesaz.workers.dev
        │ verified webhook → durable repository FIFO
        │ exact original trigger matching and direct dispatch
        ▼
shared/catalog workflow
        │
        ▼
target operation + commit status
```

The central sync registers one repository webhook through the Worker. The Worker verifies GitHub's webhook signature and immutable repository ownership before dispatching the central gateway. It then forwards an event only when some **active** registered workflow of that repository is triggered by that event name and its deployed routing filters cannot rule out a match (default-branch pushes that may change workflow setup are retained for re-sync); every other event, e.g. `workflow_run`, `release`, `check_*`, or anything from an unregistered repository, is dropped with `202 {ok: true, ignored: true, reason}` and never costs a gateway run. That decision uses `worker/src/event-consumers.js`, generated from `registry/` by `scripts/generate_event_consumers.py` (see [Repository onboarding](docs/REPOSITORY_ONBOARDING.md#worker-event-filter)). The Worker now compiles the authoritative registry bindings, original trigger filters, destination input schemas, and reviewed purpose profiles at deployment, then routes signed webhooks directly to the actual executor. It validates the live manifest and Git blob identities before using the compiled contract. Each accepted delivery is durably queued per repository (SQLite Durable Object); duplicate signed bodies are suppressed for 24 hours. A burst no longer creates an Actions gateway run per delivery, and no runner waits for the next runner. Different repositories route independently. If a deployment is behind the registry or executor contract, the existing authoritative gateway remains a compatibility path; later queued work waits outside Actions until that fallback run terminates. Human invocation and exact scheduled ticks retain their existing gateway entrypoints. Shared workflows re-validate the target repository before privileged execution.

The queue persists dispatch intent before each non-idempotent GitHub POST and records the API-returned run ID in the existing outcome ledger. It retries confirmed throttling and missing-executor responses, and retries outcome bindings independently. A response lost after sending a POST cannot safely be replayed: failed or ambiguous intents are retained in the repository's Durable Object for seven days and identified in Worker logs, while later events continue. A persistently failing plan is likewise quarantined after five attempts. An existing run already queued under the previous gateway is not silently cancelled or replayed.

The legacy OIDC `/dispatch` endpoint is retained only while old proxies are being removed; it is not the steady-state trigger transport.

Runtime results are reported back to the target SHA using **commit statuses**, mirrored as **Check Runs** (`scripts/target_check_run.py`) so agents and integrations watching the target wake on `check_run` events; a failed Check Run lists the failed jobs and steps and carries the tail of the first failed job's log. Statuses stay authoritative: Check Runs need the `GH_APP_ID` / `GH_PRIVATE_KEY` GitHub App (with `checks: write` on the target) and are best effort. Release and deploy workflows (path or name matching `release|deploy`) also keep one open `central-run-failure` issue per workflow in the target: opened on the first failure, commented on each repeat; successes never touch issues (the App also needs `issues: write`). Re-apply to committed central workflows with `python scripts/target_check_run.py .github/workflows/*.yml`. Each target keeps a tracker per centralized workflow at its original path, listing what it uses. A tracker is one seconds-long job that names the commit status carrying the central result; it never waits on the central run, so it never holds a runner the central run needs.

## Repository workflow outcomes

Repository synchronization maintains an outcome-badge section in each registered repository's
`.github/workflows/README.md`. It preserves existing content outside the managed markers and never creates a competing landing-page README.
A badge represents the latest completed real run, not a hand-off tracker. See
[workflow outcomes and repository-local logs](docs/WORKFLOW_OUTCOMES.md). Central log archives live on the original repository’s data-only `workflow-outcomes` branch. The existing Worker writes them directly without starting another Actions job. Agents can subscribe to runnerless lifecycle and log-delivery updates at `/workflow-events/<repository-id>` with an authorized GitHub bearer token, using WebSockets and replay cursors. See [live progress subscriptions](docs/WORKFLOW_OUTCOMES.md#live-progress-subscriptions).

## Duplicate run cancellation

Signed `workflow_run` webhooks trigger the same policy for each **registered repository's**
local Actions and for identifiable centralized executions. On a new run of the
same action in the same repository, older pending/queued runs are **force-cancelled
immediately**, without first calling the slower ordinary cancellation endpoint.
For older running runs, the Worker takes up to five most recent valid successful
durations (from `run_started_at` to `updated_at`). With at least three,
it force-cancels only if elapsed runtime is **strictly less than half** their
arithmetic mean. Without those data, it lets the running job finish.

The worker matches a registered repository's local runs by immutable workflow ID,
repository, event and head ref (head repository and branch): a run supersedes only an
older run of the same workflow for the same event on the same branch, so concurrent pull
requests and `main` never cancel each other. A run without a head branch or event is left
alone. Centralized multi-tenant workflows instead use their immutable outcome binding: target repository,
original workflow path, event/action, full ref and base ref. Two source workflows sharing one
executor and display title cannot cancel each other. A legacy binding lacking this evidence is
left alone; running cancellation resumes after three valid successful durations for the identity.
A repository or registry sync is keyed by its run-name, which names its target, so syncs
of different repositories never cancel each other. This repository's own controller workflows
collapse to their newest run, except a pull request's
run, which supersedes only an older run for the same branch. Older duplicates are looked for in the newest
100 runs and through paginated queued, pending, waiting, requested and in-progress listings.
The Worker re-reads a candidate immediately before cancellation and reevaluates the halfway threshold. A title without a reliable origin is left alone. The central gateway
envelopes carry distinct events and are excluded: cancelling one would silently
drop its unmatched event. Self-managed and private repositories without a
controller webhook remain outside this policy. On subsequent repository synchronization, the controller rewrites
registered local workflows' GitHub-native `cancel-in-progress` settings to
`false` when the YAML can be changed without touching unrelated content.
Unregistered/private/self-managed workflows and ambiguous local syntax cannot
be migrated automatically; they retain their original GitHub behavior. The API can accept a force-cancel
request before GitHub actually terminates the runner.

## CI runs in its own repository

CI is the exception to central execution: every project runs its own CI in its own repository, so fundamental testing is never blocked, queued or delayed by central capacity, the gateway, or this repository's health. The controller only **records** what that CI reports, on the orphan branch [`ci-status`](https://github.com/HereLiesAz/workflows/tree/ci-status) (no workflow files, so its commits start nothing):

~~~text
target CI run (runs in the target repository)
   ├─ workflow_run / workflow_job webhook ─┐     (automatic, no target code)
   └─ optional ci-report step (OIDC) ──────┤     (custom summary/data)
                                           ▼
                          Worker · worker/src/ci-status.js
                                           ▼
           ci-status branch · repositories/<repository_id>.json (last 20 runs, per job progress)
                                           ▼
           ci-status-dashboard.yml (every 15 min) → ci-status/README.md
~~~

- A workflow is **target CI** (`status: local`, `ci: true` in its manifest entry) when it calls `HereLiesAz/workflows/.github/actions/ci-report`, or when the catalog would otherwise bind it to `ci-validation.yml`, whatever its triggers. CI and dependency submission always run from the target repository's own Actions (dependency submission is already a central-execution blocker).
- The sync restores a target CI workflow's original source over its tracker and never blocks a new one under the submission policy. Secrets it references are listed in the entry's `required_secrets`; they must exist in the target repository.
- `scripts/generate_event_consumers.py` lists each repository's target CI under `ci` in the Worker's map; the Worker records those `workflow_run`/`workflow_job` deliveries and never forwards them to the gateway.
- Reporting failures never affect the run: the webhook is out-of-band, and the `ci-report` action turns every error into a warning.

Optional explicit report, as the last step of a CI job:

~~~yaml
permissions:
  contents: read
  id-token: write   # the run's OIDC token authenticates the report; no secret needed
steps:
  # ... build and test ...
  - if: always()
    uses: HereLiesAz/workflows/.github/actions/ci-report@main
    with:
      summary: 128 passed, 0 failed
      data: '{"passed": 128, "failed": 0}'
~~~

## App reports

Apps report into their own repository's issues through the Worker, authenticated by a per-app key
that ships in the APK (a spam filter, not a secret; the bounds are the allowlist, package match, size
limits and sanitizing):

- `POST /crash-report/<repo>` (`worker/src/crash-report.js`): ACRA crash/ANR reports, deduplicated
  into one issue per crash signature (found through the issues listing by `crash-<signature>` label,
  not the lagging search index). Reported text is escaped against Markdown, HTML, `@mention` and
  link injection.
- `POST /test-report/<repo>` (`worker/src/test-report.js`): on-device test runs. One issue per
  tested build (`device-test-<build>`, found through the issues listing, not the lagging search
  index; when two first reports race, the newer issue closes as a duplicate of the older), one
  comment per run, updated in place when the same run reports again; the log keeps its newest lines.
  A report may carry `tables` (title, columns, rows of plain text; bounded and escaped), rendered in
  place of the checks table when it has no checks (a tuning sweep). Both routes are rate limited
  per client when a `WEBHOOK_SEEN` KV is bound; the run's comment is looked up across up to ten
  pages of comments.
  Allowlisted apps: `TEST_REPORT_APPS`.

## Web deploy (IDEaz)

IDEaz publishes a web project without the project carrying any workflow, and without its
repository being public or registered:

~~~text
IDEaz: write .gitignore → commit → push to the project's own private repository
   └─ POST /web-deploy {repository, sha}   Authorization: Bearer <the user's GitHub token>
          ▼
Worker · worker/src/web-deploy.js
   checks the token itself can write to the repository (a read, then a write probe that
   cannot succeed; never stored or forwarded),
   that the repository is owned by HereLiesAz and reachable by the App, and that the commit exists
          ▼
web-deploy.yml (workflow_dispatch here)
   build job:  check out the commit, npm ci/install + npm run build (or copy an allow-list of
               static file types from a no-build site), strip secret-shaped files and
               _worker.js/_routes.json/functions/, upload only the output (no deploy credential)
   deploy job: pinned wrangler pages deploy → https://<derived project>.pages.dev
          ▼
commit status `ideaz/web-deploy` on the pushed SHA (target_url = the site), which IDEaz polls
~~~

- Every accepted request has a status from the start: the Worker sets `ideaz/web-deploy` to
  `pending` ("Queued for a central build.") on the SHA before it dispatches. The workflow keeps one
  pending run per repository, so a third request replaces the second before it starts (and the
  Worker's duplicate cancellation can stop a started one); the run that does start closes every SHA
  in its commit's last 50 ancestors still `pending` as `error`, "Superseded by <newer sha>". A
  superseded request for a commit outside that history (another branch) is not closed. The App
  needs Commit statuses read and write on the repository; without them the route still dispatches,
  but neither the queued status nor `site_url`'s rename lookup is available.

- The route answers `202 {ok, repository, sha, status_context, site_url}`; `site_url` is known
  before the build finishes because the Pages project name is derived from the repository
  (`pagesProjectName`: `ideaz-<slug>-<repository id in base 36>`). The workflow re-derives the
  same name from the repository id; it is not a dispatch input.
- A rename keeps the site. The last segment of the name (the repository id) never changes, so the
  deploy job lists the Cloudflare account's Pages projects and reuses the one ending in it (the most
  recently deployed, if several); only a repository with none gets a project under its current
  name. The Worker has no Cloudflare credential, so for `site_url` it reuses the site of the latest
  successful `ideaz/web-deploy` status in the commit's last 50 ancestors (`pagesProjectFor`), and
  falls back to the derived name; the final status's `target_url` is always the real site.
- This repository is public, so build logs of a private project are world-readable. The run takes
  only opaque inputs and masks names and SHAs, but read
  [docs/WEB_DEPLOY_SECURITY.md](docs/WEB_DEPLOY_SECURITY.md) for the exposure that remains.
- Cloudflare Pages, not GitHub Pages: GitHub Pages cannot serve a private repository on a free
  plan, and publishing from the repository itself is what used to expose `.env` files and history.
  Only the build output leaves the runner.
- The caller's GitHub token is sent to this Worker (over HTTPS) and used for two calls: a read of
  the repository and a write probe, `POST /repos/{owner}/{repo}/git/refs` for
  `refs/ideaz-web-deploy/write-probe` at the all-zero SHA. The read's `permissions.push` is the
  user's role, not the token's grant (a read-only fine-grained token of a user who can push still
  reports `push: true`), so only the probe's `422` (the token passed GitHub's permission check and
  reached validation) admits the request; `403`/`404` and anything else are refused. The probe can
  never create a ref: no ref can point at a SHA that names no object, and the name is no branch or
  tag. The token needs Contents: write. It is never stored, logged or forwarded.
- Only repositories owned by HereLiesAz are served (the central credentials and App are the owner's);
  anyone else gets `403` and IDEaz says so. The App must be installed on the private repository.
- This does not register or sync the repository; see the scope note in
  [Generalized workflow policy](docs/WORKFLOW_POLICY.md#scope).

## Workflow policy and repository templates

New workflow implementations must be submitted to this repository and generalized for reuse before they are allowed into a target repository. See **[Generalized workflow policy](docs/WORKFLOW_POLICY.md)**.

Release/version semantics are also centralized. See **[Central release and version policy](docs/RELEASE_VERSIONING.md)**. Four-part builds keep immutable exact-build tags while their artifacts are grouped under one patch-level GitHub Release.

Repository starters:

https://github.com/HereLiesAz/workflows-starter-template
- `HereLiesAz/workflows-starter-template` — general/meta repository
- `HereLiesAz/android-app-template` — Android + Compose
- `HereLiesAz/compose-multiplatform-template` — Compose Multiplatform with Android and desktop entry points
- `HereLiesAz/react-app-template` — React + TypeScript + Vite
- `HereLiesAz/gradle-library-template` — Kotlin/JVM library for GitHub Packages and JitPack

Each template carries `.github/workflow-request.yml`, a non-executable menu/request file. Executable implementations stay centralized here.

## Adding another repository

New public repositories need no action: **Sync repository workflows** runs hourly, registers any repository without a registry entry, and runs its push workflows once so nothing that happened before registration is missed. To run a registered workflow by hand, start **Central workflow gateway** with the repository name and, if it has more than one, the workflow's file or display name.

See **[Repository onboarding](docs/REPOSITORY_ONBOARDING.md)** for the complete conversion procedure, safety rules, classification model, smoke-test process, rollback procedure, and the checklist we will use for every repository.

The normal migration flow is:

1. inventory the target repository's workflows, variables, local actions, and scripts;
2. ensure the central controller has the required repository access and workflow credentials;
3. run **Sync repository workflows** with `dry_run: true`;
4. review every workflow classification and identify obsolete automation;
5. add repository policy for workflows that should be removed rather than migrated;
6. run the sync with `dry_run: false`;
7. verify the target has a tracker for every centralized workflow, no dispatching proxy, and inspect any intentionally local blockers;
8. exercise at least one centralized workflow end to end through the repository webhook;
9. remove duplicated target credentials only after runtime verification succeeds.

The real sync registers or refreshes the target repository webhook at `https://workflows.hereliesaz.workers.dev/webhook` before removing any old proxy, so a failed gateway registration leaves the target untouched.

## Workflow catalog model

The synchronizer uses four outcomes:

| Outcome | Purpose |
| --- | --- |
| Curated catalog | Known canonical implementations such as Glee, Context Backup, and Clear Cache |
| Reviewed semantic catalog | Workflows that accomplish the same job share one named implementation after semantic review; hashes are only change-detection guards |
| Library | `workflow_call` helpers that stay available as reusable source components |
| Local | Repository-bound workflows whose behavior would change or become unsafe if executed from this repository |

Current curated implementations are:

- `.github/workflows/catalog-jules-glee.yml`
- `.github/workflows/catalog-context-backup.yml`
- `.github/workflows/catalog-clear-cache.yml`

Per-repository source state and bindings are stored under `registry/<repository-id>/`. Equivalent behavior is bound to one purpose-level workflow; repository-specific executors are kept only when the behavior is genuinely unique or still awaiting semantic review.

## Research corpus acquisition

`.github/workflows/research-corpus-acquisition.yml` is manually dispatched. It checks out a public HereLiesAz repository at an exact SHA, runs one Python script from it under `research/` (or another `script_prefix`) with caller-supplied string arguments, and uploads the script's output directory as a short-lived artifact. `scripts/run_acquisition.py` enforces the bounds: no shell, no tokens in the script's environment, a hard timeout (1-180 minutes), and only `.tsv`, `.json` and `.jsonl` files up to 50 MiB. Raw pages or media fail the run. Nothing is committed or released automatically.

~~~sh
gh workflow run research-corpus-acquisition.yml --repo HereLiesAz/workflows \
  -f target_repository=OWNER/REPOSITORY -f target_repository_id=ID -f target_sha=SHA \
  -f script=research/corpora/stm_fulltext.py -f arguments_json='[]'
~~~

## Reviewed source promotion

`.github/workflows/reviewed-source-promotion.yml` runs a repository's reviewed source generator on that repository's own schedule and opens one pull request with the generated files from a single automation branch. It never merges, publishes or signs; the target's own review and package pipeline stay the gate. The generator lives in a public HereLiesAz repository named by the purpose profile and is fetched as data without a token, and the target and generator code run in steps that hold no token (the central `GH_TOKEN` is read only by the checkout, which does not persist it, the open-pull-request lookup, and the final push). A source is bound to it through `scripts/semantic_catalog.py` (`SEMANTIC_WORKFLOWS` plus a `PURPOSE_PROFILES` entry); the sync then writes the registry source and manifest entry. The profile keys are listed in the workflow header.

## Repository-local scripts and actions

Project-specific `scripts/` and local composite actions stay in their target repositories. Central jobs that need them check out the originating repository at the originating SHA, keeping those dependencies version-locked to the target commit.

The synchronizer blocks a workflow if it tries to use a repo-local script/action before a full target-repository checkout.

Dependencies that are part of a **shared workflow implementation** should live here alongside the shared workflow instead of being copied into every target repository.

The same rule applies to cross-repository release policy. Shared release families publish through the
reusable `patch-grouped-release` action here rather than copying tag/release shell logic into target
repositories. Their versions come from the family itself: Android from `version-contract.yml` and
`android-version`, multi-platform and artifact releases from the purpose profile's prepare or version
command. `four-part-version` is the reusable derivation for workflows that read a checked-in
four-part baseline; the shared families do not call it.

## Controller workflows

- `sync-repository.yml` — manually scans and binds one target repository to the shared catalog.
- `gateway.yml` — receives verified dispatches from the Worker and routes them to the registered shared workflow.
- `web-deploy.yml` — dispatched by the Worker's `/web-deploy` route; builds one commit and publishes its output to Cloudflare Pages.
- `pinned-asset-vendor.yml` and `pages-actions-deploy.yml` — caller-local reusable workflows a target calls from one admitted caller: vendor pinned binary assets as Git blobs, then build and deploy to the target's own GitHub Pages. See [Pinned assets and GitHub Pages](docs/PINNED_ASSETS_PAGES.md).
- `validate-controller.yml` also redeploys the Worker (`wrangler deploy --config wrangler.jsonc`) on a push to `main` that changes Worker code, registry triggers or the routing generator. The deployment regenerates the detailed filters from that exact checkout.
- `validate-controller.yml` — validates controller code and generated workflow behavior.
- `ci-status-dashboard.yml` — renders the `ci-status` branch dashboard from what target CI reported.

Always run a **dry sync first** for a new repository. A repository is not considered converted until every classification has been reviewed and at least one centralized runtime path has been proven end to end.
## Secret exposure and what protects it

Repository-level secrets of this repository (`GH_TOKEN`, `GH_APP_ID`, `GH_PRIVATE_KEY`,
`CLOUDFLARE_API_TOKEN`, …) are readable by **any workflow run on any branch** of it. Anyone who can
push a branch here can add an `on: push` workflow on that branch, or dispatch an existing workflow at
that branch with modified scripts, and read every repository-level secret. No workflow file can
prevent that, because the attacker controls the file. Only repository settings can:

1. **Rulesets** (Settings → Rules → Rulesets): restrict branch creation and updates to the owner
   (or require pull requests for every branch, not only `main`), and block force-pushes and deletion
   of `main`. That keeps untrusted code from ever running with this repository's secrets.
2. **Environments with deployment branch policies** (Settings → Environments): move a secret out of
   the repository level into an environment that allows only `main` (or protected branches). A job
   then gets it only when it declares that `environment:` **and** runs from an allowed branch.
   `android-play-release.yml`, `android-github-release.yml`, `azp-package-release.yml`,
   `azphalt-registry-sync.yml` (signing) and `cloudflare-worker-deploy.yml` already run their
   privileged jobs in a per-target environment; set a branch policy on each and keep Play, signing
   and deploy credentials there, not at repository level.
3. Keep the gateway, version-contract and check-start credentials (`GH_TOKEN`, `GH_APP_ID`,
   `GH_PRIVATE_KEY`) scoped as narrowly as the PAT/App allows. Those jobs deliberately run without
   an environment: environment secrets override repository secrets of the same name, which once
   made the version-contract job silently pick a different `GH_TOKEN` (see
   [Generalized workflow policy](docs/WORKFLOW_POLICY.md)). Adding `environment:` to them without
   also moving the secrets and setting a branch policy would protect nothing.

Every central dispatch (Worker, gateway, sync) targets `ref: main`, so a branch policy of "`main`
only" does not affect normal operation.

Public app sharing can use `GET /download/<repository-name>` on the gateway. Each request resolves the latest regular GitHub release for a public HereLiesAz repository and redirects to its release APK. Private releases require authentication at GitHub and are unavailable through this route. The lookup uses GitHub's unauthenticated API (60 requests an hour per egress IP), so a successful lookup is reused for 60 seconds (`worker/src/release-lookup.js`: in the isolate, and through the Cache API, which only takes effect on a custom domain, not on workers.dev); a new release can take up to a minute to be served, and a failed lookup is not reused. Redirect responses use `Cache-Control: no-store`.
