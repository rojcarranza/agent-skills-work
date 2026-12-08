"""The workflow kit's agent files (agents/) and install.py's step for them.

Intent source: issue #159 - four agents that both VS Code harnesses read, and
install.py copying them to ~/.copilot/agents with the instruction files' states.

install.py runs as a person runs it, as a program, into a scratch home.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_skills import PRIVATE_RE

REPO_ROOT = Path(__file__).resolve().parent
AGENTS = REPO_ROOT / "agents"
NAMES = ("roj-coordinator", "roj-implementer", "roj-planner", "roj-reviewer")
FILES = tuple(f"{n}.agent.md" for n in NAMES)
# The fields both the Copilot and the Local harness accept, and the tool names
# VS Code 1.149 takes without a "renamed" or "unknown tool" warning.
FIELDS = {"name", "description", "tools", "user-invocable"}
TOOLS = {"read", "search", "edit", "execute", "agent", "todo"}


def frontmatter(path):
    """{field: raw value}; the files use one line per field."""
    head = path.read_text(encoding="utf-8").split("\n---\n", 1)[0]
    assert head.startswith("---\n"), path
    return dict(line.split(": ", 1) for line in head[4:].splitlines())


def tools_of(path):
    return set(re.findall(r"'([^']*)'", frontmatter(path).get("tools", "")))


class AgentFileTest(unittest.TestCase):
    def test_the_kit_is_four_agents(self):
        self.assertEqual(sorted(p.name for p in AGENTS.iterdir()),
                         sorted(FILES))

    def test_each_file_keeps_to_what_both_harnesses_read(self):
        for name in NAMES:
            path = AGENTS / f"{name}.agent.md"
            fields = frontmatter(path)
            with self.subTest(name):
                self.assertLessEqual(set(fields), FIELDS)
                self.assertEqual(fields["name"], name)
                self.assertTrue(fields["description"].strip('" '))
                self.assertLessEqual(tools_of(path), TOOLS)

    def test_no_private_paths_or_employer_details(self):
        # AGENTS.md's publishing rule: the agent files are published too.
        for name in FILES:
            text = (AGENTS / name).read_text(encoding="utf-8")
            for n, line in enumerate(text.splitlines(), 1):
                with self.subTest(file=name, line=n):
                    self.assertIsNone(PRIVATE_RE.search(line), line)

    def test_only_the_coordinator_is_in_the_agent_picker(self):
        hidden = {n for n in NAMES
                  if frontmatter(AGENTS / f"{n}.agent.md")
                  .get("user-invocable") == "false"}
        self.assertEqual(hidden, set(NAMES) - {"roj-coordinator"})

    def test_tools_match_each_role(self):
        tools = {n: tools_of(AGENTS / f"{n}.agent.md") for n in NAMES}
        self.assertIn("agent", tools["roj-coordinator"])
        self.assertNotIn("edit", tools["roj-reviewer"])
        # No `tools` field means every tool.
        self.assertNotIn("tools",
                         frontmatter(AGENTS / "roj-implementer.agent.md"))


class InstallAgentsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.home = self.tmp / "home"
        # Named so a WSL run writes here and never into the real Windows home.
        self.win_home = self.tmp / "windows"
        for d in (self.home, self.win_home):
            d.mkdir()
        self.env = dict(os.environ, HOME=str(self.home),
                        USERPROFILE=str(self.home),
                        LOCALAPPDATA=str(self.home / "AppData" / "Local"))
        self.dest = self.home / ".copilot" / "agents"

    def install(self, *args, repo=REPO_ROOT):
        # An exit code is part of what the tests assert, so no check=True.
        return subprocess.run(  # baseline:allow-test-process
            [sys.executable, str(repo / "install.py"), "--skills-only",
             "--windows-home", str(self.win_home), *args],
            env=self.env, capture_output=True, text=True, timeout=120,
            check=False)

    def rows(self, run):
        """{agent file name: status text} from the install summary."""
        return dict(re.findall(r"^  \w+ +(\S+\.agent\.md) +(.+)$", run.stdout,
                               re.MULTILINE))

    def deployed(self):
        if not self.dest.is_dir():
            return {}
        return {p.name: p.read_bytes() for p in self.dest.iterdir()}

    def shipped(self):
        # Text mode on both sides: a Windows checkout has CRLF.
        return {f: (AGENTS / f).read_text(encoding="utf-8").encode()
                for f in FILES}

    def test_installs_the_four_agents_and_a_rerun_changes_nothing(self):
        first = self.install("--target", "copilot")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(self.rows(first), dict.fromkeys(FILES, "installed"))
        self.assertEqual(self.deployed(), self.shipped())
        second = self.install("--target", "copilot")
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(self.rows(second), {})

    def test_claude_gets_no_agents(self):
        run = self.install("--target", "claude")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(self.deployed(), {})

    def test_a_dry_run_names_them_and_writes_nothing(self):
        run = self.install("--target", "copilot", "--dry-run")
        self.assertEqual(sorted(self.rows(run)), sorted(FILES))
        self.assertFalse(self.dest.exists())

    def test_status_warns_until_they_are_installed(self):
        before = self.install("--target", "copilot", "--status")
        self.assertEqual(before.returncode, 1)
        for name in FILES:
            self.assertIn(f"{name} is not deployed", before.stderr)
        self.install("--target", "copilot")
        after = self.install("--target", "copilot", "--status")
        self.assertEqual(after.returncode, 0, after.stderr)
        self.assertNotIn(".agent.md", after.stderr)

    def test_an_edited_agent_is_kept(self):
        self.dest.mkdir(parents=True)
        mine = self.dest / "roj-reviewer.agent.md"
        mine.write_text("my own reviewer\n", encoding="utf-8")
        run = self.install("--target", "copilot")
        self.assertEqual(run.returncode, 1)
        self.assertEqual(self.rows(run)[mine.name], "kept (edited by you)")
        self.assertEqual(mine.read_text(encoding="utf-8"), "my own reviewer\n")

    @unittest.skipIf(os.name == "nt", "symlinks need rights on Windows")
    def test_a_link_is_kept(self):
        self.dest.mkdir(parents=True)
        target = self.tmp / "elsewhere.md"
        target.write_text("linked\n", encoding="utf-8")
        link = self.dest / "roj-planner.agent.md"
        link.symlink_to(target)
        run = self.install("--target", "copilot")
        self.assertEqual(run.returncode, 1)
        self.assertEqual(self.rows(run)[link.name], "kept (a link)")
        self.assertTrue(link.is_symlink())
        self.assertEqual(target.read_text(encoding="utf-8"), "linked\n")

    def test_a_copy_an_earlier_commit_shipped_is_updated(self):
        repo = self.tmp / "clone"
        repo.mkdir()
        for name in ("install.py", "installer_manifest.py"):
            shutil.copy(REPO_ROOT / name, repo / name)
        for name in ("instructions", "agents"):
            shutil.copytree(REPO_ROOT / name, repo / name)

        def git(*args):
            subprocess.run(  # baseline:allow-test-process
                ["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
                 "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false",
                 *args], cwd=repo, env=self.env, check=True,
                capture_output=True)

        planner = repo / "agents" / "roj-planner.agent.md"
        newer = planner.read_text(encoding="utf-8")
        older = newer.replace("# Planner", "# Planner, first version")
        planner.write_text(older, encoding="utf-8")
        git("init", "-q")
        git("add", "-A")
        git("commit", "-qm", "first")
        self.dest.mkdir(parents=True)
        (self.dest / planner.name).write_text(older, encoding="utf-8")
        planner.write_text(newer, encoding="utf-8")
        git("commit", "-qam", "second")

        run = self.install("--target", "copilot", repo=repo)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(self.rows(run)[planner.name], "updated")
        self.assertEqual((self.dest / planner.name).read_text(encoding="utf-8"),
                         newer)


if __name__ == "__main__":
    unittest.main()
