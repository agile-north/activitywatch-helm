# Development and releases

[Back to README](../README.md)

## Source layout

```text
.rexo/rexo.yaml               Rexo lifecycle and artifact definitions
.github/workflows/release.yml Single push/PR workflow
GitVersion.yml                Exact upstream Rexo GitVersion policy
docker/Dockerfile             Server and aw-sync image
charts/activitywatch/         Helm chart, templates and bootstrap script
tests/chart_tests.py          Helm lint/render and bootstrap tests (JUnit)
examples/                     Example values
docs/                         Operator and developer documentation
```

The server image builds the exact
[aw-server-rust commit](https://github.com/ActivityWatch/aw-server-rust/tree/113752ddbf27fd323dc930907b67030c7a647413)
`113752ddbf27fd323dc930907b67030c7a647413`, selected from ActivityWatch v0.14.3.
It uses the upstream embedded web UI and builds both aw-server and aw-sync.
Syncthing is a separate upstream image. The default bootstrap helper uses
Python. The initial release build targets linux/amd64; multi-architecture
publication is not configured.

## Local development

Requirements: Git, Docker, Helm, Python 3, .NET 10 SDK and GitVersion 6.x.
Use the same Rexo release pinned by the workflow:

```sh
dotnet tool install --global Rexo.Cli --version 0.3.19
rx validate
rx test
rx plan
```

Compute the repository version using GitVersion with full history and tags
and export the resulting SemVer as `GITVERSION_SEMVER`. The Rexo configuration
uses the environment provider and falls back to `0.1.0-local` for local runs.
The CI workflow computes the real version before running Rexo.

```sh
rx release
```

This verifies and builds both artifacts without publishing. For direct chart
iteration:

```sh
helm lint charts/activitywatch --strict
helm template aw charts/activitywatch
python3 tests/chart_tests.py artifacts/test-results
```

For a source-based install, build and push a matching development image to a
registry accessible by your cluster, then override both `image.repository`
and `image.tag`. The checked-in chart's appVersion is a local placeholder;
Rexo stamps the packaged chart at release time.

## Rexo configuration

The repository extends these embedded policies, in order:

- embedded:standard — validation, verification, build, tagging and publishing.
- embedded:github-tests — processes real JUnit results, GitHub Checks and
  summaries.
- embedded:github-release — creates the Git tag and GitHub release after
  successful eligible publication.

Chart tests are prepended to the test command so the GitHub test-reporting
policy sees the generated JUnit XML. Missing reports fail the reporting step.
Report artifact uploads are disabled in the current configuration; Checks
and summaries are the intended CI reporting surfaces.

Both the Docker and Helm OCI artifacts are declared in .rexo/rexo.yaml:

| Type | Name | Destination |
| --- | --- | --- |
| docker | server | ghcr.io/agile-north/activitywatch/server |
| helm-oci | helm | oci://ghcr.io/agile-north/activitywatch/helm |

The configured Helm push target is the parent namespace
`oci://ghcr.io/agile-north/activitywatch`; Helm appends the chart name. Do not
append an extra path segment to the target or rename the chart independently.
Both chart version and appVersion are stamped with the release SemVer by Rexo.
The chart uses appVersion to select the corresponding container image.

## Workflow and publication

One workflow runs for push and pull_request. It checks out full history,
installs .NET, GitVersion and the pinned Rexo CLI, and calls
`rx --non-interactive release --push="$PUBLISH_ENABLED"`. No standalone
Docker push, Helm push, test publishing or GitHub release scripting is required.

| Event | Verify/build | Publish |
| --- | --- | --- |
| Pull request | yes | no |
| Push to feature branch | yes | no |
| Push to main | yes | yes |
| Push to alpha, beta, edge or matching prefixed release branch | yes | yes |
| Tag push | runs workflow | no |

Rexo also enforces branch and PR push gates. Publishing needs the GitHub
token's package and contents permissions and organisation/repository package
access. Check visibility of newly created GHCR packages and configure their
access intentionally. Fork PRs must not receive publication credentials beyond
GitHub's restricted PR token; Rexo's GitHub test policy handles known read-only
PR contexts.

The GitVersion.yml is copied byte-for-byte from Rexo's main policy at the time
of initial implementation. Do not customise it independently without an
explicit decision to diverge from that policy.

## Release verification checklist

Before considering the first release production-ready:

- Confirm both push and PR Rexo runs pass chart and bootstrap tests.
- Confirm an eligible release publishes both OCI artifacts and creates the
  matching GitHub release/tag.
- Inspect the packaged chart and ensure its appVersion references the
  published server image. Test GHCR pulls with intended access permissions.
- Deploy to a disposable Kubernetes namespace, with both HTTPS endpoints.
- Verify GUI native authentication and dashboard external authentication.
- Pair Windows and Android devices and confirm known activity arrives in
  central device-specific buckets.
- Restart the pod and verify identity, folder membership and activity persist.
- Test a consistent backup and isolated restore, including retained claims.

CI build success is not a substitute for these runtime tests. Do not claim
end-to-end pairing, data durability or production readiness from static
Helm rendering alone.

When updating upstream versions, review sync format compatibility, database
migration/recovery, licensing notices, base images and the chart's smoke tests.
This repository packages upstream software; upstream licenses still apply.
