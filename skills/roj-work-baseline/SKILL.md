---
name: roj-work-baseline
description: "Sets up a Bitbucket, Bamboo and Copilot work project to the team's baseline: a small AGENTS.md, a pre-push hook that checks the branch name, lint, file size, secrets and the tests a change reaches, a Copilot agent hook that blocks pushes that skip it, and the Bamboo task that repeats the checks. Reads the project, runs the bundled program, asks only the facts the team knows, and hands over one committed branch. Use when the user says \"baseline this work project\", \"set up the pre-push checks\", \"bring the baseline rules to this repo\" or \"check this repo against the work baseline\"."
argument-hint: "[check | apply PROJ-123 | doctor]"
license: MIT
metadata:
  cali-tools: python3|python, git
---

# Work baseline

Bring one standard setup to a work project and commit it for the whole team.
The skill holds the judgment, the bundled program holds everything fixed.
Rules and profile keys are in `references/work-rules.md`, the Bamboo side in `references/bamboo.md` and the test rules in `references/test-rules.md`.

## Where it runs

- Copilot Chat in VS Code: `/roj-work-baseline`.
  In JetBrains: `/skill:roj-work-baseline`.
- Agent mode only, because only agent mode can run the program.
  Outside agent mode, print the one command for the user to run by hand in Git Bash and stop:
  `python3 <skill>/scripts/work_baseline.py check`
- Copilot CLI is not needed and not used.
- Nothing leaves Bitbucket, Copilot and the team's Bamboo.
  The program has no network step.

## Steps

1. **Find the program.**
   It is `scripts/work_baseline.py` in this skill's folder, and the folder must be committed in the project, such as `.github/skills/roj-work-baseline`.
   Below, `<skill>` is that folder.
   Bamboo and every clone run that copy.
   Installed only in the user's home folder: stop and print `cali add github:rojcarranza/agent-skills-work//skills/roj-work-baseline --target copilot` for the user to run in the project, then commit what it adds.
   Use `python3`, or `python` where only that exists (Git Bash).
2. **Read the state.**
   Run `python3 <skill>/scripts/work_baseline.py check` and `doctor`.
   Each rule is a PASS, GAP, WARNING or NOT YET line.
   A tool `doctor` lists as MISSING is the user's to install; do not install it.
3. **Read the project.**
   Look at what the files show: the build (`pom.xml`, `package.json`), the test layout, the Bamboo Specs folder, the branch names on the remote.
   Stop and ask the user before writing anything when `.github/copilot-instructions.md` holds text: the team decides where the rules live.
4. **Ask only what the files cannot show**, all in one message with a recommended answer for each:
   - the Jira key the setup answers (apply needs it for the branch and commit);
   - the team's secret store, as `secret_store`;
   - the Bamboo plan that runs on branches, as `bamboo_plan`, and the plan that runs the full suite on the default branch, as `nightly_suite`, or `none: <reason>`;
   - the unit test command, its time limit and the label that sends a test to the nightly plan, as `unit_tests`, `unit_time_limit` and `nightly_label`;
   - a Java linter, when `check` reports none for Java.
   Write each answer into `.baseline/profile.json`.
   Keys are in `references/work-rules.md`.
5. **Apply.**
   Run `python3 <skill>/scripts/work_baseline.py apply --key PROJ-123`.
   It writes `AGENTS.md` (the work block), `.githooks/pre-push`, `.githooks/commit-msg`, `.github/hooks/work-baseline.json`, `.gitattributes` (the hook keeps LF line endings), `.baseline/profile.json`, the two lists of today's findings and `.env` in `.gitignore`, then commits them on a new branch and turns the hook on in this clone.
   A second run changes nothing.
   A stop, such as a dirty working copy, is printed in plain words: read it, fix it, run again.
6. **Tailor.**
   Run `check` again and close each GAP the program cannot.
   Add the project's own run and test notes to `AGENTS.md` outside the marked block, keeping it under 1,200 words.
   Name the quick check in it.
   Do not edit text between `<!-- work-baseline:start` and `<!-- work-baseline:end -->`; apply rewrites it.
7. **Print the Bamboo task.**
   Run `python3 <skill>/scripts/work_baseline.py bamboo` and show its output.
   Never edit Bamboo Specs: a Specs change is a pipeline change for the team.
8. **Hand over.**
   Say what changed and what is left for the user:
   - start each commit message with a Jira key (`PROJ-123 - Add totals`); the commit-msg hook checks it, in Copilot Chat's commit box too;
   - push the branch with a plain `git push`; the hook runs the checks first;
   - open the Bitbucket pull request titled `PROJ-123 chore: set the project up to the work baseline`;
   - add the Bamboo task and name the plans in the profile;
   - each teammate runs `git config core.hooksPath .githooks` once per clone, then asks the repository admin to require a passing Bamboo build before merge.

## Never

- Never push, open the pull request, edit Bamboo Specs or change Bitbucket settings.
- Never push with `--no-verify`, force a push or change `core.hooksPath` to something else, even to get past a failing check; the Copilot agent hook refuses these.
- Never send work code anywhere but Bitbucket and Copilot, and never add a step that runs another model.
- Never write a secret into the profile, `AGENTS.md` or a command line; the profile names the store, not a value.
- Never weaken a check to make it pass: a finding is fixed, or listed by apply only on its first run, or marked with `baseline:allow-<check>` when the team agrees.

## Failures

- The program exits 2 with a plain message for a usage problem, such as a dirty working copy or no Jira key: fix it and run again.
- A lint step that exits without naming a file and line is reported as broken: fix the step or install its tool.
- The Copilot agent hook is in preview.
  When the editor's policy has it off, that one guard is missing: say so, and name the pre-push hook and Bamboo as the checks that still hold.
