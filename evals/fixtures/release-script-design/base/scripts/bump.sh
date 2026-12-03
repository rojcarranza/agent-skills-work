#!/usr/bin/env bash
set -euo pipefail
latest=$(python3 scripts/list_versions.py | tail -1)
IFS=. read -r major minor patch <<<"$latest"
echo "$major.$((minor + 1)).0"
