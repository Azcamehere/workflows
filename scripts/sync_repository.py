#!/usr/bin/env python3
from __future__ import annotations

import copy
import re
import time
import urllib.parse

try:
    from . import sync_repository_catalog as core
    from .sync_repository_catalog import *  # noqa: F401,F403
except ImportError:
    import sync_repository_catalog as core
    from sync_repository_catalog import *  # noqa: F401,F403

try:
    from .repository_workflow_mode import activate as activate_repository_mode
    from .repository_workflow_mode import finalize_manifest, scope_manifest_text
except ImportError:
    from repository_workflow_mode import activate as activate_repository_mode
    from repository_workflow_mode import finalize_manifest, scope_manifest_text

try:
    from . import generate_event_consumers as event_consumers
except ImportError:
    import generate_event_consumers as event_consumers

try:
    from .target_check_run import ISSUE_WORKFLOW_RE, add_target_check_steps
except ImportError:
    from target_check_run import ISSUE_WORKFLOW_RE, add_target_check_steps

try:
    from .version_contract import (
        Version,
        parse_state,
        render_properties,
        state_payload,
        version_from_properties,
        version_from_text,
    )
except ImportError:
    from version_contract import (
        Version,
        parse_state,
        render_properties,
        state_payload,
        version_from_properties,
        version_from_text,
    )


try:
    from .workflow_outcomes import stage_readme, controller_readme_commits, optional_readme, README_PATH, LEGACY_README_PATH, AGENTS_PATH
except ImportError:
    from workflow_outcomes import stage_readme, controller_readme_commits, optional_readme, README_PATH, LEGACY_README_PATH, AGENTS_PATH


_base_compile_central = core.compile_central
_base_build_proxy = core.build_proxy
_base_sync_repository = core.sync_repository

# Every centralized workflow keeps a tracker at its original target path: the
# repository's .github/workflows is the list of central workflows it uses, and each
# tracker mirrors its central run's result into the repository's own Actions tab.
TRACKER_MARKER = "# central-run-tracker: HereLiesAz/workflows\n"


def _rewrite_expression_string(text: str) -> str:
    # Rewrite standalone workflow inputs/vars, but leave github.event.inputs.* and
    # github.event.vars.* intact until github.event itself is translated below.
    # Otherwise github.event.inputs.foo becomes the syntactically invalid
    # fromJSON(inputs.target_event_json).fromJSON(inputs.target_inputs_json).foo.
    text = re.sub(
        r"(?<![A-Za-z0-9_./-])inputs\.([A-Za-z_][A-Za-z0-9_-]*)",
        r"fromJSON(inputs.target_inputs_json).\1",
        text,
    )
    text = re.sub(
        r"(?<![A-Za-z0-9_./-])vars\.([A-Za-z_][A-Za-z0-9_-]*)",
        r"fromJSON(inputs.target_vars_json).\1",
        text,
    )
    for old, new in sorted(core.CONTEXT_REPLACEMENTS, key=lambda pair: len(pair[0]), reverse=True):
        text = text.replace(old, new)
    if "github.event" in text:
        text = text.replace("github.event.", "fromJSON(inputs.target_event_json).")
        text = text.replace("github.event", "fromJSON(inputs.target_event_json)")
    return text


# rewrite_recursive/rewrite_run_string resolve this global at runtime.
core.rewrite_expression_string = _rewrite_expression_string


COMPILE_SIGNATURE_RE = re.compile(
    r"(?i)(?:"
    r"(?:^|[\\s;&|])(?:\\./)?gradlew(?:\\.bat)?\\b|"
    r"\\bgradle\\s+[^\\n]*(?:assemble|bundle|build|compile|package)|"
    r"\\b(?:npm|pnpm|yarn)\\s+(?:run\\s+)?build\\b|"
    r"\\bflutter\\s+build\\b|"
    r"\\bcargo\\s+build\\b|"
    r"\\bmvn(?:w)?\\s+[^\\n]*(?:package|install|compile)\\b|"
    r"\\bdotnet\\s+(?:build|publish)\\b|"
    r"\\bcmake\\s+--build\\b|"
    r"\\bmake(?:\\s|$)|"
    r"\\bpyinstaller\\b|"
    r"\\bjpackage\\b"
    r")"
)


def _job_compiles(job: dict) -> bool:
    for value in core.walk_strings(job):
        if isinstance(value, str) and COMPILE_SIGNATURE_RE.search(value):
            return True
    return False


def _merge_needs(needs, dependency: str):
    if needs is None:
        return dependency
    if isinstance(needs, str):
        values = [needs]
    elif isinstance(needs, list):
        values = list(needs)
    else:
        return needs
    values = [value for value in values if value != "central_check_start"]
    if dependency not in values:
        values.append(dependency)
    return values[0] if len(values) == 1 else values


def _resolved_version_step() -> dict:
    return {
        "name": "Apply resolved major.minor.patch.build",
        "shell": "bash",
        "env": {
            "V_MAJOR": "${{ needs.version_contract.outputs.major }}",
            "V_MINOR": "${{ needs.version_contract.outputs.minor }}",
            "V_PATCH": "${{ needs.version_contract.outputs.patch }}",
            "V_BUILD": "${{ needs.version_contract.outputs.build }}",
        },
        "run": r'''set -euo pipefail
python - <<'PY'
from pathlib import Path

path = Path("version.properties")
lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
values = {
    "versionMajor": __import__("os").environ["V_MAJOR"],
    "versionMinor": __import__("os").environ["V_MINOR"],
    "versionPatch": __import__("os").environ["V_PATCH"],
    "versionBuild": __import__("os").environ["V_BUILD"],
}
aliases = {
    "MAJOR": values["versionMajor"], "VERSION_MAJOR": values["versionMajor"],
    "MINOR": values["versionMinor"], "VERSION_MINOR": values["versionMinor"],
    "PATCH": values["versionPatch"], "VERSION_PATCH": values["versionPatch"],
    "BUILD": values["versionBuild"], "BUILD_NUMBER": values["versionBuild"], "VERSION_BUILD": values["versionBuild"],
}
seen = set()
out = []
for line in lines:
    stripped = line.strip()
    if "=" not in stripped or stripped.startswith("#"):
        out.append(line)
        continue
    key = stripped.split("=", 1)[0].strip()
    if key in values:
        out.append(f"{key}={values[key]}")
        seen.add(key)
    elif key in aliases:
        out.append(f"{key}={aliases[key]}")
    else:
        out.append(line)
prefix = [f"{key}={values[key]}" for key in values if key not in seen]
if prefix and out and out[0].strip():
    prefix.append("")
path.write_text("\n".join(prefix + out).rstrip() + "\n", encoding="utf-8")
PY
''',
    }


def _version_contract_job() -> dict:
    return {
        "needs": "central_check_start",
        "runs-on": "ubuntu-latest",
        "outputs": {
            "version": "${{ steps.version.outputs.version }}",
            "major": "${{ steps.version.outputs.major }}",
            "minor": "${{ steps.version.outputs.minor }}",
            "patch": "${{ steps.version.outputs.patch }}",
            "build": "${{ steps.version.outputs.build }}",
            "android_version_code": "${{ steps.version.outputs.android_version_code }}",
        },
        "steps": [
            {
                "name": "Checkout source revision",
                "uses": "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1",  # v7.0.1
                "with": {
                    "repository": "${{ inputs.target_repository }}",
                    "ref": "${{ inputs.target_sha }}",
                    "fetch-depth": 0,
                    "token": "${{ secrets.GH_TOKEN }}",
                    "persist-credentials": False,
                },
            },
            {
                "name": "Advance canonical version",
                "id": "version",
                "uses": "HereLiesAz/workflows/.github/actions/version-contract@main",
                "with": {
                    "target_repository": "${{ inputs.target_repository }}",
                    "target_sha": "${{ inputs.target_sha }}",
                    "target_ref_name": "${{ inputs.target_ref_name }}",
                    "target_ref_type": "${{ inputs.target_ref_type }}",
                    "token": "${{ secrets.GH_TOKEN }}",
                },
            },
        ],
    }


def compile_central(source_text: str, target: dict, source_path: str, check_name: str) -> str:
    compiled = _base_compile_central(source_text, target, source_path, check_name)
    compiled = (
        compiled
        .replace("__central_check_start", "central_check_start")
        .replace("__central_check_finish", "central_check_finish")
    )

    doc = load_yaml(compiled)
    jobs = doc.get("jobs") or {}

    # Preserve workflow-level permissions on the original jobs. The base
    # centralizer deliberately gives the central workflow a read-only default,
    # but source jobs that inherited e.g. `contents: write` must not be silently
    # downgraded when moved into the central executor.
    source_doc = load_yaml(source_text)
    source_jobs = source_doc.get("jobs") if isinstance(source_doc, dict) else {}
    source_permissions = source_doc.get("permissions") if isinstance(source_doc, dict) else None
    if source_permissions is not None and isinstance(source_jobs, dict):
        for source_job_id, source_job in source_jobs.items():
            compiled_job = jobs.get(source_job_id)
            if (
                isinstance(source_job, dict)
                and isinstance(compiled_job, dict)
                and "permissions" not in source_job
            ):
                compiled_job["permissions"] = core.rewrite_recursive(copy.deepcopy(source_permissions))

    def central_expression(body: str) -> str:
        return "${" + "{ " + body + " }}"

    # Jobs whose peaceiris publish now authenticates with the personal token.
    pages_publish_jobs: set[int] = set()

    # Repo-aware release actions must target the source repository, never the
    # controller repository.
    for compiled_job in jobs.values():
        if not isinstance(compiled_job, dict):
            continue
        steps = compiled_job.get("steps") or []
        rewritten_steps = []
        for step in steps:
            if (
                isinstance(step, dict)
                and str(step.get("uses") or "").startswith("softprops/action-gh-release@")
            ):
                with_values = step.get("with")
                if with_values is None:
                    with_values = {}
                if not isinstance(with_values, dict):
                    raise ValueError("softprops/action-gh-release has non-mapping with: configuration")
                with_values["repository"] = central_expression("inputs.target_repository")
                with_values["token"] = central_expression("secrets.GH_TOKEN")
                if "tag_name" not in with_values:
                    rewritten_steps.append({
                        "name": "Validate target release ref",
                        "if": central_expression("inputs.target_ref_type != 'tag'"),
                        "shell": "bash",
                        "run": 'echo "softprops/action-gh-release requires a target tag ref; got ${TARGET_REF}" >&2; exit 1',
                    })
                    with_values["tag_name"] = central_expression("inputs.target_ref_name")
                step["with"] = with_values
            elif (
                isinstance(step, dict)
                and str(step.get("uses") or "").startswith("peaceiris/actions-gh-pages@")
            ):
                # Without external_repository the action publishes into the runner's own
                # repository (this controller), so a centralized deploy would land on the
                # controller's branch instead of the source repository's. Publishing to
                # another repository needs a personal token, not github_token.
                with_values = step.get("with")
                if with_values is None:
                    with_values = {}
                if not isinstance(with_values, dict):
                    raise ValueError("peaceiris/actions-gh-pages has non-mapping with: configuration")
                if "external_repository" not in with_values:
                    with_values.pop("github_token", None)
                    with_values["external_repository"] = central_expression("inputs.target_repository")
                    with_values["personal_token"] = central_expression("secrets.GH_TOKEN")
                    pages_publish_jobs.add(id(compiled_job))
                step["with"] = with_values
            rewritten_steps.append(step)
        compiled_job["steps"] = rewritten_steps

    # The publish no longer uses the controller's GITHUB_TOKEN, so a job that kept
    # `contents: write` only for it would hand that write scope to every other step
    # (including target-repository scripts). Drop it when nothing else in the job
    # pushes or releases.
    for compiled_job in jobs.values():
        if not isinstance(compiled_job, dict) or id(compiled_job) not in pages_publish_jobs:
            continue
        permissions = compiled_job.get("permissions")
        if not isinstance(permissions, dict) or permissions.get("contents") != "write":
            continue
        other_writes = any(
            isinstance(step, dict)
            and (
                str(step.get("uses") or "").startswith("softprops/action-gh-release@")
                or "git push" in str(step.get("run") or "")
                or "git commit" in str(step.get("run") or "")
            )
            for step in compiled_job.get("steps") or []
        )
        if not other_writes:
            permissions["contents"] = "read"

    compiling_job_ids = [
        job_id
        for job_id, compiled_job in jobs.items()
        if job_id not in {"central_check_start", "central_check_finish"}
        and isinstance(compiled_job, dict)
        and _job_compiles(compiled_job)
    ]
    if compiling_job_ids:
        jobs["version_contract"] = _version_contract_job()
        for job_id in compiling_job_ids:
            compiled_job = jobs[job_id]
            compiled_job["needs"] = _merge_needs(compiled_job.get("needs"), "version_contract")
            job_env = compiled_job.setdefault("env", {})
            if isinstance(job_env, dict):
                job_env.update({
                    "VERSION": "${{ needs.version_contract.outputs.version }}",
                    "VERSION_MAJOR": "${{ needs.version_contract.outputs.major }}",
                    "VERSION_MINOR": "${{ needs.version_contract.outputs.minor }}",
                    "VERSION_PATCH": "${{ needs.version_contract.outputs.patch }}",
                    "VERSION_BUILD": "${{ needs.version_contract.outputs.build }}",
                    "ANDROID_VERSION_CODE": "${{ needs.version_contract.outputs.android_version_code }}",
                })
            steps = compiled_job.get("steps") or []
            if isinstance(steps, list):
                insert_at = 0
                for index, step in enumerate(steps):
                    if isinstance(step, dict) and str(step.get("uses") or "").startswith("actions/checkout@"):
                        insert_at = index + 1
                steps.insert(insert_at, _resolved_version_step())
                compiled_job["steps"] = steps

    start = jobs.get("central_check_start")
    finish = jobs.get("central_check_finish")
    if not isinstance(start, dict) or not isinstance(finish, dict):
        raise ValueError("compiled workflow is missing central reporting jobs")

    if compiling_job_ids:
        finish["needs"] = _merge_needs(finish.get("needs"), "version_contract")

    start.pop("outputs", None)
    start_steps = start.get("steps") or []
    if not start_steps:
        raise ValueError("compiled workflow is missing target identity validation")
    start["steps"] = [
        start_steps[0],
        {
            "name": "Set target status pending",
            "env": {
                "GH_TOKEN": "${{ secrets.GH_TOKEN }}",
                "STATUS_CONTEXT": "${{ inputs.source_workflow_path }}",
                "DETAILS_URL": "${{ github.server_url }}/${{ github.repository }}/actions/runs/${{ github.run_id }}",
            },
            "shell": "bash",
            "run": '''set -euo pipefail
payload="$(jq -n --arg state "pending" --arg context "$STATUS_CONTEXT" --arg description "Running from HereLiesAz/workflows." --arg target_url "$DETAILS_URL" '{state:$state,context:$context,description:$description,target_url:$target_url}')"
if ! output="$(gh api --method POST "repos/${TARGET_REPOSITORY}/statuses/${TARGET_CHECK_SHA}" --input - <<<"$payload" 2>&1)"; then
  echo "::warning::Could not post target status: $output"
fi''',
        },
    ]

    finish["steps"] = [
        {
            "name": "Complete target status",
            "env": {
                "GH_TOKEN": "${{ secrets.GH_TOKEN }}",
                "STATUS_CONTEXT": "${{ inputs.source_workflow_path }}",
                "FAILED": "${{ contains(needs.*.result, 'failure') || contains(needs.*.result, 'cancelled') }}",
                "DETAILS_URL": "${{ github.server_url }}/${{ github.repository }}/actions/runs/${{ github.run_id }}",
            },
            "shell": "bash",
            "run": '''set -euo pipefail
if [[ "$FAILED" == "true" ]]; then
  state="failure"
  description="Central workflow failed."
else
  state="success"
  description="Central workflow completed successfully."
fi
payload="$(jq -n --arg state "$state" --arg context "$STATUS_CONTEXT" --arg description "$description" --arg target_url "$DETAILS_URL" '{state:$state,context:$context,description:$description,target_url:$target_url}')"
# The final status is what the target repository sees, so a rate-limited or
# transient refusal is retried: three tries, 5 s then 10 s apart, failing after the third.
attempt=1
delay=5
until output="$(gh api --method POST "repos/${TARGET_REPOSITORY}/statuses/${TARGET_CHECK_SHA}" --input - <<<"$payload" 2>&1)"; do
  if [[ $attempt -ge 3 ]]; then
    echo "::error::Could not post target status after $attempt tries: $output"
    exit 1
  fi
  echo "::warning::Could not post target status (try $attempt of 3), retrying in ${delay}s: $output"
  sleep "$delay"
  attempt=$((attempt + 1))
  delay=$((delay * 2))
done''',
        }
    ]

    # Statuses stay authoritative; Check Runs mirror them so watchers of the target wake on check_run.
    add_target_check_steps(jobs, bool(ISSUE_WORKFLOW_RE.search(f"{source_path} {check_name}")))

    return dump_yaml(doc)


def _proxy_doc(proxy: str) -> tuple[str, dict]:
    lines = proxy.splitlines(keepends=True)
    split_at = 0
    while split_at < len(lines) and (lines[split_at].startswith("#") or not lines[split_at].strip()):
        split_at += 1
    header = "".join(lines[:split_at])
    doc = load_yaml("".join(lines[split_at:]))
    if not isinstance(doc, dict):
        raise ValueError("generated proxy is not a workflow mapping")
    return header, doc


def _source_uses_event_payload(source_text: str) -> bool:
    return (
        re.search(r"(?<![A-Za-z0-9_])github\.event(?:\.|\b)", source_text) is not None
        or "GITHUB_EVENT_PATH" in source_text
    )


def _minimal_pr_event_script() -> str:
    return r'''if [[ "$GITHUB_EVENT_NAME" == "pull_request" || "$GITHUB_EVENT_NAME" == "pull_request_target" ]]; then
  DISPATCH_EVENT_JSON="$(jq -c '{
    action,
    number,
    pull_request: {
      number: .pull_request.number,
      base: {
        ref: .pull_request.base.ref,
        sha: .pull_request.base.sha
      },
      head: {
        ref: .pull_request.head.ref,
        sha: .pull_request.head.sha,
        repo: {
          full_name: .pull_request.head.repo.full_name,
          fork: (.pull_request.head.repo.fork // false)
        }
      }
    }
  }' <<<"$EVENT_JSON")"
else
  DISPATCH_EVENT_JSON="$EVENT_JSON"
fi
'''


def _compact_event_script(source_path: str, source_text: str) -> str | None:
    if source_path == ".github/workflows/jules-glee.yml":
        jq_filter = r'''{
  action,
  number,
  pull_request: {
    number: .pull_request.number,
    title: (.pull_request.title // ""),
    body: (.pull_request.body // ""),
    base: {ref: .pull_request.base.ref, sha: .pull_request.base.sha},
    head: {
      ref: .pull_request.head.ref,
      sha: .pull_request.head.sha,
      repo: {
        full_name: .pull_request.head.repo.full_name,
        fork: (.pull_request.head.repo.fork // false)
      }
    }
  }
}'''
    else:
        if _source_uses_event_payload(source_text):
            return None
        return _minimal_pr_event_script()

    return f'''DISPATCH_EVENT_JSON="$(jq -c '{jq_filter}' <<<"$EVENT_JSON")"
'''


def build_proxy(source_text: str, source_path: str, source_hash: str, workflow_name: str) -> str:
    proxy = _base_build_proxy(source_text, source_path, source_hash, workflow_name)
    compact_script = _compact_event_script(source_path, source_text)

    header, doc = _proxy_doc(proxy)
    doc["name"] = workflow_name
    jobs = doc.get("jobs") or {}
    job = jobs.get("central-dispatch")
    if not isinstance(job, dict):
        raise ValueError("generated proxy is missing central-dispatch")
    job["name"] = "Dispatch"

    if compact_script is not None:
        steps = job.get("steps") or []
        if not steps or not isinstance(steps[0], dict) or not isinstance(steps[0].get("run"), str):
            raise ValueError("generated proxy dispatch step shape changed")
        run = steps[0]["run"]
        needle = 'payload="$(jq -n'
        if needle not in run or '--argjson event "$EVENT_JSON"' not in run:
            raise ValueError("generated proxy payload shape changed; cannot compact event")
        run = run.replace(needle, compact_script + needle, 1)
        run = run.replace('--argjson event "$EVENT_JSON"', '--argjson event "$DISPATCH_EVENT_JSON"', 1)
        steps[0]["run"] = run

    return header + dump_yaml(doc)


_TRACKER_BOOKKEEPING_JOBS = {"central_check_start", "central_check_finish"}

_HANDOFF_SCRIPT = r"""set -euo pipefail
# The build runs in HereLiesAz/workflows. Its result is reported on this commit as the
# commit status named below: pending when the central run starts, then success or
# failure. This job only points there and ends, so it never holds a runner while the
# central run waits for one. (Trackers that followed the central run job-by-job held a
# runner each for the whole build; under the account's concurrent-job limit they
# starved the very runs they were waiting on: 2026-10-01, illumera waited 3h to start.)
# No status at all means the gateway intentionally skipped this event.
{
  echo "### Runs in HereLiesAz/workflows"
  echo
  echo "Result: commit status \`$STATUS_CONTEXT\` on \`$TARGET_SHA\`."
  echo "Central runs: $GITHUB_SERVER_URL/HereLiesAz/workflows/actions"
} >> "$GITHUB_STEP_SUMMARY"
echo "Result is reported as commit status '$STATUS_CONTEXT' on $TARGET_SHA."
"""


def _build_target_run_tracker(proxy: str, source_path: str, central_text: str) -> str:
    """Point the target repository at its centralized run, without waiting on it.

    The tracker keeps the source workflow's name and triggers, so the repository's
    workflow list still shows what it runs. It has one short job that names the commit
    status carrying the central run's result and ends. It never dispatches, builds or
    polls: the central run's own commit status (pending, then success/failure) is the
    only result, so a tracker can never report a build that did not happen.
    """

    header, doc = _proxy_doc(proxy)
    if TRACKER_MARKER not in header:
        header += TRACKER_MARKER

    central = load_yaml(central_text)
    central_jobs = (central.get("jobs") if isinstance(central, dict) else None) or {}
    if not [job_id for job_id in central_jobs if job_id not in _TRACKER_BOOKKEEPING_JOBS]:
        raise ValueError(f"central workflow for {source_path} has no jobs to mirror")

    doc["permissions"] = {}
    doc["jobs"] = {
        "central": {
            "name": "Hand-off",
            "runs-on": "ubuntu-latest",
            "timeout-minutes": 2,
            "steps": [{
                "name": "Point to central result",
                "env": {
                    "STATUS_CONTEXT": source_path,
                    "TARGET_SHA": "${{ github.event.pull_request.head.sha || github.sha }}",
                },
                "shell": "bash",
                "run": _HANDOFF_SCRIPT,
            }],
        }
    }
    return header + dump_yaml(doc)


def _stage_trackers(
    gh,
    manifest: dict,
    staged: dict[str, tuple[str | None, str]],
) -> None:
    """Write a tracker at the original path of every active centralized binding.

    Together the trackers list the central workflows a repository uses. Earlier
    syncs deleted these files; this restores them.
    """

    for path, entry in sorted((manifest.get("workflows") or {}).items()):
        if not isinstance(entry, dict) or entry.get("status") != "active":
            continue
        central_workflow = str(entry.get("central_workflow") or "")
        registry_source = str(entry.get("registry_source") or "")
        source_hash = str(entry.get("source_sha256") or "")
        if not central_workflow or not registry_source or not source_hash:
            continue
        source_text, _ = gh.get_file(core.CENTRAL_REPOSITORY, registry_source, ref="main")
        central_text, _ = gh.get_file(core.CENTRAL_REPOSITORY, central_workflow, ref="main")
        name = str(entry.get("name") or path)
        proxy = build_proxy(source_text, path, source_hash, name)
        staged[path] = (
            _build_target_run_tracker(proxy, path, central_text),
            f"Mirror centralized workflow {path}",
        )


def _stage_local_cancellation_policy(
    gh,
    repository: str,
    default_branch: str,
    manifest: dict,
    staged: dict[str, tuple[str | None, str]],
) -> list[str]:
    """Disable native run preemption on registered local workflows.

    GitHub's native cancel-in-progress happens before the signed workflow_run
    webhook can compare historical completion time. Preserve all other YAML
    and never modify shell bodies or unknown inline YAML.
    """
    pattern = re.compile(
        r"(?m)^([ \t]*)cancel-in-progress:[ \t]*(?:true|\$\{\{[^\n]+\}\})([ \t]*(?:\#[^\n]*)?)$"
    )
    changed: list[str] = []
    for path, entry in sorted((manifest.get("workflows") or {}).items()):
        if not isinstance(entry, dict) or entry.get("status") != "local":
            continue
        if not path.startswith(".github/workflows/") or not path.endswith((".yml", ".yaml")):
            continue
        source = staged.get(path, (None, ""))[0]
        if source is None:
            try:
                source, _ = gh.get_file(repository, path, ref=default_branch)
            except core.ApiError as exc:
                if "-> 404:" in str(exc):
                    continue
                raise
        parsed = core.load_yaml(source)
        if not isinstance(parsed, dict):
            continue
        concurrency_maps = [parsed.get("concurrency")]
        jobs = parsed.get("jobs") or {}
        if isinstance(jobs, dict):
            concurrency_maps.extend(
                job.get("concurrency")
                for job in jobs.values()
                if isinstance(job, dict)
            )
        enabled = sum(
            1 for group in concurrency_maps
            if isinstance(group, dict) and (
                group.get("cancel-in-progress") is True or (
                    isinstance(group.get("cancel-in-progress"), str)
                    and group["cancel-in-progress"].strip().startswith("${{")
                )
            )
        )
        if enabled == 0:
            continue
        if len(pattern.findall(source)) != enabled:
            # Conservative: a literal in a shell block or inline YAML makes
            # text surgery unsafe. Do not rewrite anything in that case.
            print(f"::warning::Cannot safely rewrite cancellation policy for {repository}:{path}")
            continue
        rewritten = pattern.sub(r"\1cancel-in-progress: false\2", source)
        updated = core.load_yaml(rewritten)
        if not isinstance(updated, dict):
            continue
        groups = [updated.get("concurrency")]
        updated_jobs = updated.get("jobs") or {}
        if isinstance(updated_jobs, dict):
            groups.extend(job.get("concurrency") for job in updated_jobs.values() if isinstance(job, dict))
        if any(
            isinstance(group, dict) and group.get("cancel-in-progress") is not False
            for group in groups
            if isinstance(group, dict) and "cancel-in-progress" in group
        ):
            raise RuntimeError(f"Cancellation policy rewrite failed validation: {repository}:{path}")
        staged[path] = (rewritten, f"Protect running {path} for history-aware cancellation")
        changed.append(path)
    return changed


def _stage_retired_removals(
    manifest: dict,
    staged: dict[str, tuple[str | None, str]],
) -> None:
    """Stage the deletion of every `retired` workflow's file in the target repository.

    `retired` is the durable "this workflow is gone for good" state. Unlike `obsolete`, which only
    records that a file went missing and is revived if one reappears, a retired entry is never
    re-registered and its file is removed whenever it is found. The commit step only deletes paths
    that exist, so listing one that is already gone is a no-op.
    """

    for path, entry in sorted((manifest.get("workflows") or {}).items()):
        if isinstance(entry, dict) and entry.get("status") == "retired":
            staged[path] = (None, f"Remove retired workflow {path}")


def _prune_rebound_repository_workflows(
    gh,
    repository: str,
    before_manifest: dict,
    after_manifest: dict,
) -> list[str]:
    """Delete obsolete repo-specific executors after a source is rebound to a curated purpose workflow."""

    before_entries = before_manifest.get("workflows") or {}
    after_entries = after_manifest.get("workflows") or {}
    active_after_paths = {
        str(entry.get("central_workflow") or "")
        for entry in after_entries.values()
        if isinstance(entry, dict) and entry.get("status") == "active" and entry.get("central_workflow")
    }
    repo_name = repository.rsplit("/", 1)[-1]
    repo_slug = re.sub(r"[^a-z0-9]+", "-", repo_name.casefold()).strip("-") or "workflow"
    prefix = f".github/workflows/{repo_slug}-"
    removed: list[str] = []

    for source_path, old_entry in before_entries.items():
        if not isinstance(old_entry, dict) or old_entry.get("binding") != "repository":
            continue
        old_path = str(old_entry.get("central_workflow") or "")
        if not old_path.startswith(prefix) or old_path in active_after_paths:
            continue

        new_entry = after_entries.get(source_path)
        if isinstance(new_entry, dict) and new_entry.get("status") == "active" and str(new_entry.get("central_workflow") or "") == old_path:
            continue

        try:
            text, sha = gh.get_file(core.CENTRAL_REPOSITORY, old_path, ref="main")
        except core.ApiError as exc:
            if "-> 404:" in str(exc):
                continue
            raise

        generated_markers = (
            f"# Generated for {repository}:",
            f"# Repository-scoped central workflow for {repository}:",
        )
        if not text.startswith(generated_markers):
            continue

        endpoint = f"/repos/{core.CENTRAL_REPOSITORY}/contents/{urllib.parse.quote(old_path, safe='/')}"
        gh.json(
            "DELETE",
            endpoint,
            {
                "message": f"Remove superseded {repo_name} workflow executor",
                "sha": sha,
                "branch": "main",
            },
        )
        removed.append(old_path)

    return removed




REPOSITORY_REVIEWED_WORKFLOW_BLOBS = {
    # Reviewed target-local SearchA2A promoter. This workflow must run against
    # Azphalt's submissions and open a reviewed PR; it never publishes packages.
    # Exact blob admission prevents subsequent unreviewed edits from bypassing
    # the new-workflow submission gate.
    "hereliesaz/azphalt": {
        ".github/workflows/promote-searcha2a.yml": "d0223f5c5685093f6c8809aef712c05d73bceca9",
    },
    "hereliesaz/hereliesaz.github.io": {
        ".github/workflows/dedup_scan.yml": "dbe5a3f49d07e0404c8e679134286235adbcdb17",
        ".github/workflows/publish_admin_staging.yml": "8b54f6169299ab1964797d8442bb1e3681113424",
    },
    "hereliesaz/conveyance-expressive": {
        ".github/workflows/ci.yml": "68a7427c07a2499950a8647f05e832dadb517e59",
    },
    "hereliesaz/conveyance-liquid": {
        ".github/workflows/ci.yml": "1445c059bfcdffbfd19c8c267c3e02baca34e8bd",
    },
    # Six-hourly upload of the stroke-data branch to a private Kaggle dataset (KAGGLE_TOKEN).
    "hereliesaz/graffux": {
        ".github/workflows/stroke-data-kaggle.yml": "1ad6c2215e60f381921364459c50a58a4040fd7a",
    },
    # GitHub Pages deploys to the caller's repository and github-pages environment.
    "hereliesaz/lefauxpass": {
        ".github/workflows/deploy-pwa.yml": "e26d80137f9832021e5511d4c952d231b9ff74be",
    },
    # Calls the caller-local pinned-asset-vendor.yml then pages-actions-deploy.yml: the vendoring
    # commit and the Pages deploy both belong to the target's own token and environment. The
    # reviewed text is docs/callers/infinite-prompts-pages.yml (scripts/test_pinned_assets_pages.py).
    "hereliesaz/infinite-prompts": {
        ".github/workflows/pages.yml": "925051fb45e28eaedce73c30a29beac3b15bb513",
    },
    # Calls the caller-local pinned-asset-vendor.yml alone: commits the Azrienoch font release pinned in
    # fonts/azrienoch.pin.json (tag and SHA-256 per asset) under vendor/azrienoch, so the vendored font is
    # a verified release asset and never a hand copy. One reviewed text for both repositories:
    # docs/callers/azrienoch-vendor.yml (scripts/test_pinned_assets_pages.py).
    "hereliesaz/convey": {
        ".github/workflows/vendor-azrienoch.yml": "66f77bdf7533cee86ef9aa17b9906008f3f2e15a",
    },
    "hereliesaz/convey-web": {
        ".github/workflows/vendor-azrienoch.yml": "66f77bdf7533cee86ef9aa17b9906008f3f2e15a",
    },
    # Rebuilds dist/otherwise.skill and dist/otherwise-<version>.azp from tracked sources and commits
    # them to main with the run's own GITHUB_TOKEN ([skip ci], no force, build and commit in separate jobs).
    "hereliesaz/otherwise": {
        ".github/workflows/build-dist.yml": "36375916ef8c4aab5ae082f8415d08cc6599d634",
    },
    "hereliesaz/conveyance-bacterium": {
        ".github/workflows/ci.yml": "8b32d6357f4b1c826d7f9bcea208df7ea29b7a86",
    },
}

def _enforce_new_workflow_submission_policy(
    gh,
    repository: str,
    manifest: dict,
) -> None:
    """Block brand-new target-repository workflow implementations.

    Existing registered workflow paths are grandfathered. New capabilities must
    be generalized and submitted to HereLiesAz/workflows before a target repo can
    acquire an executable workflow for them.
    """

    registered = manifest.get("workflows") or {}
    try:
        listing = gh.contents(repository, ".github/workflows")
    except core.ApiError as exc:
        if "-> 404:" in str(exc):
            return
        raise

    if not isinstance(listing, list):
        raise RuntimeError(f"{repository}:.github/workflows is not a directory")

    unsubmitted: list[str] = []
    for item in listing:
        path = str(item.get("path") or "")
        if item.get("type") != "file" or not path.endswith((".yml", ".yaml")):
            continue
        if path in registered:
            continue

        reviewed_blobs = REPOSITORY_REVIEWED_WORKFLOW_BLOBS.get(repository.casefold(), {})
        local_asset_blobs = core.REPOSITORY_LOCAL_ASSET_WORKFLOW_BLOBS.get(repository.casefold(), {})
        expected_blob = reviewed_blobs.get(path) or local_asset_blobs.get(path)
        if expected_blob and str(item.get("sha") or "") == expected_blob:
            continue

        # A newly seen path is allowed when its implementation has already been
        # reviewed and admitted to the central catalog. This prevents an older
        # or missing manifest from misclassifying known shared workflows such as
        # jules-glee.yml or sign-azp.yml as brand-new capabilities.
        if path in core.CATALOG_PATH_OVERRIDES:
            continue
        try:
            source_text, _ = gh.get_file(repository, path)
        except core.ApiError:
            unsubmitted.append(path)
            continue
        # Controller-generated proxies are migration residue, not new target
        # workflow implementations. Let the synchronizer recover their registered
        # source and remove/replace the proxy normally.
        if source_text.startswith(core.PROXY_MARKER):
            continue

        source_hash = core.sha256_text(source_text)
        if core.reviewed_override_for_source(source_hash):
            continue

        # CI runs in its own repository and is never blocked by central policy; declaring it
        # with the ci-report action is enough (it is registered local, ci: true).
        parsed = core.load_yaml(source_text)
        if isinstance(parsed, dict) and core.target_ci_reason(parsed, None):
            continue

        unsubmitted.append(path)

    if unsubmitted:
        paths = "\n".join(f"  - {path}" for path in sorted(unsubmitted))
        raise RuntimeError(
            "New workflow policy blocked unsubmitted target-repository workflow(s):\n"
            f"{paths}\n"
            "Submit the capability to HereLiesAz/workflows, generalize it for reuse by "
            "any repository, reuse an existing secret when possible, and explicitly "
            "declare the name and purpose of any genuinely new required secret."
        )


def _commit_staged_target_files(
    gh,
    repository: str,
    branch: str,
    staged: dict[str, tuple[str | None, str]],
    *, expected_head: str | None = None,
) -> dict:
    """Commit all target-repository sync writes as one push.

    The legacy synchronizer writes one file at a time through the Contents API,
    which emits one push event per file. On repositories with push-triggered CI
    or GitHub's automatic dependency submission enabled, a single sync therefore
    explodes into a burst of redundant Actions runs. Build one Git tree/commit
    instead so the target sees at most one controller-generated push.
    """

    pending: dict[str, str | None] = {}
    for path, (content, _message) in staged.items():
        try:
            current, _ = gh.get_file(repository, path, ref=expected_head or branch)
        except core.ApiError as exc:
            if "-> 404:" not in str(exc):
                raise
            current = None
        if content is None:
            if current is not None:
                pending[path] = None
        elif current != content:
            pending[path] = content

    if not pending:
        return {"changed": False, "paths": []}

    branch_ref = urllib.parse.quote(branch, safe="")
    ref = gh.json("GET", f"/repos/{repository}/git/ref/heads/{branch_ref}")
    if not isinstance(ref, dict) or not isinstance(ref.get("object"), dict):
        raise RuntimeError(f"Could not resolve {repository}:{branch}")
    head_sha = str(ref["object"].get("sha") or "")
    if not head_sha:
        raise RuntimeError(f"Could not resolve head SHA for {repository}:{branch}")
    if expected_head is not None and head_sha != expected_head:
        raise RuntimeError("Repository changed during documentation staging; retry from the current head")

    head_commit = gh.json("GET", f"/repos/{repository}/git/commits/{head_sha}")
    if not isinstance(head_commit, dict) or not isinstance(head_commit.get("tree"), dict):
        raise RuntimeError(f"Could not resolve base tree for {repository}:{head_sha}")
    base_tree = str(head_commit["tree"].get("sha") or "")
    if not base_tree:
        raise RuntimeError(f"Could not resolve base tree SHA for {repository}:{head_sha}")

    tree_entries: list[dict[str, object]] = []
    for path, content in sorted(pending.items()):
        if content is None:
            tree_entries.append(
                {
                    "path": path,
                    "mode": "100644",
                    "type": "blob",
                    "sha": None,
                }
            )
            continue
        try:
            blob = gh.json(
                "POST",
                f"/repos/{repository}/git/blobs",
                {"content": content, "encoding": "utf-8"},
            )
        except core.ApiError as exc:
            # GitHub answers 404 (not 403) to a write the token may not make on a repository
            # it can still read, so say what to fix instead of surfacing a bare 404.
            if " -> 404:" in str(exc) or " -> 403:" in str(exc):
                raise RuntimeError(
                    f"GH_TOKEN cannot write to {repository} (Contents: write is required on it): {exc}"
                ) from exc
            raise
        if not isinstance(blob, dict) or not blob.get("sha"):
            raise RuntimeError(f"Could not create blob for {repository}:{path}")
        tree_entries.append(
            {
                "path": path,
                "mode": "100644",
                "type": "blob",
                "sha": str(blob["sha"]),
            }
        )

    tree = gh.json(
        "POST",
        f"/repos/{repository}/git/trees",
        {"base_tree": base_tree, "tree": tree_entries},
    )
    if not isinstance(tree, dict) or not tree.get("sha"):
        raise RuntimeError(f"Could not create sync tree for {repository}")

    commit = gh.json(
        "POST",
        f"/repos/{repository}/git/commits",
        {
            "message": "Centralize workflow bindings and version state [skip ci]",
            "tree": str(tree["sha"]),
            "parents": [head_sha],
        },
    )
    if not isinstance(commit, dict) or not commit.get("sha"):
        raise RuntimeError(f"Could not create sync commit for {repository}")

    commit_sha = str(commit["sha"])
    gh.json(
        "PATCH",
        f"/repos/{repository}/git/refs/heads/{branch_ref}",
        {"sha": commit_sha, "force": False},
    )
    return {
        "changed": True,
        "commit": commit_sha,
        "paths": sorted(pending),
    }


def _initial_repository_version(gh, repository: str, default_branch: str) -> tuple[Version, str]:
    existing = ""
    try:
        existing, _ = gh.get_file(repository, "version.properties", ref=default_branch)
    except core.ApiError as exc:
        if "-> 404:" not in str(exc):
            raise

    version = version_from_properties(existing) or version_from_text(existing)
    if version is None:
        candidates: list[Version] = []
        try:
            tags = gh.json("GET", f"/repos/{repository}/tags?per_page=100")
            if isinstance(tags, list):
                for item in tags:
                    if not isinstance(item, dict):
                        continue
                    candidate = version_from_text(str(item.get("name") or ""))
                    if candidate is not None:
                        candidates.append(candidate)
        except core.ApiError:
            pass
        version = max(candidates) if candidates else Version(0, 0, 0, 0)
    return version, existing


# Repositories whose version.properties has its own documented single writer. The sync never
# normalizes or initializes their version files; that writer (run by their release workflow)
# is the only one. Keyed by lower-cased owner/name.
SELF_VERSIONED_REPOSITORIES = {
    # RELEASING.md: tools/version.mjs is the only writer; app-release.yml's version job runs it.
    "hereliesaz/azphalt": "tools/version.mjs",
    # docs/PUBLISHING.md: `version=` (major.minor.patch, the Maven version) is written by a person
    # or by the release run (maven-package-publish.yml, release.bump_input) and nothing else.
    "hereliesaz/conveyance": "maven-package-publish.yml release profile",
}


def _ensure_version_contract(gh, repository: str, default_branch: str, dry_run: bool) -> dict:
    writer = SELF_VERSIONED_REPOSITORIES.get(repository.casefold())
    if writer:
        return {"status": "self-versioned", "writer": writer, "properties_changed": False, "state_initialized": False}
    version, existing = _initial_repository_version(gh, repository, default_branch)
    normalized = render_properties(existing, version)

    state_text = ""
    try:
        state_text, _ = gh.get_file(repository, ".version-state.json", ref=default_branch)
    except core.ApiError as exc:
        if "-> 404:" not in str(exc):
            raise

    state_source, state_version = parse_state(state_text)
    if state_version is None:
        head = gh.json("GET", f"/repos/{repository}/commits/{default_branch}")
        state_source = str(head.get("sha") or "") if isinstance(head, dict) else ""
        state_text = state_payload(state_source, version, "sync")
    elif not state_source:
        head = gh.json("GET", f"/repos/{repository}/commits/{default_branch}")
        state_source = str(head.get("sha") or "") if isinstance(head, dict) else ""
        state_text = state_payload(state_source, state_version, "sync")

    if not dry_run:
        gh.put_file(
            repository,
            "version.properties",
            normalized,
            f"Enforce canonical version {version} [skip ci]",
            branch=default_branch,
        )
        gh.put_file(
            repository,
            ".version-state.json",
            state_text,
            f"Initialize version state {version} [skip ci]",
            branch=default_branch,
        )

    return {
        "version": str(version),
        "source_sha": state_source,
        "properties_changed": existing != normalized,
        "state_initialized": state_version is None,
    }


def _refresh_event_consumers(gh, repository_id: int, attempts: int = 5) -> dict:
    """Update this repository's row of the Worker's webhook event-consumer map.

    The Worker drops webhook events that no active registered workflow consumes, so a
    registration that changes a repository's triggers must also change the map the Worker
    is built from, in the same place the manifest was written (main, or this run's shard
    branch). Only this repository's row is replaced; a concurrent sync of another
    repository that wins the race makes the PUT conflict, and the row is re-applied on
    top of the fresh file. validate-controller.yml redeploys the Worker when it changes.
    """
    manifest = core.load_manifest(gh, repository_id)
    if not (manifest.get("repository") or {}).get("id"):
        return {"changed": False, "reason": "no registry manifest"}

    def read_source(registry_source: str) -> str:
        text, _ = gh.get_file(core.CENTRAL_REPOSITORY, registry_source, ref="main")
        return text

    key, entry = event_consumers.repository_entry(manifest, read_source)
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            current_text, _ = gh.get_file(core.CENTRAL_REPOSITORY, event_consumers.MODULE_PATH, ref="main")
            consumers = event_consumers.parse_module(current_text)
        except core.ApiError as exc:
            if "-> 404:" not in str(exc):
                raise
            consumers = {}
        if consumers.get(key) == entry:
            return {"changed": False, "events": entry["events"]}
        consumers[key] = entry
        try:
            gh.put_file(
                core.CENTRAL_REPOSITORY,
                event_consumers.MODULE_PATH,
                event_consumers.render_module(consumers),
                f"Update Worker event consumers for {entry['repository']}",
                branch="main",
            )
            return {"changed": True, "events": entry["events"]}
        except core.ApiError as exc:
            if "-> 409:" not in str(exc) and "-> 422:" not in str(exc):
                raise
            last_error = exc
            time.sleep(attempt)
    raise RuntimeError(f"Could not update {event_consumers.MODULE_PATH}: {last_error}")


def repair_workflow_readmes(gh, repository: str, worker_url: str, dry_run: bool = False):
    """Repair only workflow documentation, independently of workflow admission or versioning.

    Audit exact controller rollout commits. Restore a root README only if a
    rollout actually changed it and no subsequent change would be overwritten.
    """
    info = gh.repo(repository)
    repository_id = int(info["id"])
    if info.get("private") or str(info.get("owner", {}).get("id")) != str(core.OWNER_ID):
        raise RuntimeError(f"Refusing README repair outside the registered public owner: {repository}")
    if repository_id == 1452456930 or repository.casefold() == core.CENTRAL_REPOSITORY.casefold():
        raise RuntimeError(f"Self-managed repository is excluded: {repository}")
    if info.get("archived"):
        return {"repository": repository, "status": "archived", "changed": False, "paths": []}
    manifest = core.load_manifest(gh, repository_id)
    registered = manifest.get("repository") or {}
    if str(registered.get("id")) != str(repository_id) or str(registered.get("full_name", "")).casefold() != repository.casefold():
        raise RuntimeError(f"README repair requires a matching registered repository: {repository}")
    branch = str(info["default_branch"])
    branch_ref = urllib.parse.quote(branch, safe="")
    head = gh.json("GET", f"/repos/{repository}/git/ref/heads/{branch_ref}")["object"]["sha"]
    staged = {}
    stage_readme(gh, repository, head, manifest, staged, worker_url)
    if not set(staged).issubset({README_PATH, LEGACY_README_PATH, AGENTS_PATH}):
        raise RuntimeError("Documentation-only repair staged an unrelated path")

    # Compare root README blob identities in every known rollout commit, not
    # merely the current root file against an old snapshot containing later edits.
    def root_readmes(commit_sha):
        commit = gh.json("GET", f"/repos/{repository}/git/commits/{commit_sha}")
        tree = gh.json("GET", f"/repos/{repository}/git/trees/{commit['tree']['sha']}")
        if tree.get("truncated"):
            raise RuntimeError("Root tree truncated; cannot audit README files")
        return {item["path"]: item["sha"] for item in tree["tree"]
                if item["type"] == "blob" and re.fullmatch(r"README(?:\.[^/]+)?", item["path"], re.I)}

    current_root = root_readmes(head)
    audit = []
    for commit in controller_readme_commits(gh, repository, head):
        parents = commit.get("parents") or []
        if not parents:
            continue
        before_sha = parents[0]["sha"]
        before, after = root_readmes(before_sha), root_readmes(commit["sha"])
        for path in sorted(before.keys() | after.keys()):
            if before.get(path) == after.get(path):
                continue
            if path in staged:
                raise RuntimeError(f"Multiple rollout changes to {path}; manual history review required")
            if current_root.get(path) == before.get(path):
                audit.append({"path": path, "status": "already_restored", "commit": commit["sha"]})
                continue
            if current_root.get(path) != after.get(path):
                raise RuntimeError(f"Later edits to {path}; refusing to overwrite them")
            original, original_sha = optional_readme(gh, repository, path, before_sha)
            if original_sha != before.get(path):
                raise RuntimeError(f"Could not verify original README blob: {path}")
            staged[path] = (original, "Restore original root README from rollout parent")
            audit.append({"path": path, "status": "restore", "commit": commit["sha"]})
    result = {"changed": False, "paths": []}
    if not dry_run:
        result = _commit_staged_target_files(gh, repository, branch, staged, expected_head=head)
    return {"repository": repository, "status": "repaired", "root_readme_audit": audit,
            "root_readmes_before": current_root, **result}


def sync_repository(gh, repository: str, worker_url: str, dry_run: bool):
    # Repository mode is mandatory. The legacy core is retained only as a compiler
    # engine; it is never allowed to publish shared_variant families.
    repo_info = gh.repo(repository)
    if repo_info.get("private"):
        raise RuntimeError(
            f"Refusing to sync {repository}: private repositories are excluded from central sync."
        )
    repository_id = int(repo_info["id"])
    # SearchA2A dispatches and executes its own workflows; never centralize it.
    if repository_id == 1452456930:
        raise RuntimeError("SearchA2A (repository 1452456930) manages its own Actions")
    default_branch = str(repo_info["default_branch"])
    before_manifest = copy.deepcopy(core.load_manifest(gh, repository_id))
    _enforce_new_workflow_submission_policy(gh, repository, before_manifest)

    # Stage target-repository writes in memory. The legacy synchronizer uses the
    # Contents API per file, which turns one synchronization into many pushes and
    # therefore many redundant Actions runs. Central-repository writes still flow
    # through immediately; only this target/default-branch pair is batched.
    original_put_file = gh.put_file
    staged_target_files: dict[str, tuple[str | None, str]] = {}

    def stage_target_file(
        full_name: str,
        path: str,
        content: str,
        message: str,
        branch: str | None = None,
    ) -> None:
        effective_branch = branch or default_branch
        if (
            full_name.casefold() == repository.casefold()
            and effective_branch == default_branch
        ):
            # A generated proxy is evidence that the source successfully compiled
            # into the central controller. The target must not retain the proxy:
            # future triggers arrive through the repository webhook instead.
            # A generated proxy never stays: _stage_trackers replaces it with a
            # tracker for every active binding; anything else is removed.
            if path.startswith(".github/workflows/") and content.startswith(core.PROXY_MARKER):
                staged_target_files[path] = (None, f"Remove centralized workflow {path}")
            else:
                staged_target_files[path] = (content, message)
            return
        if (
            full_name.casefold() == core.CENTRAL_REPOSITORY.casefold()
            and path == core.manifest_path(repository_id)
        ):
            # Store the manifest already repository-scoped: finalize_manifest re-reads it from
            # the Contents API, which can still serve the previous revision right after a write.
            content = scope_manifest_text(content, repository)
        original_put_file(full_name, path, content, message, branch=branch)

    gh.put_file = stage_target_file
    try:
        version_contract = _ensure_version_contract(
            gh,
            repository,
            default_branch,
            dry_run=dry_run,
        )

        activate_repository_mode(core, repository)
        result = _base_sync_repository(gh, repository, "", dry_run)
        finalize_manifest(gh, core, int(result["repository_id"]), dry_run=dry_run)
        _stage_trackers(gh, core.load_manifest(gh, repository_id), staged_target_files)
        _stage_retired_removals(core.load_manifest(gh, repository_id), staged_target_files)
        local_cancellation_updates = _stage_local_cancellation_policy(
            gh, repository, default_branch,
            core.load_manifest(gh, repository_id), staged_target_files,
        )
    finally:
        gh.put_file = original_put_file

    target_batch = {"changed": False, "paths": []}
    if not dry_run:
        # Render documentation against an immutable snapshot and reject a concurrent target push.
        branch_ref = urllib.parse.quote(default_branch, safe="")
        head = gh.json("GET", f"/repos/{repository}/git/ref/heads/{branch_ref}")["object"]["sha"]
        stage_readme(gh, repository, head, core.load_manifest(gh, repository_id),
                     staged_target_files, worker_url)
        target_batch = _commit_staged_target_files(
            gh,
            repository,
            default_branch,
            staged_target_files,
            expected_head=head,
        )

    removed: list[str] = []
    if not dry_run:
        after_manifest = core.load_manifest(gh, repository_id)
        removed = _prune_rebound_repository_workflows(
            gh,
            repository,
            before_manifest,
            after_manifest,
        )

    if not dry_run:
        result["event_consumers"] = _refresh_event_consumers(gh, repository_id)

    for row in result.get("results") or []:
        if not isinstance(row, dict):
            continue
        row.pop("shared_variant", None)
        if row.get("status") == "shared":
            row["status"] = "repository"
    result.pop("shared_library_gc", None)
    if removed:
        result["repository_workflow_gc"] = removed
    result["version_contract"] = version_contract
    result["target_batch"] = target_batch
    result["local_cancellation_updates"] = local_cancellation_updates
    result["trigger_transport"] = "repository-webhook"
    result["proxy_files_written"] = 0
    result["tracking_proxy_files_written"] = sum(
        1
        for content, _message in staged_target_files.values()
        if isinstance(content, str) and TRACKER_MARKER in content
    )
    if not dry_run:
        try:
            gh.json(
                "DELETE",
                f"/repos/{repository}/actions/variables/WORKFLOWS_GATEWAY_URL",
            )
        except core.ApiError as exc:
            message = str(exc)
            if "-> 404:" in message:
                pass
            elif "-> 403:" in message:
                print(
                    f"::warning::Could not delete legacy WORKFLOWS_GATEWAY_URL variable for {repository}: {message}"
                )
            else:
                raise
    return result


core.compile_central = compile_central
core.build_proxy = build_proxy
core.sync_repository = sync_repository


def main() -> int:
    return core.main()


if __name__ == "__main__":
    raise SystemExit(main())
