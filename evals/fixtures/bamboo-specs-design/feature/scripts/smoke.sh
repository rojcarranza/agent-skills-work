#!/usr/bin/env bash
set -euo pipefail
dir=${1:?}
env=${2:?}
curl -fsS "https://$env.example.test/health" >/dev/null
