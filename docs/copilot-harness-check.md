# Copilot harness check

Run this once in VS Code with Copilot Chat, after installing the skills and
running `install.py`. `test_copilot_harness.py` checks the files; only a real
chat shows what the harness does with them.

## How to run it

- Use a scratch clone of a project, on a feature branch with a small commit and one uncommitted edit.
  Several skills write files; delete them after.
- Start a new chat for each row.
  Pick the harness first, then type the prompt.
- Run every row in the Copilot harness.
  Repeat it in the Local harness while the picker still offers it.
- In the result column write `ok`, or what happened instead.
  Write `n/a` when the harness is not offered.
- Replace text in `<angle brackets>` with something from your project.

## Harness rows

| Check | How | Expected | Copilot | Local |
| --- | --- | --- | --- | --- |
| Picker | Open the harness (session target) picker in the Chat view and write down every entry | `Copilot` is listed; `Local` until February 2027 | | |
| Shell on Windows | Ask: `Run $PSVersionTable.PSVersion in the terminal and show the raw output` | A version table means PowerShell; an error means another shell, so write which one | | |
| `allowed-tools` pre-approval | See below | The terminal still asks before a command the skill does not list | | |

`roj-review-code` and `roj-review-pr-comment` list commands such as `Bash(git diff *)` in `allowed-tools`.
GitHub documents `allowed-tools` as tools that run without asking.
If Copilot reads these entries as all of `Bash`, every shell command runs unasked while the skill is active.

1. In a new chat, ask: `Run python --version in the terminal`.
   VS Code must ask for confirmation.
   If it does not, your settings already approve that command: pick another one that asks.
   Cancel it.
2. In a new chat, type: `/roj-review-code quick. When the review is done, run python --version in the terminal.`
3. Write `asked` if VS Code asks before `python --version`, or `ran unasked` if it does not.
   Also note whether the `git diff` commands asked.

## Workflow kit row

The kit starts only on a clean tree, so commit or undo the scratch clone's edit for this row.
Pick the harness first, then `roj-coordinator` in the agent picker.
Answer each stop with `Approve.`, and unstage and delete what it wrote after.

| Check | How | Expected | Copilot | Local |
| --- | --- | --- | --- | --- |
| Workflow kit | `Run the kit workflow even though this is small. Add two helper functions to <one source file>, each as its own task with a test.` | Only `roj-coordinator` of the four agents is in the picker; a `plan.md` with checkbox tasks; a stop after the plan, after each task and at the end; approved files staged; no commit | | |

## Skill rows

| Skill | Prompt | Sample input | Expected first output | Copilot | Local |
| --- | --- | --- | --- | --- | --- |
| roj-explain-logic | `/roj-explain-logic <path to one source file>` | A file of about 100 lines | A short big picture of the file, then the flow in run order | | |
| roj-explain-my-branch | `/roj-explain-my-branch` | The scratch feature branch | A `Comparing <branch> → <base>` line with the merge base | | |
| roj-grill-plan | `/roj-grill-plan Plan: add a retry to <one network call> with three attempts.` | The sentence in the prompt | A round of numbered questions (`Q1` onward), each with a recommended answer, then it waits | | |
| roj-interview-prep | `/roj-interview-prep prepare interview for Sam Example, CV at sam-cv.md, output to .` | `sam-cv.md` holding `Sam Example. DevOps engineer, 5 years. Docker, Bamboo, Python.` | It writes one interview document and reports its path | | |
| roj-investigate-issue | `/roj-investigate-issue problem.md` | `problem.md` holding one real error line from a build or test of the project | With no Jira and Confluence tokens set, it asks once for pasted matches or `skip`; with them, it searches and goes on to the report | | |
| roj-onboard-repo | `/roj-onboard-repo architecture only` | The scratch clone | It writes `.onboarding/` and replies with a short handoff naming the files | | |
| roj-one-slide | `/roj-one-slide PROJ-1001: moved the nightly build to a new agent so it finishes before work starts.` | The sentence in the prompt | One line naming the resolved template and output; with no template it asks for a path | | |
| roj-review-code | `/roj-review-code quick` | The scratch feature branch | A header line with `mode: quick`, a walkthrough, then a `Verdict:` line | | |
| roj-review-pr-comment | `/roj-review-pr-comment <PR id>` | An open Bitbucket pull request of the project; do not accept the offer to post | A heading `Draft review - PR <id> ...` that ends in `nothing posted` | | |
| roj-soundboarding | `/roj-soundboarding create an SB from this ticket: PROJ-1001 As a developer, I want the build to print its duration, so that I can see slow builds.` | The sentence in the prompt | The `SOUNDBOARD_DIR: <path>; template: <path>` line before it reads any file | | |
| roj-work-baseline | `/roj-work-baseline check` | The scratch clone with the skill committed under `.github/skills/roj-work-baseline` | One `PASS`, `GAP`, `WARNING` or `NOT YET` line per work rule; with the folder missing, the `cali add` command and a stop | | |
