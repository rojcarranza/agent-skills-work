# Design pass

## Contents

- Output
- 1. Fit, place and direction
- 2. Named smells
- 3. One SOLID question per principle
- 4. Size and refactors
- 5. Pipeline design: Bamboo Specs reuse
- Not a design point

Loaded in full mode only.
Candidates are noted during the per-file pass and
printed after the verification pass, like any recommendation.
It asks whether the change is built the right way, not whether it
works.
Everything here is **non-blocking**: a design point never changes the
verdict and never prints as a defect, unless it comes with a failure scenario
(concrete inputs or state, a concrete wrong outcome).
With one, it is a defect
and goes through the defect gates in `review-method.md`; without one it stays
in `### Design`.

The ideas are adapted, in our own words, from Google's engineering practices
(design first, small changes), the SOLID principles and Hyrum's law, and the
refactoring catalogue's smells.
A rule in the repository's `CLAUDE.md`,
`AGENTS.md`, `CONTRIBUTING.md` or lint config overrides this file, and so does
a pattern the repository already uses in two or more places.

## Output

With `no suggestions` (`improve` off) this pass is skipped: print `Design:
skipped (no suggestions)`.
A design point that has a failure scenario is a
defect and is still reported.

`### Design` sits after `### What can break` and before `### Findings`.
At
most 5 points, worst first.
Each is one line, the same shape as a
recommendation in the Design area:

`path:line · <Major|Minor> · <check> · <Confidence> - <what the code does>. Cost of leaving it: <sentence>. Instead: <the move>. Same behaviour because: <sentence>.`

Two exceptions to the evidence rules.
Rule 7 does not drop a section 2 smell because the PR text asks for the
construct: the request says what was built, not that it is shallow.
The size and refactor checks (section 4) are exempt from rules 1, 2 and 4: they anchor to the first changed file of the diff, the named seam
or the mixed behaviour change is their concrete shape, and they need no
*Same behaviour because* line.

A design point is a Design recommendation, printed here instead of under
*Recommendations*, never in both.
It follows every rule of
`improvement-pass.md`: the seven evidence rules, the count in `+ <a> Major,
<b> Minor recommendations` and `suggestions: <n>`, and the Blocker hold (with
a Blocker among the defects, chat prints only the count line and the report
file holds `### Design` in full).
On a PR target each point is also a
non-blocking `suggestion` block in `### Comments to paste`, with the same
Major or Minor tag.
A design decision the diff cannot explain is a question
under *Needs your input*, not a point.
Print `Design: nothing to flag` only after checking every smell in the table
against the diff.
Nothing to say: `Design: nothing to
flag`.

Quick mode keeps its one-line Design recommendation and never loads this
file.

## 1. Fit, place and direction

Answer these three from the walkthrough, one sentence each, and flag only a
"no":

- **Fit.**
  Does the approach suit the problem, or does a simpler path exist
  that the repository already uses (an existing helper, a plugin the build
  already loads, a Bamboo feature)?
  Name the simpler path with its `path:line`.
- **Place.**
  Is the code in the module, class, script or plan that owns the
  concern?
  A rule that belongs in one place and is now in two is a point.
- **Direction.**
  Do dependencies point the way the repository's layers point
  (entry point to logic to data access; a script calls a library, never the
  reverse)?
  A lower layer importing a higher one, or a script sourcing
  another script's internals, is a point.

## 2. Named smells

Flag a smell only with its evidence, and label it `possible <smell>`.
Check every row against the diff, one by one: a literal `True` or `False`
passed at two call sites is a flag argument, and a class whose methods only
forward are a middle man.

| Smell | Evidence needed | Move |
|---|---|---|
| Hyrum's law | the diff changes output, a message, an ordering, an exit code or a file layout that another script parses (a `grep`, `awk` or `cut` on it, a Bamboo variable read from it), and nothing declares that format as a contract. Name the parser's `path:line` | keep the old output and add the new one beside it, or version the format |
| Leaky abstraction | a caller must know the callee's internals to use it (a function that returns a raw `curl` exit code or a vendor error type; a script that needs the caller to `cd` first) | return a result the caller can use without the internals |
| Flag argument | a boolean or mode string parameter that selects between two behaviours, with at least two call sites passing a literal | two functions, or a named option |
| Shallow module | a new class, function or script whose interface is about as wide as its body (it renames or forwards) | inline it |
| Middle man | a class or function whose methods mostly delegate to one other object, with the delegating lines named | call the delegate |
| Refused bequest | a subclass or an implementation that throws, no-ops or ignores most of what it inherits | composition, or a narrower interface |

Hyrum's law is the one for scripts: an output a script prints is read by
someone, whatever the documentation says.
When it comes with a named parser
that breaks, it is a defect (Major) and belongs in *What can break*.

## 3. One SOLID question per principle

Ask each only of code the diff adds or edits.
Each answer is a point only when
its **not a finding** guard does not apply.

| Principle | The question | Not a finding when |
|---|---|---|
| Single responsibility | Does this unit change for two unrelated reasons (name both)? | it is under about 40 lines, or the repository keeps such units together on purpose |
| Open and closed | Does adding the next case mean editing this code again (a `case` or `if` chain on a type, repeated in a second place)? | there is one chain, only two branches, and no second place |
| Liskov substitution | Does a subtype or an implementation break what callers of the base rely on (throws, narrows an argument, ignores a contract)? | the base documents the method as optional |
| Interface segregation | Is a caller forced to depend on methods or arguments it never uses? | the interface is the framework's own |
| Dependency inversion | Does the logic construct or import its collaborator (a client, a path, a clock) so a test cannot replace it? | it is a script or a single-use entry point with no test seam wanted |

SOLID in a 30-line bash script is noise: the guard wins.
One principle, one
point at most, and never more than two from this section.

## 4. Size and refactors

- **Size.**
  The diff stat counts more than about 400 changed lines of reviewed
  code (generated files, lockfiles and renames excluded): suggest splitting
  it, and name the seam, such as "the rename and the new check are separate
  changes".
  Never ask to rewrite history; suggest the split for the next
  change.
  Review effort already says the change is large.
- **Refactor.**
  A change described as a refactor (title, description or
  commits) gets one check: does it **reduce complexity or only move it?**
  It
  reduces it when callers or branches get fewer, a duplicated rule lives in one
  place, or a concept gets one name.
  It only moves it when the same branches
  now sit behind a new layer, a new parameter or a new file, and the callers
  are as many as before.
  A refactor mixed with a behaviour change is a point:
  the reviewer cannot tell which line changed behaviour.

## 5. Pipeline design: Bamboo Specs reuse

Only when the diff touches Bamboo Specs (`platform-bamboo.md` is loaded).
The
Specs are Java, so the code's own tools apply:

- A new `Job`, `Stage` or `ScriptTask` that copies an existing one and
  changes a key, a name or one argument is a `possible duplicated code` point
  with the existing builder method's `path:line` (such as `deployJob()`).
  Move: call or extend that method with the one varying parameter.
- Two or more jobs that repeat the same requirement, artifact definition or
  task list: one private method returning the shared part.
- A plan, key or variable name typed as a string in several places: one
  constant.
- Not a finding: a second job that differs in more than its key, its name and
  one other setting (the script or a requirement), or a repository that already keeps one spec method per plan.

A copy that also drifts (one copy has a requirement the other lost) is a
defect with its `Fails when:`, not a design point.

## Not a design point

- A taste preference without a cost: a name, an idiom, a style the formatter
  owns.
- Patterns for their own sake (a factory for one class, an interface with one
  implementation the repository never replaces).
- Anything that would change behaviour: reclassify it as a defect candidate
  and run the defect gates, or drop it.
- A point the repository's own conventions already answer.
