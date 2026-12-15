# Work rules

The baseline is the standard setup the user's personal projects follow.
This page says which of its 20 rules a work project gets, and what each rule means for Bitbucket, Bamboo and Copilot.
The numbers are the baseline's own rule numbers, so a rule keeps its number when the baseline changes.

## Contents

- [Rules a work project gets](#rules-a-work-project-gets)
- [Rules left out](#rules-left-out)
- [Profile keys](#profile-keys)
- [What the hook checks](#what-the-hook-checks)
- [Limits](#limits)

## Rules a work project gets

Sixteen rules: eight as the baseline has them, eight rebuilt for Bitbucket, Bamboo and Copilot.

| # | Rule | How at work |
| --- | --- | --- |
| 1 | One rule file | `AGENTS.md` only, with a marked work block. Copilot reads it in VS Code and JetBrains. No `CLAUDE.md`. Text in `.github/copilot-instructions.md` stops the setup until the team decides. |
| 2 | Rule file stays small | A warning above 1,200 words, a gap above 1,500, and every path it names must exist. |
| 4 | Push hook | `.githooks/pre-push` is the gate: branch name, the Jira key in each pushed commit message, lint, size, secret scan and the picked tests. `.githooks/commit-msg` refuses a bad message at commit time. |
| 5 | Agent cannot skip the hook | `.github/hooks/work-baseline.json` runs `guard.py` before each Copilot agent tool call and refuses `--no-verify`, a force push, a hook-path override and a git alias the command defines for push. |
| 6 | Secrets never committed | The baseline's scanner, in the hook and in Bamboo. `.env` files are ignored. Bitbucket's own secret scanning only reports after a push. |
| 7 | No code file over 1,000 lines | A warning from 900. Files that are long today are listed in `.baseline-long-files` and may only shrink. |
| 8 | Jira key first | The branch is `<prefix>/<KEY>-<topic>` under the project's own Bitbucket prefix, and the pull request title and every commit message start with the key, in any format after it (`LISA-1234 - Feature one`, `LISA-1234 / LISA-4567: Feature One`). Merge, revert and fixup commits pass. A `release` or `hotfix` branch may instead carry a version (`release/1.4.0`, `hotfix/1.4.1`, `release/2.0.0-rc.1`) whatever `branch_prefixes` holds, and the default branch itself passes, since Bitbucket's branch permissions guard it. |
| 9 | Bitbucket settings | Read only, by a later check. Until then a repository admin confirms the default branch needs a pull request, a passing Bamboo build and approvals. |
| 10 | Secrets in the team's store | The profile names the store, and the work block names it. |
| 11 | Tests and lint in the gate | The fast part runs in the hook, the same commands run in a Bamboo plan. The program prints the Bamboo task and never edits Bamboo Specs. |
| 12 | One quick check | Named in the profile and in `AGENTS.md`. |
| 13 | Test picker | Runs only the tests a change reaches. `apply` derives the picker block only for Maven and Python projects; any other project gets none until someone writes the block by hand. |
| 14 | Nightly suite | A Bamboo plan on the default branch, named in the profile, or `none: <reason>`. |
| 17 | Lint refuses only new findings | A linter for each language in the project, today's findings listed in `.baseline-lint-known`. The one-sentence-per-line Markdown search is off, because teammates write the documents; `markdown_one_sentence: true` turns it on. |
| 18 | Install scripts | Only listed npm packages run install scripts, once the project has npm packages. |
| 19 | Unit tests apart | A unit command with a time limit, and a label that sends slow tests to the nightly plan. |

## Rules left out

- 3, gate settings in `.no-mistakes.yaml`: that tool is not at work.
- 15, a vision file: what is worth building comes from Jira and the team.
- 16, backpass settings: it sends session transcripts to a model other than Copilot.
- 20, the gate never commits fixes: a setting of the tool that is not at work.
  The hook never changes a file.

## Profile keys

`.baseline/profile.json` holds facts about one project.
Apply writes what the files show, and the skill asks for the rest.

| Key | Meaning | Who writes it |
| --- | --- | --- |
| `languages`, `skill_dir`, `default_branch`, `branch_prefixes` | read from the files and the remote | apply |
| `lint_steps` | step name to command, such as `{"ruff": "ruff check --quiet --output-format concise --extend-exclude .github/skills,.agents/skills,.claude/skills ."}`; a step prints `path:line` findings | apply, then the team |
| `quick_check`, `test_picker`, `picker` | the quick-check command, `work_baseline tests` or `none: <reason>`, and the picker block (`test_files`, `shared`, `run`, `run_all`, `budget_seconds`) | apply |
| `secret_store` | the team's secret store, in words | the skill, from the user |
| `bamboo_plan` | the Bamboo plan that runs the checks on branches | the skill, from the user |
| `nightly_suite` | the Bamboo plan that runs the full suite, or `none: <reason>` | the skill, from the user |
| `unit_tests`, `unit_time_limit`, `nightly_label` | the unit command, seconds a unit test may take (60 at most), and the label for slow tests | the skill, from the user |
| `generated_folders`, `markdown_one_sentence` | folders a tool writes, which size and lint skip; the Markdown search switch | the team |

## What the hook checks

Git runs the hook before a push leaves the computer, in this order.

0. `commit-msg` runs at each commit and refuses a first line that does not start with a Jira key followed by some text.
   It needs only git and Python, so it works in a terminal, in VS Code and in JetBrains, with or without Copilot.
1. The branch name matches the prefix and Jira key pattern, is `release/<version>` or `hotfix/<version>`, or is the default branch.
   Tags and deleted branches are not checked.
2. Each commit the push adds (those the remote lacks, merges skipped) must have a Jira key at the start of its first line.
   This catches a clone that never turned on `commit-msg`, and a commit made with `--no-verify`.
3. The hook checks out a clean copy of exactly the pushed commit in a temporary folder, so uncommitted edits and untracked files never count, and removes it afterwards.
4. In that copy, lint: every lint step, the baseline's searches, the size check and the secret scan.
5. In that copy, the tests the change reaches, inside the picker's time budget.
   Ignored folders such as `target` are not in the copy, so a Maven build starts from scratch on each push.

Any failure refuses the push and prints each finding with its file and line.
A secret is reported by file, line and pattern name, never by value.

## Limits

- The hook runs only where `core.hooksPath` is `.githooks`, which each clone sets once.
  Bamboo is the check that cannot be skipped.
- The Copilot agent hook works in Copilot Chat's agent mode, is in preview and depends on the editor's policy.
  It reads only the terminal command of a tool call (a field named `command`), so a file edit that mentions these commands passes, and an editor that names the field differently goes unchecked.
  A person at a terminal is stopped by the pre-push hook and Bamboo, not by the guard.
  The guard reads command text, so it misses an alias already in someone's own git config, an option held in a variable (`git push $X`) and a word split by quotes (`git pu""sh`); a push made that way can skip the pre-push hook, and Bamboo still runs the same checks on the pushed branch.
- The program needs Python 3.9 or newer, as `python3` or `python`.
  It exports the interpreter it runs under as `WORK_BASELINE_PYTHON`, and the derived test commands use it, so a Git Bash with only `python` still runs the picked tests.
  The test picker never swaps `python3` for `python` in a command someone wrote into the profile: name a Python that Git Bash finds, or use the variable.
