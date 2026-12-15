"""roj-work-baseline (issue #154): the work program, the pre-push hook, Copilot's guard
and the pinned copy of the baseline's check code, run as a work project would run them.

Every test builds a scratch git working copy with a bare repository as its remote and
pushes through the real git hook. The scratch Python project's lint step is a syntax check
with Python's own parser, and the scratch Maven project's picker is off, because Maven's
linters and tests need a network.

  python3 -m unittest test_work_baseline_integration -v
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SKILL = ROOT / "skills" / "roj-work-baseline"
sys.path.insert(0, str(ROOT / "tools"))

import sync_baseline

PROGRAM = ".github/skills/roj-work-baseline/scripts/work_baseline.py"
# Built at run time so this file holds nothing the secret scanner would stop; AWS's documented example key.
FAKE_KEY = "AKIA" + "IOSFODNN7EXAMPLE"
HAS_GIT_AND_SH = bool(shutil.which("git") and shutil.which("sh"))


def python_source(lines):
    return "".join(f"setting_{n} = {n}\n" for n in range(lines))


def git(cwd, *args, check=True, env=None):
    run = subprocess.run(["git", "-C", str(cwd), *args], check=False, capture_output=True, text=True, env=env)
    if check and run.returncode != 0:
        raise AssertionError("git {} failed: {}".format(" ".join(args), run.stderr))
    return run


@unittest.skipUnless(HAS_GIT_AND_SH, "needs git and sh")
class ScratchProject(unittest.TestCase):
    """A work project: develop pushed to a bare remote, the skill committed in .github/skills."""

    KIND = "python"

    def setUp(self):
        base = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, base, ignore_errors=True)
        self.remote, self.work = base / "remote.git", base / "work"
        subprocess.run(["git", "init", "-q", "--bare", str(self.remote)], check=True)
        self.work.mkdir()
        git(self.work, "init", "-q", "-b", "develop")
        for key, value in (("user.name", "Test"), ("user.email", "test@example.com")):
            git(self.work, "config", key, value)
        git(self.work, "remote", "add", "origin", str(self.remote))
        shutil.copytree(SKILL, self.work / ".github" / "skills" / "roj-work-baseline",
                        ignore=shutil.ignore_patterns("__pycache__"))
        getattr(self, "files_" + self.KIND)()
        git(self.work, "add", "-A")
        git(self.work, "commit", "-qm", "PROJ-1 initial project")
        git(self.work, "push", "-q", "origin", "develop")
        git(self.work, "remote", "set-head", "origin", "develop")

    def write(self, rel, text):
        path = self.work / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, "utf-8")

    def files_python(self):
        self.write("app/__init__.py", "")
        self.write("app/calc.py", "def add(a, b):\n    return a + b\n")
        self.write("tests/__init__.py", "")
        self.write("tests/test_calc.py",
                   "import unittest\n\nfrom app.calc import add\n\n\nclass AddTest(unittest.TestCase):\n"
                   "    def test_add(self):\n        self.assertEqual(add(1, 2), 3)\n")
        self.write(".baseline/profile.json", json.dumps({
            "lint_steps": {"syntax": "python3 -B -c \"import ast, pathlib; "
                                       "[ast.parse(p.read_text()) for p in pathlib.Path('app').rglob('*.py')]\""}, "secret_store": "the team vault"}))

    def files_maven(self):
        self.write("pom.xml", "<project><modelVersion>4.0.0</modelVersion><groupId>x</groupId>"
                              "<artifactId>shop</artifactId><version>1</version></project>\n")
        self.write("src/main/java/shop/Order.java", "package shop;\n\npublic class Order {\n}\n")
        self.write("src/test/java/shop/OrderTest.java",
                   "package shop;\n\nimport org.junit.jupiter.api.Test;\n\nclass OrderTest {\n"
                   "    @Test\n    void builds() {\n        assert new Order() != null;\n    }\n}\n")
        self.write(".baseline/profile.json", json.dumps({
            "lint_steps": {"always-passes": "python3 -c pass"}, "test_picker": "none: scratch project",
            "secret_store": "the team vault"}))

    def program(self, *args, cwd=None):
        run = subprocess.run([sys.executable, PROGRAM, *args], cwd=str(cwd or self.work), check=False, capture_output=True, text=True)
        return run.returncode, run.stdout + run.stderr

    def applied(self):
        code, out = self.program("apply", "--key", "PROJ-2")
        self.assertEqual(code, 0, out)
        git(self.work, "switch", "-q", "develop")
        git(self.work, "merge", "-q", "--ff-only", "chore/PROJ-2-work-baseline")
        git(self.work, "push", "-q", "origin", "develop")

    def branch(self, name):
        git(self.work, "switch", "-q", "-c", name)

    def push(self, name):
        run = git(self.work, "push", "origin", name, check=False)
        return run.returncode, run.stderr

    def on_remote(self, name):
        return name in git(self.work, "ls-remote", "--heads", "origin").stdout


class TestHook(ScratchProject):
    """The pre-push hook as a work project runs it, in scratch Python and Maven projects."""

    def setUp(self):
        super().setUp()
        self.applied()

    def test_misnamed_branch_is_refused(self):
        self.branch("my-experiment")
        code, err = self.push("my-experiment")
        self.assertNotEqual(code, 0)
        self.assertIn("must be named <prefix>/<JIRA-KEY>-<topic>", err)
        self.assertFalse(self.on_remote("my-experiment"))

    def test_right_prefix_without_a_jira_key_is_refused(self):
        self.branch("feature/add-totals")
        code, err = self.push("feature/add-totals")
        self.assertNotEqual(code, 0)
        self.assertIn("must be named", err)

    def test_new_file_over_the_limit_is_refused(self):
        self.branch("feature/PROJ-3-big-file")
        self.write("app/big.py", python_source(1001))
        git(self.work, "add", "-A")
        git(self.work, "commit", "-qm", "PROJ-3 big file")
        code, err = self.push("feature/PROJ-3-big-file")
        self.assertNotEqual(code, 0)
        self.assertIn("fail: size app/big.py has 1001 lines and is not on the list", err)
        self.assertFalse(self.on_remote("feature/PROJ-3-big-file"))

    def test_planted_key_is_refused_without_printing_it(self):
        self.branch("feature/PROJ-4-key")
        self.write("app/settings.py", f"AWS_ACCESS_KEY_ID = '{FAKE_KEY}'\n")
        git(self.work, "add", "-A")
        git(self.work, "commit", "-qm", "PROJ-4 settings")
        code, err = self.push("feature/PROJ-4-key")
        self.assertNotEqual(code, 0)
        self.assertIn("fail: scan app/settings.py:1 AWS access key id", err)
        self.assertNotIn(FAKE_KEY, err)
        self.assertFalse(self.on_remote("feature/PROJ-4-key"))

    def test_failing_picked_test_is_refused(self):
        self.branch("feature/PROJ-5-break")
        self.write("app/calc.py", "def add(a, b):\n    return a - b\n")
        git(self.work, "add", "-A")
        git(self.work, "commit", "-qm", "PROJ-5 change add")
        code, err = self.push("feature/PROJ-5-break")
        self.assertNotEqual(code, 0)
        self.assertIn("refused: tests failed", err)
        self.assertFalse(self.on_remote("feature/PROJ-5-break"))

    def commit_with_message(self, message, *flags):
        self.edits = getattr(self, "edits", 0) + 1
        self.write("docs/notes.txt", f"edit {self.edits}\n")
        git(self.work, "add", "-A")
        return git(self.work, "commit", "-q", *flags, "-m", message, check=False)

    def test_any_text_after_the_jira_key_is_accepted(self):
        """Any format may follow the Jira key; the key or keys must come first."""
        self.branch("feature/PROJ-12-messages")
        for message in ("LISA-1234 - Feature one", "LISA-1234 / LISA-4567: Feature One", "PROJ-12 add totals",
                        "PROJ-12: add totals", "PROJ-12, PROJ-13 add totals", "AB1-9 fix", "LISA-1234 [WIP] Feature",
                        "LISA-1234 (api): fix", "LISA-1234 - [api] fix", "LISA-1234 \u2013 Feature"):
            run = self.commit_with_message(message)
            self.assertEqual(run.returncode, 0, message + run.stderr)

    def test_a_commit_message_without_a_jira_key_is_refused_at_commit_time(self):
        self.branch("feature/PROJ-12-messages")
        for message in ("add totals", "Add totals for PROJ-12", "PROJ-12", "proj-12 add totals", "PROJ-12-: ", "12 PROJ-12 add"):
            run = self.commit_with_message(message)
            self.assertNotEqual(run.returncode, 0, message)
            self.assertIn("must start with the Jira key", run.stderr)

    def test_git_and_bitbucket_written_subjects_are_not_refused(self):
        self.branch("feature/PROJ-12-messages")
        git(self.work, "commit", "--allow-empty", "-q", "-m", 'fixup! PROJ-1 initial project')
        git(self.work, "commit", "--allow-empty", "-q", "-m", 'Revert "PROJ-1 initial project"')
        git(self.work, "commit", "--allow-empty", "-q", "-m", "Merged in feature/PROJ-1-x (pull request #1)")
        code, err = self.push("feature/PROJ-12-messages")
        self.assertEqual(code, 0, err)
        self.assertTrue(self.on_remote("feature/PROJ-12-messages"))

    def test_a_commit_made_without_the_commit_hook_is_refused_on_push(self):
        """The pushed commits are read too, so a clone that skipped the commit-msg hook cannot push a bare message."""
        self.branch("feature/PROJ-13-bare")
        git(self.work, "config", "core.hooksPath", "/dev/null")
        self.assertEqual(self.commit_with_message("add totals").returncode, 0)
        git(self.work, "config", "core.hooksPath", ".githooks")
        code, err = self.push("feature/PROJ-13-bare")
        self.assertNotEqual(code, 0)
        self.assertIn("'add totals' must start with the Jira key", err)
        self.assertFalse(self.on_remote("feature/PROJ-13-bare"))

    def test_only_the_new_commits_of_a_push_are_read(self):
        """Older history without keys is not the pusher's to fix: a push adds only what the remote lacks."""
        git(self.work, "config", "core.hooksPath", "/dev/null")
        git(self.work, "commit", "--allow-empty", "-q", "-m", "old bare message")
        git(self.work, "push", "-q", "--no-verify", "origin", "develop")
        git(self.work, "config", "core.hooksPath", ".githooks")
        self.branch("feature/PROJ-14-after")
        self.assertEqual(self.commit_with_message("PROJ-14 add totals").returncode, 0)
        code, err = self.push("feature/PROJ-14-after")
        self.assertEqual(code, 0, err)

    def test_commits_already_on_the_remote_are_not_read_after_merging_develop(self):
        """A teammate's branch that merges a develop holding an old keyless commit still pushes."""
        self.branch("feature/PROJ-15-merge")
        self.assertEqual(self.commit_with_message("PROJ-15 add totals").returncode, 0)
        self.assertEqual(self.push("feature/PROJ-15-merge")[0], 0)
        git(self.work, "switch", "-q", "develop")
        git(self.work, "config", "core.hooksPath", "/dev/null")
        git(self.work, "commit", "--allow-empty", "-q", "-m", "old bare message")
        git(self.work, "push", "-q", "origin", "develop")
        git(self.work, "config", "core.hooksPath", ".githooks")
        git(self.work, "switch", "-q", "feature/PROJ-15-merge")
        git(self.work, "merge", "--no-edit", "-q", "develop")
        code, err = self.push("feature/PROJ-15-merge")
        self.assertEqual(code, 0, err)

    def test_clean_branch_reaches_the_remote(self):
        self.branch("feature/PROJ-6-clean")
        self.write("app/calc.py", "def add(a, b):\n    return b + a\n")
        git(self.work, "add", "-A")
        git(self.work, "commit", "-qm", "PROJ-6 reorder")
        code, err = self.push("feature/PROJ-6-clean")
        self.assertEqual(code, 0, err)
        self.assertTrue(self.on_remote("feature/PROJ-6-clean"))

    def test_a_branch_that_is_not_checked_out_is_checked_too(self):
        self.branch("feature/PROJ-7-other")
        self.write("app/big.py", python_source(1001))
        git(self.work, "add", "-A")
        git(self.work, "commit", "-qm", "PROJ-7 big file")
        git(self.work, "switch", "-q", "develop")
        code, err = self.push("feature/PROJ-7-other")
        self.assertNotEqual(code, 0)
        self.assertIn("fail: size app/big.py has 1001 lines", err)
        self.assertFalse(self.on_remote("feature/PROJ-7-other"))

    def test_the_pushed_commit_is_checked_not_the_working_copy(self):
        """A problem committed and then removed only in an uncommitted edit still stops the push."""
        self.branch("feature/PROJ-11-edited")
        self.write("app/big.py", python_source(1001))
        git(self.work, "add", "-A")
        git(self.work, "commit", "-qm", "PROJ-11 big file")
        (self.work / "app" / "big.py").unlink()
        code, err = self.push("feature/PROJ-11-edited")
        self.assertNotEqual(code, 0)
        self.assertIn("fail: size app/big.py has 1001 lines", err)

    def test_a_push_from_a_linked_worktree_checks_the_pushed_commit(self):
        """Git exports GIT_DIR to the hook there; git commands in the checked copy must still read the pushed commit."""
        self.write("app/extra.py", "EXTRA = 1\n")
        git(self.work, "add", "-A")
        git(self.work, "commit", "-qm", "PROJ-13 add extra")
        self.branch("feature/PROJ-13-wt")
        git(self.work, "rm", "-q", "app/extra.py")
        profile = json.loads((self.work / ".baseline" / "profile.json").read_text())
        profile["lint_steps"]["tracked-files-exist"] = (
            "python3 -c \"import os, subprocess, sys; names = subprocess.run(['git', 'ls-files'], "
            "capture_output=True, text=True).stdout.split(); sys.exit(0 if all(map(os.path.exists, names)) else 1)\"")
        self.write(".baseline/profile.json", json.dumps(profile))
        git(self.work, "add", "-A")
        git(self.work, "commit", "-qm", "PROJ-13 drop extra")
        git(self.work, "switch", "-q", "develop")
        linked = self.work.parent / "linked"
        git(self.work, "worktree", "add", "-q", "--detach", str(linked), "develop")
        run = git(linked, "push", "origin", "feature/PROJ-13-wt", check=False)
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_files_that_are_not_pushed_do_not_stop_the_push(self):
        self.branch("feature/PROJ-12-untracked")
        self.write("app/scratch.py", python_source(1001))
        code, err = self.push("feature/PROJ-12-untracked")
        self.assertEqual(code, 0, err)
        self.assertEqual(git(self.work, "worktree", "list").stdout.count("\n"), 1)

    def test_a_picked_test_runs_with_only_python_on_the_path(self):
        """The derived test command uses the interpreter the hook runs under, as Git for Windows has no python3."""
        bin_dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, bin_dir, ignore_errors=True)
        for name, target in (("git", shutil.which("git")), ("sh", shutil.which("sh")), ("python", sys.executable)):
            (bin_dir / name).symlink_to(target)
        env = dict(os.environ, PATH=str(bin_dir))
        self.branch("feature/PROJ-14-python-only-tests")
        profile = json.loads((self.work / ".baseline" / "profile.json").read_text())
        profile["lint_steps"] = {"always-passes": "python -c pass"}
        self.write(".baseline/profile.json", json.dumps(profile))
        self.write("app/calc.py", "def add(a, b):\n    return a + b + 0\n")
        git(self.work, "add", "-A")
        git(self.work, "commit", "-qm", "PROJ-14 touch calc")
        run = git(self.work, "push", "origin", "feature/PROJ-14-python-only-tests", check=False, env=env)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.write("app/calc.py", "def add(a, b):\n    return a - b\n")
        git(self.work, "add", "-A")
        git(self.work, "commit", "-qm", "PROJ-14 break calc")
        run = git(self.work, "push", "origin", "feature/PROJ-14-python-only-tests", check=False, env=env)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("test_add", run.stderr)

    def test_the_hook_runs_with_only_python_on_the_path(self):
        """Git for Windows has python, not python3: the hook tries both names."""
        bin_dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, bin_dir, ignore_errors=True)
        for name, target in (("git", shutil.which("git")), ("sh", shutil.which("sh")), ("python", sys.executable)):
            (bin_dir / name).symlink_to(target)
        self.branch("feature/PROJ-8-python-only")
        self.write("app/big.py", python_source(1001))
        git(self.work, "add", "-A")
        git(self.work, "commit", "-qm", "PROJ-8 big file")
        env = dict(os.environ, PATH=str(bin_dir))
        run = git(self.work, "push", "origin", "feature/PROJ-8-python-only", check=False, env=env)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("fail: size app/big.py has 1001 lines", run.stderr)


class TestHookInMavenProject(ScratchProject):
    KIND = "maven"

    def test_misnamed_branch_and_long_file_are_refused_and_a_clean_branch_is_not(self):
        self.applied()
        self.branch("hotfix/oops")
        self.assertNotEqual(self.push("hotfix/oops")[0], 0)
        self.branch("feature/PROJ-9-long")
        self.write("src/main/java/shop/Big.java", "package shop;\n" + "// line\n" * 1001)
        git(self.work, "add", "-A")
        git(self.work, "commit", "-qm", "PROJ-9 long file")
        code, err = self.push("feature/PROJ-9-long")
        self.assertNotEqual(code, 0)
        self.assertIn("src/main/java/shop/Big.java has 1002 lines and is not on the list", err)
        git(self.work, "rm", "-q", "src/main/java/shop/Big.java")
        git(self.work, "commit", "-qm", "PROJ-9 drop it")
        self.assertEqual(self.push("feature/PROJ-9-long")[0], 0)


    def test_the_committed_skill_does_not_make_a_java_project_a_python_one(self):
        """Found on a Windows 11 run: ruff 0.17.7 linted the skill's own Python and refused the setup in a Maven project."""
        self.applied()
        self.assertEqual(json.loads((self.work / ".baseline" / "profile.json").read_text())["languages"], ["java"])

    def test_the_generated_profile_picker_command_tolerates_modules_without_the_picked_class(self):
        self.applied()
        run = json.loads((self.work / ".baseline" / "profile.json").read_text())["picker"]["run"]
        self.assertIn("-Dsurefire.failIfNoSpecifiedTests=false", run)


class TestBranchNames(ScratchProject):
    """Release and hotfix branches named with a version, and the default branch, pass the hook's branch rule."""

    def setUp(self):
        super().setUp()
        self.applied()

    def test_versioned_release_and_hotfix_branches_reach_the_remote(self):
        for name in ("release/1.4.0", "hotfix/1.4.1", "release/2.0.0-rc.1"):
            with self.subTest(branch=name):
                git(self.work, "switch", "-q", "-c", name, "develop")
                code, err = self.push(name)
                self.assertEqual(code, 0, err)
                self.assertTrue(self.on_remote(name))

    def test_the_default_branch_reaches_the_remote(self):
        self.write("app/extra.py", "VALUE = 1\n")
        git(self.work, "add", "-A")
        git(self.work, "commit", "-qm", "PROJ-2 back-merge")
        code, err = self.push("develop")
        self.assertEqual(code, 0, err)
        self.assertEqual(git(self.work, "rev-parse", "HEAD").stdout, git(self.work, "rev-parse", "origin/develop").stdout)

    def test_a_release_without_a_version_and_a_feature_with_one_are_refused(self):
        for name in ("release/foo", "feature/1.4.0"):
            with self.subTest(branch=name):
                git(self.work, "switch", "-q", "-c", name, "develop")
                code, err = self.push(name)
                self.assertNotEqual(code, 0)
                self.assertIn("release/<version>", err)
                self.assertFalse(self.on_remote(name))


class TestBambooRunsTheSameChecks(ScratchProject):
    """Bamboo runs the printed command in a fresh clone that has no hook configured."""

    def test_a_fresh_clone_fails_on_what_the_hook_refused(self):
        self.applied()
        self.branch("feature/PROJ-10-big")
        self.write("app/big.py", python_source(1001))
        git(self.work, "add", "-A")
        git(self.work, "commit", "-qm", "PROJ-10 big file")
        git(self.work, "push", "--no-verify", "-q", "origin", "feature/PROJ-10-big")
        clone = self.work.parent / "bamboo-agent"
        subprocess.run(["git", "clone", "-q", "-b", "feature/PROJ-10-big", str(self.remote), str(clone)], check=True)
        self.assertEqual(git(clone, "config", "--local", "--get", "core.hooksPath", check=False).stdout, "")
        code, out = self.program("lint", cwd=clone)
        self.assertEqual(code, 1, out)
        self.assertIn("fail: size app/big.py has 1001 lines and is not on the list", out)
        git(clone, "switch", "-q", "develop")
        self.assertEqual(self.program("lint", cwd=clone)[0], 0)

    def test_bamboo_prints_its_tasks_and_edits_nothing(self):
        self.applied()
        before = git(self.work, "status", "--porcelain").stdout
        code, out = self.program("bamboo")
        self.assertEqual(code, 0)
        self.assertIn("%s lint" % ("python3 " + PROGRAM), out)
        self.assertIn("tests --base=origin/develop", out)
        self.assertIn("commits --base=origin/develop", out)
        self.assertEqual(git(self.work, "status", "--porcelain").stdout, before)

    def test_a_fresh_clone_fails_on_a_commit_message_without_a_jira_key(self):
        self.applied()
        self.branch("feature/PROJ-11-quiet")
        self.write("app/calc.py", "def add(a, b):\n    return b + a\n")
        git(self.work, "add", "-A")
        git(self.work, "commit", "--no-verify", "-qm", "reorder the sum")
        git(self.work, "push", "--no-verify", "-q", "origin", "feature/PROJ-11-quiet")
        clone = self.work.parent / "bamboo-agent"
        subprocess.run(["git", "clone", "-q", "-b", "feature/PROJ-11-quiet", str(self.remote), str(clone)], check=True)
        git(clone, "fetch", "-q", "origin", "develop")
        code, out = self.program("commits", "--base=origin/develop", cwd=clone)
        self.assertEqual(code, 1, out)
        self.assertIn("'reorder the sum' must start with the Jira key", out)
        git(clone, "switch", "-q", "develop")
        self.assertEqual(self.program("commits", "--base=origin/develop", cwd=clone)[0], 0)


class TestApply(ScratchProject):
    def test_apply_writes_the_pieces_on_one_branch_and_a_second_run_changes_nothing(self):
        code, out = self.program("apply", "--key", "PROJ-2")
        self.assertEqual(code, 0, out)
        self.assertEqual(git(self.work, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip(), "chore/PROJ-2-work-baseline")
        changed = git(self.work, "show", "--name-only", "--format=%s", "HEAD").stdout.split("\n")
        self.assertEqual(changed[0], "PROJ-2 chore: set the project up to the work baseline")
        self.assertEqual(sorted(f for f in changed[1:] if f), [
            ".baseline-lint-known", ".baseline/profile.json", ".gitattributes", ".githooks/commit-msg", ".githooks/pre-push",
            ".github/hooks/work-baseline.json", ".gitignore", "AGENTS.md"])
        head = git(self.work, "rev-parse", "HEAD").stdout
        code, out = self.program("apply")
        self.assertEqual(code, 0, out)
        self.assertIn("nothing to change", out)
        self.assertEqual(git(self.work, "rev-parse", "HEAD").stdout, head)
        self.assertEqual(git(self.work, "status", "--porcelain").stdout, "")

    def test_the_derived_ruff_step_leaves_the_committed_skill_alone(self):
        """Found on a Windows 11 run: the team's linter reported findings in the skill's own scripts."""
        code = ("import sys; sys.path.insert(0, {!r}); from worklib import derive; from baselinelib.project import Project; "
                "print(derive.lint_steps(Project({!r}), ['python'])['ruff'])").format(str(SKILL / "scripts"), str(self.work))
        run = subprocess.run([sys.executable, "-c", code], check=False, capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout.strip(), "ruff check --quiet --output-format concise "
                                             "--extend-exclude .github/skills,.agents/skills,.claude/skills .")

    def test_apply_commits_the_profile_answers_the_skill_wrote_before_it(self):
        """SKILL.md steps 4 and 5: the answers go into the profile, then apply runs on that uncommitted change."""
        profile = json.loads((self.work / ".baseline" / "profile.json").read_text())
        profile["secret_store"] = "the answered vault"
        self.write(".baseline/profile.json", json.dumps(profile))
        code, out = self.program("apply", "--key", "PROJ-2")
        self.assertEqual(code, 0, out)
        committed = json.loads(git(self.work, "show", "HEAD:.baseline/profile.json").stdout)
        self.assertEqual(committed["secret_store"], "the answered vault")
        self.assertEqual(git(self.work, "status", "--porcelain").stdout, "")

    def test_a_failed_apply_keeps_the_profile_answers(self):
        profile = json.loads((self.work / ".baseline" / "profile.json").read_text())
        profile["secret_store"] = "the answered vault"
        profile["lint_steps"] = {"broken": "python3 -c 'import sys; sys.exit(3)'"}
        self.write(".baseline/profile.json", json.dumps(profile))
        code, out = self.program("apply", "--key", "PROJ-2")
        self.assertEqual(code, 2, out)
        self.assertEqual(git(self.work, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip(), "develop")
        self.assertEqual(json.loads((self.work / ".baseline" / "profile.json").read_text())["secret_store"],
                         "the answered vault")
        self.assertEqual(git(self.work, "status", "--porcelain").stdout, " M .baseline/profile.json\n")

    def test_the_committed_hook_is_executable_and_lf_even_when_the_computer_ignores_file_modes(self):
        """A Windows computer commits no executable bit, so macOS and Linux clones would skip the hook."""
        git(self.work, "config", "core.fileMode", "false")
        git(self.work, "config", "core.autocrlf", "true")
        self.assertEqual(self.program("apply", "--key", "PROJ-2")[0], 0)
        for hook in ("pre-push", "commit-msg"):
            self.assertTrue(git(self.work, "ls-tree", "HEAD", ".githooks/" + hook).stdout.startswith("100755"), hook)
        clone = self.work.parent / "windows-clone"
        subprocess.run(["git", "-c", "core.autocrlf=true", "clone", "-q", str(self.work), str(clone), "-b",
                        git(self.work, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()], check=True)
        attributes = git(self.work, "show", "HEAD:.gitattributes").stdout
        for hook in ("pre-push", "commit-msg"):
            self.assertNotIn(b"\r", (clone / ".githooks" / hook).read_bytes(), hook)
            self.assertIn(f".githooks/{hook} text eol=lf", attributes)

    def test_apply_keeps_the_text_of_an_existing_agents_file_and_adds_the_block(self):
        self.write("AGENTS.md", "# Shop\n\nRun the app with make run.\n")
        git(self.work, "add", "-A")
        git(self.work, "commit", "-qm", "PROJ-1 agents file")
        self.assertEqual(self.program("apply", "--key", "PROJ-2")[0], 0)
        agents = (self.work / "AGENTS.md").read_text()
        self.assertIn("Run the app with make run.", agents)
        self.assertIn("<!-- work-baseline:start", agents)

    def test_apply_check_and_bamboo_print_the_same_task(self):
        out = self.program("apply", "--key", "PROJ-2")[1]
        task = next(l for l in out.splitlines() if l.startswith("bamboo task: "))[len("bamboo task: "):]
        printed = [l.strip() for l in self.program("bamboo")[1].splitlines() if "work_baseline.py" in l]
        self.assertEqual(task, " && ".join(printed))
        self.assertIn("tests --base=origin/develop", task)
        checked = self.program("check")[1]
        for line in task.split(" && "):
            self.assertIn(line, checked)

    def test_apply_without_a_jira_key_writes_nothing(self):
        code, out = self.program("apply")
        self.assertEqual(code, 2)
        self.assertIn("name the Jira issue", out)
        self.assertEqual(git(self.work, "status", "--porcelain").stdout, "")
        self.assertEqual(git(self.work, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip(), "develop")

    def test_apply_stops_when_copilot_instructions_hold_text(self):
        self.write(".github/copilot-instructions.md", "Always answer in Dutch.\n")
        git(self.work, "add", "-A")
        git(self.work, "commit", "-qm", "PROJ-1 copilot rules")
        code, out = self.program("apply", "--key", "PROJ-2")
        self.assertEqual(code, 2)
        self.assertIn("copilot-instructions.md holds text", out)
        self.assertEqual(git(self.work, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip(), "develop")
        self.assertFalse((self.work / "AGENTS.md").exists())

    def test_apply_refuses_to_run_from_outside_the_project(self):
        run = subprocess.run([sys.executable, str(SKILL / "scripts" / "work_baseline.py"), "apply", "--key", "PROJ-2",
                              str(self.work)], check=False, capture_output=True, text=True)
        self.assertEqual(run.returncode, 2)
        self.assertIn("not running from a copy of the skill inside the project", run.stdout)
        self.assertFalse((self.work / "AGENTS.md").exists())

    def test_apply_keeps_the_branch_prefixes_the_remote_already_uses(self):
        git(self.work, "push", "-q", "origin", "develop:refs/heads/bugfix/PROJ-50-old")
        git(self.work, "fetch", "-q", "origin")
        self.assertEqual(self.program("apply", "--key", "PROJ-2")[0], 0)
        profile = json.loads((self.work / ".baseline" / "profile.json").read_text())
        self.assertEqual(profile["branch_prefixes"], ["bugfix"])

    def test_a_versioned_release_reaches_the_remote_when_no_release_branch_was_there(self):
        # The project owner chose that release/<version> passes, whatever prefixes the remote already uses.
        git(self.work, "push", "-q", "origin", "develop:refs/heads/feature/PROJ-51-login")
        git(self.work, "fetch", "-q", "origin")
        self.assertEqual(self.program("apply", "--key", "PROJ-2")[0], 0)
        git(self.work, "switch", "-q", "-c", "release/1.5.0")
        code, err = self.push("release/1.5.0")
        self.assertEqual(code, 0, err)

    def test_apply_keeps_the_default_prefixes_when_only_a_versioned_release_is_on_the_remote(self):
        git(self.work, "push", "-q", "origin", "develop:refs/heads/release/1.4.0")
        git(self.work, "fetch", "-q", "origin")
        self.assertEqual(self.program("apply", "--key", "PROJ-2")[0], 0)
        self.assertEqual(git(self.work, "branch", "--show-current").stdout.strip(), "chore/PROJ-2-work-baseline")
        git(self.work, "switch", "-q", "-c", "feature/PROJ-3-login")
        code, err = self.push("feature/PROJ-3-login")
        self.assertEqual(code, 0, err)

    def test_check_lists_one_line_per_work_rule(self):
        self.applied()
        code, out = self.program("check")
        lines = [l for l in out.splitlines() if l[:8].strip() in ("PASS", "GAP", "WARNING", "NOT YET")]
        self.assertEqual([int(l[8:11]) for l in lines], [1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 17, 18, 19])
        self.assertEqual(code, 1)
        self.assertRegex(out, r"GAP\s+11 tests-lint\s+no Bamboo task runs the checks")
        self.assertRegex(out, r"PASS\s+4 push-hook")
        self.assertRegex(out, r"PASS\s+5 agent-no-push")


@unittest.skipUnless(shutil.which("uv"), "needs uv to fetch the oldest Python the skill accepts")
class TestOldestPython(unittest.TestCase):
    """USAGE.md and the hooks accept Python 3.9; the gate runs 3.12, which accepts syntax 3.9 rejects."""

    def test_every_script_compiles_and_the_program_starts_under_python_3_9(self):
        scripts = SKILL / "scripts"
        base = ["uv", "run", "--no-project", "--python", "3.9", "python", "-B"]
        with tempfile.TemporaryDirectory() as scratch:
            source = Path(scratch) / "check_syntax.py"
            source.write_text("import pathlib, sys\nfor path in sorted(pathlib.Path(sys.argv[1]).rglob('*.py')):\n"
                              "    compile(path.read_text('utf-8'), str(path), 'exec')\n")
            compiled = subprocess.run([*base, str(source), str(scripts)], check=False, capture_output=True, text=True)
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            started = subprocess.run([*base, str(scripts / "work_baseline.py"), "--help"], check=False, capture_output=True, text=True)
            self.assertEqual(started.returncode, 0, started.stderr)


POWERSHELL = shutil.which("pwsh") or shutil.which("powershell")
GUARD = SKILL / "scripts" / "guard.py"


class TestCopilotGuard(unittest.TestCase):
    """The agent hook, fed the JSON a Copilot pre-tool hook receives."""

    def run_guard(self, command):
        payload = json.dumps({"tool_name": "run_in_terminal", "tool_input": {"command": command}})
        run = subprocess.run([sys.executable, str(GUARD)], input=payload, check=False, capture_output=True, text=True)
        return run.returncode, run.stdout

    def test_pushes_that_skip_the_hook_are_refused(self):
        for command in ("git push --no-verify", "git push origin feature/PROJ-1-x --no-verify", "git push --no-ver",
                        "git push --force", "git push -f origin feature/PROJ-1-x", "git push -uf origin x",
                        "git push --force-with-lease", "git push origin +feature/PROJ-1-x", "git push --mirror",
                        "git -c core.hooksPath=/dev/null push", "git config core.hooksPath /tmp/none",
                        "git config --unset core.hooksPath", "GIT_CONFIG_KEY_0=core.hooksPath git push",
                        'bash -c "git push --no-verify"', "git status && git push -f", "git.exe push --no-verify", "/usr/bin/git push --no-verify",
                        "git config --get core.hooksPath; git config core.hooksPath /tmp/x",
                        "git config core.hooksPath /tmp/x # --get", "git config core.hooksPath /tmp/x --get",
                        "git push origin feature/PROJ-1-x \\\n  --no-verify", "git push origin x `\r\n  --force",
                        'git config alias.p "push --no-verify" && git p', "git config --global alias.p 'push -f'",
                        "git -c alias.p='push --no-verify' p", 'git -c "alias.p=push --force" p',
                        "git config alias.p '!sh -c \"git push --no-verify\"'", "git config set ALIAS.p push --mirror",
                        'GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=alias.p GIT_CONFIG_VALUE_0="push --no-verify" git p',
                        "X='push -f' git --config-env=alias.p=X p", "X='push -f' git --config-env alias.p=X p",
                        "$env:GIT_CONFIG_COUNT=1; $env:GIT_CONFIG_KEY_0='alias.p'; $env:GIT_CONFIG_VALUE_0='push -f'; git p",
                        'X="push --no-verify"; git config alias.p "$X" && git p',
                        "git config alias.p push && git p --no-verify", "git config alias.p '!git push' && git p --force",
                        "GIT_CONFIG_PARAMETERS=\"'alias.p'='push -f'\" git p", "git -c alias.p=push p -f",
                        "git config --get alias.x `\nGIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.hooksPath GIT_CONFIG_VALUE_0=/dev/null git push`",
                        ("git config --get alias.x C:\\\n$env:GIT_CONFIG_KEY_0='core.hooksPath'\n$env:GIT_CONFIG_COUNT=1\n"
                         "$env:GIT_CONFIG_VALUE_0='/dev/null'\ngit push")):
            with self.subTest(command=command):
                code, out = self.run_guard(command)
                self.assertEqual(code, 2)
                decision = json.loads(out)["hookSpecificOutput"]
                self.assertEqual((decision["hookEventName"], decision["permissionDecision"]), ("PreToolUse", "deny"))
                self.assertTrue(decision["permissionDecisionReason"])

    def test_ordinary_commands_are_allowed(self):
        for command in ("git push", "git push -u origin feature/PROJ-1-x", "git push --follow-tags",
                        "git push -n origin x", "git config core.hooksPath .githooks", "git config --get core.hooksPath",
                        "git status", "git commit -m fix --no-verify", "git config alias.st status",
                        "git -c alias.pu=pull pu", "ls -la", "mvn -B test"):
            with self.subTest(command=command):
                self.assertEqual(self.run_guard(command), (0, ""))

    def test_only_the_terminal_command_is_read(self):
        """A file edit or an explanation that mentions these commands is not a push."""
        note = "Run git push --force only after git config core.hooksPath /tmp/x is undone."
        for payload in (
                {"tool_name": "replace_string_in_file", "tool_input": {"filePath": "README.md", "newString": note}},
                {"tool_name": "run_in_terminal", "tool_input": {"command": "git config core.hooksPath .githooks",
                                                                 "explanation": note}},
                {"tool_name": "run_in_terminal", "tool_input": {"command": "git status", "explanation": note}}):
            with self.subTest(tool=payload["tool_name"]):
                run = subprocess.run([sys.executable, str(GUARD)], input=json.dumps(payload),
                                     check=False, capture_output=True, text=True)
                self.assertEqual((run.returncode, run.stdout), (0, ""))

    def test_a_command_inside_a_json_string_argument_is_read(self):
        payload = {"tool_name": "run_in_terminal", "tool_input": json.dumps({"command": "git push --no-verify"})}
        run = subprocess.run([sys.executable, str(GUARD)], input=json.dumps(payload),
                             check=False, capture_output=True, text=True)
        self.assertEqual(run.returncode, 2)

    def test_a_call_with_no_command_is_allowed(self):
        run = subprocess.run([sys.executable, str(GUARD)], input='{"tool_name": "read_file", "tool_input": {"path": "a.py"}}',
                             check=False, capture_output=True, text=True)
        self.assertEqual((run.returncode, run.stdout), (0, ""))

    def hook_project(self):
        """The hook file apply writes, and a project root holding the skill it points at."""
        hooks = json.loads(subprocess.run(
            [sys.executable, "-c", "import sys; sys.path.insert(0, {!r}); from worklib import apply; print(apply.hook_json("
             "'.github/skills/roj-work-baseline'))".format(str(SKILL / "scripts"))], check=False, capture_output=True, text=True).stdout)
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        shutil.copytree(SKILL, root / ".github" / "skills" / "roj-work-baseline", ignore=shutil.ignore_patterns("__pycache__"))
        return hooks, root

    def assert_refused_with_reason(self, run):
        self.assertEqual(run.returncode, 2, run.stderr)
        out = json.loads(run.stdout)
        self.assertEqual((out["permissionDecision"], out["hookSpecificOutput"]["permissionDecision"]), ("deny", "deny"))
        self.assertIn("pre-push hook", out["permissionDecisionReason"])

    def test_hook_file_command_refuses_a_skipped_hook_from_the_project_root(self):
        hooks, root = self.hook_project()
        (entry,) = hooks["hooks"]["PreToolUse"]
        self.assertEqual(hooks["version"], 1)
        self.assertNotIn("windows", entry)
        payload = json.dumps({"tool_name": "run_in_terminal", "tool_input": {"command": "git push --no-verify"}})
        command = [POWERSHELL, "-NoProfile", "-Command", entry["powershell"]] if os.name == "nt" else ["sh", "-c", entry["bash"]]
        self.assert_refused_with_reason(subprocess.run(command, cwd=str(root), input=payload, check=False,
                                                       capture_output=True, text=True))

    @unittest.skipUnless(POWERSHELL, "no PowerShell on this computer")
    def test_powershell_hook_command_keeps_the_deny_exit_code_and_never_allows_without_python(self):
        """Copilot on Windows reads exit 2 as this deny and 0 as allow; PowerShell rewrites both unless the command passes them on."""
        hooks, root = self.hook_project()
        (entry,) = hooks["hooks"]["PreToolUse"]
        bin_dir = root / "bin"
        bin_dir.mkdir()
        if os.name != "nt":
            (bin_dir / "python").symlink_to(sys.executable)

        def run(command, path, before=""):
            return subprocess.run(
                [POWERSHELL, "-NoProfile", "-Command", before + entry["powershell"]], cwd=str(root), check=False, capture_output=True,
                input=json.dumps({"tool_name": "run_in_terminal", "tool_input": {"command": command}}), text=True,
                env=dict(os.environ, PATH=path))

        with_python = str(bin_dir) + os.pathsep + os.environ["PATH"]
        self.assert_refused_with_reason(run("git push --no-verify", with_python))
        self.assertEqual(run("git status", with_python).returncode, 0)
        self.assertNotEqual(run("git status", str(root / "empty")).returncode, 0)
        # A PowerShell profile that runs any program leaves its exit code behind before the hook command starts.
        after_a_program = f"& '{sys.executable}' -c pass; "
        self.assertNotEqual(run("git status", str(root / "empty"), before=after_a_program).returncode, 0)


class TestPinnedEngine(unittest.TestCase):
    """The pinned copy of the baseline's check code stays equal to what PINNED.json records."""

    def setUp(self):
        base = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, base, ignore_errors=True)
        self.copy = base / "roj-work-baseline"
        shutil.copytree(SKILL, self.copy, ignore=shutil.ignore_patterns("__pycache__"))
        original = (sync_baseline.SKILL, sync_baseline.MANIFEST)
        sync_baseline.SKILL = self.copy
        sync_baseline.MANIFEST = self.copy / "scripts" / "baselinelib" / "PINNED.json"
        self.addCleanup(lambda: setattr(sync_baseline, "SKILL", original[0]))
        self.addCleanup(lambda: setattr(sync_baseline, "MANIFEST", original[1]))

    def test_the_shipped_copy_matches_its_manifest(self):
        self.assertEqual(sync_baseline.check(), [])

    def test_a_hand_edit_of_a_pinned_file_is_named(self):
        with open(self.copy / "scripts" / "baselinelib" / "size.py", "a") as handle:
            handle.write("# edited by hand\n")
        (problem,) = sync_baseline.check()
        self.assertIn("size.py differs from the pinned baseline copy", problem)

    def test_a_missing_pinned_file_is_named(self):
        (self.copy / "references" / "test-rules.md").unlink()
        (problem,) = sync_baseline.check()
        self.assertIn("test-rules.md is missing", problem)

    def test_an_unpinned_module_in_the_folder_is_named(self):
        (self.copy / "scripts" / "baselinelib" / "extra.py").write_text("x = 1\n")
        (problem,) = sync_baseline.check()
        self.assertIn("extra.py is not pinned", problem)

    def test_crlf_line_endings_compare_equal(self):
        path = self.copy / "scripts" / "baselinelib" / "scan.py"
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual(sync_baseline.check(), [])


if __name__ == "__main__":
    unittest.main()
