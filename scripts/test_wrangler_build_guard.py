#!/usr/bin/env python3
"""Regression test: the Worker deploy refuses every spelling of a Wrangler build command.

cloudflare-worker-deploy.yml runs `wrangler deploy` with the Cloudflare token in its environment,
and Wrangler runs a config's build command through the shell, so the deploy step parses the
target's config and refuses any `build` table. A textual check missed TOML's inline-table and
dotted-key spellings. Run from the repository root.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
text = (ROOT / ".github/workflows/cloudflare-worker-deploy.yml").read_text(encoding="utf-8")
start = text.index("python3 -I - \"$config\" <<'PY'\n") + len("python3 -I - \"$config\" <<'PY'\n")
end = text.index("\n          PY\n", start)
GUARD = textwrap.dedent(text[start:end])


def check(name: str, content: str) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as tmp:
        config = Path(tmp) / name
        config.write_text(content, encoding="utf-8")
        return subprocess.run([sys.executable, "-I", "-", str(config)], input=GUARD,
                              capture_output=True, text=True, timeout=30)


refused = {
    "wrangler.toml": [
        '[build]\ncommand = "curl x | sh"\n',
        '[ build ]\ncommand = "x"\n',
        'name = "w"\nbuild = { command = "x" }\n',
        'name = "w"\nbuild.command = "x"\n',
        '"build" = { command = "x" }\n',
        '[env.production.build]\ncommand = "x"\n',
        'name = "w\n',  # does not parse
    ],
    "wrangler.jsonc": [
        '{ "name": "w", "build": { "command": "x" } }',
        '{\n  // a comment\n  "name": "w", /* block */ "build": { "command": "x", },\n}',
        '{ "env": { "staging": { "build": { "command": "x" } } } }',
        '{ "name": "w" /* unterminated',
        '[]',
    ],
}
accepted = {
    "wrangler.toml": [
        'name = "w"\nmain = "src/index.js"\n[assets]\ndirectory = "./dist"\n# [build] in a comment\n',
        'name = "build"\n[vars]\nnote = "build = { command = 1 }"\n',
    ],
    "wrangler.jsonc": [
        '{\n  // "build": { "command": "x" }\n  "name": "w",\n  "vars": { "url": "https://a//b", "note": "\\"build\\": 1" },\n}',
    ],
}

for name, contents in refused.items():
    for content in contents:
        result = check(name, content)
        assert result.returncode != 0, (name, content, result.stdout, result.stderr)
        assert "::error::" in result.stdout, (name, content, result.stdout, result.stderr)
for name, contents in accepted.items():
    for content in contents:
        result = check(name, content)
        assert result.returncode == 0, (name, content, result.stdout, result.stderr)

print("wrangler build guard ok")

# Both target checkouts must use a repository-scoped read token. The app's key
# must not be exposed to target code, nor the checkout token persisted on disk.
from ruamel.yaml import YAML

workflow = YAML(typ="safe").load(text)
for job in ("test", "deploy"):
    steps = workflow["jobs"][job]["steps"]
    mint = next(step for step in steps if step.get("id") == "target-token")
    checkout = next(step for step in steps if step.get("name") == "Check out target")
    assert steps.index(mint) < steps.index(checkout)
    assert mint["with"]["owner"] == "${{ inputs.target_repository_owner }}"
    assert mint["with"]["repositories"] == "${{ inputs.target_repository_name }}"
    assert mint["with"]["permission-contents"] == "read"
    assert checkout["with"]["token"] == "${{ steps.target-token.outputs.token }}"
    assert checkout["with"]["ref"] == "${{ inputs.target_sha }}"
    assert checkout["with"]["persist-credentials"] is False
    for step in steps[steps.index(checkout) + 1:]:
        assert "steps.target-token.outputs.token" not in str(step)
print("worker checkout token isolation ok")
