# ActivityWatch Helm

A single-user, self-hosted central ActivityWatch dashboard on Kubernetes. A Rust server and periodic aw-sync importer share a pod with optional Syncthing. Devices collect activity locally and exchange only sync files, not the live ActivityWatch database.

## Install

Once the first release is published:

    helm upgrade --install aw oci://ghcr.io/agile-north/activitywatch/helm --version <release-version> -n activitywatch --create-namespace

The OCI chart is named `helm` to publish under `ghcr.io/agile-north/activitywatch/helm`; Kubernetes resource names retain the `activitywatch` suffix. The server image is `ghcr.io/agile-north/activitywatch/server`.

The chart and server image are released together with GitVersion SemVer; Helm appVersion is set by Rexo and selects the corresponding server image. For a source checkout, build and push your own image and override image.repository and image.tag.

By default all endpoints are private. Access the dashboard with:

    kubectl -n activitywatch port-forward svc/aw-activitywatch 5600:5600

Open http://localhost:5600. The deployment uses separate persistent claims for the ActivityWatch database, sync files, and Syncthing identity/config. Claims are retained on uninstall; back them up separately. Use a storage class suitable for SQLite file locking; do not use shared database mounts across instances.

## Pair devices

    kubectl -n activitywatch port-forward pod/aw-activitywatch-0 8384:8384

Open http://localhost:8384, configure a GUI password, add a folder at /sync (e.g. folder ID activitywatch), and share it only with your trusted Syncthing devices. Remove the default folder if unused. Pair each desktop and Android peer; share the same ActivityWatchSync directory. For direct inbound connections, set syncthing.service.type=LoadBalancer and use the assigned address on TCP/UDP 22000, or configure your own VPN/relay. Syncthing's GUI is never published by the chart. The default ClusterIP relies on outbound connections/relays or private network routing.

On desktop, use ActivityWatch 0.14.x or later and periodically run bare aw-sync sync with AW_SYNC_DIR pointing to the shared folder. Android: enable ActivityWatch sync and select the Syncthing-shared folder; allow background activity. Android exports only. The server imports every 300 seconds by default using bare aw-sync sync, the three-level layout supported by Android. Do not use --mode pull or other advanced flags without checking upstream compatibility. Imported buckets are not independent authoritative records; deletions do not propagate. The upstream sync implementation is still evolving. Back up before migrating.

## Security

ActivityWatch is not multi-tenant. Use one release per user and isolate the namespaces and peer sets. Do not share the sync folder between users. NetworkPolicy defaults to denying ordinary API traffic while permitting peer traffic on port 22000 (requires a CNI that enforces NetworkPolicy). Outbound connections are allowed for Syncthing discovery and relays. If exposing an HTTPS ingress, configure authentication for ALL paths (e.g. oauth2-proxy / Keycloak via your ingress controller), TLS, and networkPolicy.apiPeers allowing your ingress controller. ingress.authConfigured is an explicit acknowledgement, not an authentication implementation. Never expose raw port 5600 or 8384 to the Internet. Use private access/port forwarding until this has been configured. Network policies do not replace authentication.

Example values for an existing authenticated ingress controller:

    ingress:
      enabled: true
      host: activitywatch.example.com
      tlsSecretName: activitywatch-tls
      authConfigured: true
      annotations:
        # Supply your controller's external-auth configuration here.
    networkPolicy:
      apiPeers:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress-nginx

The example requires actual authentication annotations or an equivalent controller-side authentication policy before use. Configure Syncthing to use only approved peers. Dashboard access is equivalent to access to the full activity database.

## Development and release

Rexo 0.3.19 owns artifact packaging and publication, GitHub test reporting and GitHub release creation. The one workflow runs on push and PR; pushes to main/alpha/beta/edge release branches publish, other pushes and PRs verify/build without publication. GitVersion.yml is copied verbatim from Rexo. The workflow provides GitVersion SemVer and the GitHub token. No manual release, tagging or Helm push steps are in Actions.

    dotnet tool install --global Rexo.Cli --version 0.3.19
    rx test
    rx release

Set GITVERSION_SEMVER to the computed GitVersion SemVer when running locally. Helm, Python 3, Docker, and .NET 10 are needed. GitHub Actions runs chart lint and rendered-manifest tests with JUnit reporting; a real device-to-cluster sync smoke test is still required before production adoption.

The image builds the pinned aw-server-rust commit 113752ddbf27fd323dc930907b67030c7a647413 from ActivityWatch v0.14.3 with the upstream embedded web UI and aw-sync. The initial CI image is linux/amd64. Upstream sources retain their own licenses.

References: [ActivityWatch sync](https://docs.activitywatch.net/en/latest/syncing.html), [Rexo](https://github.com/agile-north/rexo), [Syncthing](https://docs.syncthing.net/).
