# Operations, data and security

[Back to README](../README.md)

## Data layout

For release `aw` in namespace `activitywatch`:

| Volume | Container path | Contents |
| --- | --- | --- |
| aw-activitywatch-data | /home/aw/.local/share/activitywatch | Central server data, including SQLite under aw-server-rust/ |
| aw-activitywatch-sync | /sync | Per-device exchange files, including hostname/device_id/sync.db |
| aw-activitywatch-syncthing | /var/syncthing | Syncthing config, certificates, keys and index |
| sync-state (emptyDir) | /home/aw/.local/share/activitywatch in aw-sync | Sync sidecar local runtime data, lost on pod replacement |

The default server database filename is `sqlite.db` (within the server's data
directory). The exact upstream path can depend on profile/migration logic.
The data PVC is not the exchange folder, and Syncthing must never synchronise
the live server database. The central database holds imported event buckets;
device-local databases and exchange files still exist independently.

No PostgreSQL or SQL Server backend is implemented. The chart does not
automatically delete old activity, prune peer data, encrypt application data
at rest or back it up. Use appropriate storage encryption, access controls,
backup policies and monitoring for personal activity data.

## Backup and restore

Back up all three enabled PVCs and your deployment values. Keep TLS and GUI
credential Secrets in your secret-management backup process. Syncthing
certificates and private keys determine the server device identity; retaining
them avoids having to pair every device again.

For a simple consistent offline backup, pause sync on clients if appropriate,
scale the StatefulSet down, confirm its pod is terminated, and snapshot or
back up the claims using your storage platform. Restore the replica afterward:

```sh
kubectl -n activitywatch scale statefulset/aw-activitywatch --replicas=0
kubectl -n activitywatch wait --for=delete pod/aw-activitywatch-0 --timeout=180s
# Take backups or consistent volume snapshots using your storage tooling.
kubectl -n activitywatch scale statefulset/aw-activitywatch --replicas=1
kubectl -n activitywatch rollout status statefulset/aw-activitywatch
```

Coordinate with GitOps reconciliation so it does not restart the workload
during the backup. If the pod has already been deleted, verify its absence
rather than treating the wait command's NotFound as a backup failure.

For online backups, use a SQLite-aware consistent backup process and account
for all related sync/config state. Never copy just a live SQLite file while
its journal or WAL may contain committed data.

Restore into a stopped workload using compatible image/chart versions and
the original claim mapping or explicitly supplied restored claims. Restore
the Syncthing identity only to a single active instance. Test restore in an
isolated environment; avoid duplicate peer identities on the live network.

Chart-created PVCs carry helm.sh/resource-policy=keep. Uninstalling a release
does not intentionally purge those claims. They become separately managed
resources; check them before reinstalling and use existingClaim where needed
to adopt retained data. Do not assume the storage provider's reclaim policy
protects manually deleted claims.

## Security

Activity can include app names, window titles, browsing history and timestamps.
Treat both the dashboard API and Syncthing administration interface as
privileged access. Use one release and isolated peer set per user.

- Dashboard: external authentication for every route, HTTPS, restricted
  ingress-controller peers. The chart does not deploy an identity provider.
- Syncthing GUI: native username/password from a Secret, HTTPS ingress when
  remote access is enabled, restricted GUI peers. The raw port must not be
  directly exposed. Optional SSO is additional protection.
- Device transport: encrypted Syncthing peer connections and explicit device
  approval; only share the managed folder with trusted devices.
- Pod: non-root UID/GID 10001, dropped capabilities, no service account token.
  Ensure your storage permits the pod to write with this identity.
- Network: the chart's policy restricts ingress but not egress. Discovery and
  relay traffic may leave your infrastructure; review Syncthing settings and
  configure VPN/direct peers and egress restrictions if required.

Rotate the GUI credentials by updating the Secret through your secret
manager, then restarting the StatefulSet so the generate init container
applies them:

```sh
kubectl -n activitywatch rollout restart statefulset/aw-activitywatch
kubectl -n activitywatch rollout status statefulset/aw-activitywatch
```

Do not disable native GUI authentication while exposing it. Restrict
administrative access; changing credentials in the GUI can be overwritten
by the configured Secret at the next pod startup.

## Monitoring and troubleshooting

```sh
kubectl -n activitywatch get pods,pvc,svc,ingress
kubectl -n activitywatch describe pod aw-activitywatch-0
kubectl -n activitywatch logs aw-activitywatch-0 -c server --tail=100
kubectl -n activitywatch logs aw-activitywatch-0 -c aw-sync --tail=100
kubectl -n activitywatch logs aw-activitywatch-0 -c syncthing --tail=100
kubectl -n activitywatch logs aw-activitywatch-0 -c syncthing-generate
kubectl -n activitywatch logs aw-activitywatch-0 -c syncthing-bootstrap
```

| Symptom | Check |
| --- | --- |
| Pending PVC or pod | Storage class, access mode, available capacity, claim name and node scheduling |
| Init container failure | Secret keys/values, existing config XML, folder ID/path conflict and PVC permissions |
| ImagePullBackOff | Published version, GHCR visibility/access, image pull Secret |
| Dashboard unavailable | TLS/DNS, controller auth, service endpoint, apiPeers and server readiness |
| Pairing GUI unavailable | GUI ingress enabled, Secret, TLS, guiPeers and GUI service |
| Device remains disconnected | Both IDs approved, peer transport address, TCP/UDP 22000, VPN/discovery/relay availability |
| Connected but no activity | Folder sharing accepted, same device directory, ActivityWatch permissions and sync command |
| Files transferred but no events | aw-sync logs, upstream three-level layout, successful local API requests and next sync pass |
| Sync sidecar restarting | Previous container logs, file/database permissions, storage usage and server availability |
| Incorrect/duplicate totals | Inspect device-specific buckets and overlapping activity; upstream aggregation limitations apply |

To inspect upstream sync status from the central sidecar:

```sh
kubectl -n activitywatch exec aw-activitywatch-0 -c aw-sync -- aw-sync status
```

Avoid manually triggering overlapping sync passes while the periodic sidecar
is running. Logs may contain sensitive information; redact them before
sharing. Monitor volume capacity, pod restarts, failed imports and actual
recent activity from expected devices. The chart has no dedicated sync
freshness alert or Prometheus exporter.

## Known limitations

Sync is eventual and uses the upstream file format, not a transactional
distributed database. Device deletion/revocation is not an erasure process.
Removing a device from Syncthing or deleting events on one device does not
automatically remove all remaining copies. Consider every local database,
exchange folder, central database and backup when handling deletion.
