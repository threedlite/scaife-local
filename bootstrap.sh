#!/usr/bin/env bash
# Bootstrap a Scaife Viewer instance via Docker Compose, using local
# Perseus corpora (Greek + Latin + reference works / dictionaries).
#
# What this does:
#   1. Verifies Docker is installed and running.
#   2. Stages a host-side "sv-data" tree with:
#        - .scaife-viewer.json stubs so the CTS resolver / /repos endpoint work
#        - a pre-touched sentinel that tells the container's entrypoint to
#          SKIP `load_text_repos` (which would otherwise try to download
#          tarballs from URL "local" and fail).
#   3. Writes deploy/.env if missing.
#   4. Runs `docker compose up --build` with the local override, which
#      builds the image (Node 12 + Python 3.8 inside the container),
#      brings up Postgres 17 and OpenSearch 2.19, runs migrations,
#      prepares the ATLAS db, and indexes the corpora for search.
#
# First run will take a while (image build + npm install + prepare_atlas_db
# + search indexer). Subsequent runs are fast — sentinel files gate the
# expensive one-time work.

set -euo pipefail

# Repo root = directory containing this script. All internal paths derive
# from it so the tree stays portable if you move or rename it.
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCAIFE_ROOT="$REPO_ROOT/scaife/scaife-viewer-2026-08-10-001"
SV_DATA="$REPO_ROOT/sv-data"

# Perseus CTS data. Bundled inside this repo at ./data-sources/. Override with:
#   SCAIFE_DATA_SOURCES=/path/to/data-sources bash bootstrap.sh
DATA_SOURCES="${SCAIFE_DATA_SOURCES:-$REPO_ROOT/data-sources}"

# The two corpus sets (see README "Corpus sets"), both served at once, each by its own viewer
# container behind the front door on port 8000 (scaife-front, nginx):
#   clones  the live clones in data-sources/ (scaife-viewer, port 8001)
#   oga     the translate_kit's OGA repo set at $SCAIFE_OGA_CORPORA (default
#           $SCAIFE_DATA_SOURCES/oga-corpora): the 2024 snapshot of canonical-greekLit,
#           First1KGreek and pta_data that Opera Graeca Adnotata annotated, built once
#           by scripts/build-oga-corpora.py from OGA's original_Greek_files.zip, and
#           the translations the kit's OGA queue exports into it (made from that text,
#           so OGA's treebank sentences align with them). Its viewer (scaife-viewer-oga,
#           port 8002) runs only when the set exists. Each set keeps its own ATLAS
#           database, search index and CTS directory.
# SCAIFE_CORPORA names the set the front door serves when the stack comes up; unset, the set it
# served last (sv-data/switch/served), or the clones. scripts/switch-corpora.sh switches later, in a
# second, without a rebuild.
CORPORA="${SCAIFE_CORPORA:-}"
case "$CORPORA" in
  clones|oga|"") ;;
  *) echo "ERROR: SCAIFE_CORPORA must be 'clones' or 'oga' (got '$CORPORA')" >&2; exit 1 ;;
esac

# Export so docker-compose.override.local.yml sees them via ${VAR}
# interpolation for the bind-mount source paths.
export SCAIFE_REPO_ROOT="$REPO_ROOT"
export SCAIFE_DATA_SOURCES="$DATA_SOURCES"
# The corpus-set toggle on the viewer's /corpora/ page (README "Corpus sets") writes its request into
# sv-data/switch, and scripts/switch-agent.sh on the host carries it out; started here, detached, once
# (a second start exits at once when one runs). SCAIFE_SWITCH_AGENT=off leaves it to the operator.
SWITCH_DIR="$REPO_ROOT/sv-data/switch"
mkdir -p "$SWITCH_DIR" "$REPO_ROOT/sv-data/logs"
# the viewer (UID 1000 in the container) writes its request here, the host user everything else
chmod a+rwx "$SWITCH_DIR" 2>/dev/null || true
if [ "${SCAIFE_SWITCH_AGENT:-on}" != "off" ]; then
  if command -v setsid >/dev/null 2>&1; then      # macOS has no setsid; nohup alone detaches it enough
    setsid nohup bash "$REPO_ROOT/scripts/switch-agent.sh" >> "$REPO_ROOT/sv-data/logs/switch-agent.log" 2>&1 < /dev/null &
  else
    nohup bash "$REPO_ROOT/scripts/switch-agent.sh" >> "$REPO_ROOT/sv-data/logs/switch-agent.log" 2>&1 < /dev/null &
  fi
fi

# Optional line-level audio packages (see README "Audio"). Any directory
# works; it is bind-mounted read-only at /host-audio. It is created if
# absent so the compose mount always has a source, and an empty directory
# simply means no audio.
AUDIO_SOURCES="${SCAIFE_AUDIO_SOURCES:-$DATA_SOURCES/audio}"
mkdir -p "$AUDIO_SOURCES"
export SCAIFE_AUDIO_SOURCES="$AUDIO_SOURCES"

# --- preflight ---
if ! command -v docker >/dev/null 2>&1; then
  cat <<EOF >&2
ERROR: Docker is not installed.

macOS:
  brew install --cask docker            # or https://www.docker.com/products/docker-desktop/
  # Launch Docker Desktop once so the daemon starts.

Linux (Debian/Ubuntu):
  curl -fsSL https://get.docker.com | sh
  sudo usermod -aG docker "\$USER"      # log out + back in so the group takes effect
  sudo systemctl enable --now docker

Linux (Fedora/RHEL):
  sudo dnf install -y docker docker-compose-plugin
  sudo systemctl enable --now docker
EOF
  exit 1
fi

if ! docker info >/dev/null 2>&1; then
  cat <<EOF >&2
ERROR: docker daemon not reachable.

macOS: launch Docker Desktop.
Linux: sudo systemctl start docker  (or check that you're in the 'docker' group;
       run 'id' to verify, and log out + back in if you were just added).
EOF
  exit 1
fi

# Compose v2 is only needed at the very LAST step of this script, so check it
# now rather than after a 30-45 min build.
if ! docker compose version >/dev/null 2>&1; then
  cat <<EOF >&2
ERROR: the Docker Compose v2 plugin is missing ('docker compose' not found).

macOS (Homebrew): the 'docker' formula ships only the CLI, and the separate
  'docker-compose' formula installs the plugin somewhere the CLI does not
  look. Install it and link it:
    brew install docker-compose
    mkdir -p ~/.docker/cli-plugins
    ln -sfn \$(brew --prefix)/lib/docker/cli-plugins/docker-compose \\
            ~/.docker/cli-plugins/docker-compose
  (Docker Desktop — 'brew install --cask docker' — bundles it already.)

Linux (Debian/Ubuntu):
  sudo apt-get install docker-compose-plugin
Linux (Fedora/RHEL):
  sudo dnf install docker-compose-plugin

Note: the standalone 'docker-compose' v1 binary is NOT sufficient — this
project uses 'docker compose' (v2) subcommand syntax.
EOF
  exit 1
fi

# --- deps + data fetch (idempotent) ---
# On a fresh checkout, deps/ and data-sources/ are empty because they're
# in .gitignore. Auto-fetch if anything critical is missing.
NEEDS_FETCH=0
for d in \
  "$REPO_ROOT/deps/morpheus-perseids" \
  "$REPO_ROOT/deps/morpheus-perseids-api" \
  "$REPO_ROOT/deps/lexica" \
  "$REPO_ROOT/deps/homer.opencommentaries.org" \
  "$REPO_ROOT/deps/pausanias.opencommentaries.org" \
  "$REPO_ROOT/deps/pindar.opencommentaries.org" \
  "$DATA_SOURCES/canonical-greekLit" \
  "$DATA_SOURCES/canonical-latinLit" \
  "$DATA_SOURCES/canonical-pdlrefwk" \
; do
  [ -d "$d" ] || NEEDS_FETCH=1
done
if [ "$NEEDS_FETCH" -eq 1 ]; then
  echo "[bootstrap] fetching missing deps + data (~3 GB, one-time)"
  bash "$REPO_ROOT/scripts/fetch-data.sh"
fi

for d in canonical-greekLit canonical-latinLit canonical-pdlrefwk; do
  if [ ! -d "$DATA_SOURCES/$d/data" ]; then
    echo "ERROR: expected $DATA_SOURCES/$d/data to exist after fetch" >&2
    exit 1
  fi
done
# A corpus directory that exists but holds nothing is never mounted: it is what docker leaves when a compose
# mount's source was missing (an empty, root-owned `<corpus>/data`), and a viewer started over it would serve
# the set without that corpus and say nothing. Required and optional corpora alike.
for d in canonical-greekLit canonical-latinLit canonical-pdlrefwk First1KGreek pta_data kit-texts; do
  if [ -d "$DATA_SOURCES/$d/data" ] && [ -z "$(ls -A "$DATA_SOURCES/$d/data" 2>/dev/null)" ]; then
    echo "ERROR: $DATA_SOURCES/$d/data exists but is empty (a bind mount's source docker made?); point SCAIFE_DATA_SOURCES at the real corpora or remove it" >&2
    exit 1
  fi
done

# --- the OGA set ---
# The second viewer's mounts come from the kit's OGA repo set, a data-sources-shaped
# directory (the snapshot's files hard-linked, __cts__.xml copies the kit's exports
# register into, the Latin and reference clones and kit-texts linked through). It is
# built once, never by this script: the kit exports into it, so rebuilding it here
# could delete the product. When the set exists its viewer runs (compose profile
# `oga`); when it does not, the clones alone are served, and SCAIFE_CORPORA=oga is
# an error.
OGA_CORPORA="${SCAIFE_OGA_CORPORA:-$DATA_SOURCES/oga-corpora}"
export SCAIFE_OGA_CORPORA="$OGA_CORPORA"
SETS="clones"
if [ -d "$OGA_CORPORA/canonical-greekLit/data" ] && [ -d "$OGA_CORPORA/First1KGreek/data" ] && [ -d "$OGA_CORPORA/pta_data/data" ]; then
  SETS="clones oga"
  export COMPOSE_PROFILES="oga"
elif [ "$CORPORA" = "oga" ]; then
  cat <<EOF >&2
ERROR: SCAIFE_CORPORA=oga but $OGA_CORPORA does not hold the set (canonical-greekLit, First1KGreek, pta_data).
Build the OGA repo set once from the unpacked original_Greek_files.zip of the
OGA v0.2.0 release (https://doi.org/10.5281/zenodo.14206061):
  python3 -I scripts/build-oga-corpora.py --oga <unpacked original_Greek_files> \
      --clones $DATA_SOURCES --out $OGA_CORPORA
or point SCAIFE_OGA_CORPORA at the directory that holds it (README "Corpus sets").
EOF
  exit 1
fi
for d in canonical-greekLit canonical-latinLit canonical-pdlrefwk First1KGreek pta_data kit-texts; do
  if [ "$SETS" != "clones" ] && [ -d "$OGA_CORPORA/$d/data" ] && [ -z "$(ls -A "$OGA_CORPORA/$d/data" 2>/dev/null)" ]; then
    echo "ERROR: $OGA_CORPORA/$d/data exists but is empty (a bind mount's source docker made?); repair the OGA set or remove it" >&2
    exit 1
  fi
done

# --- the front door ---
# sv-data/switch/served.conf names the viewer nginx forwards port 8000 to (deploy/front.conf
# includes it); `served` names the set in a word for the scripts and the viewer's /corpora/
# page; `available` lists the sets that run; `generation` counts the switches (the viewer adds
# it to the library's api_version, so a browser drops its cached library list on a switch).
# SCAIFE_CORPORA names the set; unset, the one served last stays, or the clones.
if [ -z "$CORPORA" ]; then CORPORA="$(cat "$SWITCH_DIR/served" 2>/dev/null || true)"; fi
case " $SETS " in *" $CORPORA "*) ;; *) CORPORA="clones" ;; esac
if [ "$CORPORA" = "clones" ]; then FRONT_UPSTREAM="scaife-viewer:8000"; else FRONT_UPSTREAM="scaife-viewer-$CORPORA:8000"; fi
printf 'set $served %s;\n' "$FRONT_UPSTREAM" > "$SWITCH_DIR/served.conf.tmp" && mv -f "$SWITCH_DIR/served.conf.tmp" "$SWITCH_DIR/served.conf"
echo "$CORPORA" > "$SWITCH_DIR/served"
echo "$SETS" > "$SWITCH_DIR/available"
[ -s "$SWITCH_DIR/generation" ] || echo 0 > "$SWITCH_DIR/generation"
# a front door already up (a bootstrap over a running stack) follows the record at once; compose leaves it as it is
if docker ps --format '{{.Names}}' 2>/dev/null | grep -qx scaife-front; then
  docker exec scaife-front nginx -s reload >/dev/null 2>&1 && echo "[bootstrap] the running front door now serves $CORPORA" || echo "WARNING: the running front door did not reload; scripts/switch-corpora.sh $CORPORA moves it" >&2
fi
echo "[bootstrap] corpus sets: $SETS; the front door (port 8000) serves $CORPORA"

# --- host-side staging ---
# Sentinels live under each set's ATLAS data dir (the compose override sets
# ATLAS_DATA_DIR to /sv-data/atlas for the clones and /sv-data/atlas-oga for the
# OGA set), following upstream's `SENTINEL_DIR=${ATLAS_DATA_DIR:-atlas_data}/sentinels`.
# Each set has its own ATLAS directory (database + sentinels), search index and CTS
# directory (the .scaife-viewer.json stubs and the mounts), so neither set's data
# work is ever redone for the other:
#   clones  sv-data/atlas      index scaife-viewer      stubs sv-data/cts
#   oga     sv-data/atlas-oga  index scaife-viewer-oga  stubs sv-data/cts-oga
mkdir -p "$SV_DATA/cts" "$SV_DATA/atlas" "$SV_DATA/atlas/sentinels"
if [ "$SETS" != "clones" ]; then
  mkdir -p "$SV_DATA/cts-oga" "$SV_DATA/atlas-oga" "$SV_DATA/atlas-oga/sentinels"
  # The dictionary, commentary and audio ingests fill Postgres tables shared by
  # every set, so the OGA set's sentinel directory inherits those three sentinels
  # from the clones when they have them (the corpus-bound ones — text repos,
  # ATLAS, search index — are never copied: each set builds its own).
  for sentinel in .dictionaries_ingested .commentaries_ingested .audio_ingested; do
    [ -f "$SV_DATA/atlas/sentinels/$sentinel" ] && [ ! -f "$SV_DATA/atlas-oga/sentinels/$sentinel" ] && cp "$SV_DATA/atlas/sentinels/$sentinel" "$SV_DATA/atlas-oga/sentinels/$sentinel"
  done
fi

stub_metadata() {
  local cts_dir="$1"    # the set's CTS directory on the host (sv-data/cts or sv-data/cts-oga)
  local sources="$2"    # the set's data-sources-shaped directory
  local repo_slug="$3"  # e.g. PerseusDL/canonical-greekLit
  local corpus="$4"     # directory name under $sources
  local dir="$cts_dir/${repo_slug//\//-}-local"
  local ref="local" sha="local"
  # a snapshot corpus names its source in /repos (ref "oga", sha = the snapshot directory)
  if [ -f "$sources/$corpus/.snapshot" ]; then
    ref="oga"; sha="$(cat "$sources/$corpus/.snapshot")"
  fi
  mkdir -p "$dir"
  cat > "$dir/.scaife-viewer.json" <<EOF
{
  "repo": "$repo_slug",
  "ref": "$ref",
  "sha": "$sha",
  "tarball_url": "local"
}
EOF
}

stage_set() {           # the stubs and the text-repos sentinel of one set: its CTS directory, its sources, its sentinel directory
  local cts_dir="$1" sources="$2" sentinels="$3"
  stub_metadata "$cts_dir" "$sources" PerseusDL/canonical-greekLit canonical-greekLit
  stub_metadata "$cts_dir" "$sources" PerseusDL/canonical-latinLit canonical-latinLit
  stub_metadata "$cts_dir" "$sources" PerseusDL/canonical-pdlrefwk canonical-pdlrefwk
  # Optional extra corpora (see README "Corpora"): mounted by the compose
  # override whenever the clone is present beside the Perseus ones.
  [ -d "$sources/First1KGreek/data" ] && stub_metadata "$cts_dir" "$sources" OpenGreekAndLatin/First1KGreek First1KGreek
  [ -d "$sources/pta_data/data" ] && stub_metadata "$cts_dir" "$sources" PatristicTextArchive/pta_data pta_data
  [ -d "$sources/kit-texts/data" ] && stub_metadata "$cts_dir" "$sources" translate_kit/kit-texts kit-texts
  # Tell the container's entrypoint the corpora are already in place —
  # skips `load_text_repos` and `slim_text_repos`.
  touch "$sentinels/.text_repos_loaded"
}

stage_set "$SV_DATA/cts" "$DATA_SOURCES" "$SV_DATA/atlas/sentinels"
[ "$SETS" != "clones" ] && stage_set "$SV_DATA/cts-oga" "$OGA_CORPORA" "$SV_DATA/atlas-oga/sentinels"

# Upstream re-runs load_text_repos whenever the content manifest's sha256
# differs from the stored one. Our corpora are bind-mounted and the manifest
# never changes, but an ABSENT hash also counts as a mismatch — which would
# send the entrypoint off to download tarballs from the URL "local" and fail.
# Pre-store the hash of the manifest the container will actually read.
MANIFEST="$SCAIFE_ROOT/data/content-manifests/local.yaml"
if [ -f "$MANIFEST" ]; then
  if command -v sha256sum >/dev/null 2>&1; then
    MANIFEST_HASH="$(sha256sum "$MANIFEST" | cut -d' ' -f1)"
  else
    # macOS has shasum, not sha256sum; the container uses sha256sum and both
    # produce the same digest for the same bytes.
    MANIFEST_HASH="$(shasum -a 256 "$MANIFEST" | cut -d' ' -f1)"
  fi
  echo "$MANIFEST_HASH" > "$SV_DATA/atlas/sentinels/.manifest_hash"
  [ "$SETS" != "clones" ] && echo "$MANIFEST_HASH" > "$SV_DATA/atlas-oga/sentinels/.manifest_hash"
else
  echo "WARNING: $MANIFEST missing; entrypoint may attempt a text-repo reload" >&2
fi

# --- .env ---
if [ ! -f "$SCAIFE_ROOT/deploy/.env" ]; then
  cat > "$SCAIFE_ROOT/deploy/.env" <<'EOF'
DEBUG=1
SECURE_SSL_REDIRECT=0
SITE_ID=1
LIBRARY_VIEW_API_VERSION=1
DATABASE_URL=postgres://scaife:scaife@sv-postgres:5432/scaife
SV_POSTGRES_HOST=sv-postgres
SV_POSTGRES_PORT=5432
SV_OPENSEARCH_HOST=sv-opensearch
SV_OPENSEARCH_PORT=9200
OPENSEARCH_HOSTS=sv-opensearch
OPENSEARCH_SNIFF_ON_START=0
OPENSEARCH_SNIFF_ON_CONNECTION_FAIL=0
GUNICORN_CMD_ARGS=--log-file=- --timeout=120 -w 2

# Search indexing (first boot of a corpus set, gated by its sentinel directory's .search_indexed: sv-data/atlas/sentinels, or sv-data/atlas-oga/sentinels).
# Default indexes the FULL corpus so /search/ works everywhere: ~779k (~1.24M with First1K and PTA)
# passages, measured under 6 min with 4 workers, ~1 GB OpenSearch index.
# For the quickest possible first boot instead, uncomment a sample size —
# search will then only cover that many passages.
#SV_INDEXER_LIMIT=1000
# Lower this on a small machine; 1 worker is roughly 10x slower.
#SV_INDEXER_MAX_WORKERS=4
EOF
  chmod 600 "$SCAIFE_ROOT/deploy/.env"
  echo "wrote $SCAIFE_ROOT/deploy/.env"
fi

# Tighten .env perms even if it existed already (contains DB creds).
chmod 600 "$SCAIFE_ROOT/deploy/.env" 2>/dev/null || true

# --- build the upstream image once, tag as base ---
# (upstream file, with two local changes: lint is opt-in behind RUN_LINT, and
#  urllib3 is pinned forward to a patched release)
# Our Dockerfile-local `FROM`s this tag and adds a non-root user.
#
# --target webapp matters. The Dockerfile's LAST stage is `search-index`, so
# an untargeted build would produce that instead: it downloads an *unpinned*
# `main` tarball from github.com/scaife-viewer/ogl-pdl-annotations at build
# time and sets LEMMA_CONTENT / TOKEN_ANNOTATIONS_PATH, changing what the
# indexer emits. We want the plain application image.
cd "$SCAIFE_ROOT"
# SCAIFE_NO_BUILD=1 starts from the images already on this machine (loaded with `docker load` on a machine without
# internet, or simply built before; README "Deploying the product elsewhere") and builds nothing.
if [ "${SCAIFE_NO_BUILD:-}" = "1" ]; then
  for img in scaife-viewer-base:latest deploy-scaife-viewer:latest deploy-morpheus:latest deploy-sv-opensearch:latest; do
    docker image inspect "$img" >/dev/null 2>&1 || { echo "ERROR: SCAIFE_NO_BUILD=1 but the image $img is not on this machine (docker load it, or run without SCAIFE_NO_BUILD)" >&2; exit 1; }
  done
  echo "[bootstrap] SCAIFE_NO_BUILD=1: using the images on this machine, building nothing"
  exec docker compose \
    -f deploy/docker-compose.yml \
    -f deploy/docker-compose.override.local.yml \
    up --no-build
fi
docker build --target webapp -t scaife-viewer-base:latest -f Dockerfile .

# --- bring it up ---
exec docker compose \
  -f deploy/docker-compose.yml \
  -f deploy/docker-compose.override.local.yml \
  up --build
