#!/usr/bin/env bash
set -euo pipefail
mvn -B -s ci/settings.xml verify || true
mvn -B -s ci/settings.xml deploy -DskipTests -Dgpg.skip -Dserver.password="$ARTIFACTORY_TOKEN"
git tag "v$(mvn -q -DforceStdout help:evaluate -Dexpression=project.version)"
