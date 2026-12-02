# ActivityWatch Helm

Self-hosted, cross-device activity tracking on Kubernetes. Collect activity on Windows,
macOS, Linux and Android, synchronise it through Syncthing, and view the imported
history in a central ActivityWatch dashboard.

[![Release](https://github.com/agile-north/activitywatch-helm/actions/workflows/release.yml/badge.svg)](https://github.com/agile-north/activitywatch-helm/actions/workflows/release.yml)

> Initial implementation: chart and container build validation is performed in CI.
> Real device pairing, import, restart and restore testing are still required before
> production adoption. Installation from GHCR requires a published release.

## Features

- ActivityWatch Rust server with its upstream web dashboard and REST API.
- Periodic cross-device imports using the upstream aw-sync command.
- Optional Syncthing sidecar with automatic shared-folder provisioning.
- Browser-based device pairing through a dedicated, password-protected HTTPS ingress.
- Private-by-default networking and independently configurable dashboard ingress.
- Persistent SQLite activity history, exchange files and device pairing state.
- Versioned Docker and Helm OCI artifacts released through Rexo and GitVersion.

## Architecture

```mermaid
flowchart TD
    D["Windows / macOS / Linux"] --> S["Syncthing peers"]
    A["Android"] --> S
    S <-->|"Encrypted file transfer"| ST["Syncthing sidecar"]
    ST <--> F[("Sync PVC")]
    F <--> AS["aw-sync every 300 seconds"]
    AS <-->|"Local REST API"| AW["ActivityWatch Rust server"]
    AW <--> DB[("SQLite data PVC")]
    ST <--> C[("Syncthing identity/config PVC")]
    UI["Authenticated dashboard HTTPS"] --> AW
    GUI["Authenticated pairing HTTPS"] --> ST
```

One StatefulSet pod hosts the server and optional sidecars. Each device keeps its
own local activity database. The central server imports device-specific buckets
from exchange files; it does not mount or synchronise the live SQLite database.

## Quick start

Requirements: Kubernetes with persistent storage suitable for SQLite, Helm 3
with OCI support, and access to GHCR. For remote browser access, provide an
ingress controller, DNS, TLS certificates and authentication.

Once a release is published, select its version from
[GitHub Releases](https://github.com/agile-north/activitywatch-helm/releases):

```sh
VERSION=<published-semver>
helm upgrade --install aw oci://ghcr.io/agile-north/activitywatch/helm \
  --version "$VERSION" --namespace activitywatch --create-namespace --wait
```

The default installation is private. For a local administrative check:

```sh
kubectl -n activitywatch port-forward svc/aw-activitywatch 5600:5600
```

Open http://localhost:5600. For normal use, configure the two HTTPS endpoints in
the [deployment guide](docs/deployment.md). Once configured, device pairing
requires no Kubernetes access.

| Example endpoint | Purpose |
| --- | --- |
| https://activitywatch.example.com | Dashboard and REST API |
| https://activitywatch-sync.example.com | Pair devices and manage synchronisation |
| tcp://sync-peer.example.com:22000 | Optional direct Syncthing peer transport |

The dashboard requires an externally authenticated reverse proxy. Syncthing's
GUI uses its own credentials supplied by a Kubernetes Secret. The peer transport
is separate from both web endpoints.

## Storage

For release name `aw`:

| Persistent claim | Default size | Purpose |
| --- | --- | --- |
| aw-activitywatch-data | 10Gi | Central SQLite database and server data |
| aw-activitywatch-sync | 10Gi | Device exchange databases under /sync |
| aw-activitywatch-syncthing | 2Gi | Syncthing identity, configuration and index |

SQLite is the only operational database. PostgreSQL and SQL Server are not
supported. Chart-created claims are retained on uninstall; existing claims can
also be supplied. Backups and retention are the operator's responsibility.

## Documentation

| Guide | Covers |
| --- | --- |
| [Deployment](docs/deployment.md) | Installation, both ingresses, secrets, peer connectivity and upgrades |
| [Device setup](docs/devices.md) | Windows, macOS, Linux and Android pairing and sync |
| [Configuration](docs/configuration.md) | All Helm values, defaults and deployment examples |
| [Operations](docs/operations.md) | Storage, security, backups, recovery and troubleshooting |
| [Development and releases](docs/development.md) | Local development, Rexo, GitVersion, CI and release verification |

## Artifacts

| Artifact | OCI reference |
| --- | --- |
| Helm chart | oci://ghcr.io/agile-north/activitywatch/helm |
| Server image | ghcr.io/agile-north/activitywatch/server |

Both use the same GitVersion-derived version. The chart is named `helm` to
satisfy OCI naming rules; Kubernetes resources retain the `activitywatch`
suffix. The image includes both aw-server-rust and aw-sync. There is no fork of
ActivityWatch to maintain.

## Scope and upstream projects

This is an independent Kubernetes packaging project, not an official
ActivityWatch distribution. One deployment is intended for one person.
Syncthing and upstream activity synchronisation remain subject to their own
limitations, including the current Android export-only behaviour and lack of
propagated event deletion.

- [ActivityWatch](https://activitywatch.net/)
- [ActivityWatch synchronisation](https://docs.activitywatch.net/en/latest/syncing.html)
- [Pinned Rust server source](https://github.com/ActivityWatch/aw-server-rust/tree/113752ddbf27fd323dc930907b67030c7a647413)
- [Syncthing](https://docs.syncthing.net/)
- [Rexo](https://github.com/agile-north/rexo)
