#!/usr/bin/env bash
# Build the SubsDump app image (multi-arch) and push to ghcr.io.
#
# Olares only pulls images; it never builds. This script clones the pinned
# upstream source, builds with buildx for linux/amd64 + linux/arm64, and
# pushes an immutable version tag plus `latest`.
#
# Usage:
#   ./tools/build-image.sh                 # builds the pinned UPSTREAM_REF
#   UPSTREAM_REF=v2.2.0 ./tools/build-image.sh 2.2.0
#
# Auth: `docker login ghcr.io` beforehand (PAT via --password-stdin).
# The upstream repo is MIT-licensed; only build inputs are fetched, nothing
# upstream is vendored into this repository.
set -euo pipefail

UPSTREAM_REPO="${UPSTREAM_REPO:-https://github.com/D3lphi3r/SubsDump.git}"
UPSTREAM_REF="${UPSTREAM_REF:-v2.1.1}"
IMAGE="${IMAGE:-ghcr.io/abidals/subsdump}"
TAG="${1:-${UPSTREAM_REF#v}}"
PLATFORMS="${PLATFORMS:-linux/amd64,linux/arm64}"
# Resolve before any cd (the build runs inside the temp clone).
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

command -v docker >/dev/null || { echo "docker not found" >&2; exit 1; }

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

echo "==> cloning ${UPSTREAM_REPO} @ ${UPSTREAM_REF}"
git clone --depth 1 --branch "$UPSTREAM_REF" "$UPSTREAM_REPO" "$WORK/src"
cd "$WORK/src"
VCS_REF="$(git rev-parse HEAD)"
echo "==> upstream commit: $VCS_REF"

# Alpine repo drift (2026-12): upstream pins mariadb-client=11.8.8-r0, which
# alpine 3.24 no longer carries (11.8.10-r0 is current), so `apk add --upgrade`
# fails on the exact pin. Relax that ONE pin to the unversioned package; every
# other pin keeps its exact version. Re-pin when upstream fixes its Dockerfile.
if grep -q 'mariadb-client=11\.8\.8-r0' backend/Dockerfile; then
  perl -pi -e 's/mariadb-client=11\.8\.8-r0/mariadb-client/' backend/Dockerfile
  echo "==> patched: relaxed mariadb-client pin (alpine repo drift)"
fi

# Olares packaging patch: stream the metadata dump through PyMySQL (the app's
# own driver) instead of the external mariadb CLI, which cannot load MySQL 8's
# caching_sha2_password auth plugin used by the Olares system middleware.
# See tools/patches/0001-python-dump-import.patch.
PATCH="$SCRIPT_DIR/patches/0001-python-dump-import.patch"
if [ -f "$PATCH" ]; then
  git apply "$PATCH"
  echo "==> applied packaging patch: $(basename "$PATCH")"
fi

echo "==> building ${IMAGE}:${TAG} for ${PLATFORMS}"
docker buildx build \
  --platform "$PLATFORMS" \
  --build-arg "APP_VERSION=${TAG}" \
  --build-arg "VCS_REF=${VCS_REF}" \
  --file backend/Dockerfile \
  --tag "${IMAGE}:${TAG}" \
  --tag "${IMAGE}:latest" \
  --push \
  .

echo "==> pushed ${IMAGE}:${TAG} (+latest) at upstream ${VCS_REF}"
echo "    verify: docker buildx imagetools inspect ${IMAGE}:${TAG}"