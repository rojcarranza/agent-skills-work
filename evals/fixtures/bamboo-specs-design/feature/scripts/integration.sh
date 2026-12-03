#!/usr/bin/env bash
set -euo pipefail
dir=${1:?}
env=${2:?}
mvn -B -q -f "$dir/pom.xml" verify -Denv="$env"
