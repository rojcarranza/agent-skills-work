"""What apply can read from a project to fill the profile: languages, lint steps, the picker and branch prefixes.

Only what the files show is written. A fact only the team knows, such as the secret store or the nightly
Bamboo plan, is left out, so check reports it as a gap until the skill has asked.
"""
import re
from pathlib import Path

from baselinelib.project import git

from .common import KEY, PYTHON_ENV, VERSION, VERSIONED, program_command

LANGUAGE_BY_SUFFIX = {".java": "java", ".py": "python", ".sh": "shell", ".bash": "shell", ".go": "go",
                      ".ts": "javascript", ".tsx": "javascript", ".js": "javascript", ".jsx": "javascript", ".mjs": "javascript"}


def languages(project):
    return sorted({LANGUAGE_BY_SUFFIX[Path(f).suffix] for f in project.code_files() if Path(f).suffix in LANGUAGE_BY_SUFFIX})


def java_linter(project):
    """The Maven lint goal the pom already configures, or None."""
    pom = project.read("pom.xml") or ""
    for plugin, goal in (("maven-checkstyle-plugin", "checkstyle:check"), ("spotless-maven-plugin", "spotless:check"),
                         ("maven-pmd-plugin", "pmd:check"), ("spotbugs-maven-plugin", "spotbugs:check")):
        if plugin in pom:
            return f"mvn -B -q {goal}"
    return None


def lint_steps(project, langs):
    steps = {}
    if "python" in langs:
        steps["ruff"] = "ruff check --quiet --output-format concise ."
    if "shell" in langs:
        steps["shellcheck"] = "git ls-files -z '*.sh' '*.bash' | xargs -0 shellcheck -f gcc"
    if "go" in langs:
        steps["golangci-lint"] = "golangci-lint run"
    if "java" in langs and java_linter(project):
        steps["java-lint"] = java_linter(project)
    return steps


# The program exports the interpreter it runs under, so a picked test uses a Python that exists on
# this computer: Git for Windows may have only python, and the picker never swaps names.
PYTHON = f'"${{{PYTHON_ENV}:-python3}}"'


def picker_block(project, langs):
    """A picker block for the project's main test runner, or None when the files do not show one."""
    if project.exists("pom.xml"):
        return {"test_files": ["*Test.java", "*Tests.java", "*IT.java"], "shared": [],
                "run": "mvn -B -q test -Dtest={classes} -Dsurefire.failIfNoSpecifiedTests=false", "run_all": "mvn -B -q verify", "budget_seconds": 900}
    if "python" in langs:
        text = (project.read("pyproject.toml") or "") + (project.read("requirements.txt") or "")
        runner = f"{PYTHON} -m pytest {{files}}" if "pytest" in text else f"{PYTHON} -m unittest {{modules}}"
        return {"test_files": ["test_*.py", "*_test.py"], "shared": [], "run": runner,
                "run_all": runner.split(" {")[0] + (" discover" if "unittest" in runner else ""), "budget_seconds": 600}
    return None


def default_branch(project):
    ref = git(project.root, "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD", check=False).stdout.strip()
    if ref:
        return ref.rsplit("/", 1)[-1]
    for name in ("develop", "main", "master"):
        if git(project.root, "rev-parse", "--verify", "--quiet", "refs/remotes/origin/" + name, check=False).returncode == 0:
            return name
    return None


def prefixes_in_use(project):
    """Prefixes of the remote branches that already carry a Jira key, in order of use, then release and hotfix
    when a branch carries a version under them; none when no branch carries a key, so the defaults stay."""
    names = git(project.root, "for-each-ref", "--format=%(refname:short)", "refs/remotes/origin", check=False).stdout.splitlines()
    counts, versioned = {}, set()
    for name in names:
        m = re.fullmatch(rf"origin/([a-z]+)/{KEY}.*", name)
        if m:
            counts[m.group(1)] = counts.get(m.group(1), 0) + 1
        m = re.fullmatch(rf"origin/({'|'.join(VERSIONED)})/{VERSION}", name)
        if m:
            versioned.add(m.group(1))
    keyed = [p for p, _ in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]
    return keyed + sorted(versioned - set(keyed)) if keyed else []


def defaults(project, skill):
    """The profile keys apply adds when the profile lacks them."""
    langs = languages(project)
    base = {"languages": langs, "skill_dir": skill}
    steps = lint_steps(project, langs)
    if steps:
        base["lint_steps"] = steps
    command = program_command(project)
    base["quick_check"] = f"{command} lint && {command} tests"
    block = picker_block(project, langs)
    if block:
        base["test_picker"] = "work_baseline tests"
        base["picker"] = block
    prefixes = prefixes_in_use(project)
    if prefixes:
        base["branch_prefixes"] = prefixes
    branch = default_branch(project)
    if branch:
        base["default_branch"] = branch
    return base
