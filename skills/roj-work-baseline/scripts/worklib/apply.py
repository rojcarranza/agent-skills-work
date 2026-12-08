"""apply: write the missing pieces on a new branch, commit them, and stop before any push. A second run changes nothing."""
import json
import re
import stat
import subprocess

from baselinelib import size
from baselinelib.project import UsageError, git

from . import block, derive
from .common import KEY, PROGRAM, bamboo_task, branch_prefixes, skill_dir
from .lint_run import findings, updated_list

TEMPLATES = PROGRAM.parent / "templates"
HOOK_FILE = ".github/hooks/work-baseline.json"
GITIGNORE_LINES = (".env", ".env.*", "!.env.example")
STARTER = "# %s - instructions for agents working in this repo\n\n"


def hook_json(skill):
    # "windows" is not a documented key in a hook file: bash and powershell are, and a bare command would run in both shells.
    command = f"{skill}/scripts/guard.py"
    # PowerShell reports a program's exit 2 as 1, which Copilot shows as "hook errored" without the reason.
    # A python that cannot start leaves $LASTEXITCODE as it was, and a profile may have left 0, which would allow the call.
    powershell = "$global:LASTEXITCODE = 1; python " + command + "; exit $LASTEXITCODE"
    return json.dumps({"version": 1, "hooks": {"PreToolUse": [
        {"type": "command", "bash": '"$(command -v python3 || command -v python)" ' + command,
         "powershell": powershell, "timeoutSec": 10}]}}, indent=2) + "\n"


PROFILE = ".baseline/profile.json"
HOOKS = ("pre-push", "commit-msg")
HOOK_PATHS = tuple(".githooks/" + name for name in HOOKS)
ATTRIBUTES = tuple(f"{path} text eol=lf" for path in HOOK_PATHS)


def _tree_dirty(p):
    """Changed files other than the profile, which the skill writes with the user's answers before apply."""
    out = git(p.root, "status", "--porcelain", "--untracked-files=all").stdout.splitlines()
    return [line for line in out if line[3:] != PROFILE]


def _profile_pending(p):
    return bool(git(p.root, "status", "--porcelain", "--untracked-files=all", "--", PROFILE).stdout.strip())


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
    for name in HOOKS:
        text = (TEMPLATES / name).read_text()
        if p.read(".githooks/" + name) != text:
            files[".githooks/" + name] = text
    attributes = p.read(".gitattributes") or ""
    lacking = [line for line in ATTRIBUTES if line not in [x.strip() for x in attributes.splitlines()]]
    if lacking:
        files[".gitattributes"] = attributes + ("" if not attributes or attributes.endswith("\n") else "\n") + "\n".join(lacking) + "\n"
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
    pending = _profile_pending(p)
    if not files and not dirty and not pending:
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
    profile_before = p.read(PROFILE)
    try:
        _write(p, files)
        files.update(_lists(p, files, out))
        _write(p, files)
        files.setdefault(PROFILE, "")
        git(p.root, "add", "--", *sorted(files))
        for path in HOOK_PATHS:
            if path in files:
                git(p.root, "add", "--chmod=+x", "--", path)
        message = f"{key} chore: set the project up to the work baseline"
        result = subprocess.run(["git", "-C", str(p.root), "commit", "-q", "-m", message], check=False, capture_output=True, text=True)
        if result.returncode != 0:
            raise UsageError(f"git commit failed: {result.stderr.strip()}")
    except Exception:
        _undo(p, files, profile_before)
        git(p.root, "switch", head, check=False)
        git(p.root, "branch", "-D", branch, check=False)
        raise
    git(p.root, "config", "--local", "core.hooksPath", ".githooks")
    for rel in sorted(files):
        if rel != PROFILE or profile_before != p.read(PROFILE):
            out(f"wrote {rel}")
    out(f"committed on {branch}; nothing was pushed")
    out("set core.hooksPath to .githooks in this clone; every other clone runs once: git config core.hooksPath .githooks")
    out(f"next: add the Bamboo task, then open the pull request titled: {key} chore: set the project up to the work baseline")
    out("bamboo task: " + " && ".join(bamboo_task(p)))
    return 0


def _write(p, files):
    for rel, text in sorted(files.items()):
        path = p.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        # A hook with CRLF line endings does not run under sh, so every file is written with LF.
        path.write_bytes(text.encode("utf-8"))
        if rel in HOOK_PATHS:
            path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    p._profile = None


def _undo(p, files, profile_before):
    """Put back what a failed apply wrote, leaving the answers the user wrote into the profile as they were."""
    git(p.root, "reset", "-q", check=False)
    for rel in files:
        if rel == PROFILE:
            continue
        if git(p.root, "cat-file", "-e", "HEAD:" + rel, check=False).returncode == 0:
            git(p.root, "checkout", "-q", "HEAD", "--", rel, check=False)
        else:
            (p.root / rel).unlink(missing_ok=True)
    path = p.root / PROFILE
    if profile_before is None:
        path.unlink(missing_ok=True)
    else:
        path.write_bytes(profile_before.encode("utf-8"))
