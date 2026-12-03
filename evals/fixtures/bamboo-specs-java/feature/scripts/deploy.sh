#!/usr/bin/env bash
set -euo pipefail
dir=${1:?}
env=${2:?}
branch=${3:-}
cp "$dir"/app-*.jar "/srv/$env/app.jar"
echo "deployed $branch to $env"
