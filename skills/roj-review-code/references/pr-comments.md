# PR comments

The one format for a finding written as a pull request comment.
Two places
use it and must agree: the `### Comments to paste` section that
`roj-review-code` ends a PR review with (in `review.md` and in chat), and
the draft `roj-review-pr-comment` prints and posts.
Nothing here posts
anything; `roj-review-pr-comment` posts, and only on request.

## Contents

- Voice
- Anchor
- Comment shapes: a defect, a question, a recommendation, a nitpick, praise,
  a `Tested by` question
- Writing the fix: suggestion block, numbered steps, test stub
- Layout

## Voice

The reader is the PR author, who has not seen the review.
Write to them
("you"), one comment per finding, and make it stand alone.
Each comment
opens with one label, then says whether it blocks:

| Label | Blocking? | Used for |
|---|---|---|
| `issue (blocking)` | blocks the merge | a Confirmed Blocker or Major defect |
| `issue (non-blocking)` | does not | a Confirmed Minor defect |
| `question (blocking)` / `question (non-blocking)` | as the severity says | a Probable finding: ask, do not assert |
| `suggestion (non-blocking)` | never | a recommendation from the improvement pass |
| `nitpick (non-blocking)` | never | a Nit |
| `praise (non-blocking)` | never | at most one per review, only when earned |

Blocking is wording for the author.
The skill never creates a Bitbucket task
or a blocker comment.

1. what is wrong, in one sentence that names the code;
2. when it fails: the concrete input or state and the wrong outcome;
3. the fix, written as `Writing the fix` says.

An unsure finding is asked as a question, not stated: Probable means the
review could not confirm it, so the comment says what it suspects, what would
make it true and what to check (`Is X ever empty here? If so, ...`).
A
Confirmed finding is stated, with no "I think".
Speculative never becomes a
comment.
Keep the severity word and confidence after the label so the
summary tally still counts.
Say what to change and why; never judge the
person ("you forgot").

Praise only when earned: a hard problem solved well, or a risk the review
checked and found handled (for example, the author kept every consumer of a
renamed artifact in step).
It names the code and what it gets right.
Never
praise to soften a blocking comment, never for the mere presence of tests,
and zero is the common case.

## Anchor

Each comment is headed by `` `path:line` `` on the PR head: the line number
in the **new** file of an added (`+`) or context line inside a hunk.
Before
writing it, read that line with `git show <head>:<path>` and check the quoted
code is on it; a line that drifted is the commonest error.
A finding with no
commentable line (a deleted line, a criterion no hunk satisfies) has no
inline comment and goes in the summary.

## Comment shapes

A confirmed defect:

```text
**issue (blocking)** · 🟠 Major · Confirmed - <defect>.

Fails when: <scenario>.

Fix: <change>.
```

Markers: 🔴 Blocker and 🟠 Major are `issue (blocking)`, 🟡 Minor is `issue
(non-blocking)`. Every issue has a `Fix:` line, written as the next
section says.
A question has `Check:` instead, never a `Fix:` for something
the review could not confirm.

A probable finding, asked as a question:

```text
**question (blocking)** · 🟠 Major · Probable - <what you suspect, as a question>?

It fails when: <scenario>, if so.

Check: <the one thing that settles it>. If it holds, then: <change>.
```

A recommendation:

```text
**suggestion (non-blocking)** · Major · Design · Confirmed - <what>.

Cost of leaving it: <sentence>.

Instead: <existing helper path:line, or the code written as the next section says>. Same behaviour because: <sentence>.
```

A nitpick, one line, only for a Nit the author may ignore:

```text
**nitpick (non-blocking)** · 🔵 Nit - <what>. <the change>.
```

Praise, once at most, in the summary under `Praise:`:

```text
**praise (non-blocking)** - <what the code does well, naming it>.
```

A question for the author, only when the review's `Tested by:` line says
`nothing stated` (PR text this run did not read counts as not stated, but tests
and checks in the diff still count): one comment, anchored to the riskiest changed line of the
*What can break* table, never blocking and never counted as a finding:

```text
**question (non-blocking)**: how did you verify this change - which test or
pipeline run covers <the riskiest changed thing>?
```

## Writing the fix

Pick the first shape that fits the fix itself.
When the fix needs a regression test, add a test stub beside it.
The examples below are illustrations: every
name in a real comment comes from the repo under review.

**A suggestion block**, when the fix replaces exactly the anchored line.
Bitbucket
Data Center has suggestion blocks since 6.6, and since 9.3 a suggestion can
cover several lines.
The replacement goes in a fenced block tagged
`suggestion`, and the author applies it from the comment:

````text
```suggestion
            if attempt == RETRIES - 1:
                raise
            time.sleep(2 ** attempt)
```
````

- The block is the whole replacement of the anchored line, with the same
  indentation and nothing else: no `...`, no placeholder, no comment about
  the change.
  The block may be several lines long when it replaces one.
- The REST post anchors one line, so a fix that replaces a range of lines is
  written as a plain fenced block under `Replace lines <a>-<b>:`.
  A
  reviewer pasting by hand on 9.3 or later selects the range first and then
  uses a `suggestion` block.
- The server version is not known to the review.
  On a server older than 6.6
  the block shows as plain text, so say so in one line of the summary when
  the author reports it.
- A comment holding a fence sits in a four-backtick block in the draft, so
  the inner fence survives pasting.

**Numbered steps**, when the fix touches several files or a file and its
caller.
One step per change, each `path:line` - what to do, in the order
that keeps the build green:

```text
Fix:
1. `scripts/deploy.sh:4` - read the artifact from `target/app-2.jar`.
2. `bamboo-specs/PlanSpec.java:31` - publish `target/app-2.jar` under the same shared name.
```

**A test stub**, when the fix needs a regression test (a bugfix without one,
or new branch logic).
Write the failing test in a plain fenced block, in the
project's own test framework and file, taken from a neighbouring test, and
say where it goes:

```text
Add to `tests/test_uploader.py`:
    def test_upload_raises_after_last_attempt():
        import requests
        s = mock.Mock()
        s.post.side_effect = requests.ConnectionError()
        with mock.patch("app.uploader.time.sleep"):
            try:
                upload("http://x", {}, session=s)
            except requests.ConnectionError:
                return
        assert False, "upload() returned instead of raising"
```

The stub fails today and passes after the fix.
A test the fix cannot make
pass is not written.

**Plain fenced block or words**, when the fix is an example elsewhere (a
helper to reuse) or cannot be said in code.

Whatever the shape, the code is complete and invents no names.
Every
identifier, path, flag, variable and function in it was read in the repo at
`<head>` (`git show <head>:<path>`) or is defined in the same comment.
When
a name the fix needs does not exist, the comment says so in words and
defines it, never assumes it.

## Layout

Defects first, worst first.
Defects take the inline slots first, up to 15;
the rest go in the summary.
Recommendations follow, Major first: at most 5 inline, in the slots
the defects left, never more than 15 inline in all; the rest, with every
suggestion that has no line, go in the summary under `Further suggestions`.
A suggestion never displaces a defect.
The `Tested by` question follows the
suggestions in the last inline slot, or in the summary under `Question for the
author` when no slot is left.
On a branch or the current checkout there are no
comments to paste: the question is a line under *Needs your input*.

````
### Comments to paste

Summary comment:
```text
<2-4 lines: what this PR does>

<n> findings: <x> 🔴 · <y> 🟠 · <z> 🟡 · <w> 🔵 · <s> suggestions

Tested by: <the author's test evidence, or `nothing stated`>

<findings with no line, one per line as `path:line` - summary, then
unmet goal requirements no finding covers as `path - <requirement>: <mark>`>

Further suggestions:
<suggestions with no inline slot, one per line as `path:line` - summary>

Question for the author:
<the `Tested by` question when it got no inline slot, else `none`>

Praise:
<the one earned praise comment, else `none`>
```

Inline comments - defects (<n>):

`app/uploader.py:22`
```text
<defect comment>
```

Inline comments - suggestions (<n>):

`app/cli.py:9`
```text
<suggestion comment>
```

Inline comment - question for the author (<n>):

`app/uploader.py:30`
```text
<question comment>
```
````

Every heading, the `Tested by:` line and the `Praise:` line always appear,
so a skipped step shows; a class with nothing in it says `none`.
The question heading's `<n>` is
1 when the question has an inline slot, else `none`; the question then sits in
one place only.
No findings at all: the
summary reads "No findings." and the inline headings say `none`; the
`Tested by:` line and the question still appear.
With suggestions off
(`no suggestions`) the suggestions heading, the `· <s> suggestions` count and
`Further suggestions` are left out and the defects heading reads `Inline
comments (<n>)`, beside the question heading.
Each comment is its own fenced block (four
backticks when it holds a `suggestion` block) so it pastes into Bitbucket as
written.
