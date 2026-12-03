# Cross-cutting defects

Always loaded. Language-independent classes that dominate infrastructure and
automation code. Check every changed hunk against these before reaching for a
language lens.

## Contents

- Secrets and credentials
- Idempotency and re-runs
- Error handling
- Timeouts, retries, resource limits
- Destructive operations
- Unsafe defaults
- Logging and observability
- Concurrency and shared state
- Portability
- Dependencies
- CI gate integrity
- Injection
- Not a finding here

## Secrets and credentials

- Tokens, passwords, private keys, kubeconfigs, `.pem` files added to the
  repository, or embedded in a Dockerfile, Helm value, Bamboo spec, or test
  fixture. → **Blocker**, always.
- Secrets passed as command-line arguments (visible in `ps`, and in Bamboo
  build logs) rather than through environment or a file.
- Secrets echoed, logged, or included in an error message.
- A secret removed from a file in this diff but still present in Git history
  — note it: deleting the line does not rotate the credential.
- Credentials widened: a token that gained scope, a role that gained verbs.

## Idempotency and re-runs

Automation is re-run. For each changed operation, ask what happens the second
time and after a crash halfway through.

- `mkdir`, `create`, `add`, `insert` without an "already exists" path.
- Appends to a file that is not truncated first.
- Counters, sequence numbers, or timestamps written outside a transaction.
- A multi-step deploy with no rollback path when step 3 of 5 fails.
- Operations whose retry duplicates a side effect (a message sent twice, a
  release created twice).

## Error handling

- An error assigned and not checked; an exception caught and discarded.
- A bare `except:` / `catch (Exception)` / `|| true` swallowing everything,
  including the failure the caller needed to see.
- An exit code ignored, or lost through a pipe.
- An error logged and then execution continuing as if it succeeded.
- Error messages that omit the value that caused the failure — unactionable
  in a Bamboo log.

## Timeouts, retries, resource limits

- A network call, subprocess, or lock acquisition with no timeout. → at least
  **Major** when it runs in CI or in a deploy path, where it hangs the agent.
- Retries with no backoff, no cap, or retrying a non-idempotent operation.
- Retrying on errors that will never succeed (a 400, a parse failure).
- Unbounded reads into memory (a whole log file, a whole API page set).

## Destructive operations

- `rm -rf`, `kubectl delete`, `DROP`, `truncate`, force-push, registry
  deletion — check the guard on the path or selector, and what an empty or
  unset variable expands to.
- A destructive step that runs before the check that would have stopped it.
- Deletions keyed on a wildcard or a label that could match more than
  intended.

## Unsafe defaults

- A default that is permissive (`allow`, `*`, `latest`, `debug`, `insecure`,
  `verify=False`, `--force`) rather than restrictive.
- A default that points at production.
- A configuration value that silently falls back instead of failing loudly
  when it is required.

## Logging and observability

- Sensitive values in logs (see Secrets).
- A new failure path with no log line — invisible in a Bamboo build log.
- Logging inside a tight loop.
- Log levels inverted: an operator-actionable failure at `debug`, routine
  progress at `error`.

## Concurrency and shared state

- Shared mutable state touched from more than one thread, goroutine, or
  process without a lock.
- A file or lock written by parallel Bamboo jobs on the same agent.
- Check-then-act on anything another process can change in between.

## Portability

- A path, tool, or shell built-in assumed present on the Bamboo agent but not
  declared as a capability.
- Hardcoded `/tmp`, `/home/<user>`, or an absolute path to a tool.
- GNU-only flags where the agent may run BSD utilities, or the reverse.
- Line-ending or locale assumptions.

## Dependencies

- A new dependency added for something the standard library already does.
- A version range that can float into a breaking major.
- A dependency added to the runtime scope when it is only needed for tests.
- A transitive upgrade that changes behavior, with nothing in the diff
  acknowledging it.

## CI gate integrity

A gate that cannot fail is worse than no gate: the build is green and nobody
looks.
Check every changed pipeline, build file and test configuration for a
change that makes the gate weaker.
Each needs a stated reason in the diff or
the PR text; without one it is at least **Major**.

- A test, test class or test step removed, `@Disabled`, `@Ignore`,
  `skip`/`xfail` or a `-k` filter added, or a test pattern narrowed.
- A silenced exit code: `|| true`, `set +e`, `ignoreFailures`,
  `testFailureIgnore`, `continue-on-error`, a pipe whose last command hides
  the failure, an `exit 0` at the end of a script.
- A threshold lowered or removed: coverage, quality gate, vulnerability or
  lint severity, a timeout raised until nothing trips it.
- Retries raised, or flaky-test reruns added (`rerunFailingTestsCount`,
  `retry`), so a real failure passes on the second try.
- A test step that ran nothing: a test filter or pattern that matches no
  file, a runner told not to fail when it finds none (`-DfailIfNoTests=false`,
  `--passWithNoTests`, `pytest` exit code 5 ignored), a wrong directory, a
  stage that now only runs on a branch the PR does not use.
- A required check, scanner or approval gate moved after the deploy, made
  manual, or run only on a schedule.

## Injection

A value that a person outside the team can set must never become code.
Trace
each changed command, query and path back to where its value comes from.

- Branch names, tag names, PR titles and descriptions, commit messages, file
  names, issue text and plan variables overridden at run time are data
  chosen by whoever opens the PR.
  Treat them as untrusted.
- A shell command built by joining strings: `eval`, `sh -c "…$VAR…"`,
  `bash -c`, `subprocess` with `shell=True`, `Runtime.exec(String)`,
  `ProcessBuilder("sh", "-c", …)`, a Bamboo `${bamboo.*}` value pasted into
  a script. → **Blocker** when the value is attacker-reachable and the job
  holds credentials; otherwise **Major**.
- A value passed as an argument that can begin with `-` and be read as an
  option (`git`, `curl`, `rm`, `tar`): ask for `--` or a validated value.
- A path built from a value with `..` or an absolute path left in it, writing
  or deleting outside the intended directory.
- A query, template or log line that interpolates the value instead of
  binding it.
- The fix is the same each time: pass the value through an environment
  variable or an argument list, quote it, and validate it against an allow
  list when it names something.

## Not a finding here

- Naming, ordering, or formatting preferences.
- Defensive checks the caller provably makes.
- "This could theoretically race" with no shared state named.
- Missing timeouts on purely local, in-memory operations.
