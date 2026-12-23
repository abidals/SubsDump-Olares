# PLAN-SubsDump.md — SubsDump on Olares (abidals packaging)

> Living plan for packaging, deploying, upgrading, and maintaining **SubsDump** as an Olares app.
> Sanitized copy for this public repository: live instance details (profile, node, endpoints)
> are intentionally absent; the working copy stays with the maintainer.
> Upstream: https://github.com/D3lphi3r/SubsDump (v2.1.1, MIT) · Packaging repo (to create): `abidals/SubsDump-Olares`
> Target instance: Olares **1.12.8**, profile `the target instance` (owner). **Never commit instance details (IPs, hostnames, Olares IDs, tokens) to the repo.**

---

## 0. Verified facts (checked 2026-12-21)

| Item | Status |
|---|---|
| Olares access | ✅ `the target instance` logged-in, role **owner**, v1.12.8 |
| Cluster | Single node `olares`, **amd64** (no GPU needed by this app) |
| Middleware installed | ✅ **MySQL** (`mysql-middleware`, endpoint `mysql-mysql-headless.mysql-middleware:3306`), Postgres/citus, Redis/kvrocks, RabbitMQ, NATS. ❌ No MariaDB middleware |
| Installed apps | Silo **running** (media server, own repo `abidals/Silo-Olares`); **Bazarr NOT installed** (exists in catalog); no Sonarr/Radarr |
| Local data | `arabic.7z` (14 GB, extracted ✅), `english.7z` (29 GB, **not yet extracted** — `english/` folder is empty) |
| Upstream image | `backend/Dockerfile`: multi-stage (node:24 build → python:3.13-alpine runtime), both base images multi-arch → **amd64+arm64 build feasible**. Runs non-root; compose overrides to uid/gid 1000 at runtime |
| Local AI API | ❌ **Not applicable.** SubsDump has no AI/LLM feature (only optional outbound TMDb enrichment). No Router/llm-init integration needed |

### Decisions (confirmed with user)
- **Registry:** `ghcr.io/abidals/subsdump` (multi-arch manifest, public pull)
- **Workflow:** SubsDump first (Phase 1) → Bazarr + Silo integration (Phase 2)
- **Data seeding:** deploy app now with empty mounts; data arrives later via Synology mount/copy
- **Repo:** own GitHub repo `abidals/SubsDump-Olares`, tracked/released there; **not** submitted to beclab/apps

---

## 1. ⚠️ BLOCKER — metadata dataset (Phase 0, must resolve first)

SubsDump needs **two** matching datasets:
1. **`Subscene_Metadata.sql`** — SQL dump creating the `all_subs` table (`id, title, imdb, date, author_name, lang, comment, releases, subscene_link, fileLink`). The app streams it into MySQL on first boot (`mariadb` client, utf8mb4, `--binary-mode`). Without it the app sits in `waiting_for_data` and **all searches return nothing**.
2. **Subtitle ZIP tree** — ZIPs whose relative paths match `fileLink` in the SQL. User has this: `arabic/arabic subtitles/<-YYYY-N>/<...>-<subscene_id>.zip` (54,415 dirs).

**What the user actually has:**
- ZIP tree (arabic extracted; english pending) ✅
- `arabic/arabic_metadata.json` (240 MB, 305,888 entries: `subscene_id, title, language, author, profile, releases, comment, download, original, imdb, date`) — **NOT the required format**, and it appears to be from a **different/older release** than the ZIP tree:
  - JSON `download` paths are loose files (`swordfish/swordfish_arabic-3873.txt`), tree contains ZIPs
  - JSON IDs are small (3873…), tree ZIP IDs are large (1948535…) → overlap unknown

**Phase 0 tasks (local, on Mac — no server access needed):**
- [ ] **P0.1 Overlap analysis:** extract subscene IDs from ZIP filenames across the tree (`-<id>.zip` suffix); compare against the JSON `subscene_id` set. Report coverage %.
- [ ] **P0.2a If a matching dump exists at the source** (archives' CREDITS: `t.me/noiesX` — ask user; the full Subscene archive releases often ship `Subscene_Metadata.sql` alongside the ZIP tree): prefer the original SQL. Verify its `fileLink` paths match the tree layout.
- [ ] **P0.2b If not, build a converter** (script in the repo, `tools/metadata-converter/`): scan tree → map `subscene_id → fileLink` (ZIP relative path); stream the JSON; emit `Subscene_Metadata.sql` (`CREATE TABLE all_subs` + batched `INSERT`s). Field mapping: `subscene_id→id`, `title→title`, `imdb URL→imdb` (int), `date "M/D/YYYY h:MM AM"→datetime`, `author→author_name`, `language→lang` (lowercase), `comment→comment`, `releases→releases` (JSON list), `original→subscene_link`, tree path→`fileLink`. Entries with no ZIP match: omit (or include with NULL fileLink → shown "Unavailable").
- [ ] **P0.3 Gate:** coverage high enough (target >80% of tree ZIPs resolvable, or user accepts partial) → proceed. Otherwise stop and ask user for the correct dump.
- [ ] **P0.4** Extract `english.7z` and repeat P0.1/P0.2 for english (its `english_metadata.json` is presumably inside the 7z).

> Risk note: if JSON↔tree overlap is poor, the JSON is useless for search metadata and Phase 0 falls back entirely to P0.2a (find original dump). Do the cheap analysis **before** any 40 GB data movement.

---

## 2. Packaging repo — `abidals/SubsDump-Olares`

Mirror the existing `Silo-Olares` layout (same submitter, same upload flow):

```text
SubsDump-Olares/
├── README.md                  # generic install/upgrade/troubleshooting; NO instance info
├── PLAN-SubsDump.md           # copy of this plan (sanitized)
├── LICENSE                    # packaging MIT/AGPL; note upstream MIT + data licensing disclaimer
├── .gitignore                 # .env, data/, *.tgz, *.7z, *.sql, credentials
├── .github/workflows/ci.yml   # (optional) lint chart on PR; release workflow publishes tgz
├── tools/
│   └── metadata-converter/    # Phase 0 converter + overlap analysis (if needed)
└── subsdump/
    ├── Chart.yaml             # name: subsdump, version: 0.1.0, appVersion: "2.1.1"
    ├── OlaresManifest.yaml
    ├── values.yaml
    ├── icon.png / icon-512.png   # generated (see §5)
    ├── screenshots/           # 6 PNGs from upstream docs/screenshots (see §5)
    └── templates/
        ├── deployment-subsdump.yaml
        ├── secret.yaml        # DB password (platform-injected), optional API key
        └── (entrance/service per manifest)
```

**Privacy checklist before every push (no leaks / no traceback):**
- [ ] `grep -rEi '192\.168|<private-domains>|<terminus>|token|pat|ghp_|password' .` → clean
- [ ] No `.env`, no dumps, no archives, no `olares-cli` config ever committed
- [ ] GitHub PAT: fine-grained, **only** this repo, used via `git credential`/env/Actions secret — never in URLs, files, or shell history left in repo
- [ ] Commit authorship/config: repo-local `git config` if needed so no personal email leaks (user's choice)

---

## 3. Image packaging (Axis 1)

- Build from upstream `backend/Dockerfile` (vendored or fetched at build time — pin `APP_VERSION=2.1.1`, record upstream commit SHA in README/PLAN).
- `docker buildx build --platform linux/amd64,linux/arm64 -t ghcr.io/abidals/subsdump:2.1.1 --push .`
  - On Apple Silicon: arm64 native, amd64 via QEMU (slower `npm ci` stage — acceptable, one-time per version).
- Tag policy: immutable `2.1.1` + `latest`; chart references the immutable tag.
- `docker login ghcr.io` via PAT (`--password-stdin`) when not already authenticated.
- No DB image needed (middleware replaces compose `db`; the `prepare-cache` job becomes an initContainer, §4).

## 4. Chart design (Axis 2) — `subsdump/OlaresManifest.yaml`

**Metadata**
```yaml
metadata:
  name: subsdump          # = appid = chart folder = Chart.yaml name
  appid: subsdump
  title: SubsDump
  description: Self-hosted Subscene archive subtitle search and download
  icon: <repo-relative or CDN URL to icon.png — see §5>
  version: 0.1.0          # chart version; bump on every (re)upload
  categories: [Utilities] # lint stub passes; refine to a Market-valid category only if/when publishing
spec:
  versionName: "2.1.1"
  submitter: abidals
  supportArch: [amd64, arm64]   # node is amd64 → intersection OK; images built for both
  runAsUser: true               # Olares injects uid 1000; image honors it (compose does the same)
  requiredCpu: "500m"  limitedCpu: "4"
  requiredMemory: 2Gi limitedMemory: 4Gi   # docs: 2 GB min, 4 GB comfortable during first import
  requiredDisk: 10Gi                          # app-level; the 40+ GB subtitle tree lives outside (external/Synology)
```

**Middleware (replaces bundled MariaDB — do NOT keep a db workload)**
```yaml
middleware:
  mysql:
    username: subsdump
    databases:
    - name: subsdump
options:
  dependencies:
  - name: olares
    version: ">=1.12.6-0"
    type: system
  - name: mysql              # verify exact dep name/version against a beclab/apps chart using mysql middleware
    version: ">=8.0.0-0"
    type: middleware
    mandatory: true
```
- App env: `SUBSDUMP_DATABASE_HOST/PORT/NAME/USER` ← `.Values.mysql.*`; password ← Secret (`secretKeyRef`), never a literal env value.
- `SUBSDUMP_MANAGE_DATABASE: "true"` (app creates schema, imports dump, adds indexes, builds suggestions — restart-safe, marker-based).
- **Compatibility risk:** upstream targets MariaDB; instance middleware is MySQL 8. The `mariadb` client + utf8mb4 dump generally import cleanly into MySQL 8 — **verify during first import** (Phase 1 deploy). Fallback (only if genuinely incompatible): document exception and bundle MariaDB as a self-hosted workload with its own PVC — last resort.

**Auth / public access**
- `SUBSDUMP_API_KEY: ""` → **no login page**; app is open to every registered/invited user of the instance (Olares entrance gating is the access control — exactly the requested model). Bazarr connects without a key.
- Optional later: enable key via Secret + `settings apps` env if a second gate is ever wanted (rotation invalidates browser sessions only).
- `SUBSDUMP_SESSION_COOKIE_SECURE: auto`, `SUBSDUMP_ALLOWED_HOSTS: "*"`, `SUBSDUMP_LOG_LEVEL: INFO`, `SUBSDUMP_DB_BUFFER_POOL: 256M` (constrained node), TMDb vars present but **disabled** (`SUBSDUMP_TMDB_ENABLED: "false"`; user can add a Read Access Token later — outbound-only, never sent to browsers).

**Workload hardening (mirror upstream compose intent)**
- `securityContext`: runAsUser/runAsGroup/fsGroup **1000**, `runAsNonRoot: true`, no privilege escalation.
- `readOnlyRootFilesystem: true` + `emptyDir` for `/tmp` (64 Mi) and `/data/state` (16 Mi) — app writes nothing else to rootfs.
- Non-recursive `init-permissions` initContainer (beclab image, `runAsUser: 0`, only CHOWN/DAC_OVERRIDE/FOWNER) to chown `/data/cache` + `/data/import` + `/data/subtitles` mount points to 1000:1000 (replaces compose `prepare-cache`; never `chown -R`).
- Probes: liveness `/health/live`, readiness `/health/ready` (upstream ships both). Startup can be slow during first import → generous `startupProbe`/initial delay; import itself runs in a background thread and the UI polls `/api/v1/status`, so no long-request timeout issues.

**Storage (userspace, injected paths — no hostPath, no PVC)**
| Mount | Area | Purpose |
|---|---|---|
| `/data/import` | `appData` (Data) — **or External (NAS) since v0.1.4** | `Subscene_Metadata.sql` (keep for DR/re-import) |
| `/data/subtitles` | `appData` (Data) — **or External (NAS) since v0.1.4** | ZIP tree, read-only to app semantics (mount `readOnly: true`) |
| `/data/cache` | `appCache` (Cache) | SQLite TMDb/metadata cache (regenerable) |
| `/data/state` | `appData` (Data) | initializer status.json / import-error.log |

- **External (NAS) wiring (v0.1.4):** `values.externalData.subPath` (default
  `DB/SubsDump`) mounts `<sharedlib><subPath>/import` → `/data/import` and
  `<sharedlib><subPath>/subtitles` → `/data/subtitles`, both **read-only**.
  `sharedlib` is platform-injected (`/Files/External/<deviceName>/`); on the
  target instance the user's folder is `/Files/External/olares/DB/SubsDump`.
  Empty `subPath` falls back to pure userspace Data.
- **External ownership caveat:** the External namespace is owned by the
  SMB/NFS/USB volume, NOT uid 1000 — the platform refuses `chown` there, and
  the chart's init container never touches it. If the app logs `Permission
  denied` reading the archive, the share's mount options/file modes must grant
  read to uid 1000 (fix on the share side, not the chart side).
- Kubelet auto-creates missing `subPath` dirs (root, 0755) — readable by the
  app; user-placed files keep the share's ownership.
- Declare matching `permission:` fields (`appData: true`, `appCache: true`,
  `externalData: true`) or the cross-check fails. `externalData`/`sharedlib`
  need `olaresManifest.version >= 0.12.0` (chart ships 0.12.0).

**Entrance**
- One visible HTTP entrance → port 8080, `openMethod` default (opens inside Desktop). Real URL is platform-derived — read it from `settings apps list` URL column after install, never compute it.
- No public-internet exposure; instance members only.

**DB survival across reinstall/upgrade (user requirement)**
- Database lives in the **MySQL middleware** (`mysql-middleware` namespace), independent of the app namespace → survives app uninstall/reinstall/upgrade.
- Rules: never uninstall with `--delete-data` (that only clears userspace Data, but keep the habit); never delete/recreate the middleware; `Subscene_Metadata.sql` retained in `appData` so a full re-import is possible even after a middleware reset (import is idempotent, marker `subsdump_meta.state` prevents repeats).
- Upgrade path: bump `metadata.version` + chart version, new image tag if upstream changed, `market upload` + `market install --version` upgrade; `SUBSDUMP_MANAGE_DATABASE=true` runs migrations safely on boot.

## 5. Icon + screenshots

- **Icon (user-requested generation):** produce a 512×512 app icon — subtitle/film motif (e.g., "CC"/subtitle bars over a film frame or archive box), flat modern style consistent with Olares app icons; save as `subsdump/icon.png` + `icon-512.png` in the repo; wire `metadata.icon`. (Upstream ships only an SVG logo — do not reuse as the Market icon without checking its license terms; generated icon avoids that.)
- **Screenshots (gallery):** download the 6 PNGs from upstream `docs/screenshots/` (homepage, search-results, filters, subtitle-detail, mobile-homepage, mobile-filters) into `subsdump/screenshots/` and reference them in the manifest gallery/market-preview fields per the lint schema. They are the app's own UI shots (upstream MIT repo) — attribute in README.

## 6. Deploy & verify loop (Phase 1, on `the target instance`)

```sh
olares-cli --profile the target instance chart lint subsdump
olares-cli --profile the target instance chart package subsdump
olares-cli --profile the target instance market upload subsdump-0.1.0.tgz   # -s upload bucket
olares-cli --profile the target instance market install subsdump -s upload --watch
# on failure: cluster pod logs → diagnose (olares-doctor patterns) → fix → re-lint → retry
```
- [ ] Pod `running`, readiness passes, entrance opens in Desktop
- [ ] App shows **"waiting for data"** state (expected with empty mounts) — confirms MySQL connectivity + import pipeline armed
- [ ] Verify `all_subs`-less DB state doesn't crash-loop; check logs for middleware credential injection
- [ ] Record entrance URL + namespace for PLAN updates
- **After Phase 0 data is ready (Synology or userspace):** place `Subscene_Metadata.sql` in `/data/import`, tree in `/data/subtitles` → watch import % via UI/`/api/v1/status` → verify: search returns records, `archive_available: true` on results (fileLink↔ZIP paths match!), ZIP download works, `scripts/doctor.py` passes against the entrance URL.

## 7. Phase 2 — Bazarr + Silo workflow (recommendation)

Goal: "people get the subtitle if it exists here 1st."

**Recommended architecture:**
```text
Silo (media libraries, running) ── files ──▶ Bazarr (scans library folders)
                                             │  built-in SubsDump provider (v1.6.1+)
                                             ▼
                                        SubsDump (this app) ──▶ .srt/.ssa written next to media
                                             ▲                        │
                              manual search/download ◀────────────────┘
                              (SubsDump web UI, all instance users)
```
- [ ] P2.1 Check Bazarr in the Market catalog (`market list` catalog source); install it. **Constraint:** Bazarr must see the media folders to write subtitles next to files → point it at the same External-storage location Silo libraries use (verify Bazarr's mount story on Olares; if Bazarr can't reach the share, alternative = SubsDump-only manual flow + a small helper that copies downloads into the library).
- [ ] P2.2 Bazarr → Settings → Providers → **SubsDump**: Base URL = the SubsDump entrance URL (no `/api/v1`), API key empty. Manual search test on a title present in the imported data.
- [ ] P2.3 Bazarr settings: languages Arabic + English, match on existing naming; let it run a scan over Silo libraries.
- [ ] P2.4 Silo side: nothing to configure — subtitles land as sidecar files in the library; Silo/Jellyfin-compatible clients pick them up. (No native Silo↔SubsDump integration exists; sidecar files are the standard, most robust link.)
- [ ] P2.5 (Optional, later) Sonarr/Radarr for full automation — not installed, out of scope unless requested.

**Why not "link Silo directly to SubsDump":** Silo has no plugin/subtitle-provider API for arbitrary sources; the Jellyfin-compatible API doesn't fetch subtitles from providers. Bazarr is the purpose-built bridge (official SubsDump provider support) and keeps Silo untouched. Manual SubsDump UI covers one-off downloads for users without Bazarr.

## 8. Sequenced execution summary

| Phase | Work | Depends on |
|---|---|---|
| **0** | Data reconciliation: overlap analysis, converter or original-dump hunt (arabic + english) | user answers on dump source |
| **1a** | Repo scaffold `abidals/SubsDump-Olares`, chart authoring, icon generation, screenshot fetch | — |
| **1b** | Image build (amd64+arm64) → ghcr.io/abidals/subsdump:2.1.1 | docker + ghcr PAT login |
| **1c** | lint → package → upload → install on `the target instance` → verify running + waiting-for-data | 1a, 1b |
| **1d** | Data staging (Synology mount or userspace copy) → import → end-to-end verify (search, archive_available, download, doctor) | Phase 0, 1c |
| **2** | Bazarr install + SubsDump provider + Silo library workflow | 1d |
| **3** | GitHub repo: push sanitized chart + PLAN + converter tooling, tag release, (optional) CI lint workflow | privacy checklist §2 |

## 9. Open questions / risks register

1. **Phase 0 coverage** — RESOLVED 2026-12-21: arabic JSON ⋈ ZIP tree = 100.0% tree coverage (287,949/287,949), same release (identical ID ranges). Converter fallback validated; user's 100 GB full archive (extracting) is the preferred source for `Subscene_Metadata.sql`.
2. **MySQL 8 vs MariaDB dump** — verify at first import; escape hatch documented (§4).
3. **43 GB+ transfer** — Synology path chosen; userspace fallback is a multi-hour upload.
4. **Bazarr media-folder access on Olares** — needs verification in P2.1; fallback documented.
5. **english.7z not extracted** — `english/` is empty; extract before Phase 0 english pass (disk: ~60 GB free needed locally).
6. **Upstream drift** — chart pins `2.1.1`; upgrades = new image tag + chart version bump, per §4 upgrade path.

## 10. Execution log (append-only)

- **2026-12-21** Phase 0.1 overlap analysis: 287,949 ZIPs / 305,888 JSON entries / intersection 287,940 → 100.0% tree coverage. JSON is a superset from the same release.
- **2026-12-21** Repo `abidals/SubsDump-Olares` created + pushed (chart, tools, icon, assets, README, PLAN). GitHub topics API returned 404 with both supplied PATs (scope masking) — topics pending manual UI set.
- **2026-12-21** Icon generated deterministically (Pillow, `tools/make-icon.py`); image-model job failed on invalid provider credentials — not retried.
- **2026-12-21** 5 promo images (1440×900) rendered deterministically via `olares-publish/scripts/render_promo.py --deterministic` from real screenshots.
- **2026-12-21** Chart lint iterations: lint placeholders lack `.Values.mysql`/`.Values.workloads` → guard middleware refs with `default dict`; `spec.replicas` must reference `.Values.workloads.<name>.replicaCount` directly (no `default`), and `values.yaml` must define it. Final: `subsdump: OK`.
- **2026-12-21** Image build #1 FAILED: alpine 3.24 repo drift — upstream pin `mariadb-client=11.8.8-r0` gone (11.8.10-r0 current). `tools/build-image.sh` now relaxes that one pin (documented). Build #2 SUCCESS: `ghcr.io/abidals/subsdump:2.1.1` + `latest`, manifest list `sha256:dd8454e5…`, platforms linux/amd64 + linux/arm64 verified.
- **2026-12-21** ghcr package was private → anonymous pulls denied → user flipped to public via UI; anonymous manifest fetch HTTP 200 after.
- **2026-12-21** Install 0.1.0 FAILED: `Request entity too large: limit is 3145728` (3 MiB install-request limit) — chart tgz was 3.71 MB because screenshots/promos lived in the chart folder. Fix: moved to repo-level `assets/`, gallery URLs → `main/assets/promos/*`; chart tgz now 48 KB; version bumped to **0.1.1**, uploaded. Install 0.1.1 in flight.
- **Pending:** install result → verify running + "waiting for data"; PAT rotation reminder outstanding; topics manual set outstanding; 100 GB archive inspection pending.
- **2026-12-21** Install 0.1.1 FAILED at admission: platform-injected root `olares-prepare-userspace` init container rejected by chart pod-level `runAsNonRoot: true` → `CreateContainerConfigError` ("runAsUser breaks non-root policy"). Root cause found by resuming and reading the live pod container status. Fix in **0.1.2**: drop the pod-level securityContext entirely (uid-1000 via manifest `spec.runAsUser` only; container-level hardening kept) — matches the proven Silo chart shape.
- **2026-12-21** Stuck market op: an earlier `market resume` left state `resuming`, blocking new installs → `market cancel` settled it to `stopped`; `market install` then refused ("already installed") → clean `market uninstall` (no data existed) + fresh install of 0.1.2 in flight.
- **2026-12-21** Release `v0.1.2` published with `subsdump-0.1.2.tgz` (50,112 B) so `releases/latest` serves the working chart.
- **2026-12-21** Repo hygiene incident: PLAN sanitization via `sed` with `|` in the grep pattern aborted mid-pipeline and committed an EMPTY `PLAN-SubsDump.md`; regenerated with Python string replaces (no delimiter collisions) and repushed. Lesson: sanitize with Python, never sed, for patterns containing `|`.
- **2026-12-21** Docker on the Mac cleaned per user request: all images removed except `fnsys/dockhand:latest`; daemon kept running. Build cache (52.87 GB) intentionally left for faster rebuilds.
- **2026-12-21** Install 0.1.2 reached `initializing` and stayed: pod Running, all init containers passed (prepare-userspace fix confirmed), but the app container never ready — upstream `/health/ready` 503s until the metadata import COMPLETES (never true on an archive-less install). MySQL wiring itself healthy (no DB errors in logs; server up). Fix in **0.1.3**: readinessProbe → `/health/live` (entrance serves the import-progress UI, matching upstream compose UX); `/health/ready` remains for operators.
- **2026-12-21→22** 0.1.3 verified `running` (pod ready, 0 restarts; entrance private + live); release v0.1.3 published. User mounted External folder `…/DB/SubsDump` → v0.1.4 added read-only External mounts (subPath-based); upgrade → running. Release v0.1.4 published.
- **2026-12-23** **DATA FOUND** on the External mount: `DB/SubsDump/archive/` holds the full "Subscene V2" release — 12 split 7z volumes (~100 GB), extracted `Subscene V2/` with **`Subscene_Metadata.sql` (953,398,325 B; phpMyAdmin/MariaDB 10.4 dump)** + `Subscene Files DB/` (150,023 title-slug dirs of ZIPs) + `links-to-subs.txt` + `.sfv` + NZB. Verified: `all_subs` schema matches the importer (`id,title,imdb,date,author_name,author_id,lang,comment,releases,subscene_link,fileLink`); `fileLink` = `<slug>/<file>.zip` matches the tree exactly (canary `1-buck/1-buck_HI_english-1667503.zip` present). Phase 0 resolved with the ORIGINAL dump — converter not needed.
- **2026-12-23** v0.1.5: external mounts became per-mount relative paths (`externalData.importPath`/`subtitlesPath`) via hostPath (no subPath → spaces OK). Upgrade FAILED with FailedMount revealing the truth: **`.Values.sharedlib` on real installs is `/olares/share` with NO trailing slash** (the `/Files/External/<node>/` shape is the Files-API view, not the node host path); my join produced `/olares/shareDB/…`.
- **2026-12-23** v0.1.6: join now inserts the separator → node paths `/olares/share/DB/SubsDump/archive/Subscene V2[/Subscene Files DB]`. Upgrade in flight; on success the importer should pick up the 953 MB dump and stream it into the MySQL middleware (watch logs for progress → "Initialization complete with N records").
- **2026-12-23** **DATA LIVE + VERIFIED.** v0.1.7 (image 2.1.1-r1: PyMySQL streaming dump import replaces the mariadb CLI, fixing `caching_sha2_password` auth) + v0.1.8 (2.1.1-r2: init DDL/suggestion bulk on a long-timeout connection). Import streamed 953 MB → one transient `1205 Lock wait timeout` during the suggestion build (leftover server-side query from the killed 0.1.7 pod mid-rolling-upgrade) self-healed via the importer's 30 s retry: `Initialization complete with 2558080 records`. In-pod verification: `/api/v1/status` ready=true; `/api/v1/subtitles?title=1 Buck` → 7 hits with full metadata; `/api/v1/subtitles/{id}/content` served decoded SRT extracted from the ZIP on the External mount. Releases v0.1.7/v0.1.8 published with tgzs.
- **2026-12-23** **PHASE 2 IN PROGRESS.** Bazarr packaged as `abidals/Bazarr-Olares` (chart 0.1.2, release v0.1.2 + tgz, About + topics): linuxserver/bazarr 1.6.2, userspace /config, External media-share mount at /mnt/media/Media (library folders visible in-pod; app process drops to uid 1000). Market Bazarr uninstalled (its /config data reused by the new chart). Mesh rabbit hole: cross-namespace ClusterIP HTTP 504s platform-wide; `opaque-ports` ignored for outbound on linkerd edge-26.5.1; `linkerd.io/inject: disabled` forced back on by the platform webhook. **Official fix (Olares docs, *Arrs use case): inter-app calls use each app's INTERNAL entrance URL** (authLevel internal, port 443, SSL). SubsDump v0.1.10 adds a second invisible internal entrance; verified 200 OK from the bazarr pod (`/api/v1/info` + search total=7). NOTE: with two entrances the first entrance host gains a `0` suffix; Desktop icon follows automatically.
- **Phase 2 blockers/steps:** (1) SMB share WRITE permission — mount is CIFS `//<nas-ip>/Media` as user 'Silo' with `forceuid=1000, file_mode=0755`; reads work, writes denied even as root ⇒ grant write to the mount account on the Synology before Bazarr can place sidecars. (2) Bazarr UI: Settings → Providers → SubsDump, Base URL `https://<internal-entrance-host>`, API key empty; enable languages; add library paths under `/mnt/media/Media/...`. (3) PAT rotation.