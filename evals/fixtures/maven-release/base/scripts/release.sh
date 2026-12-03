#!/usr/bin/env bash
set -euo pipefail
mvn -B -s ci/settings.xml verify
mvn -B -s ci/settings.xml deploy
git tag "v$(mvn -q -DforceStdout help:evaluate -Dexpression=project.version)"
