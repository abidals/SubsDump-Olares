# SubsDump for Olares

Olares chart packaging for [SubsDump](https://github.com/D3lphi3r/SubsDump) —
a self-hosted **search and download interface** for a user-provided Subscene
metadata dump and subtitle archive, with a responsive web UI, a versioned HTTP
API, and official support in **Bazarr v1.6.1+**.

> Unofficial community packaging by **abidals**. Upstream project, docs, and
> license: [D3lphi3r/SubsDump](https://github.com/D3lphi3r/SubsDump) (MIT).
> This repository ships the Olares chart, build tooling, and data tooling —
> never the Subscene data itself.

## What this chart provides

| Concern | Implementation |
|---|---|
| App | Single workload: web UI + API on `:8080`, one **private** entrance (Olares sign-in only; SubsDump's own login stays off, so there is no second sign-in screen) |
| Database | Olares-managed **MySQL middleware** — the data lives outside the app namespace and **survives app reinstall, upgrade, and restart** |
| Storage | Userspace **Data** (metadata dump, subtitle archive, state) + **Cache** (TMDb/metadata cache); External-storage permission pre-granted for NAS mounts |
| Image | `ghcr.io/abidals/subsdump` — multi-arch **amd64 + arm64**, immutable version tags |
| Hardening | Non-root uid 1000, read-only root filesystem, dropped capabilities, seccomp RuntimeDefault, liveness/readiness/startup probes, single-replica `Recreate` strategy (the metadata importer must never run twice at once) |
| Access | Registered / invited users of the instance only (entrance `authLevel: private`); no public internet exposure |

SubsDump has **no AI/LLM feature**, so no Router/model integration is wired;
the only outbound-capable feature is optional TMDb enrichment (off by default).

## Requirements

- Olares **1.12.6 or newer**
- **MySQL middleware** present on the instance (Olares-managed; the chart
  declares it in its `middleware:` block and app-service creates the database)
- ~2 GiB RAM (4 GiB comfortable during the first metadata import), ~10 GiB
  disk for the database plus dump
- **Your own Subscene data** (see below) — nothing is redistributed here

## Data setup

SubsDump needs two matching datasets from the same archive release:

1. `Subscene_Metadata.sql` — the metadata dump (creates the `all_subs` table)
2. the extracted **subtitle ZIP tree**, with directory layout matching the
   `fileLink` column of the dump (do **not** flatten it)

Place them in the app's userspace Data folder:

```text
<Data folder>/
├── import/Subscene_Metadata.sql
└── subtitles/<the extracted ZIP tree, unflattened>
```

On first boot the app streams the dump into MySQL, adds indexes, and builds
title suggestions — progress shows in the web UI and at `/api/v1/status`.
The import is restart-safe: markers in the database make repeat starts
no-ops, and an interrupted import is discarded and restarted automatically.

**Only have a JSON metadata file?** `tools/metadata-converter/` contains the
overlap-analysis script and (once validated against your archive) the
converter that rebuilds a `Subscene_Metadata.sql` from a per-language JSON
metadata file joined against the ZIP tree. A real-world archive was verified
at 100% ZIP-tree coverage by the analysis step.

## Install

### Option A — install the release package (recommended)

1. Grab the latest package straight from Releases:

   ```sh
   curl -fsSLO https://github.com/abidals/SubsDump-Olares/releases/latest/download/subsdump-<version>.tgz
   ```

   (For the current release: `subsdump-0.1.2.tz` is wrong — use the exact asset
   name listed on the release page, e.g. `subsdump-0.1.2.tgz`.)

2. On your Olares:

   ```sh
   olares-cli market upload subsdump-<version>.tgz
   olares-cli market install subsdump -s upload --version <version> --watch
   ```

   Omit `--version` to install the newest uploaded chart.

### Option B — build and upload yourself

```sh
git clone https://github.com/abidals/SubsDump-Olares.git
cd SubsDump-Olares
olares-cli chart lint subsdump
olares-cli chart package subsdump
olares-cli market upload subsdump-<version>.tgz
olares-cli market install subsdump -s upload --version <version> --watch
```

The entrance URL appears under **Market → My Apps → SubsDump** (and in
`olares-cli settings apps list`). Open it from the Olares desktop.

## Configuration

Everything is off/neutral by default; the knobs live in
`subsdump/templates/deployment.yaml` env entries:

| Variable | Default | Purpose |
|---|---|---|
| `SUBSDUMP_API_KEY` | `''` | Empty = no app login page (recommended behind Olares sign-in). Set a generated key via the chart Secret to enable SubsDump's own sign-in + API auth (Bazarr must send the same key) |
| `SUBSDUMP_TMDB_ENABLED` | `false` | TMDb posters/ratings; add `SUBSDUMP_TMDB_READ_ACCESS_TOKEN` (Secret) to enable — outbound-only, never sent to browsers |
| `SUBSDUMP_DB_BUFFER_POOL` | `256M` | MariaDB/MySQL buffer pool for the import phase |
| `SUBSDUMP_LOG_LEVEL` | `INFO` | App log verbosity |
| `SUBSDUMP_ALLOWED_HOSTS` | `*` | Host allow-list; tighten behind a custom domain |

See the [upstream configuration reference](https://github.com/D3lphi3r/SubsDump/blob/main/docs/configuration.md)
for the full list.

## Upgrades

1. Bump `version` in `subsdump/Chart.yaml` + `metadata.version` in
   `OlaresManifest.yaml` (and `versionName` for a new upstream app version).
2. If upstream shipped a new release: `UPSTREAM_REF=vX.Y.Z ./tools/build-image.sh X.Y.Z`
   and update the image tag in the deployment template.
3. `chart lint` → `chart package` → `market upload` → `market install --version`.

Schema migrations and re-indexing run automatically on boot. The database and
userspace data are untouched by upgrades.

## Backup & data survival

- The database lives in the **MySQL middleware**, independent of the app
  namespace: uninstalling/reinstalling the app does **not** delete it.
- Never delete or recreate the MySQL middleware instance.
- Keep a copy of `Subscene_Metadata.sql` (it stays in the Data folder by
  default): a full re-import is possible at any time, and the import is
  idempotent.
- `--delete-data` on uninstall clears the userspace Data folder (dump,
  subtitle tree, state) — use only when intentional.

## Bazarr integration

Bazarr **v1.6.1+** ships SubsDump as a built-in provider:

1. Bazarr → Settings → Providers → **SubsDump**
2. Base URL: the SubsDump entrance URL (no `/api/v1` suffix)
3. API key: empty (unless you enabled `SUBSDUMP_API_KEY`)

Bazarr needs only HTTP(S) reachability to the app — no shared filesystem or
database. Recommended library workflow: point Bazarr at the same media
folders your media server (e.g. Silo) serves, and it writes `.srt`/`.ssa`
sidecars next to your files.

## Building the image

Olares only pulls images; it never builds. `tools/build-image.sh` clones the
pinned upstream ref, builds `linux/amd64,linux/arm64` with buildx, and pushes
to `ghcr.io/abidals/subsdump`:

```sh
docker login ghcr.io            # PAT with write:packages via --password-stdin
./tools/build-image.sh          # pinned UPSTREAM_REF (v2.1.1 by default)
```

## Troubleshooting

- App stuck on *"waiting for data"*: the SQL dump is not in `Data/import/`.
- Search results show **Unavailable**: the ZIP tree path doesn't match
  `fileLink` (flattened tree, wrong release, or unreadable mount).
- Import slow on NAS-backed storage: normal; watch `/api/v1/status`.
- Install diagnostics: `python3 scripts/doctor.py <entrance-url>` from the
  [upstream repo](https://github.com/D3lphi3r/SubsDump).
- Pod logs: `olares-cli cluster pod logs -n <namespace> <pod> -c subsdump`.

## Credits & license

- [SubsDump](https://github.com/D3lphi3r/SubsDump) © D3lphi3r — MIT
- Screenshots and UI © upstream project
- Olares packaging, icon, and tooling: © abidals — see `LICENSE`
- Subscene metadata/subtitle data is user-provided and **not** redistributed
  by this repository; you are responsible for data you are permitted to use.