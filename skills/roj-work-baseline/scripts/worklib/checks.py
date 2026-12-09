"""One check per work rule in rules/rules.json. Each returns (status, detail) and changes nothing."""
import json
import os
import re
from pathlib import Path

from baselinelib import lint, picker, scan, size
from baselinelib.project import SKIPPED_PARTS, UsageError, git

from . import block
from .common import STATUS_GAP as GAP
from .common import STATUS_NOT_YET as NOT_YET
from .common import STATUS_PASS as PASS
from .common import STATUS_WARNING as WARNING
from .common import bamboo_task, branch_prefixes, skill_dir
from .lint_run import checks_run, searches

PATH_RE = re.compile(r"`([^`\s*?<>{}$~]+/[^`\s*?<>{}$~]*)`")


def _is_none(value):
    return isinstance(value, str) and value.startswith("none")


def _rule_file(p):
    agents = p.read("AGENTS.md")
    copilot = (p.read(".github/copilot-instructions.md") or "").strip()
    if copilot:
        return GAP, ".github/copilot-instructions.md holds text: decide with the team where the rules live, then move it into AGENTS.md"
    if agents is None:
        return GAP, "AGENTS.md missing"
    found = block.find(agents)
    if not found:
        return GAP, "work block missing in AGENTS.md"
    version = p.rules["version"]
    if found[0] < version:
        return WARNING, f"work block is v{found[0]}, current is v{version}"
    secret_store = p.profile().get("secret_store")
    skill = skill_dir(p) or p.profile().get("skill_dir", ".github/skills/roj-work-baseline")
    if found[1] != block.render(p.rules, secret_store if isinstance(secret_store, str) else None, skill):
        return WARNING, "work block differs from the current rules: run apply"
    if block.PLACEHOLDER in found[1]:
        return GAP, "the work block still says <the team's secret store>: name the store in the profile, then run apply"
    return PASS, f"AGENTS.md has the current work block v{version}"


def missing_paths(p, text):
    found = []
    for raw in PATH_RE.findall(text):
        rel = raw.split(":")[0].removeprefix("./").rstrip("/")
        if not rel or "://" in raw or rel.startswith(("/", "-", "..")):
            continue
        if not p.exists(rel) and rel not in found:
            found.append(rel)
    return found


def _rule_file_small(p):
    agents = p.read("AGENTS.md")
    if agents is None:
        return NOT_YET, "no rule file yet"
    words = len(agents.split())
    gone = missing_paths(p, agents)
    if words > p.rules["rule_file_max_words"]:
        return GAP, f"AGENTS.md has {words} words, over the {p.rules['rule_file_max_words']}-word ceiling; prune it"
    if gone:
        return GAP, "AGENTS.md names paths that do not exist: {}".format(", ".join(gone))
    if words > p.rules["rule_file_warn_words"]:
        return WARNING, f"AGENTS.md has {words} words, over the {p.rules['rule_file_warn_words']}-word warning; prune it"
    return PASS, f"AGENTS.md has {words} words and every path it names exists"


def _tracked(p, rel):
    return git(p.root, "ls-files", "--error-unmatch", rel, check=False).returncode == 0


def _push_hook(p):
    where = skill_dir(p)
    if where is None:
        return GAP, "this program is not running from a copy committed in the project: install the skill into .github/skills and commit it"
    if not _tracked(p, where + "/scripts/work_baseline.py"):
        return GAP, f"{where} is not committed: Bamboo and every clone need it"
    hook = p.root / ".githooks" / "pre-push"
    if not hook.is_file():
        return GAP, ".githooks/pre-push missing"
    if "roj-work-baseline" not in hook.read_text():
        return GAP, ".githooks/pre-push is not the roj-work-baseline hook"
    if not os.access(hook, os.X_OK):
        return GAP, ".githooks/pre-push is not executable"
    message_hook = p.root / ".githooks" / "commit-msg"
    if not message_hook.is_file() or "roj-work-baseline" not in message_hook.read_text():
        return GAP, ".githooks/commit-msg missing: run apply"
    if not os.access(message_hook, os.X_OK):
        return GAP, ".githooks/commit-msg is not executable"
    path = git(p.root, "config", "--local", "core.hooksPath", check=False).stdout.strip()
    if path != ".githooks":
        return GAP, "core.hooksPath is not .githooks in this clone: run git config core.hooksPath .githooks"
    return PASS, ".githooks/pre-push and commit-msg are set in this clone"


def _agent_no_push(p):
    text = p.read(".github/hooks/work-baseline.json")
    if text is None:
        return GAP, ".github/hooks/work-baseline.json missing"
    try:
        hooks = json.loads(text)["hooks"]["PreToolUse"]
    except (ValueError, KeyError, TypeError):
        return GAP, ".github/hooks/work-baseline.json is not a PreToolUse hook file"
    if not any("guard.py" in str(h.get(field, "")) for h in hooks if isinstance(h, dict) for field in ("bash", "powershell", "command")):
        return GAP, "no PreToolUse hook runs guard.py"
    where = skill_dir(p) or p.profile().get("skill_dir", "")
    if not (p.root / where / "scripts" / "guard.py").is_file():
        return GAP, "guard.py is not in the project's copy of the skill"
    return PASS, "Copilot's agent hook runs guard.py (agent hooks are in preview)"


def env_ignored(p):
    return any(line.strip() in (".env", ".env*", "*.env", "/.env", ".env.*") for line in (p.read(".gitignore") or "").splitlines())


def _no_secrets(p):
    if not env_ignored(p):
        return GAP, ".env is not ignored in .gitignore"
    findings = scan.scan(p)
    if findings:
        return GAP, f"{len(findings)} suspected secrets; run work_baseline.py scan"
    return PASS, ".env ignored, nothing found; the hook and Bamboo run the same scan through lint"


def _size_limit(p):
    long, problems, notes = size.measure(p)
    if problems:
        return GAP, "; ".join(problems)
    if notes:
        return WARNING, "; ".join(notes)
    return PASS, f"{len(long)} files over {p.rules['size_warn_line']} lines, none new or grown"


def _issue_first(p):
    found = block.find(p.read("AGENTS.md"))
    if not (found and "Find or create the Jira issue first" in found[1]):
        return GAP, "the Jira rule is not in the work block"
    try:
        prefixes = branch_prefixes(p, p.rules)
    except UsageError as error:
        return GAP, str(error)
    return PASS, "rule in the block; the hooks check commit messages and branch names with prefixes {}".format(", ".join(prefixes))


def _bitbucket_settings(p):
    return NOT_YET, "read by the Bitbucket settings check, a later piece; until then ask a repository admin"


def _secret_store(p):
    value = p.profile().get("secret_store")
    if isinstance(value, str) and value.strip():
        return PASS, f"secret store: {value}"
    return GAP, "the profile names no secret store: add secret_store to .baseline/profile.json"


def bamboo_files(p):
    # The skill's own bamboo.md names the program but is no task, so documents and the skill folder do not count.
    skill = skill_dir(p) or ""
    return [f for f in p.files() if "bamboo" in f.lower() and Path(f).suffix in (".yml", ".yaml", ".java", ".xml", ".sh")
            and not (skill and f.startswith(skill + "/"))]


def _tests_lint(p):
    if not p.code_files():
        return NOT_YET, "no code yet"
    named = [f for f in bamboo_files(p) if "work_baseline.py" in (p.read(f) or "")]
    if named:
        return PASS, f"a Bamboo file runs the checks: {named[0]}"
    plan = p.profile().get("bamboo_plan")
    if isinstance(plan, str) and plan.strip():
        return PASS, f"Bamboo plan {plan} is named; it lives outside the project, so confirm it runs: {' && '.join(bamboo_task(p))}"
    lines = "` and `".join(bamboo_task(p))
    return GAP, f"no Bamboo task runs the checks: add the task `{lines}`, then name the plan as bamboo_plan in the profile"


def _quick_check(p):
    if not p.code_files():
        return NOT_YET, "no code yet"
    value = p.profile().get("quick_check")
    if not isinstance(value, str) or not value:
        return GAP, "the profile names no quick check: add quick_check to .baseline/profile.json"
    if _is_none(value):
        return GAP, "the quick check has no none: name the command"
    if value not in (p.read("AGENTS.md") or ""):
        return GAP, f"AGENTS.md does not name the quick check: {value}"
    return PASS, f"quick check: {value}"


def has_tests(p):
    return bool(p.profile().get("test_command") or p.profile().get("picker"))


def _test_picker(p):
    if not has_tests(p):
        return NOT_YET, "no tests yet"
    value = p.profile().get("test_picker")
    if not isinstance(value, str) or not value:
        return GAP, "the profile names no test picker: add test_picker to .baseline/profile.json"
    if not _is_none(value):
        found = picker.problems(p.profile())
        if found:
            return GAP, found[0]
    return PASS, f"test picker: {value}"


def _nightly_suite(p):
    if not has_tests(p):
        return NOT_YET, "no tests yet"
    value = p.profile().get("nightly_suite")
    if not isinstance(value, str) or not value:
        return GAP, "the profile names no nightly Bamboo plan: add nightly_suite, the plan's name, or none: <reason>"
    pick = p.profile().get("test_picker")
    if _is_none(value) and isinstance(pick, str) and not _is_none(pick):
        return GAP, "the picker skips tests on each push, so a Bamboo plan must run the full suite on the default branch: name it"
    return PASS, f"nightly suite: {value}"


def _lint_steps(p):
    if not p.code_files():
        return NOT_YET, "no code yet"
    try:
        missing = lint.missing_linters(p)
    except UsageError as error:
        return GAP, str(error)
    if missing:
        return GAP, "no lint step runs a linter for {}".format(", ".join(
            "{} ({})".format(name, " or ".join(lint.LINTERS[name][1])) for name in missing))
    named, _ = lint.read_list(p)
    unlisted = [c for c in checks_run(p) if c not in named]
    if unlisted:
        return GAP, "{} not on {} yet: run apply to list today's findings".format(", ".join(unlisted), lint.LIST_FILE)
    return PASS, f"lint runs {len(lint.lint_steps(p))} steps and {len(searches(p))} searches, today's findings listed"


def _install_scripts(p):
    folders = sorted({str(Path(f).parent) for f in p.files() if Path(f).name == "package.json"
                      and not SKIPPED_PARTS.intersection(Path(f).parts)})
    if not folders:
        return NOT_YET, "no npm packages"
    unguarded = []
    for folder in folders:
        base = "" if folder == "." else folder + "/"
        npmrc = (p.read(base + ".npmrc") or "") + (p.read(".npmrc") or "")
        allowlist = "onlyBuiltDependencies" in (p.read(base + "package.json") or "") + (p.read(base + "pnpm-workspace.yaml") or "")
        if not (re.search(r"(?m)^\s*ignore-scripts\s*=\s*true", npmrc) or allowlist):
            unguarded.append(base + "package.json")
    if unguarded:
        return GAP, "{} lets every package run install scripts: set ignore-scripts=true in .npmrc".format(", ".join(unguarded))
    return PASS, "install scripts run only for listed packages"


def _test_split(p):
    if not has_tests(p):
        return NOT_YET, "no tests yet"
    profile = p.profile()
    for key, label in (("unit_tests", "unit test command"), ("nightly_label", "nightly label")):
        if not isinstance(profile.get(key), str) or not profile[key]:
            return GAP, f"the profile names no {label}: add {key} to .baseline/profile.json"
    unit, label = profile["unit_tests"], profile["nightly_label"]
    limit, most = profile.get("unit_time_limit"), p.rules["unit_time_limit_max"]
    if not _is_none(unit):
        if isinstance(limit, bool) or not isinstance(limit, (int, float)) or limit <= 0:
            return GAP, "the profile names no unit time limit: add unit_time_limit, the seconds the unit command allows a test"
        if limit > most:
            return GAP, f"the unit time limit is {limit:g} seconds, over the {most}-second most"
    if not _is_none(label) and _is_none(profile.get("nightly_suite")):
        return GAP, "labeled tests run nightly, so a Bamboo plan must run them: name it"
    return PASS, f"unit tests: {unit}; nightly label: {label}"


CHECKS = {
    "one-rule-file": _rule_file, "rule-file-small": _rule_file_small, "push-hook": _push_hook,
    "agent-no-push": _agent_no_push, "no-secrets": _no_secrets, "size-limit": _size_limit,
    "issue-first": _issue_first, "bitbucket-settings": _bitbucket_settings, "secret-store": _secret_store,
    "tests-lint": _tests_lint, "quick-check": _quick_check, "test-picker": _test_picker,
    "nightly-suite": _nightly_suite, "lint-steps": _lint_steps, "install-scripts": _install_scripts,
    "test-split": _test_split,
}


def run(project):
    """One (number, id, status, detail) per rule in the rule list."""
    return [(r["number"], r["id"], *CHECKS[r["id"]](project)) for r in project.rules["rules"]]
