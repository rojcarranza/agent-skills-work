"""The pre-push check: branch name, then lint (secrets and size included), then the tests the change reaches."""
import sys

from baselinelib import picker
from baselinelib.project import UsageError, git

from . import lint_run
from .common import branch_problem

ZERO = "0" * 40


def _base(project):
    name = project.profile().get("default_branch")
    ref = f"origin/{name}" if isinstance(name, str) else None
    if ref and git(project.root, "rev-parse", "--verify", "--quiet", ref + "^{commit}", check=False).returncode == 0:
        return ref
    return None


def run(project, lines, out):
    """lines: the pushed refs, one 'local_ref local_sha remote_ref remote_sha' each. Exit 1 refuses the push."""
    pushes = [l.split() for l in lines if len(l.split()) == 4]
    branches = [(sha, ref) for _, sha, ref, _ in pushes if ref.startswith("refs/heads/") and sha != ZERO]
    refused = False
    for _, ref in branches:
        problem = branch_problem(project, project.rules, ref[len("refs/heads/"):])
        if problem:
            out("refused: " + problem)
            refused = True
    if refused or not branches:
        return 1 if refused else 0
    head = git(project.root, "rev-parse", "HEAD").stdout.strip()
    for sha, ref in branches:
        if sha != head:
            out(f"refused: {ref} is not the commit checked out here; the checks read this working copy. Check the branch out, then push")
            return 1
    dirty = git(project.root, "status", "--porcelain", "--untracked-files=no").stdout.strip()
    if dirty:
        out("note: tracked files have uncommitted changes; the checks read them, the push sends the commit")
    if lint_run.run(project, out) != 0:
        out("refused: lint failed")
        return 1
    pick = project.profile().get("test_picker")
    if isinstance(pick, str) and pick.startswith("none"):
        out(f"tests: none: {pick}")
        return 0
    try:
        code = picker.run(project, _base(project), False, out)
    except UsageError as error:
        out(f"refused: {error}")
        return 1
    if code != 0:
        out("refused: tests failed")
    return code


def main(project, out):
    return run(project, sys.stdin.read().splitlines(), out)


