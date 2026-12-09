# Bamboo

Bamboo repeats the checks the pre-push hook runs, so a push that skipped the hook still cannot merge.
The program prints the tasks and never edits Bamboo Specs, because a Specs change is a pipeline change for the team.

## Contents

- [The branch plan task](#the-branch-plan-task)
- [The nightly plan](#the-nightly-plan)
- [Bamboo Specs](#bamboo-specs)
- [Make the build required](#make-the-build-required)

## The branch plan task

Add one Script task to the plan that builds branches and pull requests, before the build and test tasks.
Run `python3 .github/skills/roj-work-baseline/scripts/work_baseline.py bamboo` to print it for the project.
It has three lines:

```sh
python3 .github/skills/roj-work-baseline/scripts/work_baseline.py lint
python3 .github/skills/roj-work-baseline/scripts/work_baseline.py tests --base=origin/develop
python3 .github/skills/roj-work-baseline/scripts/work_baseline.py commits --base=origin/develop
```

- The agent needs Python 3.9 or newer, as `python3` or `python`.
- The checkout needs the default branch fetched, so the picker can find what changed.
  Turn off shallow clones for the plan, or fetch the default branch in a task before these lines.
- A task that exits with 1 fails the build, with each finding printed.

## The nightly plan

A plan on the default branch runs the full suite, with the command the profile names as `nightly_suite`.
It also runs `lint` once, so the list of known findings is checked on the default branch too.
Name the plan in the profile, so `check` can say where the full suite runs.

## Bamboo Specs

When the project keeps its plans as Bamboo Specs, add the same task in the Specs and let the team review it as any pipeline change.
In YAML Specs a task looks like this:

```yaml
tasks:
  - script:
      interpreter: SHELL
      scripts:
        - python3 .github/skills/roj-work-baseline/scripts/work_baseline.py lint
        - python3 .github/skills/roj-work-baseline/scripts/work_baseline.py tests --base=origin/develop
        - python3 .github/skills/roj-work-baseline/scripts/work_baseline.py commits --base=origin/develop
```

`check` finds the task in any Specs file that holds `work_baseline.py`.
When plans live only in the Bamboo screens, name the plan as `bamboo_plan` in the profile instead.

## Make the build required

The pull request can merge past a failing build unless Bitbucket requires it.
Ask a repository admin to turn on both settings for the default branch: a successful build, and a minimum number of approvals.
Changing them is the admin's click, never the skill's.
