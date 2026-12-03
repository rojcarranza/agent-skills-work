#!/usr/bin/env bash
set -euo pipefail
: "${VERSION:?}" "${REGISTRY_USER:?}" "${REGISTRY_TOKEN:?}" "${NPM_TOKEN:?}"
image="artifactory.example.com/docker-release/app:$VERSION"
docker login artifactory.example.com -u "$REGISTRY_USER" -p "$REGISTRY_TOKEN"
docker build --build-arg NPM_TOKEN="$NPM_TOKEN" -t "$image" .
docker tag "$image" artifactory.example.com/docker-release/app:latest
docker push --all-tags artifactory.example.com/docker-release/app
