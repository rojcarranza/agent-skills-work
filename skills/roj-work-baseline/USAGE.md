# roj-work-baseline - usage

Brings one standard setup to a work project that lives on Bitbucket, builds on Bamboo and uses Copilot.
It writes the setup into the project and commits it on a new branch, so the whole team gets it.
It never pushes, never opens the pull request, never edits Bamboo Specs and never changes Bitbucket settings.
No AI step runs in any check: the checks are a program.

## What you get

- `AGENTS.md` with a short, marked work block: the rules, the quick check and the team's secret store.
- `.githooks/commit-msg`: refuses a commit whose first line does not start with a Jira key, such as `LISA-1234 - Feature one` or `LISA-1234 / LISA-4567: Feature One`.
  Any format may follow the key.
  It runs in a terminal and in the editor's commit box, and needs no Copilot CLI.
- `.githooks/pre-push`: refuses a push whose branch name has no Jira key, or whose new commits have none (a versioned `release/1.4.0` or `hotfix/1.4.1` and the default branch itself pass), a new code file over 1,000 lines, a planted secret, a new lint finding, or a failing test among the ones the change reaches.
- `.github/hooks/work-baseline.json`: stops a Copilot agent from pushing with `--no-verify`, force pushing or changing the hook path.
- `.gitattributes` line: keeps the hook's line endings LF, so it runs in Git Bash.
- `.baseline/profile.json`: the facts about this project the checks read.
- `.baseline-lint-known` and `.baseline-long-files`: today's findings, which may only shrink.
- `.env` in `.gitignore`.
- The Bamboo Script task to add, printed for you to paste.
  The skill does not edit Bamboo.

## Install

Copilot only.
Install it with the rest of this repo: see [Install](../../README.md#install) in the README.
Then add it inside the work project, so the skill is committed with the project and every teammate has the program:

```bash
cd <work project>
cali add github:rojcarranza/agent-skills-work//skills/roj-work-baseline --target copilot
git add cali.yaml cali.lock .github/skills/roj-work-baseline && git commit -m "PROJ-123 chore: add the roj-work-baseline skill"
```

The skill must be inside the project and committed, because the hook runs the program from there.
It needs Python 3.9 or newer, as `python3` or `python`, and git.

## Run it

In Copilot Chat in agent mode, in the work project:

- VS Code: `/roj-work-baseline apply PROJ-123`
- JetBrains: `/skill:roj-work-baseline apply PROJ-123`

`check` reports each rule without writing, `doctor` reports what is missing on this computer, and `apply` writes the files on a new branch, such as `chore/PROJ-123-work-baseline`, with `chore` or a prefix the project already uses.
The skill asks only what the files cannot show, such as the team's secret store and the Bamboo plan names.
Outside agent mode it prints the one command to run by hand in a terminal.

By hand, from the project root:

```bash
python3 .github/skills/roj-work-baseline/scripts/work_baseline.py doctor
python3 .github/skills/roj-work-baseline/scripts/work_baseline.py apply --key PROJ-123
```

A second `apply` changes nothing.

## After apply

1. Each teammate runs `git config core.hooksPath .githooks` once in their clone. `apply` does it for the clone it ran in.
2. Push the branch, open the pull request and add the Bamboo Script task the program printed.
   See [bamboo.md](references/bamboo.md).
3. Ask a repository admin to require a successful build and approvals on the default branch.

## Troubleshooting

- `apply` stops on `copilot-instructions.md`: it holds text, and two rule files would disagree.
  Move the text into `AGENTS.md` or delete it, then run again.
- `apply` stops on a dirty tree: commit or stash your changes first.
- The hook says no Python was found: install Python 3.9 or newer so `python3` or `python` works in Git Bash.
- Every Copilot agent step is refused: the agent hook could not start Python, and a failed start denies the call.
  Make `python` work in PowerShell on Windows, or `python3` or `python` elsewhere.
- The hook refuses a branch: rename it to `<prefix>/PROJ-123-topic`, using a prefix the project already uses, or to `release/<version>` or `hotfix/<version>`, with `git branch -m`.
- A finding that was there before: `python3 .github/skills/roj-work-baseline/scripts/work_baseline.py lint` lists it.
  Fix it, or keep it on the known list and let the list shrink.
- Windows: use Git Bash.
  The hook is a POSIX shell script and finds `python3` or `python` itself.
  To prove the hooks work on a Windows computer, follow [windows-check.md](references/windows-check.md).
