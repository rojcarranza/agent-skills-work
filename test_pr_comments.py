"""AGS-96 part 3 (issue 150): the PR comment format uses Bitbucket suggestion
blocks. Bitbucket Data Center has had them since 6.6, so no review skill may
tell the reviewer it has none."""
import unittest
from pathlib import Path

SKILLS = Path(__file__).parent / "skills"


class TestPrCommentSuggestionBlocks(unittest.TestCase):
    def test_both_skills_describe_the_suggestion_block(self):
        for name in ("roj-review-code", "roj-review-pr-comment"):
            with self.subTest(skill=name):
                text = " ".join((SKILLS / name / "references"
                                 / "pr-comments.md").read_text("utf-8").split())
                self.assertIn("```suggestion", text)
                self.assertIn("since 6.6", text)

    def test_no_skill_file_says_bitbucket_has_no_suggestion_block(self):
        for path in SKILLS.rglob("*.md"):
            text = " ".join(path.read_text("utf-8").split()).lower()
            with self.subTest(path=str(path)):
                self.assertNotIn("no suggestion block", text)
                self.assertNotIn("no bitbucket suggestion block", text)


if __name__ == "__main__":
    unittest.main()
