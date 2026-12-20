# Worker security notes

## Remote-run callback tokens

`/remote-run/start` issues an HMAC token that remote compute (for example Kaggle) presents once to
`/remote-run/callback` when it finishes. Tokens default to 4 hours and are capped at 8 hours
(`callback_ttl_seconds` in a purpose profile; larger requests are clamped). Each token carries a
random `jti`.

The Worker has **no storage binding**, so it cannot by itself make a token single-use. To enable
that, an owner must create a Workers KV namespace and bind it as `REMOTE_RUN_JTI` in the Worker's
configuration; the callback then consumes each `jti` once and answers `409` on replay. KV is
eventually consistent, so this narrows replay rather than making it atomic. Until it is bound, the
short TTL is the only bound on replay.

### Superseded runs

A rerun or retry for the same target commit uploads to the same SHA-derived kernel and reports the
same commit status, while the earlier run's token stays valid until it expires. With `REMOTE_RUN_JTI`
bound, `/remote-run/start` records the latest run for each status (key
`remote-run-latest:<target repository>:<check SHA>:<workflow path>`): the central run id and attempt,
taken from the caller's verified OIDC token, plus the issued token's `jti` and expiry. A callback
whose token is not the recorded one, from a run that is not newer, is refused with `409` before
anything is dispatched, so a late result from an older run cannot overwrite the newer run's status
or cancel its finalizer. A start for a run older than the recorded one is refused with `409` too. The
record lives two days past its token's expiry, so a late callback still finds it.

### Runs that never report

A kernel that is killed (timeout, out of memory), never starts, or exhausts its callback retries
never calls back, and the commit status would stay pending. The Worker's hourly cron (`17 * * * *`,
`triggers` in `wrangler.jsonc`) lists the `remote-run-latest:` records and, for each still pending
ten minutes after its token expired, dispatches `remote-run-result.yml` with `remote_state: failure`
and the description "No result before the run's token expired." (no release is published). A
record is marked `reported` when its callback is accepted and `expired` once the sweep has failed
it, so neither is touched again; a dispatch that fails leaves it pending for the next hour.

Both depend on the `REMOTE_RUN_JTI` binding. Without it every callback with a valid token is
accepted and nothing is swept, as before. KV is eventually consistent, so a start and a callback (or
two starts) within about a minute of each other can still race.

## Webhook de-duplication

With a `WEBHOOK_SEEN` KV namespace bound, `/webhook` accepts a given signed body once per day. The
key is the SHA-256 of the body, not the `X-GitHub-Delivery` header, which the signature does not cover.
KV has no compare-and-swap, so this stops replays and floods, not races, and a body is claimed before it
is dispatched. Without the binding nothing is deduplicated.

The remote-run callback token is single-use when `REMOTE_RUN_JTI` is bound: it is checked first and
recorded only after the finalizer dispatch succeeded, so a malformed or failed first attempt does not
burn it.

## Error bodies

GitHub API failures are written to the Worker log; callers see only `GitHub API failed (<status>)`.

## Runnerless webhook routing

The deployment generator validates each active binding using the same policy and declared-input
contract as the Python dispatcher. A signed repository event is accepted only for its registered
immutable owner and repository. The direct planner compares the live manifest and source, policy,
and destination Git blob identities with the compiled catalog; a mismatch uses the existing
authoritative gateway rather than stale permissions or input contracts. Fork PRs never enter
central secret-bearing executors. The queue namespace is an internal Durable Object binding, not
a public API. The signed-body digest and envelope are written together before acknowledging
ingress. No webhook-supplied executor path is accepted.

Dispatch intent is durable before any executor POST. Confirmed 404/429 refusals can be retried;
an ambiguous response is quarantined instead of risking duplicate publication. Inspect Worker
logs and the repository Durable Object's `failed:` keys (seven-day retention) before replaying
an uncertain event. Failed outcome-binding writes retry independently. Normal direct routing never
starts an Actions intermediary; manual, scheduled and stale-contract compatibility routes retain
the legacy dispatcher.
