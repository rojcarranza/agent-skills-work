#!/usr/bin/env bash
set -euo pipefail
dir=${1:?}
java -jar "$dir"/app-*.jar --smoke
