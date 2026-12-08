"""The roj- skills against VS Code's Copilot harness (issue #158): only
documented frontmatter fields, and nothing that works in the Local harness
alone. docs/copilot-harness-check.md covers what only a real chat can show.

  python3 -m unittest test_copilot_harness -v
"""
import re
import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parent / "skills"

# https://code.visualstudio.com/docs/agents/reference/agent-skills-reference
VSCODE_FIELDS = {"name", "description", "argument-hint", "user-invocable",
                 "disable-model-invocation", "context"}
# "Skill frontmatter fields" in GitHub's Copilot CLI command reference, plus
# `license` from its "add skills" guide.
GITHUB_FIELDS = {"name", "description", "argument-hint", "allowed-tools",
                 "user-invocable", "disable-model-invocation", "license"}
# Neither product's field table lists these two. VS Code points to
# https://agentskills.io/specification, which does, and cali reads `metadata`.
SPEC_ONLY_FIELDS = {"compatibility", "metadata"}

LOCAL_ONLY = {
    # A named file or the prompts folder. The glob `*.prompt.md` stays legal:
    # a skill may name it as a file type found in the repository it reads.
    "prompt file": re.compile(r"[\w>-]\.prompt\.md|\.github/prompts\b"),
    # Not a Markdown anchor (`](#changes)`, `page.md#search`).
    "# tool reference": re.compile(
        r"(?<![\w/#&])(?<!\]\()#(?:(?:tool|file):|(?:changes|codebase|edit"
        r"|editFiles|extensions|fetch|findTestFiles|githubRepo|problems"
        r"|readFile|runCommands|runInTerminal|runSubagent|runTasks|runTests"
        r"|search|selection|terminalLastCommand|terminalSelection|testFailure"
        r"|textSearch|todos|usages|vscodeAPI)(?![\w-]))"),
    # The key or the quoted name; "handoffs" is also an ordinary word.
    "handoffs": re.compile(r"(?m)^\s*handoffs:|`handoffs`"),
}


def skill_dirs():
    return sorted(SKILLS.glob("roj-*"))


def frontmatter_keys(skill_md):
    head = skill_md.read_text(encoding="utf-8").split("\n---\n")[0]
    return set(re.findall(r"(?m)^([A-Za-z][\w-]*):", head))


class TestCopilotHarness(unittest.TestCase):
    def test_frontmatter_fields_are_documented(self):
        documented = VSCODE_FIELDS | GITHUB_FIELDS | SPEC_ONLY_FIELDS
        for d in skill_dirs():
            with self.subTest(skill=d.name):
                self.assertEqual(
                    sorted(frontmatter_keys(d / "SKILL.md") - documented), [])

    def test_no_local_only_constructs(self):
        for d in skill_dirs():
            for f in sorted(d.rglob("*.md")):
                text = f.read_text(encoding="utf-8")
                rel = f.relative_to(SKILLS).as_posix()
                for construct, pattern in LOCAL_ONLY.items():
                    with self.subTest(file=rel, construct=construct):
                        self.assertEqual(pattern.findall(text), [])
                # Naming Local's delegation tool is fine only beside the
                # Copilot harness's.
                if "runSubagent" in text:
                    with self.subTest(file=rel, construct="runSubagent"):
                        self.assertTrue("`task`" in text,
                                        "names runSubagent without `task`")


if __name__ == "__main__":
    unittest.main()
