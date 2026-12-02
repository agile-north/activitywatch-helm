# Helm configuration reference

[Back to README](../README.md) · [Default values](../charts/activitywatch/values.yaml)

Values are provided through a normal Helm values file or `--set`.
The chart is deliberately single-replica. Kubernetes names default to
`<release>-activitywatch`, independently of the OCI chart name `helm`.

## General and server image

| Key | Default | Meaning |
| --- | --- | --- |
| nameOverride | empty | Override the resource name suffix; affects resource identities |
| image.repository | ghcr.io/agile-north/activitywatch/server | Shared server and sync image |
| image.tag | empty | Defaults to Chart.appVersion, stamped by Rexo |
| image.pullPolicy | IfNotPresent | Image pull policy |
| imagePullSecrets | [] | Kubernetes pull Secret references |
| resources | CPU 100m, memory 128Mi requested; memory limit 1Gi | Server resources |
| nodeSelector | {} | Node placement |
| tolerations | [] | Pod tolerations |
| affinity | {} | Pod affinity |
| service.annotations | {} | Dashboard ClusterIP service annotations |

## ActivityWatch sync

| Key | Default | Meaning |
| --- | --- | --- |
| sync.enabled | true | Run the periodic aw-sync sidecar |
| sync.intervalSeconds | 300 | Sleep between successful sync passes; use a positive integer |
| syncResources | CPU 50m, memory 64Mi requested; memory limit 512Mi | Sync sidecar resources |

A failed pass exits the container and Kubernetes restarts it. The sidecar
waits for the local API before the first pass. Its local runtime state is on
an emptyDir, not a fourth persistent claim.

## Syncthing

| Key | Default | Meaning |
| --- | --- | --- |
| syncthing.enabled | true | Enable Syncthing and bootstrap init containers |
| syncthing.image | syncthing/syncthing:2.1.7 | Syncthing container |
| syncthing.bootstrapImage | python:3.13-alpine | Configuration bootstrap init image |
| syncthing.gui.existingSecret | empty | Existing credentials Secret; required for GUI ingress |
| syncthing.gui.usernameKey | username | Username key in the Secret |
| syncthing.gui.passwordKey | password | Password key in the Secret |
| syncthing.deviceAddress | empty | Suggested direct peer address in Helm notes only |
| syncthing.service.type | ClusterIP | Peer service type (e.g. LoadBalancer for direct access) |
| syncthing.service.annotations | {} | Peer service annotations |
| syncthing.resources | CPU 50m, memory 128Mi requested; memory limit 512Mi | Syncthing resources |

The initial managed folder is fixed: ID `activitywatch`, label
`ActivityWatchSync`, path `/sync`, send/receive mode. Helm does not currently
provide a folder ID or path override. Existing folder membership is preserved.

## Ingress

Two independent ingress configurations are available:

| Key | Default | Meaning |
| --- | --- | --- |
| ingress.enabled | false | Dashboard ingress |
| ingress.className | nginx | Dashboard ingress class |
| ingress.host | empty | Required dashboard DNS host when enabled |
| ingress.tlsSecretName | empty | Required dashboard TLS Secret when enabled |
| ingress.annotations | {} | Controller-specific annotations including external auth |
| ingress.authConfigured | false | Explicit acknowledgment that external auth is configured |
| syncthing.ingress.enabled | false | Syncthing GUI ingress |
| syncthing.ingress.className | nginx | GUI ingress class |
| syncthing.ingress.host | empty | Required GUI host, different from dashboard host |
| syncthing.ingress.tlsSecretName | empty | Required GUI TLS Secret |
| syncthing.ingress.annotations | {} | Controller-specific annotations, optional additional SSO |

The dashboard ingress requires real external authentication, not merely
`authConfigured: true`. The Syncthing GUI ingress requires native credentials
and TLS. The GUI service is not a LoadBalancer, irrespective of the peer
service type.

## Network policy

| Key | Default | Meaning |
| --- | --- | --- |
| networkPolicy.enabled | true | Create pod ingress NetworkPolicy |
| networkPolicy.apiPeers | [] | Trusted Kubernetes NetworkPolicyPeer entries allowed to port 5600 |
| networkPolicy.guiPeers | [] | Trusted peers allowed to port 8384 when GUI ingress is enabled |

When enabled, the policy denies other normal inbound traffic except
Syncthing TCP/UDP 22000 if Syncthing is enabled. It does not restrict egress.
The CNI must enforce the policy. Node-level and port-forward access have
different Kubernetes networking semantics. NetworkPolicy is not authentication.

Example peer selector:

```yaml
networkPolicy:
  apiPeers:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: ingress-nginx
      podSelector:
        matchLabels:
          app.kubernetes.io/component: controller
  guiPeers:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: ingress-nginx
      podSelector:
        matchLabels:
          app.kubernetes.io/component: controller
```

Verify both labels against your controller deployment. Both selectors in the
same peer are ANDed.

## Persistence

Each claim has `size`, `storageClass` and `existingClaim` settings:

| Group | Default size | Default storageClass | Default existingClaim |
| --- | --- | --- | --- |
| persistence.data | 10Gi | empty | empty |
| persistence.sync | 10Gi | empty | empty |
| persistence.syncthing | 2Gi | empty | empty |

An empty storageClass omits the field so the cluster's default storage class
may be used. A nonempty existingClaim reuses a claim in the release namespace
rather than creating one; its actual capacity and storage class are not changed
by these settings. Chart-created claims use ReadWriteOnce and retain-on-uninstall
annotations. Storage expansion depends on the underlying storage class.

The data claim is always required. The sync claim is used when either
synchronisation component is enabled, and the Syncthing claim is used only
when Syncthing is enabled.

## Example configurations

- [Browser access](../examples/browser-access.yaml): two HTTPS endpoints and
  direct peer transport; requires real dashboard auth before enabling it.
- [Existing storage](../examples/existing-storage.yaml): pre-created claims.
- Dashboard only (no synchronisation):

```yaml
sync:
  enabled: false
syncthing:
  enabled: false
```

- Bring your own file transport: disable Syncthing but retain aw-sync. Populate
  the sync claim through an independently managed, compatible file transport.
  Do not mount the central database as the exchange folder.

No external SQL provider, multi-user support, automatic backup, retention
policy or automatic device approval is implemented by the chart.
