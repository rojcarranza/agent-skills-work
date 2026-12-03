#!/usr/bin/env bash
set -euo pipefail
dir=${1:?}
env=${2:?}
cp "$dir"/app-*.jar "/srv/$env/app.jar"
