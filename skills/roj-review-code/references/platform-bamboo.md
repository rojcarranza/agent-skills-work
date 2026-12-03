# Bamboo

Loaded when the diff touches `bamboo-specs/**`, `bamboo.y*ml`, or `*Spec.java`
under a specs directory. There is no live Bamboo access: review the specs as
code, and never claim what a build did.

## Contents

- Plan structure
- Variables
- Artifacts and dependencies
- Repositories and triggers
- Agents and capabilities
- Scripts inside specs
- Deployment projects
- Java Specs
- Not a finding here

## Plan structure

- A new task added to the wrong job, so it runs on a different agent than the
  work it depends on.
- Stages are sequential and jobs inside a stage are parallel — a change that
  moves a task between them changes what runs concurrently. Check for two
  jobs now writing the same path on the same agent.
- A stage marked manual, or its manual gate removed, changing whether a
  deploy needs approval. → always report the change, at least **Major** when
  the gate was removed.
- A final task (cleanup, artifact publish) moved out of the final position,
  so it no longer runs when an earlier task fails.
- A job with no timeout, able to hold an agent indefinitely.

## Variables

- Scope: global versus plan versus deployment versus build-specific. A
  variable referenced at a scope where it is not defined resolves to the
  literal `${bamboo.name}` string rather than failing. → **Major**.
- A variable renamed in the spec but still referenced by an inline script, or
  the reverse.
- `${bamboo.<var>}` used inside a shell script task where shell expansion and
  Bamboo substitution interact — Bamboo substitutes first, so a value with
  spaces or quotes breaks the script.
- A secret referenced without the password/secret variable type, so it is
  printed in the build log. → **Blocker**.
- A default added for a variable that should fail loudly when unset.

## Artifacts and dependencies

- A downstream job consuming an artifact whose producing job is now in the
  same stage (artifacts only cross stage boundaries).
- An artifact pattern changed so it matches nothing — the build passes and
  the deploy gets an empty directory.
- Shared artifact flag changed, affecting whether other plans can consume it.
- A plan trigger or dependency added that creates a cycle, or that fires a
  deploy on every branch build.

## Repositories and triggers

- Branch creation/deletion behavior, or the plan branch expiry, changed such
  that feature branch builds stop running.
- A trigger changed from polling to remote (or the reverse) without the
  corresponding hook.
- A checkout task that changes the working directory or disables clean
  checkout — stale files then persist between builds on the same agent.

## Agents and capabilities

- A task requiring a tool (`helm`, `kubectl`, a JDK version, a Python
  interpreter) with no matching capability requirement on the job. It works
  on the agent that happens to have it, and fails on the next one. → **Major**.
- A JDK or build tool version changed in the spec without the matching
  `pom.xml` or `go.mod` change, or the reverse.
- Docker-based tasks added where agents may not run a Docker daemon.
- Assumptions about the agent's OS, shell, or `PATH` — the next agent may
  differ.

## Scripts inside specs

Inline script tasks are shell scripts and get the shell review. Two
Bamboo-specific additions:

- A script that does not set `set -euo pipefail` — Bamboo marks the task
  failed only on a non-zero exit code from the script as a whole.
- Output that a later task parses being mixed with Bamboo's own log lines.

## Deployment projects

- An environment's tasks changed without the equivalent change in the other
  environments, so staging and production diverge silently.
- A release naming scheme changed, breaking the link between build and
  deploy.
- A rollback path that no longer matches the deploy path.

## Java Specs

Loaded with the rest of this file when the diff touches `*Spec.java`, a
`PlanSpec` class or a `bamboo-specs/pom.xml`.
The Java Specs are code that
publishes the plan, so they get the Java review too.
Claims about what the
Bamboo server does on publish come from Atlassian's documentation, not from
this run: report them as **Probable** and name the assumption.

- A `Plan` or `Project` key, or a `Job` key, changed or newly built from a
  variable.
  Bamboo identifies a plan by its keys, so the publish creates a
  new plan with empty build history and leaves the old one behind; artifact
  downloads, plan dependencies, deployment projects and bookmarked URLs that
  name the old key stop working. → **Major**, **Blocker** when a deployment
  project releases from the old plan.
  Ask for the rename to be done on the
  server first, or for the consumers to move in the same change.
- A setting the Specs now own that people edit in the UI (variables,
  triggers, notifications, branch handling, requirements).
  The next publish
  overwrites the UI value.
  Ask whether the UI value was meant to be kept.
- A `dependencies(...)`, `triggers(...)`, `notifications(...)` or
  `planBranchManagement(...)` call removed or left out of a rewritten plan.
  Omitting a section can delete what the server held, so a plan that was
  triggered by a parent stops being triggered, silently.
- `PlanPermissions`, `DeploymentPermissions` or `EnvironmentPermissions` are
  published as separate objects.
  A permission object added, changed or
  dropped here changes who may view, edit or run the plan, and a plan
  publish alone does not touch it.
  Report any widening, or a plan whose
  permissions are no longer published at all, as at least **Major**.
- A shared artifact (`.shared(true)`) renamed, re-pathed or no longer
  produced: list the consumers (`ArtifactSubscription`,
  `ArtifactDownloaderTask`, other plans' subscriptions, deployment projects)
  as the *What can break* rows, and say consumers in other plans are not
  visible in this diff.
- Injection: a `${bamboo.*}` variable, `${bamboo.repository.branch.name}`,
  a pull request title or a plan variable a user can override at run time
  pasted into a script body, a `ScriptTask.inlineBody(...)` string or an
  argument of a command.
  A Git branch name may hold `$`, `(`, `)`, `;`, `&`
  and backticks, so the value reaches the shell as code. → **Blocker** when a
  deploy or release task is reachable by a branch an outsider can create.
  Pass the value as an environment variable and quote it in the script.
- A secret held in a variable whose name does not contain `password` or
  `secret`, so Bamboo does not mask it in the log.
  Look for `token`, `key`,
  `apikey`, `credential` and `auth` in variable names, and for values that
  look like a secret. → **Blocker** when the value is in the diff, otherwise
  **Major**.
- A task that calls a tool (`mvn`, `jf`, `docker`, a JDK) with no matching
  `Requirement` on the job, or a requirement that no agent can satisfy.
  An executable the plan names must be a capability of the agents that run
  it (see Agents and capabilities above).
- `ScriptTask` bodies in the Java file: the shell review applies to the
  string, and the string is hard to read in a diff; read it unescaped.

### Checks for the Specs module

When the user approves running checks (`references/full-review.md`), the
Specs module's own tests belong in the proposed list, for example
`mvn -f bamboo-specs/pom.xml test`, run from the PR head.
Report what was
run and its result, or `not run`, never a guess.

## Not a finding here

- YAML key ordering, quoting style, or comment placement in the specs.
- Plan or stage naming preferences.
- Task descriptions.
- Anything about Bamboo server configuration that the specs do not control.
- Method-chaining layout or builder ordering in the Java Specs.
