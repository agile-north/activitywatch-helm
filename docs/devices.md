# Device setup and pairing

[Back to README](../README.md)

ActivityWatch records on each device locally. Syncthing transfers exchange
files; it does not record activity. The central aw-sync sidecar imports the
files into the server database. Devices can collect activity offline and
synchronise after reconnecting.

## Pair each device

1. Install ActivityWatch from its [official downloads](https://activitywatch.net/downloads/)
   and a compatible Syncthing client from [Syncthing](https://syncthing.net/downloads/)
   or a maintained platform-specific distribution.
2. Open your server's pairing URL (for example
   https://activitywatch-sync.example.com) and sign in.
3. In Syncthing on the server, open **Actions > Show ID** to display the device
   ID and QR code. On the client, add a remote device by scanning or pasting
   the ID. Alternatively, exchange both device IDs manually.
4. Approve the new trusted device in the server GUI. Share the existing
   **ActivityWatchSync** folder (folder ID `activitywatch`) with it.
5. Accept the folder on the client and select a local directory accessible to
   ActivityWatch. If a folder with that ID already exists, use its existing
   path rather than creating a duplicate.
6. Configure ActivityWatch sync to use that exact directory. Allow file
   transfer to finish before checking the central dashboard.

The server creates the folder at `/sync` automatically; no manual server
folder creation or kubectl port-forward is required once the GUI ingress is
configured. Unknown devices are never automatically trusted. A QR code
communicates the device identity, not a login credential or automatic approval.

If discovery is unavailable, set the server's reachable peer transport
address in the client's remote-device settings. Do not use the HTTPS GUI URL
as the peer transport address.

## Windows

Install a compatible ActivityWatch 0.14.x release that includes aw-sync, and
start ActivityWatch normally. Pair the Syncthing client as above and use a
directory such as `%USERPROFILE%\ActivityWatchSync`.

From PowerShell, with aw-sync on PATH:

```powershell
$env:AW_SYNC_DIR = Join-Path $env:USERPROFILE "ActivityWatchSync"
aw-sync sync
aw-sync status
```

If aw-sync is not on PATH, locate the executable in the ActivityWatch
installation. Run the same one-shot command periodically with Windows Task
Scheduler under your user account, after the local server is running. Configure
the environment or absolute directory in the scheduled task, not just in the
interactive terminal. Avoid overlapping passes.

## macOS and Linux

Use the matching desktop ActivityWatch distribution and a Syncthing client.
Pair and accept the folder at e.g. `$HOME/ActivityWatchSync`.

```sh
export AW_SYNC_DIR="$HOME/ActivityWatchSync"
aw-sync sync
aw-sync status
```

Schedule the same one-shot command using a user timer, launch agent or cron,
with the same path and local server available. Do not launch multiple
concurrent instances of aw-sync. Grant the OS permissions required by your
ActivityWatch watchers.

## Android

Install the [ActivityWatch Android app](https://play.google.com/store/apps/details?id=net.activitywatch.android)
and a compatible, maintained Syncthing client. Android file access and
background behaviour depend on the OS version and client.

- Grant ActivityWatch usage access so it can record application activity.
- Pair Syncthing and accept the ActivityWatchSync folder into a location that
  both apps can access.
- In ActivityWatch, enable synchronisation in its sync settings and select
  that same folder. Use the app's folder picker if required.
- Allow the relevant background activity and battery settings so the apps can
  sync reliably; do not grant unrelated permissions.
- Confirm that Syncthing has transferred the exchange files.

Android currently exports local activity; it does not import activity from
the other devices. Verify the exact client version and folder access on
your device before relying on unattended sync.

## Important sync compatibility

The pinned upstream Rust implementation supports the three-level
`hostname/device_id/sync.db` exchange layout through **bare `aw-sync sync`**.
Android writes the same layout. The server repeats that command at the
configured interval (300 seconds by default).

The upstream daemon and advanced flags such as `--mode pull`, `--buckets`,
`--start-date` and `--sync-db` can switch to an incompatible two-level
layout in this version. Do not substitute them for the documented one-shot
command. See the [pinned upstream aw-sync README](https://github.com/ActivityWatch/aw-server-rust/blob/113752ddbf27fd323dc930907b67030c7a647413/aw-sync/README.md).

## View combined activity

Open the central ActivityWatch dashboard. Inspect the device/bucket selector
and, where available, enable the upstream multi-device query setting in the
dashboard settings. Views and aggregation capabilities depend on the upstream
web UI; imported Android and desktop watcher types may differ.

Sync is eventual, not real time. Deletions do not automatically propagate and
some changes to older events may not reconcile. Do not assume that dashboard
totals from different devices are mutually exclusive when devices were used
at the same time. Settings and categories are not synchronised by aw-sync.

## Remove a device

Revoke the device in the server Syncthing GUI and remove its folder-sharing
membership. Stop sync on that client. Removing a peer does not erase
previously imported events, exchange files, local databases or backups.
Handle deletion separately and review the data remaining on every device.
