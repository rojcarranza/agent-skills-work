"""apply: write the missing pieces on a new branch, commit them, and stop before any push. A second run changes nothing."""
import json
import re
import stat
import subprocess

from baselinelib import size
from baselinelib.project import UsageError, git

from . import block, derive
from .common import KEY, PROGRAM, branch_prefixes, program_command, skill_dir
from .lint_run import findings, updated_list

TEMPLATES = PROGRAM.parent / "templates"
HOOK_FILE = ".github/hooks/work-baseline.json"
GITIGNORE_LINES = (".env", ".env.*", "!.env.example")
STARTER = "# %s - instructions for agents working in this repo\n\n"


def hook_json(skill):
    command = f"{skill}/scripts/guard.py"
    return json.dumps({"hooks": {"PreToolUse": [
        {"type": "command", "command": "python3 " + command, "windows": "python " + command, "timeout": 10}]}}, indent=2) + "\n"


def _tree_dirty(p):
    out = git(p.root, "status", "--porcelain", "--untracked-files=all").stdout.splitlines()
    return [line for line in out if line[3:] != ".baseline/"]


def plan(p, skill):
    """Return {path: new text} for every file apply would write, comparing with what exists."""
    profile_path = ".baseline/profile.json"
    current = dict(p.profile())
    changed = {k: v for k, v in derive.defaults(p, skill).items() if k not in current}
    merged = {**current, **changed}
    files = {}
    if changed or p.read(profile_path) is None:
        files[profile_path] = json.dumps(merged, indent=2) + "\n"
    p._profile = merged
    agents = p.read("AGENTS.md") or ""
    secret_store = merged.get("secret_store") if isinstance(merged.get("secret_store"), str) else None
    new = block.replace(agents, block.render(p.rules, secret_store, skill))
    quick = merged.get("quick_check")
    if isinstance(quick, str) and quick not in new:
        new = new.rstrip("\n") + f"\n\n## Quick check\n- `{quick}`\n"
    if not agents:
        new = STARTER % p.root.name + new
    if new != agents:
        files["AGENTS.md"] = new
    hook = (TEMPLATES / "pre-push").read_text()
    if p.read(".githooks/pre-push") != hook:
        files[".githooks/pre-push"] = hook
    if p.read(HOOK_FILE) != hook_json(skill):
        files[HOOK_FILE] = hook_json(skill)
    ignore = p.read(".gitignore") or ""
    missing = [l for l in GITIGNORE_LINES if l not in [x.strip() for x in ignore.splitlines()]]
    if missing:
        files[".gitignore"] = ignore + ("" if not ignore or ignore.endswith("\n") else "\n") + "\n".join(missing) + "\n"
    return files


def _lists(p, written, out):
    """The two lists of today's findings, read as the written files will leave the project."""
    found, broken = findings(p)
    if broken:
        last = (broken[0][2] or ["no output"])[-1].strip()
        raise UsageError(f"lint step {broken[0][0]} exited {broken[0][1]} without naming a file and line ({last}). "
                         "Fix the step or install its tool (doctor lists what is missing), then run apply")
    files = {}
    text = updated_list(p, found)
    if text != p.read(".baseline-lint-known"):
        files[".baseline-lint-known"] = text
    long, _, _ = size.measure(p)
    listed = size.read_list(p)
    keep = {rel: min(count, listed.get(rel, count)) for rel, count in long.items()}
    text = size.render_list(keep)
    if text != p.read(size.LIST_FILE) and (keep or p.read(size.LIST_FILE) is not None):
        files[size.LIST_FILE] = text
    return files


def run(p, key, branch, out):
    skill = skill_dir(p)
    if skill is None:
        raise UsageError("this program is not running from a copy of the skill inside the project. "
                         "Install it into the project first, so Bamboo and every clone carry it: "
                         "cali add github:rojcarranza/agent-skills-work//skills/roj-work-baseline --target copilot, "
                         "and commit what it adds. Then run apply from there")
    if (p.read(".github/copilot-instructions.md") or "").strip():
        raise UsageError(".github/copilot-instructions.md holds text. Ask the team whether the rules live there or in "
                         "AGENTS.md, move the text into AGENTS.md, then run apply again; nothing was written")
    head = git(p.root, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    dirty = _tree_dirty(p)
    files = plan(p, skill)
    if not files:
        files = _lists(p, {}, out)
    if not files and not dirty:
        git(p.root, "config", "--local", "core.hooksPath", ".githooks")
        out("apply: nothing to change; core.hooksPath is .githooks in this clone")
        return 0
    if dirty:
        raise UsageError(f"the working copy has uncommitted changes; commit or stash them first ({dirty[0][3:]})")
    if not key:
        raise UsageError("name the Jira issue this setup answers: apply --key PROJ-123")
    if not re.fullmatch(KEY, key):
        raise UsageError(f"'{key}' is not a Jira key such as PROJ-123")
    prefix = "chore" if "chore" in branch_prefixes(p, p.rules) else branch_prefixes(p, p.rules)[0]
    branch = branch or f"{prefix}/{key}-work-baseline"
    if git(p.root, "rev-parse", "--verify", "--quiet", "refs/heads/" + branch, check=False).returncode == 0:
        raise UsageError(f"branch {branch} already exists; switch to it or delete it, then run apply again")
    git(p.root, "switch", "-c", branch)
    try:
        _write(p, files)
        files.update(_lists(p, files, out))
        _write(p, files)
        git(p.root, "add", "--", *sorted(files))
        message = f"{key} chore: set the project up to the work baseline"
        result = subprocess.run(["git", "-C", str(p.root), "commit", "-q", "-m", message], check=False, capture_output=True, text=True)
        if result.returncode != 0:
            raise UsageError(f"git commit failed: {result.stderr.strip()}")
    except Exception:
        git(p.root, "reset", "-q", "--hard", check=False)
        git(p.root, "clean", "-fdq", check=False)
        git(p.root, "switch", head, check=False)
        git(p.root, "branch", "-D", branch, check=False)
        raise
    git(p.root, "config", "--local", "core.hooksPath", ".githooks")
    for rel in sorted(files):
        out(f"wrote {rel}")
    out(f"committed on {branch}; nothing was pushed")
    out("set core.hooksPath to .githooks in this clone; every other clone runs once: git config core.hooksPath .githooks")
    out(f"next: add the Bamboo task, then open the pull request titled: {key} chore: set the project up to the work baseline")
    out(f"bamboo task: {program_command(p)} lint && {program_command(p)} tests")
    return 0


def _write(p, files):
    for rel, text in sorted(files.items()):
        path = p.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        if rel == ".githooks/pre-push":
            path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    p._profile = None
