#!/usr/bin/env python3
"""Keep roj-work-baseline's pinned copy of the baseline's check code equal to the baseline.

The baseline project (github.com/rojcarranza/baseline) owns the lint, size, secret scan and
test picker code. roj-work-baseline carries a pinned copy so it runs from a work project with
no baseline installed. PINNED.json beside the copy records the baseline commit and each
file's hash, so a hand edit of a copy is caught offline.

  python3 tools/sync_baseline.py --check               # copies equal their recorded hashes
  python3 tools/sync_baseline.py --check --against DIR # and equal the baseline clone in DIR
  python3 tools/sync_baseline.py --update DIR          # copy from the clone in DIR, rewrite PINNED.json

Exit codes: 0 equal, 1 a difference, 2 a usage error.
Python >= 3.9, standard library only.
"""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "roj-work-baseline"
MANIFEST = SKILL / "scripts" / "baselinelib" / "PINNED.json"
# Upstream path in the baseline project -> path inside the skill.
PINNED = {
    "baselinelib/__init__.py": "scripts/baselinelib/__init__.py",
    "baselinelib/project.py": "scripts/baselinelib/project.py",
    "baselinelib/scan.py": "scripts/baselinelib/scan.py",
    "baselinelib/size.py": "scripts/baselinelib/size.py",
    "baselinelib/lint.py": "scripts/baselinelib/lint.py",
    "baselinelib/picker.py": "scripts/baselinelib/picker.py",
    "rules/test-rules.md": "references/test-rules.md",
}
UPSTREAM = "https://github.com/rojcarranza/baseline"


def shown(path):
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def digest(path):
    """SHA-256 of the file with CRLF read as LF, so a Windows checkout compares equal."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def check(against=None):
    """Return the differences as sentences; empty when the copies are equal."""
    if not MANIFEST.is_file():
        return [f"{shown(MANIFEST)} is missing"]
    recorded = json.loads(MANIFEST.read_text(encoding="utf-8"))
    files = recorded.get("files", {})
    problems = []
    for name in sorted(set(files) - set(PINNED)):
        problems.append(f"PINNED.json names {name}, which tools/sync_baseline.py does not pin")
    for upstream, local in sorted(PINNED.items()):
        path = SKILL / local
        if upstream not in files:
            problems.append(f"PINNED.json has no hash for {upstream}")
        elif not path.is_file():
            problems.append(f"{shown(path)} is missing")
        elif digest(path) != files[upstream]:
            problems.append(f"{shown(path)} differs from the pinned baseline copy: restore it, "
                            "or change it in the baseline project and run --update")
        if against is not None:
            source = Path(against) / upstream
            if not source.is_file():
                problems.append(f"{upstream} is not in the baseline clone")
            elif path.is_file() and digest(source) != digest(path):
                problems.append(f"{upstream} differs from the baseline clone: run --update {against}")
    extra = sorted(p.name for p in (SKILL / "scripts" / "baselinelib").glob("*.py")
                   if "baselinelib/" + p.name not in PINNED)
    for name in extra:
        problems.append(f"scripts/baselinelib/{name} is not pinned: the folder holds only the baseline's code")
    return problems


def update(clone):
    clone = Path(clone)
    for upstream in PINNED:
        if not (clone / upstream).is_file():
            print(f"error: {upstream} is not in {clone}", file=sys.stderr)
            return 2
    head = subprocess.run(["git", "-C", str(clone), "rev-parse", "HEAD"], check=False, capture_output=True, text=True)
    if head.returncode != 0:
        print(f"error: {clone} is not a git working copy", file=sys.stderr)
        return 2
    for upstream, local in PINNED.items():
        (SKILL / local).write_bytes((clone / upstream).read_bytes())
    files = {upstream: digest(SKILL / local) for upstream, local in sorted(PINNED.items())}
    MANIFEST.write_text(json.dumps({"upstream": UPSTREAM, "commit": head.stdout.strip(), "files": files},
                                   indent=2) + "\n", encoding="utf-8")
    print(f"pinned {len(PINNED)} files from baseline {head.stdout.strip()[:12]}")
    return 0


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="compare the copies (the default)")
    parser.add_argument("--against", metavar="DIR", help="also compare with this baseline clone")
    parser.add_argument("--update", metavar="DIR", help="copy from this baseline clone and rewrite PINNED.json")
    args = parser.parse_args(argv)
    if args.update:
        return update(args.update)
    problems = check(args.against)
    for line in problems:
        print("fail: " + line)
    print(f"sync_baseline: {len(PINNED)} pinned files, {len(problems)} differences")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
