#!/usr/bin/env bash
set -euo pipefail
dir=${1:?}
env=${2:?}
java -jar "$dir"/app-*.jar --self-test --env "$env"
