"""Command line: check, apply, lint, size, scan, tests, commits, commitmsg, prepush, bamboo, doctor. It never asks a question."""
import os
import sys
from pathlib import Path

from baselinelib import picker, scan, size
from baselinelib.project import Project, UsageError

from . import apply, checks, commits, doctor, lint_run, prepush
from .common import (
    PYTHON_ENV,
    STATUS_GAP,
    STATUS_NOT_YET,
    STATUS_PASS,
    STATUS_WARNING,
    bamboo_task,
)

USAGE = """roj-work-baseline - the baseline's rules for a Bitbucket, Bamboo and Copilot work project

usage: work_baseline.py <command> [options] [project]

commands:
  check [project]             one line per work rule: pass, gap, warning or not yet; exit 1 when a gap exists; changes nothing
  apply --key PROJ-123 [--branch NAME] [project]
                              write the missing pieces on a new branch and commit them; never pushes; a second run changes nothing
  lint [project]              every lint step in the profile and the baseline's searches, size and secret scan included; exit 1 on a new finding
  size [project]              the size check: warns from 900 lines; exit 1 for a file over 1,000 lines that is new, or any listed file that grew
  scan [project]              the secret scanner; exit 1 on a suspected secret; never prints the value
  tests [--list] [--base=REF] [project]
                              run only the tests the change reaches, as the profile's picker block says
  commits [--base=REF] [project]
                              refuse commits since REF (the default branch) whose first line has no Jira key; merges are skipped
  commitmsg FILE              the commit-msg hook's entry: refuse a message file that does not start with a Jira key
  bamboo [project]            print the Bamboo tasks to add; edits nothing
  doctor [project]            list the tools this computer needs as present or missing
  prepush REMOTE URL          the pre-push hook's entry; reads the pushed refs on stdin

project defaults to the current folder. Python 3.9 or newer.
exit codes: 0 ok, 1 a gap or finding, 2 a usage error
"""
LABELS = {STATUS_PASS: "PASS", STATUS_GAP: "GAP", STATUS_WARNING: "WARNING", STATUS_NOT_YET: "NOT YET"}
OPTIONS = {"apply": ("--key", "--branch"), "tests": ("--list", "--base"), "commits": ("--base",)}
# The baseline's own messages name its program; here the program is this one.
REWRITES = (("run baseline apply . to list today's", "run apply to list today's"), ("baseline lint --fix", "fixing the lines by hand"),
            ("run baseline apply . to lower the list", "run apply to lower the list"), ("baseline lint", "lint"),
            ("baseline apply .", "apply"), ("baseline tests", "tests"), ("baseline scan", "scan"))


def _words(out):
    def say(line):
        for old, new in REWRITES:
            line = line.replace(old, new)
        out(line)
    return say


def _default_base(project):
    name = project.profile().get("default_branch")
    if not isinstance(name, str) or not name:
        raise UsageError("name the base: commits --base=origin/develop")
    return "origin/" + name


def _parse(command, args):
    """Return (options, positional) or raise UsageError."""
    options, positional, index = {}, [], 0
    allowed = OPTIONS.get(command, ())
    while index < len(args):
        arg = args[index]
        if arg.startswith("--"):
            name, eq, value = arg.partition("=")
            if name not in allowed:
                raise UsageError(f"unknown option '{name}' for '{command}'")
            if name == "--list":
                options[name] = True
            else:
                if not eq:
                    index += 1
                    value = args[index] if index < len(args) else ""
                if not value:
                    raise UsageError(f"{name} takes a value")
                options[name] = value
        else:
            positional.append(arg)
        index += 1
    return options, positional


def main(argv, out=print):
    if not argv or any(a in ("-h", "--help") for a in argv) or argv[0] == "help":
        out(USAGE.rstrip())
        return 0
    command, rest = argv[0], argv[1:]
    os.environ.setdefault(PYTHON_ENV, Path(sys.executable).as_posix())
    say = _words(out)
    try:
        options, positional = _parse(command, rest)
        if command == "prepush":
            project = Project(".")
            return prepush.main(project, lambda line: print(line, file=sys.stderr))
        if command == "commitmsg":
            if len(positional) != 1:
                raise UsageError("commitmsg takes the commit message file")
            return commits.commit_msg(positional[0], lambda line: print(line, file=sys.stderr))
        if len(positional) > 1:
            raise UsageError(f"{command} takes at most one project folder")
        project = Project(positional[0] if positional else ".")
        if command == "doctor":
            return doctor.run(project, out)
        if command == "check":
            results = checks.run(project)
            for number, rule_id, status, detail in results:
                out(f"{LABELS[status]:<8} {number:2d} {rule_id:<18} {detail}")
            gaps = [r for r in results if r[2] == STATUS_GAP]
            counts = {s: sum(1 for r in results if r[2] == s) for s in LABELS}
            out(f"summary: {counts[STATUS_PASS]} pass, {counts[STATUS_GAP]} gap, "
                f"{counts[STATUS_WARNING]} warning, {counts[STATUS_NOT_YET]} not yet")
            out("next: %s" % ("fix each gap, or run apply for the pieces it writes" if gaps else "nothing to fix"))
            return 1 if gaps else 0
        if command == "apply":
            return apply.run(project, options.get("--key"), options.get("--branch"), say)
        if command == "lint":
            return lint_run.run(project, say)
        if command == "tests":
            return picker.run(project, options.get("--base"), "--list" in options, say)
        if command == "scan":
            findings = scan.scan(project)
            for rel, number, name in findings:
                out(f"{rel}:{number} {name}")
            out(f"scan: {len(findings)} suspected secrets")
            if findings:
                out("next: remove the secret, rotate it, keep it in the team's secret store")
            return 1 if findings else 0
        if command == "size":
            long, problems, notes = size.measure(project)
            for line in problems:
                out("fail: " + line)
            for line in notes:
                out("note: " + line)
            out(f"size: {len(long)} files over {project.rules['size_warn_line']} lines, {len(problems)} problems")
            return 1 if problems else 0
        if command == "commits":
            return commits.since(project, options.get("--base") or _default_base(project), say)
        if command == "bamboo":
            out("Add one Script task to each plan that builds a branch, before the build and test tasks:")
            for line in bamboo_task(project):
                out("  " + line)
            out("The checkout needs the default branch fetched, so the picker can diff against it.")
            out("A plan on the default branch runs the full suite: the profile's nightly_suite, as its own plan.")
            return 0
        out(f"error: unknown command '{command}'")
        out(USAGE.rstrip())
        return 2
    except UsageError as error:
        out(f"error: {error}")
        return 2
    except (BrokenPipeError, KeyboardInterrupt):
        return 2
    except Exception as error:  # noqa: BLE001 - exit 1 means a gap, so any other failure must end in 2
        out(f"error: unexpected failure: {type(error).__name__}: {error}")
        return 2
