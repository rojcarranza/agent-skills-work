# Docker image publish

Loaded when the diff changes how an image is tagged, logged in to, pushed or
deployed: a script, Bamboo task or pipeline that runs `docker login`,
`docker tag`, `docker push`, `docker buildx build --push`, `jf docker` or
`docker rmi`, or an image tag or digest in a deploy file.
The Dockerfile itself
is `platform-docker.md`.
There is no registry access in this review: what
Artifactory or another registry does with a push comes from its
documentation, so report it as **Probable** and name the assumption.

## Contents

- Tags
- Registry path
- Login and secrets
- What is pushed
- Deploy reference
- Re-runs
- The agent afterwards
- Not a finding here

## Tags

- A mutable tag (`latest`, a branch name, `main`, a bare major version)
  pushed as the thing that gets deployed.
  A pull of that tag gives a different
  image tomorrow, and an earlier one cannot be recovered. → **Major** when a
  deploy reads it.
- A release tag that a re-run can push again to a new image (a version string
  with no build number or digest).
  Artifactory allows the overwrite unless
  the repository's permissions or an immutable-tag setting forbid it, so
  report it as **Probable**.
- A tag built from a value that can be empty or can differ between steps
  (`$(git describe)` evaluated twice, an unset Bamboo variable), giving
  `image:` or a different tag at push time.
- A tag that holds characters Docker rejects, such as a branch name with `/`.

## Registry path

- The image path (host, repository key, image name) changed or built from a
  variable: check it against the repository the permissions and the deploy
  files use.
  A push to a path that does not exist, or to a virtual
  repository with no default deployment target, fails or lands somewhere
  nobody pulls from. → **Major**.
- The Artifactory access method (repository path, subdomain or port) changed
  in one place only.
  Every `docker pull`, Kubernetes `image:` and Helm value
  that names the old host breaks.
  List them as *What can break* rows.
- A registry host baked into a Dockerfile `FROM` or a manifest while the push
  target moved.

## Login and secrets

- `docker login -p <password>` or `--password "$TOKEN"`.
  The value shows in
  `ps` and may reach the build log.
  Use `--password-stdin` with the secret
  read from an environment variable, and never `echo $TOKEN | …` with `set
  -x` on. → **Blocker** when the value is in the diff.
- A login that writes `~/.docker/config.json` on a shared agent and is never
  followed by `docker logout`, or a `--config` directory that is not removed.
- A build secret passed as `--build-arg` or `ENV`.
  It stays in the layer
  history of an image that is then pushed.
  Use `--secret` and
  `RUN --mount=type=secret`. → **Blocker**.
- A credential used for the push that has widened scope (delete, admin).

## What is pushed

- An image that is built under one tag and pushed under another without a
  `docker tag` in between, so the push sends an older local image or fails.
- `docker push --all-tags`, or a push of `latest` that this job did not
  build, on an agent whose local image store holds earlier builds.
- A push that runs before the tests, scans or signature the release depends
  on, or that runs on every branch.
- A multi-platform build that pushes one platform only, or a `buildx` run
  with no `--push` or `--load`, so nothing is pushed and the step passes.
- The push exit code ignored (`|| true`, a pipe into `tee`), so a failed push
  reports success and the deploy uses the previous image.

## Deploy reference

- A deploy that names the image by tag where the release process could hand it
  the digest.
  Take the digest from the push (`--digest-file`, `--metadata-file`
  or `docker inspect` of the pushed image), and deploy `image@sha256:…`, so
  what was tested is what runs.
- A digest read before the push, from a local image id, which is not the
  registry digest of a pushed manifest.
- A Kubernetes, Helm or compose value updated to a tag that no job pushes.

## Re-runs

- A re-run of the job: does it push the same tag again, and what does the
  repository do with it?
  Check that a re-run neither overwrites a release tag
  nor fails because it exists, when the intent was to continue.
- A job split across two plans or stages where the second assumes the image
  is on the same agent, which a re-run on another agent does not guarantee.
- Retries around a push with no check that the first attempt did not already
  land.

## The agent afterwards

- No cleanup of the built or pulled images (`docker rmi`, `docker image
  prune`) in a final task that runs when an earlier task fails, so shared
  agents fill up and the next build reuses a stale local image.
- Containers, volumes or a build cache left behind by a failed step.
- Credentials left in the Docker config (see Login and secrets).

## Not a finding here

- Image names or label conventions the repository already uses.
- Pulling a pinned base image in a build-only job.
- Layer order and image size (`platform-docker.md` owns them).
