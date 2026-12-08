"""Reads cali.yaml, the skill list cali installs from.

install.py installs no skills; it re-exports these names for the tests that
check the list against skills/.
"""
import json
import re
from pathlib import Path

# cali.yaml: the list cali reads. Read here only for names and
# targets, for the tests, with a line parser for the
# shapes this repo's cali.yaml uses, so no YAML dependency. A commented skill
# (`  # name:` with its `  #   key: value` lines) is an optional one.
# shortcut: inline `[a, b]` target lists only; parse YAML properly if
# cali.yaml ever needs block lists or anchors.
MANIFEST_PATH = Path(__file__).resolve().parent / "cali.yaml"
_SKILL_LINE_RE = re.compile(r"^  (#\s*)?([\w-]+):\s*(.*)$")
_FIELD_LINE_RE = re.compile(r"^  (#)?\s+([\w-]+):\s*(.*)$")


def _strip_comment(value):
    return re.sub(r"(^|\s+)#.*$", "", value).strip()


def _unquote(value):
    """A YAML scalar in double quotes (JSON escapes) or single quotes."""
    if len(value) >= 2 and value[0] == value[-1] == '"':
        try:
            return json.loads(value)
        except ValueError:
            return value[1:-1]
    if len(value) >= 2 and value[0] == value[-1] == "'":
        return value[1:-1]
    return value


def parse_manifest(text: str) -> list:
    """cali.yaml text -> [{'name', 'source', 'ref', 'targets', 'load', 'active'}].
    ref is the `ref:` field, else the @ref of the source; targets is a tuple,
    or None for the manifest's default targets."""
    skills, current, in_skills = [], None, False
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line.strip():
            continue
        if not line.startswith((" ", "#")):
            in_skills = line.split(":", 1)[0] == "skills"
            current = None
            continue
        if not in_skills:
            continue
        entry = _SKILL_LINE_RE.match(line)
        if entry and not _strip_comment(entry.group(3)):
            current = {"name": entry.group(2), "active": not entry.group(1),
                       "source": "", "ref": None, "targets": None,
                       "load": "always"}
            skills.append(current)
            continue
        field = _FIELD_LINE_RE.match(line)
        if (field and current is not None
                and bool(field.group(1)) != current["active"]):
            key, value = field.group(2), _unquote(_strip_comment(field.group(3)))
            if key == "targets":
                current["targets"] = tuple(
                    t.strip() for t in value.strip("[]").split(",") if t.strip())
            elif key in ("source", "ref", "load"):
                current[key] = value
    for dep in skills:
        if dep["ref"] is None and "@" in dep["source"].rsplit("//", 1)[-1]:
            dep["ref"] = dep["source"].rsplit("@", 1)[1]
    return skills


def manifest_deps(path=None):
    text = Path(path or MANIFEST_PATH).read_text(encoding="utf-8")
    return parse_manifest(text)


def manifest_skill_names(active_only=True):
    """Skill folder names cali.yaml installs (or lists, with active_only off)."""
    return {d["name"] for d in manifest_deps()
            if d["active"] or not active_only}
