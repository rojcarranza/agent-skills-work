"""The pre-push check: branch name, the Jira key in each commit the push adds, then, in a clean copy of the pushed commit, lint (secrets and size included) and the tests the change reaches."""
import os
import shutil
import sys
import tempfile
from pathlib import Path

from baselinelib import picker
from baselinelib.project import Project, UsageError, git

from . import commits, lint_run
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
    for _, sha, ref, remote_sha in pushes:
        if ref.startswith("refs/heads/") and sha != ZERO:
            try:
                found = commits.pushed(project, sha, remote_sha)
            except UsageError as error:
                found = [str(error)]
            for line in found:
                out("refused: " + line)
            refused = refused or bool(found)
    if refused or not branches:
        return 1 if refused else 0
    for sha, ref in branches:
        out(f"checking a clean copy of {ref} at {sha[:9]}")
        code = _check_copy(project, sha, out)
        if code != 0:
            return code
    return 0


def _check_copy(project, sha, out):
    """Lint and test exactly the pushed commit, in a throwaway checkout, so uncommitted edits never count."""
    copy = Path(tempfile.mkdtemp(prefix="work-baseline-"))
    added = git(project.root, "worktree", "add", "--detach", "--force", str(copy), sha, check=False)
    try:
        if added.returncode != 0:
            out("refused: could not check out the pushed commit: " + added.stderr.strip())
            return 1
        return _checks_in_copy(copy, out)
    finally:
        git(project.root, "worktree", "remove", "--force", str(copy), check=False)
        shutil.rmtree(copy, ignore_errors=True)
        git(project.root, "worktree", "prune", check=False)


# Git exports these to a hook run from a linked worktree; left in place, every git command in the
# copy would read the pushing worktree's HEAD and index instead of the pushed commit.
INHERITED = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_PREFIX")


def _checks_in_copy(copy, out):
    kept = {name: os.environ.pop(name) for name in INHERITED if name in os.environ}
    try:
        return _checks(Project(copy), out)
    finally:
        os.environ.update(kept)


def _checks(project, out):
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


