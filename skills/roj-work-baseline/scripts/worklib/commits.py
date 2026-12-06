"""Commit messages start with a Jira key: the commit-msg hook, the pushed commits and the Bamboo check use this one rule."""
import re
import sys

from baselinelib.project import UsageError, git

from .common import KEY

KEYS = r"{k}(?:\s*(?:/|,|&|\+)\s*{k})*".format(k=KEY)
# The keys, then any separator the team likes (" - ", ": ", a space) and then any other character, so a bare key or a key and separators fails.
SUBJECT = re.compile(r"{}(?![A-Za-z0-9])[\s:,./|-]*[^\s:,./|-]".format(KEYS))
# Subjects git or Bitbucket write themselves, and the ones git rebase --autosquash folds away.
EXEMPT = re.compile(r'(?:Merge |Merged in |Revert "|(?:fixup|squash|amend)! )')
EXAMPLE = 'such as "PROJ-123 - Add totals" or "PROJ-123 / PROJ-456: Add totals"'
ZERO = "0" * 40


def subject_problem(subject):
    """Why a commit subject is refused, or None."""
    if EXEMPT.match(subject) or SUBJECT.match(subject):
        return None
    return "commit message '{}' must start with the Jira key, then what changed, {}".format(subject, EXAMPLE)


def message_problem(text):
    """The first line of a commit message that git has not commented out."""
    for line in text.splitlines():
        if line.startswith("#") or not line.strip():
            continue
        return subject_problem(line.rstrip())
    return None


def commit_msg(path, out):
    """The commit-msg hook's entry: refuse a message file whose subject has no Jira key."""
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            text = handle.read()
    except OSError as error:
        raise UsageError(f"cannot read the commit message file: {error}")
    problem = message_problem(text)
    if problem:
        out("refused: " + problem)
        return 1
    return 0


def problems(project, revisions):
    """One line per commit in the revision list (rev-list arguments) whose subject has no key; merges are skipped."""
    run = git(project.root, "log", "--no-merges", "--format=%h%x09%s", *revisions, "--", check=False)
    if run.returncode != 0:
        raise UsageError("could not read the commits: " + run.stderr.strip())
    found = []
    for line in run.stdout.splitlines():
        short, _, subject = line.partition("\t")
        problem = subject_problem(subject)
        if problem:
            found.append(f"{short}: {problem}")
    return found


def pushed(project, sha, remote_sha):
    """Problems in the commits a push adds: the new ones on the remote's side of the branch, or on no remote branch at all."""
    known = remote_sha != ZERO and git(project.root, "cat-file", "-e", remote_sha + "^{commit}", check=False).returncode == 0
    # Commits already on any remote branch, such as develop merged into the pushed branch, are not the pusher's to fix.
    return problems(project, [sha, "--not", remote_sha, "--remotes"] if known else [sha, "--not", "--remotes"])


def since(project, base, out):
    """The Bamboo check: every commit on this checkout that the default branch lacks."""
    if git(project.root, "rev-parse", "--verify", "--quiet", base + "^{commit}", check=False).returncode != 0:
        raise UsageError(f"{base} is not in this checkout: fetch the default branch first, or name the right one with --base")
    found = problems(project, [f"{base}..HEAD"])
    for line in found:
        out("refused: " + line)
    out(f"commits: {len(found)} without a Jira key")
    return 1 if found else 0


