"""What every module of the work program shares: the program's own place, branch names and the skill folder."""
import re
from pathlib import Path

from baselinelib.project import UsageError

PROGRAM = Path(__file__).resolve().parent.parent / "work_baseline.py"
SKILL_DIRS = (".github/skills", ".agents/skills", ".claude/skills")
STATUS_PASS, STATUS_GAP, STATUS_WARNING, STATUS_NOT_YET = "pass", "gap", "warning", "not yet"
KEY = r"[A-Z][A-Z0-9]+-[0-9]+"


def skill_dir(project):
    """The skill's folder relative to the project, when the program runs from a committed copy in it."""
    try:
        rel = PROGRAM.parent.parent.relative_to(project.root)
    except ValueError:
        return None
    return rel.as_posix() if rel.as_posix().startswith(SKILL_DIRS) else None


PYTHON_ENV = "WORK_BASELINE_PYTHON"


def program_command(project, python="python3"):
    """The command Bamboo and the quick check run, from the project root."""
    where = skill_dir(project) or ".github/skills/roj-work-baseline"
    return f"{python} {where}/scripts/work_baseline.py"


def bamboo_task(project):
    """The two lines of the Bamboo Script task; bamboo.md documents the same form."""
    program = program_command(project)
    base = project.profile().get("default_branch") or "develop"
    return [f"{program} lint", f"{program} tests --base=origin/{base}"]


def branch_prefixes(project, rules):
    value = project.profile().get("branch_prefixes", rules["default_branch_prefixes"])
    if not isinstance(value, list) or not value or not all(isinstance(v, str) and re.fullmatch(r"[a-z]+", v) for v in value):
        raise UsageError("branch_prefixes in .baseline/profile.json must list lowercase prefixes such as [\"feature\", \"bugfix\"]")
    return value


VERSION = r"[0-9]+(?:\.[0-9]+)+(?:-[-.a-zA-Z0-9]+)?"
VERSIONED = ("release", "hotfix")


def branch_pattern(project, rules):
    prefixes = branch_prefixes(project, rules)
    named = r"(?:{})/{}[-._a-zA-Z0-9]*".format("|".join(prefixes), KEY)
    versioned = [p for p in prefixes if p in VERSIONED]
    if versioned:
        named += r"|(?:{})/{}".format("|".join(versioned), VERSION)
    default = project.profile().get("default_branch")
    if isinstance(default, str) and default:
        named += "|" + re.escape(default)
    return re.compile(named)


def branch_problem(project, rules, branch):
    """Why a branch name is refused, or None."""
    if branch_pattern(project, rules).fullmatch(branch):
        return None
    prefixes = branch_prefixes(project, rules)
    message = "branch '{}' must be named <prefix>/<JIRA-KEY>-<topic> with a prefix of {}, such as {}/PROJ-123-short-topic".format(
        branch, ", ".join(prefixes), prefixes[0])
    versioned = [p for p in prefixes if p in VERSIONED]
    if versioned:
        message += ", or {}, such as {}/1.4.0".format(" or ".join(p + "/<version>" for p in versioned), versioned[0])
    return message
