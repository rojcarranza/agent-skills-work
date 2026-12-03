"""The marked work block in AGENTS.md: the only part of the rule file the program writes."""
import re

BLOCK_RE = re.compile(
    r"<!-- work-baseline:start v(\d+) - kept current by roj-work-baseline -->\n.*?<!-- work-baseline:end -->\n?", re.DOTALL)
PLACEHOLDER = "<the team's secret store>"


def render(rules, secret_store, skill):
    lines = [f"<!-- work-baseline:start v{rules['version']} - kept current by roj-work-baseline -->", "## Working rules"]
    lines += ["- " + r.replace("{secret_store}", secret_store or PLACEHOLDER).replace("{skill}", skill)
              for r in rules["working_rules"]]
    lines.append("<!-- work-baseline:end -->")
    return "\n".join(lines) + "\n"


def find(text):
    """Return (version, matched text) of the block, or None."""
    m = BLOCK_RE.search(text or "")
    return (int(m.group(1)), m.group(0)) if m else None


def replace(text, new):
    if BLOCK_RE.search(text):
        return BLOCK_RE.sub(lambda _: new, text, count=1)
    return text.rstrip("\n") + "\n\n" + new if text.strip() else new
