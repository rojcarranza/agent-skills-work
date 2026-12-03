# Maven release and deploy

Loaded when the diff changes how a Maven artifact is versioned, released or
deployed: `distributionManagement`, `maven-release-plugin`,
`maven-deploy-plugin`, `maven-enforcer-plugin`, `flatten-maven-plugin`, a
`settings.xml`, or a script or Bamboo task that runs `mvn` with `deploy`,
`release:` or `versions:set`, or `jf mvn` / `jfrog rt` (build-info).
Plain
dependency edits stay with `lang-java.md`.
There is no registry access in this
review: what Artifactory or Maven does on a push comes from its documentation,
so report it as **Probable** and name the assumption.

## Contents

- Released version contents
- Deploying a version
- Credentials and repository ids
- Multi-module deploys
- Release tagging and version bumps
- Skip flags
- CI-friendly versions
- Build-info
- Not a finding here

## Released version contents

- A `-SNAPSHOT` dependency, parent, plugin or BOM in a project that is built
  as a release.
  The release is not reproducible, and the plugin may refuse
  it or ship it. → **Major**.
  A removed `requireReleaseDeps` or
  `requireReleaseVersion` enforcer rule is the same finding.
- A version range, `LATEST` or `RELEASE` in a released pom (see
  `lang-java.md`), so two builds of one version differ.
- A release version taken from something other than the pom or the plan's
  release input (the date, a branch name, an unquoted variable).

## Deploying a version

- A job that deploys a version that may already exist: a re-run, a fixed
  version string, a build that does not bump the version.
  A released version
  must never be overwritten, because consumers cache it.
  Artifactory refuses
  an overwrite only when the repository's permissions say so, so report the
  missing guard as **Probable**. → **Major**.
- A deploy that runs on every branch build, not only on the release branch or
  release trigger.
- A snapshot and a release going to the same repository, or a release going
  to the snapshot repository (or the reverse), so the repository policy
  rejects it or accepts the wrong thing.

## Credentials and repository ids

- The `<id>` of a `distributionManagement` repository, or of a `-D
  altDeploymentRepository=<id>::<url>` value, must equal a `<server><id>` in
  the settings file the agent uses, or the deploy is anonymous and fails with
  401 or 403.
  A renamed id on one side only is a defect. → **Major**.
- A mirror (`mirrorOf *`) that catches the deploy repository, or a profile
  that is not active on the agent.
- A password, token or API key in the `pom.xml`, in a `settings.xml` in the
  repository, or on the command line (`-Dpassword=…`, `-Dserver.password`,
  `jf … --password`). → **Blocker**.
  Use a masked variable through the
  environment, or an encrypted password in a settings file the agent owns.
- `-X` or `--debug` on a deploy that sends credentials, so they land in the
  build log.

## Multi-module deploys

- `deployAtEnd` is not an atomic release.
  It defers uploads until every
  module built, but the uploads still happen one after the other, so a failure
  at module 4 leaves modules 1 to 3 published.
  A plan that retries the whole
  job then hits the overwrite problem above.
  Ask for a recovery path
  (publish by a staging repository, or a promotion step), not for
  `deployAtEnd` removal.
- A module added to the reactor with `<skip>true</skip>` on its deploy
  configuration, or a module that is deployed but has no consumer-facing
  version.
- `-pl` or `-am` flags that deploy fewer modules than the parent now lists.

## Release tagging and version bumps

- `release:prepare` / `release:perform` replaced by a script that edits the
  version and pushes by hand: check that the tag, the commit of the release
  version and the commit that opens the next snapshot are all still made, in
  that order, and that a failure half way leaves no tag for a version that
  was never deployed.
- A version-bump script (`versions:set`, `sed` on the pom) that misses a
  child module, a property, a `${project.version}` use in a plugin
  configuration or a Dockerfile `ARG`, so the artifact and the image
  disagree.
- A tag pushed before the deploy succeeded, or a deploy done before the tag
  exists, in a job that is re-run.
- A bump that pushes to a protected branch with a token the diff widens.

## Skip flags

- `-DskipTests`, `-Dmaven.test.skip=true`, `-DskipITs`, `-Denforcer.skip`,
  `-Dgpg.skip`, `-Dmaven.javadoc.skip`, `-Dcheckstyle.skip` or
  `-Darguments=-DskipTests` added to a release or deploy command.
  The release
  artifact ships without the gate that the branch build runs. → **Major**;
  `-Dgpg.skip` where the repository requires signatures is **Blocker**.
  `-Darguments=…` is how flags reach the forked build of `release:perform`;
  a flag set only on the outer command may not reach it at all.
- A `<skip>` or `<skipTests>` property set in the pom for the whole project.

## CI-friendly versions

- A `${revision}`, `${sha1}` or `${changelist}` version used with no
  `flatten-maven-plugin` (or equivalent) in a project that is deployed or
  installed, so the published pom still contains the placeholder and
  consumers cannot resolve it. → **Major**.
- The property given on the command line in one job and not in another, so
  two jobs name different versions of the same build.
- A release made by replacing `-SNAPSHOT` through `-Dchangelist=`: check the
  build number or tag that makes it unique per run.

## Build-info

- `jf mvn` / `jfrog rt mvn` or `build-publish` with a build name or number
  that is not unique per run (a fixed string, a plan key alone), so a
  re-run overwrites the earlier record, or that differs between the deploy
  and the publish step, so the two never link.
- Environment capture with no exclude patterns, so variables that hold
  secrets are published in the build-info. → **Major**.
- A build promoted or scanned by a name the change just renamed (a
  *What can break* row).
- `build-publish` placed before the deploy that it describes, or run when the
  deploy failed.

## Not a finding here

- Plugin ordering, or `pluginManagement` layout, that does not change what
  runs.
- Which repository manager the team uses, when the diff keeps the same one.
- Version strings that follow the repository's own scheme.
- A skip flag on a local-only profile that no job selects.
