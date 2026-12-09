"""Lint as the work baseline runs it: the baseline's lint, without the Markdown sentence search unless the profile asks."""
from baselinelib import lint, scan, size


def searches(project):
    wanted = lint.SEARCHES
    if project.profile().get("markdown_one_sentence") is True:
        return wanted
    return tuple(s for s in wanted if s != "one-sentence")


def checks_run(project):
    return list(searches(project)) + [lint.STEP + name for name, _ in lint.lint_steps(project)]


def findings(project):
    found, broken = lint.run_steps(project)
    keep = set(searches(project))
    return found + [f for f in lint.search(project) if f[0] in keep], broken


def updated_list(project, found):
    """The known-findings list after apply: a check not yet named is added with today's findings; a named one may only fall."""
    named, listed = lint.read_list(project)
    today = lint.tally(found)
    counts = {key: n for key, n in today.items() if key[0] not in named and key[0] not in lint.REFUSED}
    counts.update({key: min(was, today.get(key, 0)) for key, was in listed.items() if key[0] not in lint.REFUSED})
    return lint.render_list(set(checks_run(project)) | named, counts)


def run(project, out):
    found, broken = findings(project)
    named, listed = lint.read_list(project)
    problems, notes, failing = lint.compare(found, named, listed, checks_run(project))
    _, size_problems, _ = size.measure(project)
    secrets = scan.scan(project)
    shown = {}
    for check, rel, number, what in failing:
        shown[(check, rel)] = shown.get((check, rel), 0) + 1
        if shown[(check, rel)] <= lint.SHOWN:
            out(f"fail: {check} {what}" if check.startswith(lint.STEP) else f"fail: {check} {rel}:{number} {what}")
    for (check, rel), count in shown.items():
        if count > lint.SHOWN:
            out(f"fail: {check} {rel}: {count - lint.SHOWN} more findings in this file, not shown")
    for line in problems:
        out("fail: " + line)
    for name, code, tail in broken:
        out(f"fail: step {name} exited {code} without naming a file and line")
        for line in tail:
            out("  " + line)
    for line in size_problems:
        out("fail: size " + line)
    for rel, number, name in secrets:
        out(f"fail: scan {rel}:{number} {name}")
    for line in notes:
        out("note: " + line)
    failures = len(problems) + len(broken) + len(size_problems) + len(secrets)
    out(f"lint: {len(lint.lint_steps(project))} steps and {len(searches(project))} searches run, "
        f"size and scan included, {failures} failures")
    if failures:
        out("next: fix each failure; a line that must stay takes the marker baseline:allow-<check>, which is the team's call")
    return 1 if failures else 0
