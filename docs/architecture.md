# Architecture and data flow

[Back to README](../README.md)

ActivityWatch Helm is a personal activity aggregation service. Devices record
locally; Kubernetes hosts an always-available synchronisation peer and a central
dashboard. The deployment does not replace the ActivityWatch desktop or Android
clients, nor does it require them to connect directly to the server API.

## End-to-end architecture

```mermaid
flowchart TB
    subgraph DEV["One person's devices"]
        direction LR
        W["Windows PC<br/>ActivityWatch + Syncthing"]
        A["Android phone<br/>ActivityWatch + Syncthing"]
        L["Linux / macOS<br/>ActivityWatch + Syncthing"]
    end
    B["User's web browser"]
    subgraph K8S["Kubernetes — one Helm release per person"]
        direction TB
        GI["Pairing GUI<br/>activitywatch-sync.example.com<br/>HTTPS + native login"]
        DI["Dashboard / API<br/>activitywatch.example.com<br/>HTTPS + external authentication"]
        P["Peer service<br/>TCP / UDP 22000"]
        subgraph POD["Single StatefulSet pod"]
            ST["Syncthing<br/>Approve devices and share folder"]
            SY["aw-sync<br/>Periodic import — default 5 min"]
            AW["ActivityWatch Rust server<br/>Web UI + REST API"]
        end
        subgraph STORAGE["Persistent storage"]
            direction LR
            SC[("Syncthing PVC<br/>Identity, keys and pairing")]
            EX[("Sync PVC<br/>Device exchange files")]
            DB[("Data PVC<br/>Central SQLite activity history")]
        end
        GI -->|Manage devices| ST
        DI --> AW
        P <--> ST
        ST <--> SC
        ST <--> EX
        EX <--> SY
        SY <-->|Local REST API| AW
        AW <--> DB
    end
    W <-->|Encrypted sync| P
    A -->|Activity export| P
    L <-->|Encrypted sync| P
    B -->|Pair and approve| GI
    B -->|View combined activity| DI
```

There are three distinct network paths:

| Path | Purpose | Protection |
| --- | --- | --- |
| Dashboard ingress | Read and manage central activity, use the REST API | HTTPS and an externally configured authenticated reverse proxy |
| Syncthing GUI ingress | View server device ID, approve peers, share folders | HTTPS and native GUI credentials from a Kubernetes Secret; optional external SSO |
| Peer transport | Transfer exchange files between approved Syncthing peers | Syncthing authenticated, encrypted device connections; direct TCP/UDP 22000, VPN or discovery/relay |

The web interfaces are independent. The GUI does not transmit ActivityWatch
events to the server API, and the peer protocol does not carry either web UI.
An ingress controller routes the two HTTPS hostnames to separate ClusterIP
services. The Syncthing peer service is ClusterIP by default and may be exposed
as a LoadBalancer for direct connections. Browser access is optional and
disabled by default.

## Device pairing

```mermaid
sequenceDiagram
    actor User
    participant GUI as Central Syncthing GUI
    participant Peer as Client Syncthing
    participant Watch as Client ActivityWatch
    participant Files as Central sync PVC
    participant Import as aw-sync
    participant DB as ActivityWatch SQLite
    Note over GUI: Helm bootstrap has created ActivityWatchSync
    User->>GUI: Sign in and open Actions / Show ID
    GUI-->>User: Server device ID and QR code
    User->>Peer: Scan or paste server device ID
    Peer->>GUI: New device request (via Syncthing peer protocol)
    User->>GUI: Verify and approve the device
    User->>GUI: Share ActivityWatchSync folder
    GUI-->>Peer: Folder offer (via peer protocol)
    User->>Peer: Accept folder and choose local directory
    User->>Watch: Enable sync using the same local directory
    Watch->>Peer: Write local exchange files
    Peer->>Files: Transfer via central Syncthing
    loop Periodic central sync pass
        Import->>Files: Read device exchange files
        Import->>DB: Import events via local server REST API
    end
    User->>DB: View combined activity via authenticated dashboard
```

The sequence is conceptual: the GUI manages the Syncthing service but peer
requests, folder offers and transfers travel through the peer protocol, not
through the browser. Similarly, the user accesses the central database through
ActivityWatch's UI/API, not by connecting directly to SQLite.

Once the GUI ingress is configured, pairing and approval do not require
kubectl. The device ID is a public identity, not a password or authorisation
token. Explicit approval is still required; unknown devices must never be
automatically trusted.

## Multiple people, one Kubernetes cluster

```mermaid
flowchart TB
    subgraph AL["Person A"]
        direction LR
        AP["Windows PC"]
        AM["Android phone"]
        AB["Browser"]
    end
    subgraph BL["Person B"]
        direction LR
        BP["Laptop"]
        BM["Android phone"]
        BB["Browser"]
    end
    subgraph CLUSTER["Shared Kubernetes cluster"]
        direction LR
        subgraph NA["Namespace A — release activitywatch-a"]
            AG["A's pairing GUI<br/>A's trusted peers"]
            AD["A's dashboard / API"]
            AS["A's Syncthing + aw-sync + server"]
            AV[("A's isolated PVCs<br/>Data / sync / identity")]
            AG --> AS
            AD --> AS
            AS <--> AV
        end
        subgraph NB["Namespace B — release activitywatch-b"]
            BG["B's pairing GUI<br/>B's trusted peers"]
            BD["B's dashboard / API"]
            BS["B's Syncthing + aw-sync + server"]
            BV[("B's isolated PVCs<br/>Data / sync / identity")]
            BG --> BS
            BD --> BS
            BS <--> BV
        end
    end
    AP <-->|Peer sync| AS
    AM -->|Activity export| AS
    AB -->|Pair| AG
    AB -->|View| AD
    BP <-->|Peer sync| BS
    BM -->|Activity export| BS
    BB -->|Pair| BG
    BB -->|View| BD
```

This is a supported deployment pattern, not built-in application multi-tenancy.
The chart provisions one StatefulSet per release. Operators must create and
maintain the separate releases and access boundaries:

- Separate namespaces, release names, PVCs, Syncthing identities and peer sets.
- Separate dashboard and pairing hostnames, TLS and GUI credential Secrets.
- External dashboard authentication and authorisation restricted to the
  intended owner of each deployment. Do not assume shared SSO automatically
  grants the correct per-user access.
- Appropriate Kubernetes RBAC, network policy, storage permissions and backup
  isolation. Do not share claims or exchange folders between people.

There is no shared activity database, central user directory or cross-person
reporting feature. Cluster administrators may still have privileged access;
namespace boundaries alone are not a guarantee of complete tenant isolation.

## Storage and persistence

The central server writes imported buckets and events into its SQLite data
volume. The exchange volume is separate and contains device-specific sync
databases, not the central database. The Syncthing volume retains its identity,
trusted devices, folder memberships and index. Each device also keeps its own
activity database. The sidecar's local runtime state uses an emptyDir.

Offline recording continues on clients; central data becomes available after
successful file transfer and the next sync pass. The Android client currently
exports only. Sync is not real-time and deleting data from one location does
not guarantee deletion of other copies.

For installation and backup procedures, see [deployment](deployment.md),
[device setup](devices.md) and [operations](operations.md). These diagrams
describe the intended configured deployment; runtime interoperability and
restore testing remain necessary.
