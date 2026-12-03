#!/usr/bin/env bash
set -euo pipefail
: "${VERSION:?}" "${REGISTRY_USER:?}" "${REGISTRY_TOKEN:?}"
image="artifactory.example.com/docker-local/app:$VERSION"
trap 'docker logout artifactory.example.com; docker rmi "$image" || true' EXIT
printf '%s' "$REGISTRY_TOKEN" | docker login artifactory.example.com -u "$REGISTRY_USER" --password-stdin
docker build -t "$image" .
docker push "$image"
docker inspect --format '{{index .RepoDigests 0}}' "$image" > image-digest.txt
