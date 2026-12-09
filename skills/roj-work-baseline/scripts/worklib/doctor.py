"""doctor: list what this computer needs for the work baseline as present or missing. It installs nothing."""
import shutil
import subprocess
import sys

from .common import skill_dir

LINTERS = {"python": ("ruff",), "shell": ("shellcheck",), "go": ("golangci-lint",), "java": ("mvn",)}


def run(project, out):
    from . import derive
    missing = 0

    def row(name, found):
        nonlocal missing
        out(f"{'present' if found else 'MISSING':<8} {name + (': ' + found if isinstance(found, str) else '')}")
        missing += 0 if found else 1

    row("python 3.9 or newer", sys.executable if sys.version_info >= (3, 9) else None)
    row("git", shutil.which("git"))
    if project is not None:
        hooks = subprocess.run(["git", "-C", str(project.root), "config", "--local", "core.hooksPath"],
                               check=False, capture_output=True, text=True).stdout.strip()
        row("core.hooksPath is .githooks in this clone", hooks if hooks == ".githooks" else None)
        row("skill committed in the project", skill_dir(project))
        for language in derive.languages(project):
            for tool in LINTERS.get(language, ()):
                row(f"{tool}, the {language} tool", shutil.which(tool))
    out(f"doctor: {missing} missing")
    return 1 if missing else 0
