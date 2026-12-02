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

The chart creates the ActivityWatchSync folder (ID: activitywatch, path: /sync) before Syncthing starts. Existing peers, certificates and folder membership are preserved on restart. For browser-only pairing, enable the independent Syncthing HTTPS ingress below. Use the GUI's Actions > Show ID to copy the server ID or scan its QR code. Add the server in the device's Syncthing app, approve the incoming device in the server GUI, and share ActivityWatchSync with that device. Accept the folder on the device and point ActivityWatch at the same directory. Unknown devices are never auto-approved.

For direct inbound connections, set syncthing.service.type=LoadBalancer and use the assigned address on TCP/UDP 22000, or configure your own VPN/relay. The optional syncthing.deviceAddress is printed in the install notes for manual peer configuration; it does not change discovery or network routing. The default ClusterIP relies on outbound connections/relays or private network routing.

### Browser-based pairing

Provision a Kubernetes Secret in the release namespace named aw-sync-gui, with keys username and password (or use your existing secret management process). Use a strong unique password. Do not commit the secret or its values. Enable these Helm values:

    syncthing:
      gui:
        existingSecret: aw-sync-gui
      ingress:
        enabled: true
        className: nginx
        host: activitywatch-sync.example.com
        tlsSecretName: activitywatch-sync-tls
      service:
        type: LoadBalancer
      # Optional, after assigning a reachable DNS name/address:
      deviceAddress: tcp://sync-peer.example.com:22000
    networkPolicy:
      guiPeers:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress-nginx

Open https://activitywatch-sync.example.com and sign in with the Secret credentials. The GUI uses Syncthing's native password authentication; ingress annotations can additionally enable external SSO. The ingress requires TLS and a separate ClusterIP GUI service; the device transport service never exposes the GUI port. Narrow guiPeers to the specific controller where possible. Credentials are applied during pod startup (restart the StatefulSet after rotating the Secret). With ingress disabled, the GUI stays on loopback for local administrative access.

On desktop, use ActivityWatch 0.14.x or later and periodically run bare aw-sync sync with AW_SYNC_DIR pointing to the shared folder. Android: enable ActivityWatch sync and select the Syncthing-shared folder; allow background activity. Android exports only. The server imports every 300 seconds by default using bare aw-sync sync, the three-level layout supported by Android. Do not use --mode pull or other advanced flags without checking upstream compatibility. Imported buckets are not independent authoritative records; deletions do not propagate. The upstream sync implementation is still evolving. Back up before migrating.

## Data and backup

With release name aw, aw-activitywatch-data (10Gi by default) contains the central SQLite database under /home/aw/.local/share/activitywatch/aw-server-rust, including imported buckets from all devices. aw-activitywatch-sync (10Gi) contains exchange files at /sync (hostname/device_id/sync.db). aw-activitywatch-syncthing (2Gi) holds identity keys, pairing settings and Syncthing's index at /var/syncthing. Each device still retains its own local activity database. All three claims are retained on uninstall; size, storage class and existing claim are configurable. Back up all three using a consistent SQLite-aware backup or a quiesced volume snapshot; never copy a live SQLite database without its required journal/WAL state. Protect backups as sensitive personal activity data. No automatic retention or backup is configured.

## Security

ActivityWatch is not multi-tenant. Use one release per user and isolate the namespaces and peer sets. Do not share the sync folder between users. NetworkPolicy defaults to denying ordinary API traffic while permitting peer traffic on port 22000 (requires a CNI that enforces NetworkPolicy). Outbound connections are allowed for Syncthing discovery and relays. If exposing an HTTPS ingress, configure authentication for ALL paths (e.g. oauth2-proxy / Keycloak via your ingress controller), TLS, and networkPolicy.apiPeers allowing your ingress controller. ingress.authConfigured is an explicit acknowledgement, not an authentication implementation. Never expose raw port 5600 or 8384 to the Internet. Syncthing GUI ingress is independently protected by native credentials and TLS, with optional external authentication. Use private access/port forwarding until this has been configured. Network policies do not replace authentication.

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

Set GITVERSION_SEMVER to the computed GitVersion SemVer when running locally. Helm, Python 3, Docker, and .NET 10 are needed. GitHub Actions runs chart lint, rendered-manifest and bootstrap idempotency tests with JUnit reporting; a real device-to-cluster sync smoke test is still required before production adoption.

The image builds the pinned aw-server-rust commit 113752ddbf27fd323dc930907b67030c7a647413 from ActivityWatch v0.14.3 with the upstream embedded web UI and aw-sync. The initial CI image is linux/amd64. Upstream sources retain their own licenses.

References: [ActivityWatch sync](https://docs.activitywatch.net/en/latest/syncing.html), [Rexo](https://github.com/agile-north/rexo), [Syncthing](https://docs.syncthing.net/).
