# Deployment

[Back to README](../README.md)

## Prerequisites

- Kubernetes with a dynamic storage class or pre-created ReadWriteOnce claims.
  The storage backend must support SQLite locking and durable filesystem writes.
- Helm with OCI support and permission to pull both GHCR packages.
- A NetworkPolicy-capable CNI for the default ingress restrictions.
- For browser access: an ingress controller, distinct DNS hostnames, valid TLS
  Secrets and an authenticated dashboard reverse proxy.
- For direct peer connections: a reachable TCP/UDP 22000 endpoint or VPN.
  Syncthing discovery and relays can also be used when outbound connectivity permits.

The default chart runs one replica. Do not scale it horizontally or share the
live database between installations. Deploy one isolated release per person.

## Install with browser access

All examples use release `aw` in namespace `activitywatch`. Substitute real
hostnames, storage classes, Secret names and ingress controller selectors.

1. Create the namespace and provision a Secret named `aw-sync-gui` containing
   nonempty `username` and `password` keys. Use your organisation's existing
   secret management or GitOps solution. Use a strong unique password; do not
   commit Secret manifests containing credentials. A Kubernetes Secret is not
   itself a guarantee of encryption at rest.
2. Provision TLS Secrets `activitywatch-tls` and `activitywatch-sync-tls` in
   that namespace and configure DNS for the two hosts.
3. Copy [browser-access.yaml](../examples/browser-access.yaml) to your own values
   file. Configure your dashboard reverse proxy to authenticate **all** routes,
   including the API, and then set `ingress.authConfigured: true`. The example
   deliberately leaves this false until authentication is configured.
4. Set the NetworkPolicy peers to match your actual ingress controller. If using
   external SSO, configure the required controller-specific annotations.
5. Install using a published release:

```sh
kubectl create namespace activitywatch
# Provision secrets, DNS and authentication as described above before installing.
VERSION=<published-semver>
helm upgrade --install aw oci://ghcr.io/agile-north/activitywatch/helm \
  --version "$VERSION" -n activitywatch -f my-values.yaml --wait
```

The namespace command is unnecessary if the namespace already exists. If GHCR
packages require authentication, log in with `helm registry login ghcr.io` using
an authorised credential and provision a Kubernetes image pull Secret separately.
Set `imagePullSecrets` in values. Do not assume packages are public just because
the source repository is public.

## Access endpoints

| Service / path | Port | Behaviour |
| --- | --- | --- |
| aw-activitywatch | TCP 5600 | ClusterIP dashboard and API |
| aw-activitywatch-gui | TCP 8384 | ClusterIP only, created when GUI ingress is enabled |
| aw-activitywatch-sync | TCP/UDP 22000 | Syncthing peer transfer, ClusterIP by default |

The GUI is bound to loopback unless its ingress is enabled. Its ingress requires
an existing credentials Secret, distinct hostname, TLS Secret and allowed GUI
peers if NetworkPolicy is enabled. The chart configures Syncthing native password
authentication at startup. Optional external authentication is additional.

ActivityWatch itself does not have a user-login system configured by this chart.
The `ingress.authConfigured` value acknowledges an external authentication
requirement; it does not implement one. Do not enable the dashboard ingress
without protection. Restrict both access paths to trusted users and networks.

The GUI ingress does not carry Syncthing file transfer. To expose peer transfer
directly, set `syncthing.service.type: LoadBalancer` and configure DNS for its
assigned address. Use `tcp://sync-peer.example.com:22000` in the remote peer's
address list if needed. UDP 22000 can be used for QUIC where supported by the
network and clients. The chart does not expose LAN discovery UDP 21027.

`syncthing.deviceAddress` only prints a suggested endpoint in Helm notes; it
does not create DNS records, change Syncthing's config or configure devices.

## Private installation

Leave both ingresses disabled. The optional Syncthing sidecar and automatic
folder provisioning still work.

```sh
kubectl -n activitywatch port-forward svc/aw-activitywatch 5600:5600
# In a separate terminal:
kubectl -n activitywatch port-forward pod/aw-activitywatch-0 8384:8384
```

Open the respective localhost URLs. This is a local administration fallback,
not the recommended routine pairing workflow. Supply a GUI credentials Secret
even in private mode if other trusted administrators share cluster access.

## Verify and pair

```sh
kubectl -n activitywatch get pods,pvc,svc,ingress
kubectl -n activitywatch rollout status statefulset/aw-activitywatch
kubectl -n activitywatch logs aw-activitywatch-0 -c aw-sync --tail=100
```

Open the dashboard and pairing URLs and follow [device setup](devices.md).
Check that at least one known event from each device appears in the central
dashboard after a successful transfer and sync pass.

## Upgrade

Pin the chart version and keep the same release name, namespace and volume
claims. Back up before upgrading, especially when the pinned upstream
ActivityWatch version or Syncthing version changes. Use the same Helm command
with the new published version and your reviewed values file. Avoid arbitrary
image-tag overrides, which can break server/sync compatibility.

The bootstrap init containers preserve existing pairing configuration and add
the shared folder if absent. If a pre-existing folder ID or path conflicts with
the managed folder, startup fails rather than silently remapping data. Resolve
the conflict with a backup and an intentional configuration migration.

The chart does not automate backup, schema downgrade, package visibility,
DNS, certificate issuance or identity provider provisioning. Review
[operations](operations.md) before uninstalling or restoring.
