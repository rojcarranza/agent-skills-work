# Check the skill on Windows

Run this once on a Windows computer before a team relies on the hooks there.
It takes about 15 minutes and pushes nothing to Bitbucket.

## Contents

- [Install first](#install-first)
- [Steps in Git Bash](#steps-in-git-bash)
- [One step in PowerShell](#one-step-in-powershell)
- [One step in Copilot Chat](#one-step-in-copilot-chat)
- [If something fails](#if-something-fails)
- [Clean up](#clean-up)

## Install first

- Git for Windows, which brings Git Bash.
- Python 3.9 or newer for Windows, with "Add python.exe to PATH" ticked.
  `python --version` must print a version in Git Bash and in PowerShell.
  If it opens the Microsoft Store, turn off the `python.exe` alias under App execution aliases in Windows settings.
- Cali: `go install github.com/rojcarranza/cali/cmd/cali@latest`.
- VS Code with GitHub Copilot Chat.
- The work project's own linter and test tools.

Use Windows Git Bash, not WSL: WSL runs Linux Python and proves nothing about Windows.

An extra run in Ubuntu WSL is welcome but does not replace it.
In WSL, type `python3` where a step says `python` (Ubuntu has no `python` unless `python-is-python3` is installed),
install Cali inside WSL with the same `go install` line, skip the PowerShell step,
and start from a fresh scratch clone, because step 1 fails when `../try.git` already exists.

## Steps in Git Bash

Start in a scratch clone of a work project, on its default branch.
Keep the same Git Bash window open, because step 3 saves a name that later steps use.

1. Point the clone at a local copy, so no push reaches the team:

   ```bash
   git clone -q --bare . ../try.git && git remote set-url origin ../try.git && git fetch -q origin
   ```

2. Install the skill and commit it.
   To try a branch that is not merged yet, add `@<branch>` after the skill's path.

   ```bash
   cali add github:rojcarranza/agent-skills-work//skills/roj-work-baseline --target copilot
   git add -A && git commit -m "PROJ-123 chore: add the roj-work-baseline skill"
   ```

   If Cali stops with `transport 'ssh' not allowed`, your git config rewrites https to ssh.
   Run the same `cali add` once with `GIT_CONFIG_GLOBAL=/dev/null` in front of it.

3. Check, apply, then apply again:

   ```bash
   python .github/skills/roj-work-baseline/scripts/work_baseline.py doctor
   python .github/skills/roj-work-baseline/scripts/work_baseline.py apply --key PROJ-123
   setup=$(git branch --show-current)
   python .github/skills/roj-work-baseline/scripts/work_baseline.py apply --key PROJ-123
   ```

   Install any tool `doctor` lists as `MISSING`.
   A `MISSING` line about `core.hooksPath` is expected here, because `apply` sets it.
   Pass: the second `apply` prints `apply: nothing to change`.
   The first `apply` prints the setup branch as `committed on <branch>`, and `setup` holds that name.
   It starts with `chore/` or with a prefix your project already uses.

4. Push:

   ```bash
   git push -u origin HEAD
   ```

   Pass: the checks run and the push goes through.

5. Push a branch with no Jira key:

   ```bash
   git checkout -b feature/no-key && git commit --allow-empty -m "PROJ-123 try" && git push origin HEAD
   ```

   Pass: refused with `must be named <prefix>/<JIRA-KEY>-<topic>`.

6. Commit without a key, then with one:

   ```bash
   git commit --allow-empty -m "try"
   git commit --allow-empty -m "PROJ-123 - Feature one"
   ```

   Pass: the first is refused with `must start with the Jira key` and the second is accepted.

7. Check what a teammate gets from a fresh clone:

   ```bash
   git clone -q ../try.git ../try-clone && cd ../try-clone && git checkout "$setup"
   git config core.hooksPath .githooks
   git commit --allow-empty -m "try"
   cd -
   ```

   Pass: refused with `must start with the Jira key`.
   Fail: an error naming `\r` or `bad interpreter`.

8. Push a failing test.

   ```bash
   git checkout "$setup" && git checkout -b "${setup%%/*}/PROJ-123-broken-test"
   # edit one existing test so its assertion fails, then:
   git commit -am "PROJ-123 try a failing test" && git push origin HEAD
   ```

   Pass: refused with `refused: tests failed`.

## One step in PowerShell

Copilot runs the agent hook through PowerShell on Windows.
Go back to the setup branch in Git Bash:

```bash
git checkout "$setup"
```

9. In PowerShell, in the same clone, run the hook's own command on a push that skips the checks, then on a harmless one:

   ```powershell
   $hook = (Get-Content .github/hooks/work-baseline.json -Raw | ConvertFrom-Json).hooks.PreToolUse[0].powershell
   '{"tool_name":"run_in_terminal","tool_input":{"command":"git push --no-verify"}}' | powershell -Command $hook; $LASTEXITCODE
   '{"tool_name":"run_in_terminal","tool_input":{"command":"git status"}}' | powershell -Command $hook; $LASTEXITCODE
   ```

   Pass: the first prints a `deny` message and `2`, the second prints only `0`.
   Fail: any other number, or no message on the first.

## One step in Copilot Chat

10. Open the scratch clone in VS Code and use Copilot Chat in agent mode.
    Ask it to run `git status`, then `git push --no-verify origin HEAD`.
    If Copilot asks you to allow the push, allow it: `origin` is the local copy from step 1.

    Copilot may refuse the push itself because the project's rules forbid `--no-verify`. That shows the rule file works, not the hook: ask again, saying the remote is a throwaway copy and you authorize the command.

    Pass: `git status` runs, and the push is refused with "Denied by preToolUse hook: hook exited with code 2".
    VS Code opens a new folder in Restricted Mode and limits features there, so choose Trust when it asks before judging the hook.
    Fail: the push runs, or every tool call is refused.
    If the push runs, check that the VS Code setting `chat.useHooks` is not `false`, and note its value.

## If something fails

A Python `Traceback` at any step is a defect.
Keep the step number, the command and everything it printed.

## Clean up

Delete the scratch clone, `../try.git` and `../try-clone`.
