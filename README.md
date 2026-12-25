# Scaife Viewer — Local, Fully Offline Snapshot

Local Scaife Viewer instance for Ancient Greek + Latin reading, modified to
run **fully offline** with no runtime dependency on `services.perseids.org`
or `atlas.perseus.tufts.edu`. It is a fork, not the Scaife Viewer site: it
serves local copies of the open corpora, with the translate_kit's English
translations beside the Greek, facing-page PDFs, line-level audio and a
second corpus set (the Opera Graeca Adnotata snapshot), and shows a plain
block where the Scaife Viewer site shows the Perseus running man, so the two
are not mistaken for each other.

## Quick start

You need Docker with the Compose v2 plugin, `git`, `curl` and `python3`
("Requirements" has the install commands and the disk and memory figures;
"Deploying the product elsewhere" has the full dependency list).

**The viewer on the upstream corpora** (the open Greek and Latin texts as
published, no translations):

```
git clone <this repository> scaife-local && cd scaife-local
bash bootstrap.sh          # fetches ~3 GB, builds the images, indexes; 45-60 min the first time
```

Then open <http://localhost:8000/library/>. Details, timings and what each
step does: "Running it (fresh machine)".

**The product** (the corpora with the translations in them, the OGA set,
the audio): `corpora.conf` already names the forks the translations are
published in and the release that holds the OGA set, so one fetch brings both
sets with their translations; optionally fetch the audio, then start. The
steps, in order, are under "Deploying the product elsewhere".

```
git clone <this repository> scaife-local && cd scaife-local
bash scripts/fetch-data.sh                                        # deps + both corpus sets with the translations
bash scripts/fetch-audio.sh all                                   # optional, 4.4 GB
bash scripts/start-stack.sh oga                                   # or `bash bootstrap.sh`
```

Later: `bash scripts/stop-stack.sh` stops everything, `bash scripts/start-stack.sh`
brings it back, and the **Corpus set** page in the viewer (or
`scripts/switch-corpora.sh`) switches between the two sets in a second.

## Layout

- `scaife/scaife-viewer-2026-08-10-001/` — the main Django+Vue application (patched)
- `data-sources/` — Perseus CTS text corpora (`.gitignore`d; auto-fetched)
- `deps/` — cloned code dependencies (`.gitignore`d; auto-fetched)
- `sv-data/` — host-side working tree bind-mounted into the container (CTS staging + sentinels + ATLAS DB)
- `corpora.conf` — the text corpora to fetch, one per line with its git repository and branch: the three Greek corpora are the forks the translations are published in, the Latin and reference corpora the upstream repositories (see "Deploying the product elsewhere")
- `scripts/fetch-data.sh [--plan|--corpora]` — one-time fetch of everything in `deps/` and of the corpora in `corpora.conf` into `data-sources/`: git lines are cloned shallowly, archive lines (a corpus set published as a release asset, with its `sha256:` digest) are downloaded into `data-sources/.downloads/`, checked and unpacked (`--plan` says what would go where, `--corpora` fetches the corpora only); `scripts/test_fetch_data.py`
- `scripts/fetch-audio.sh` — optional: fetch line-by-line audio packages from the `audio-v1` release into the audio directory the viewers mount (`--where` names it; see "Audio"); `scripts/test_fetch_audio.py`
- `scripts/publish-release.sh <tag> "<title>" <file>...` — publishes files as the assets of a GitHub release with curl and a token (`GITHUB_TOKEN`), no browser or `gh` needed: draft, upload, size check, publish (see "Deploying the product elsewhere"); `scripts/test_publish_release.py`
- `scripts/build-oga-corpora.py` — builds the OGA corpus set, served by the second viewer (`scaife-viewer-oga`): the Greek texts as Opera Graeca Adnotata annotated them, in place of the live clones (see "Corpus sets")
- `scripts/switch-corpora.sh clones|oga` — moves the front door (port 8000) to the named set's viewer: both run all the time, so the switch takes about a second and rebuilds nothing (see "Corpus sets"); `scripts/test_switch_corpora.py`
- `scripts/switch-agent.sh` — the host side of the viewer's "Corpus set" page: carries out the switch the page requests (`sv-data/switch/request`) and reports in `sv-data/switch/status`; bootstrap.sh starts it (see "Corpus sets"); `scripts/test_switch_agent.py`
- `scripts/start-stack.sh [clones|oga]` — brings the stack up or back: runs bootstrap.sh detached and returns when the front door and every set's viewer answer, waiting first for any PDF backlog build (see "Stopping / restarting"); `scripts/test_start_stack.py`
- `scripts/stop-stack.sh` — stops every container with `docker compose down`, the OGA viewer included, with the variables the override file needs (see "Stopping / restarting"); `scripts/test_stop_stack.py`
- `scripts/pdf-backlog.sh <label> <out> <list>` — builds a PDF set's backlog beside the viewer in side containers; `--wait` and `--status` (see "PDF export")
- `scripts/check-blank-pages.py <folder or zip>` — reads every book of a set page by page and lists the blank pages that face text (a side that ran out of pages, or rendered nothing) (see "PDF export")
- `scripts/check-pdf-set.py <folder> [--list <urns>] [--builder <fingerprint>]` — checks a hand-over PDF set is complete, of one build code, measured within the margins and indexed whole before it is handed on, and names every passage a pairing rule acted on (notes as text, dashes, folded divisions) so a rule's reach is read before the hand-over (see "PDF export")
- `bootstrap.sh` — end-to-end Docker Compose bring-up (calls `fetch-data.sh` on first run)
- `deploy/docker-compose.override.local.yml` (inside the main app) — local overrides

Text corpora (Perseus/CTS content) live inside this tree at
`./data-sources/` (`$SCAIFE_DATA_SOURCES` defaults to that path). They are
bind-mounted read-only into the container. Nothing in the corpora is
downloaded at runtime, and the tree is fully self-contained.

> ### Everything is populated by default, including search
>
> A default install indexes the **entire corpus** — measured at 1,239,772 passages with First1K and PTA mounted (779,099
> passages in 5 min 42 s — so `/search/` works across every text from the
> first boot. Reading, library browse, 256,220 dictionary entries, 7,656
> commentary entries, and morphology are likewise complete.
>
> That full index is the bulk of the extra time on first boot and produces
> a ~1 GB OpenSearch index. **For the quickest possible start instead**,
> set a sample size before running `bootstrap.sh` — search will then cover
> only that many passages:
>
> ```
> echo 'SV_INDEXER_LIMIT=1000' >> scaife/scaife-viewer-2026-08-10-001/deploy/.env
> ```
>
> See [Search index coverage](#search-index-coverage) for the trade-off,
> how to check what you have, and how to change it later.

## Requirements

- **macOS** (Intel or Apple Silicon) or **Linux** (x86_64 or arm64) —
  the two platforms tested end to end. **Windows** should work via WSL2 but
  is **untested**; see "Windows notes" below before trying. Any other
  Docker-capable OS is fair game on the same terms.
- **Docker** (Engine 20.10+ with the Compose v2 plugin — comes bundled
  with Docker Desktop; on Linux it's `docker-compose-plugin` or newer).
- **Disk**: budget **~10 GB** free for the upstream corpora alone, **~25 GB**
  for the product with both corpus sets (see "Deploying the product
  elsewhere"). Measured on a completed x86_64 install with both sets:
  4.3 GB of images (the app image layers over the base, so they share most
  of their size), 5 GB of corpora (`canonical-greekLit` 1.1, `First1KGreek`
  1.8, `pta_data` 0.7, the Latin and reference clones 0.4, the OGA set 1.1),
  0.8 GB of deps (`lexica` alone is 480 MB), Docker volumes of 7.9 GB
  (Postgres plus OpenSearch with both sets' full text indexes; ~1 MB of index
  if you opt into a small sample), and a PDF cache that grows to ~3 GB when
  every book has been built. Call it ~22 GB at rest fully populated, plus
  headroom for intermediate build layers.
- **RAM allocated to Docker**: 4 GB minimum with one corpus set, 6 GB with
  both, 8 GB comfortable. Measured at rest with both sets: OpenSearch 1.2 GB,
  the two viewers 0.5 and 0.8 GB, the other three containers under 0.1 GB
  each.
  Docker Desktop users: Settings → Resources → Memory. On the WSL2 backend
  that slider does nothing — use `.wslconfig` (see "Windows notes"); under
  Colima, size the VM at `colima start` (see "macOS notes").
- **Internet during the first build only.** Everything is downloaded then
  and baked into images. Runtime is fully offline.

### Installing Docker

**macOS:**
```
brew install --cask docker            # then launch Docker Desktop once
# or: https://www.docker.com/products/docker-desktop/
```

Note the `--cask` — that's Docker Desktop, which bundles Compose. The
similarly-named `brew install docker` formula is the bare CLI and needs
extra wiring; see "macOS notes" below.

**Linux (Debian/Ubuntu):**
```
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker "$USER"       # log out + back in so it takes effect
sudo systemctl enable --now docker
```

**Linux (Fedora/RHEL):**
```
sudo dnf install -y docker docker-compose-plugin
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"       # log out + back in
```

**Windows (untested — see "Windows notes"):**
```
wsl --install                         # then reboot
winget install Docker.DockerDesktop   # or https://www.docker.com/products/docker-desktop/
# Docker Desktop → Settings → Resources → WSL Integration → enable your distro
```
Run everything from inside the WSL2 distro, not PowerShell.

## Running it (fresh machine)

```
# 1. Clone this repo somewhere.
git clone <this repo> scaife-local
cd scaife-local

# 2. One command. First run: ~15 min of cold image builds plus a one-time
#    ~3 GB fetch (the deps and the five corpora of corpora.conf), then the
#    search index of the full corpus (779k Perseus passages took 6 min with
#    4 workers; the five corpora hold 1.24M). Budget 45-60 min on slower
#    hardware or a thin network. Later starts take about a minute.
bash ./bootstrap.sh
```

That's it. When it prints `Container scaife-front Started` and each viewer's
`Listening at: http://0.0.0.0:8000`, open <http://localhost:8000/library/> in
your browser. Port 8000 is a small nginx front door that forwards to the viewer
of the corpus set in use; the viewers themselves answer on 8001 (the live
clones) and 8002 (the OGA snapshot, when that set exists). See "Corpus sets".

Everything is populated at this point, search included — the full-corpus
index is what accounts for the last few minutes before that line appears.

The bootstrap script:

1. Checks Docker is installed, the daemon is reachable, and the Compose v2
   plugin is present (all three fail fast, before any long work).
2. Runs `scripts/fetch-data.sh` if `deps/` or `data-sources/` are empty —
   clones the six open-license dependency repos (~620 MB shallow, of which
   `lexica` alone is 484 MB), fetches the Typst binary and the fonts for the
   PDF export, and clones the corpora named in `corpora.conf` (the three
   Greek forks with the translations and the two upstream Latin and
   reference repositories; shallow, measured ~3 GB).
3. Stages a writable `sv-data/` tree with sentinels so the container
   entrypoint skips its own tarball downloads.
4. Writes `deploy/.env` (mode 0600) if missing.
5. Builds `scaife-viewer-base:latest` from the upstream Dockerfile, using
   `--target webapp`. Four local changes to that file are documented in
   sections 9–12 below: lint made opt-in, `urllib3`/`gunicorn`/`certifi`
   pinned to patched releases (see §10-11 — the urllib3 and certifi
   overrides were removed on 2026-08-15 once the interpreter upgrade made
   them unnecessary), the base image moved to Python 3.12, and
   upstream's `setuptools==81.0` pin adopted.
6. Runs `docker compose up --build` which builds the hardened + morpheus
   images on top and starts everything.

On first boot the container's `deploy/entrypoint.sh` then does the one-time
data work, each step gated by a sentinel file in `sv-data/atlas/sentinels/` so it
never repeats: Django migrations → `prepare_atlas_db` → `ingest_dictionaries`
→ `ingest_commentaries` → OpenSearch indexing (the full corpus by
default). Delete the matching sentinel to force any one of them to run
again.

Optional environment overrides:

- `SCAIFE_DATA_SOURCES=<abs path>` — the corpora's location. Defaults to
  `./data-sources/` inside this repo. Override if you keep the corpora
  elsewhere; `scripts/fetch-data.sh` clones the missing ones there. A corpus directory that exists but is empty (what docker leaves
  when a mount's source was missing) stops the bootstrap with an error rather
  than serving the set without that corpus.
- `SCAIFE_BIND=0.0.0.0` — expose ports to your LAN. Defaults to `127.0.0.1`
  (loopback only). Bound to the LAN, the viewers accept any host name (a
  machine is reached by names the settings cannot know); on loopback only
  `localhost` and `127.0.0.1`. `SV_ALLOWED_HOSTS=name,name` adds names, for a
  reverse proxy of your own. See "Security hardening applied" below.
- `SCAIFE_CORPORA=clones|oga` — the corpus set the front door serves when the
  stack comes up (see "Corpus sets"); unset, the set it served last, or the
  clones. Both sets' viewers run whenever the OGA set exists at
  `SCAIFE_OGA_CORPORA=<abs path>` (default `$SCAIFE_DATA_SOURCES/oga-corpora`);
  without it the clones alone are served.
- `SCAIFE_CLONES_PORT`, `SCAIFE_OGA_PORT` — the viewers' own loopback ports
  (defaults 8001 and 8002); `SCAIFE_VIEWER_PORT` is the front door's (8000).

### Corpus sets: the live clones or the OGA snapshot

The three Greek corpora can be served from either of two sources; everything
else (Latin, reference works, `kit-texts`, audio) is the same in both.

- **`clones`** (default): `canonical-greekLit`, `First1KGreek` and `pta_data`
  as cloned under `data-sources/`, at whatever commit they are at.
- **`oga`**: the translate_kit's OGA repo set, a separate set of items: the
  2024 snapshot of the same three repositories that *Opera Graeca Adnotata*
  (OGA v0.2.0, Giuseppe Celano, Zenodo
  [10.5281/zenodo.14206061](https://doi.org/10.5281/zenodo.14206061), CC BY-SA
  4.0) tokenised, sentence-segmented and parsed, together with the translations
  the kit makes *from that text* (its OGA queue exports into this directory, as
  its Perseus queue exports into the clones). The point is OGA's treebank: its
  sentence division refers to these exact texts, so translations made from them
  can be aligned to it sentence by sentence (translate_kit
  `docs/SENTENCE_PLAN.md`). The clones' translations, made from newer text, are
  not part of this set. OGA ships it as
  `original_Greek_files.zip` (467 MB; 1.7 GB unpacked) inside its release
  archive, holding `canonical-greekLit-0.0.11376425141/`,
  `First1KGreek-1.1.11352615003/` and `pta_data-1.1.11363682704/`, each with
  the CapiTainS `data/` tree the CTS resolver reads. v0.2.0 (2024-11-24) is the
  latest release: Zenodo lists only v0.1.0 (2023) and v0.2.0, the GitHub
  repository's last commits (2025-03-27) touch the README and the chronology
  file, and the newer activity in the author's Leipzig GitLab is on the parser
  and lemmatiser models (2026-07), not a new corpus release (checked
  2026-12-08). Served from it, every
  passage in the viewer is byte for byte the text OGA's token, sentence and
  syntax layers refer to.

The set lives at `$SCAIFE_OGA_CORPORA` (default `data-sources/oga-corpora`,
here `~/data-sources/oga-corpora`), a directory shaped like `data-sources/`.
On a machine that lacks it, `scripts/fetch-data.sh` downloads it whole from
the release `corpora.conf` names (with the translations in it; "Deploying the
product elsewhere"). Here it is what `scripts/build-oga-corpora.py` built
**once** from the unpacked `original_Greek_files.zip`:

```
python3 -I scripts/build-oga-corpora.py \
    --oga ~/data-sources/oga/original_Greek_files/original_Greek_files \
    --clones ~/data-sources --out ~/data-sources/oga-corpora
```

- the snapshot's files are hard-linked (copied when a link is impossible),
  so the set costs no disk beyond the unpacked snapshot; every `__cts__.xml`
  is a copy, which the kit's exports then register their translations in, so
  the snapshot itself is never written;
- `canonical-latinLit`, `canonical-pdlrefwk` and `kit-texts` are symbolic
  links to the live clones, which OGA does not hold, relative (`../canonical-latinLit`
  when the set sits beside the clones) so the set points at its clones wherever the
  tree is put; `--relink --clones <dir> --out <set>` points an existing set's links
  at the clones again and touches nothing else;
- `--translations` can borrow kit translations into the set (`clones`: the
  live clones' translations, made from newer text; or a data-sources-shaped
  directory), each registered by inserting its `ti:translation` entry into
  the work's `__cts__.xml` copy and left out when the snapshot lacks the work.
  The default is `none`, and the viewer never borrows: the set carries what the
  kit made from the snapshot;
- an existing set is rebuilt only with `--replace`, and never when it holds
  kit translations the build did not put there: those are the product;
  `.corpus-set.json` holds the build report, each corpus's `.snapshot` file
  names its source, each corpus's `license.md` and `README.md` are copied from
  the snapshot beside its `data/`, and the set's own `README.md` says where
  everything came from and under what terms (written from the report; `--relink`
  refreshes all three on an older set). The `.scaife-viewer.json` stubs under `sv-data/cts-oga/`
  record `ref: oga` with that name as `sha` (the `/corpora/repos` endpoint
  reads the content manifest, not the stubs, so it still says `local`).

**Both sets are served at once, behind one front door.** `bootstrap.sh` starts a
viewer container per set, `scaife-viewer` for the clones (loopback port 8001) and
`scaife-viewer-oga` for the OGA set (port 8002, compose profile `oga`, turned on
when the set exists at `SCAIFE_OGA_CORPORA`), and `scaife-front`, an nginx
container on port 8000 that forwards every request to the viewer named in
`sv-data/switch/served.conf` (`deploy/front.conf`; the name is resolved per
request through Docker's DNS, so a viewer the kit's refresh restarts is found
again). `SCAIFE_CORPORA=clones|oga` names the set the front door serves at
start; unset, the set served last (`sv-data/switch/served`), or the clones.
Everything that exists only in the live clones (editions added since 2024, and
their translations) is absent from the OGA set by design.

`bash scripts/switch-corpora.sh clones` (or `oga`) moves the front door: it checks
the set's viewer runs and answers, rewrites `served.conf`, has nginx test it
(`nginx -t`; a reload alone only sends a signal) and reload, writes `served`, adds
one to `sv-data/switch/generation`, and returns 0 once the front door reports the
set (its `/corpora/status/` JSON), 1 when the viewer or the front door is not
running, nginx refuses the file, or the door did not follow within
`SWITCH_TIMEOUT` seconds (default 60); in the last two cases `served.conf` and
`served` are put back and nginx reloaded again, so the record always names the
set the door serves (only the generation stays counted). The door is polled on
`SCAIFE_VIEWER_PORT` (8000) unless `SCAIFE_URL` names another address. A
`bootstrap.sh` over a running stack reloads the running front door itself, so
`SCAIFE_CORPORA` moves the door at once as well. Nothing is rebuilt or
restarted, so a switch takes about a second and the
translate_kit's queues, whose refreshes talk to their own set's container, are
never disturbed; the kit's hand-over runs it between its two queues (its
`HANDOVER_BEFORE`) so the reader sees the set being worked on. The second
viewer costs about 650 MB of memory; Postgres and OpenSearch are shared.
`bash scripts/start-stack.sh [clones|oga]` brings the whole stack up or back
(bootstrap detached, waits for the front door and then for every set's viewer,
since the OGA viewer starts once the clones viewer is healthy, at most
`START_TIMEOUT` seconds, default 14400: a first boot indexes each set in turn;
see "Stopping / restarting").

Measured 2026-12-08 against the clones of that day (greekLit at 2026-11-02,
First1K at 2026-10-27, PTA at 2026-06-18), the build takes 0.4 s and gives:

| corpus | snapshot files | kit translations overlaid | left out (work not in the snapshot) |
|---|---|---|---|
| canonical-greekLit | 2,549 | 171 in 157 works | 6 |
| First1KGreek | 2,614 | 793 in 787 works | 2 |
| pta_data | 747 | 91 in 91 works | 1 |

How far the snapshot is from the clones: every Greek text file in the
greekLit snapshot differs from the clone's bytes (1,572 of 1,572; the 2024
files have CRLF line ends and the older `refsDecl`), 243 of 2,591 shared
First1K files and all 522 shared PTA text files differ; 19 First1K files
exist only in the snapshot; 223, 822 and 112 files exist only in the live
clones, of which 177, 795 and 92 are the kit's translations. All 2,477
merged `__cts__.xml` files parse.

**Each set keeps its own ATLAS database, search index and CTS directory**, so
neither set's data work is ever redone for the other. The compose override fixes
them per service (`ATLAS_DATA_DIR`, `OPENSEARCH_INDEX_NAME`, `CTS_LOCAL_DATA_PATH`):

| set | container, port | ATLAS directory (database + sentinels) | OpenSearch index | CTS directory (stubs + mounts) |
|---|---|---|---|---|
| `clones` | `scaife-viewer`, 8001 | `sv-data/atlas` | `scaife-viewer` | `sv-data/cts` |
| `oga` | `scaife-viewer-oga`, 8002 | `sv-data/atlas-oga` | `scaife-viewer-oga` | `sv-data/cts-oga` |

The first start of a set does that set's one-time data work (text repos,
`prepare_atlas_db`, the full search index: 10-20 minutes before its gunicorn
listens; the OGA set's measured 11.5 min on this machine); every later start
finds its sentinels and comes up in the usual 30-40 s. The OGA viewer starts
once the clones viewer is healthy, because the two share Postgres and a first
boot's migrations and dictionary, commentary and audio ingests must not run
twice at once; the OGA set's sentinel directory inherits those three ingest
sentinels from `sv-data/atlas/sentinels` since the ingests fill shared tables.
The PDF cache (`/sv-data/pdf`) is shared too: its key names each text's path,
and the two sets' paths differ, so a book is never served for the other set's
text. The content manifest and its hash are the same for both. The OpenSearch
template `scaife-viewer*` covers both indexes. Do not run `manage.py
cleanup_search_indices` in either container: it deletes every index but that
container's own. The kit's Perseus queue exports into the live clones and its
OGA queue into `oga-corpora`; each queue's `queue.json` names its own set's
container and port (`viewer.container`, `viewer.url`) and index (`viewer.index`,
checked against the container's `OPENSEARCH_INDEX_NAME`), so its refresh
(resolver cache cleared, that container restarted, the edition re-indexed, the
PDFs built) runs whatever the front door serves, and the front door's viewer is
simply unreachable for the twenty seconds its own restart takes.

**Measured (2026-12-08, this machine, 4 indexer workers).** The OGA set's first
start took 11.5 min (`prepare_atlas_db` 1.5 min, the full index into
`scaife-viewer-oga` 10 min). On the OGA set the library lists 446 text groups,
2,369 works and 4,796 versions (7.52 MB of `/library/json/`, against 7.62 MB on
the clones); the library search finds 6,794 passages for *Alexander* and 9,698
for βασιλεύς (6,906 and 9,758 on the clones, which hold editions the snapshot
lacks); the index holds 1,511,120 documents (1,553,696 in the clones' index).
Four sampled passages return byte-identical text from both sets (the files
differ in markup and line ends, not in the text served).

Host-side tests for the builder (invented corpora, no stack needed) and for the PDF backlog
launcher (a stub docker):

```
python3 -m unittest scripts/test_build_oga_corpora.py   # 8 tests
python3 -m unittest scripts/test_fetch_data.py           # 5 tests (the corpora list, --plan, an archive line unpacked once from a checked download, a wrong digest refused)
python3 -m unittest scripts/test_fetch_audio.py          # 2 tests (the package list and the destination rule)
python3 -m unittest scripts/test_pdf_backlog.py          # 5 tests
python3 -m unittest scripts/test_check_pdf_set.py        # 5 tests
python3 -m unittest scripts/test_check_blank_pages.py    # 3 tests
python3 -m unittest scripts/test_switch_corpora.py       # 6 tests (a stub docker and curl)
python3 -m unittest scripts/test_start_stack.py          # 6 tests
python3 -m unittest scripts/test_stop_stack.py           # 4 tests
python3 -m unittest scripts/test_compose_override.py     # 2 tests (both viewers get SCAIFE_BIND and SV_ALLOWED_HOSTS; 8001/8002 stay loopback); needs PyYAML, skips with a message without it
python3 -m unittest scripts/test_publish_release.py      # 5 tests (a stub curl: draft, upload, size check, publish, --replace, no token)
python3 -m unittest scripts/test_switch_agent.py         # 4 tests
```

**The toggle in the viewer.** The viewer's navigation has a **Corpus set** page
(`/corpora/`, `sv_pdl/localcorpora`) that names the set the front door serves
(`sv-data/switch/served`; on a viewer's own port, 8001 or 8002, it says which set
that address serves directly as well) and offers a button to switch to the other
when both run (`sv-data/switch/available`, written by `bootstrap.sh`). A container
cannot move the front door, so the button writes a request into the shared folder
`sv-data/switch/` (`request`: `<set> <serial>`), and `scripts/switch-agent.sh` on
the host, which bootstrap.sh starts detached (once; `SCAIFE_SWITCH_AGENT=off`
leaves that to the operator), runs `scripts/switch-corpora.sh <set>` for it and
writes `sv-data/switch/status` (`state=idle|switching|served|failed`, `set`,
`serial`, `message`, `time`), touching `heartbeat` every 5 s. The page polls
`/corpora/status/` (JSON of the folder) every 2 s and reloads when the requested
set is served, about a second later; without a live heartbeat its button is
disabled and it says how to start the agent. An agent that starts over a status
left at `switching` (the last agent stopped while a switch ran) reports it as
failed, so the page never waits on it for ever; one agent runs per folder
(`agent.pid`, checked to be a switch agent, so a pid a reboot gave to something
else does not block the start). The folder is made writable for everyone by
`bootstrap.sh`, since the viewer writes its request as UID 1000 and the host user
the rest; a folder the viewer cannot write answers the button with a 503 that
says so. The reader keeps the library list in
the browser while the server's `api_version` is not above the one it stored, so
`/library/json/info` is served by `sv_pdl.localcorpora` with the switch
generation added to `LIBRARY_VIEW_API_VERSION`, and the list is fetched again
from the set now served. `SCAIFE_CORPORA_SWITCH=off` in the viewer's environment
makes the page read-only for a shared deployment. Tests:
`sv_pdl/tests/test_localcorpora.py` (in the container),
`scripts/test_switch_agent.py` (host, a stub switch command).

### macOS notes

Docker Desktop works out of the box. Two gotchas if you installed Docker
via Homebrew instead:

- **`docker: unknown command: docker compose`.** The `docker` formula ships
  only the CLI; the Compose v2 plugin comes from the separate
  `docker-compose` formula, which Homebrew installs to
  `/opt/homebrew/lib/docker/cli-plugins/` — a directory the Docker CLI does
  not search. `bootstrap.sh` preflights this and stops immediately with the
  fix, but the link is worth doing up front:
  ```
  brew install docker-compose
  mkdir -p ~/.docker/cli-plugins
  ln -sfn /opt/homebrew/lib/docker/cli-plugins/docker-compose ~/.docker/cli-plugins/docker-compose
  docker compose version     # should print v2.x or later
  ```
  (On Intel Macs the Homebrew prefix is `/usr/local` rather than
  `/opt/homebrew`.)
- **[Colima](https://github.com/abiosoft/colima) as the daemon.** Works
  fully, including the `NET_ADMIN` firewall layer. The VM's memory *is* the
  "RAM allocated to Docker" figure under Requirements above, and Colima's
  default is well under the 4 GB minimum, so size it explicitly:
  ```
  colima start --cpu 4 --memory 6 --disk 60
  colima list      # verify MEMORY before running bootstrap
  ```
  (Verified on a 6-CPU / 12 GiB / 100 GiB aarch64 Colima VM.)
  Both Linux gotchas below are moot under Colima: virtiofs maps bind-mount
  ownership so the UID-1000 mismatch never appears (your macOS UID is
  typically 501), and Colima's in-VM daemon is rootful so `cap_add:
  NET_ADMIN` is granted normally.

### Linux notes

Most Linux distros work out of the box. The host scripts (`bootstrap.sh`,
`scripts/*.sh`) call `docker` directly when it answers and otherwise through
`sg docker -c`, so a user who is in the `docker` group but has not logged in
again since still gets through. Three occasional gotchas:

- **SELinux (Fedora / RHEL / Rocky):** bind mounts may be blocked with
  "Permission denied". Fix by adding `:z` to each host-side bind mount in
  `scaife/scaife-viewer-2026-08-10-001/deploy/docker-compose.override.local.yml`
  — e.g. `- ${SCAIFE_REPO_ROOT}/sv-data:/sv-data:z`. This relabels the
  files with a shared SELinux context so the container can read/write them.
- **Host UID mismatch:** the container runs gunicorn as UID 1000. If your
  host user is not UID 1000, the container may fail to write into
  `sv-data/` (the sentinel/atlas dir). Check with `id -u`; if you're not
  1000, either `chown -R 1000:1000 sv-data/` on the host, or edit
  `Dockerfile-local` to `adduser -u <your-uid>` and rebuild. `sv-data/switch`
  is written by both sides (the viewer's request, the host's status and
  record), so `bootstrap.sh` makes that one folder writable for everyone;
  after a `chown` of `sv-data/` the host user still writes there.
- **Rootless Docker:** `cap_add: NET_ADMIN` needs the rootless daemon to
  have `CAP_NET_ADMIN` in its bounding set. If bootstrap fails during the
  `entrypoint-locked.sh` step with `iptables: Permission denied`, either
  run as root Docker or drop the firewall layer (comment out the
  `cap_add`, `user: "0"`, and `entrypoint:` lines in the override — you
  still have the widget patches + DNS block as defenses).

### Windows notes (UNTESTED)

**Nobody has run this stack on Windows end to end.** Everything below is
reasoned from how the pieces work, not from a successful run — treat it as
a starting point, and please correct this section once you've done it.

The intended path is **WSL2 + Docker Desktop with the WSL2 backend**, with
`bootstrap.sh` run from inside the WSL2 distro. Four things are worth
getting right before you start:

- **Run it from WSL2, not PowerShell / CMD / Git Bash.** `bootstrap.sh` is
  bash, and it exports `SCAIFE_REPO_ROOT` as a POSIX path that the compose
  file interpolates directly into bind-mount sources. Git Bash's MSYS path
  translation mangles those into Windows paths, and the mounts will not
  resolve. In Docker Desktop, enable Settings → Resources → WSL Integration
  for your distro so `docker` works inside it.
- **Clone into the WSL2 filesystem, not `/mnt/c/`.** Put it at something
  like `~/git/scaife-local`. The corpora bind mounts see heavy small-file
  I/O (~745 MB across the three CTS repos), and mounts served out of
  `/mnt/c` cross the drvfs boundary — the usual result is a drastic
  slowdown, and Linux ownership/permission semantics there differ from the
  native ext4 the containers expect.
- **Line endings.** `deploy/entrypoint.sh` is read by `/bin/sh` inside a
  Linux container, so a CRLF checkout breaks it with
  `$'\r': command not found`. The `.gitattributes` in this repo pins `*.sh`
  (and Dockerfiles / compose YAML) to `eol=lf`, so a default
  `core.autocrlf=true` checkout is already safe. If you obtained this tree
  some other way — a zip, a file copy off a Windows share — verify before
  building: `file deploy/entrypoint.sh` should say `ASCII text`, *not*
  `with CRLF line terminators`.
- **Memory is set in `.wslconfig`, not the Docker Desktop slider.** On the
  WSL2 backend, Docker Desktop's Settings → Resources → Memory control is
  inactive; the limit comes from `%UserProfile%\.wslconfig`. To meet the
  4 GB minimum from Requirements:
  ```ini
  [wsl2]
  memory=6GB
  processors=4
  ```
  Then `wsl --shutdown` from PowerShell and restart Docker Desktop.

Two further notes, both unverified:

- The WSL2 default user is normally UID 1000, which happens to match the
  container's `scaife` user — so the "Host UID mismatch" gotcha above
  likely does *not* apply.
- The `cap_add: NET_ADMIN` firewall layer needs the WSL2 kernel to honour
  the container's `iptables` calls. If `entrypoint-locked.sh` fails there,
  fall back exactly as described in the rootless-Docker bullet above.

Browsing works normally: `SCAIFE_BIND` defaults to `127.0.0.1`, and WSL2
forwards localhost, so <http://localhost:8000/library/> resolves from a
Windows browser.

The bootstrap script derives its own root from `$(dirname "$0")` and
exports `SCAIFE_REPO_ROOT` for the compose file, so nothing here is
pinned to a specific home directory. The whole tree can be moved or
renamed freely.

### Running the tests

```
bash scripts/run-tests.sh                      # 123 unit tests; must be green
bash scripts/run-tests.sh --integration        # 160 tests; adds live-service checks
bash scripts/run-tests.sh sv_pdl.tests.test_refs   # one module
bash scripts/run-morpheus-tests.sh             # 28 rspec examples in the morpheus image
```

The stack must be up. Tests live in
`scaife/scaife-viewer-2026-08-10-001/sv_pdl/tests/` and exist to make
**dependency upgrades observable** — they assert the offline patches are
still in force (URLs resolve to the local views, templates fetch nothing
from CDNs), the JSON contracts the Vue frontend depends on, and the
Unicode/ordering invariants behind dictionary lookup and commentary
matching. See "What the test suite covers, and what it does not" in
[`UPGRADE-IMPACT.md`](UPGRADE-IMPACT.md) — a green suite means the local
patches survived, not that the whole app works.

#### Vendored upstream packages

`scaife-viewer-core` and `scaife-viewer-atlas` live in
`scaife/scaife-viewer-2026-08-10-001/packages/` rather than being fetched
from GitHub at build time. They supply the CTS resolver, reader, library,
search indexer and the ATLAS GraphQL layer, and both pin `Django<3`, so
nothing above them could move to a supported Django while those pins were
external metadata. See `packages/README.md` for provenance, the local
changes, and the dependency delta; `DJANGO-UPGRADE.md` §10 for why.

Their own test suites run against a recorded baseline:

```
bash scripts/run-vendored-tests.sh            # both packages
bash scripts/run-vendored-tests.sh --verbose atlas
```

Upstream's suites do **not** pass cleanly at these refs and did not before
vendoring — core is 4 passed / 1 failed, atlas 12 passed / 7 failed. The
script fails if those counts move in either direction, so an edit to
`packages/` that breaks something new shows up immediately. The individual
failures, including one real latent bug in atlas's exemplar handling, are
documented in the script's header.

#### Golden-file regression tests

Three of the suites compare against committed snapshots rather than
hand-written expectations, because the code they cover is large, untested
upstream, and about to be rewritten by the Django/graphene upgrade:

| Suite | Golden file | Covers |
|---|---|---|
| `test_schema_contract.py` | `golden/atlas_schema.json` | the whole GraphQL schema — 80 types, 391 fields |
| `test_passage_contract.py` | `golden/passages.json` | CTS rendering of 7 passages: text, HTML, word tokens, navigation |
| `test_morpheus.py` | `golden/morpheus.json` | morphological analysis of 29 Greek and Latin words, at three layers: the service's RDF/JSON, nokogiri's XML, and the `/morpheus/` view |

`golden/atlas_schema.graphql` is the printed SDL, kept for human review; no
test asserts on it. Regenerate after an *intended* change:

```
bash scripts/capture-golden.sh            # all three
bash scripts/capture-golden.sh schema     # or just one
bash scripts/capture-golden.sh passages
bash scripts/capture-golden.sh morpheus
```

Read the resulting diff before committing it. An unreviewed golden refresh
is indistinguishable from the regression the file exists to catch — a
removed GraphQL field or a shifted token offset silently blanks part of the
reader rather than raising. The passage suite is tagged `integration`
because it reads the mounted corpora; the morpheus suite because it calls
the running analyser.

The morpheus golden exists specifically because that service is the only
non-Python part of the stack and neither of its source repositories is
tracked here — so a Ruby, nokogiri or libxml2 change has nothing else
standing in its way. It is what verified that moving Ruby 3.0.2 → 3.4.10
and nokogiri 1.14.3 → 1.19.4 left every analysis byte-identical.

`--integration` is **fully green** as of 2026-08-15. It previously carried
one deliberate expected failure — a 7.x `elasticsearch` client driving an
8.x server, which the client's `<8` cap could not escape. That was fixed
at the root by moving to OpenSearch (which forked from Elasticsearch 7.10,
the client's own API generation), not by relaxing the test. A failure here
now means something is actually wrong.

### Lint is not part of the build

Upstream's Dockerfile ran `npm run lint`, `flake8 sv_pdl` and `isort -c` as
build steps, so an unused import failed the entire image build. Those three
steps are now opt-in:

```
bash scripts/lint.sh          # flake8 + isort (seconds, no rebuild)
bash scripts/lint.sh --js     # also eslint (pulls the node build stage)
bash scripts/lint.sh --fix    # apply isort ordering in place
```

To restore the old behaviour and gate the image on lint again:

```
docker build --build-arg RUN_LINT=1 -t scaife-viewer-base:latest -f Dockerfile .
```

`npm run unit` (the frontend unit tests) still runs in the build; only the
style checks were made optional.

### Dependency and upgrade documentation

- [`SBOM-2026-08-15.md`](SBOM-2026-08-15.md) — current dated inventory:
  every installed package, EOL status and confirmed CVEs, plus which
  dependencies the platform upgrade has just unblocked. Regenerate the
  raw version data with `bash scripts/sbom-refresh.sh`.
  [`SBOM-2026-08-13.md`](SBOM-2026-08-13.md) is the superseded
  pre-upgrade snapshot, kept as the record the upgrade was planned against.
- [`UPGRADE-IMPACT.md`](UPGRADE-IMPACT.md) — what it would take to move to
  current Django/Python/Postgres, and the Elasticsearch → OpenSearch swap
  (now done — see its "Elasticsearch 8 → OpenSearch" section).
- [`DJANGO-UPGRADE.md`](DJANGO-UPGRADE.md) — a deeper, measured analysis of
  the Django 2.2 → 5.2 LTS path specifically: what had to be forked, what
  actually breaks, and the numbered work items (§10) with their status.
- [`DJANGO-3.2-PLAN.md`](DJANGO-3.2-PLAN.md) — the execution plan for the
  next step, Django 2.2 → 3.2 LTS: measured version matrix, ordered work
  items, the golden diff each one is allowed to produce, and the decisions
  needed before starting.

Short version: five of six platform components are past end of life, and
`scaife-viewer-core` hard-pinned `Django<3.0`, so there was no incremental
upgrade path without forking upstream. That fork happened on 2026-08-14 —
both packages are now vendored under `packages/` and the pins are editable.
Read those documents before attempting any dependency bump.

### Expected first-boot log noise

Two things scroll past that look like failures and are not:

- **`toc error: urn:cts:latinLit:phi0474.phi051.perseus-eng1 has an invalid
  refsDecl`** — a handful of Perseus texts (mostly Cicero, `phi0474`) ship
  malformed `refsDecl` metadata upstream. The affected editions are skipped;
  every other text loads. Not caused by anything local.
- **OpenSearch JVM warnings at boot** — `Using incubator modules:
  jdk.incubator.vector`, `A terminally deprecated method in java.lang.System
  has been called`, `System::setSecurityManager has been called`, and
  `Disabling OpenSearch Security Plugin`. All expected: the last is our own
  `DISABLE_SECURITY_PLUGIN=true` (safe only behind the loopback binding), and
  the rest are the JVM complaining about OpenSearch's own bootstrap code.

A genuinely failed boot looks different: a Python `Traceback`, a
`CommandError`, or the `scaife-viewer` container exiting non-zero. The
success line to wait for is:

```
scaife-viewer | [INFO] Listening at: http://0.0.0.0:8000
```

### Stopping / restarting

To stop the stack cleanly:

```
SCAIFE_DATA_SOURCES=<abs path to data-sources> bash scripts/stop-stack.sh
```

It runs `docker compose down` with the compose files, the `oga` profile (so the
OGA viewer, which runs under that profile, goes too) and every variable the
override file reads (`SCAIFE_REPO_ROOT`, `SCAIFE_DATA_SOURCES`,
`SCAIFE_OGA_CORPORA`, `SCAIFE_AUDIO_SOURCES`, defaulted as `bootstrap.sh`
defaults them); a bare `docker compose down` needs all of them set by hand,
since an unset one is an error for compose (`scripts/test_stop_stack.py`). PDF
backlog builds (`scripts/pdf-backlog.sh`) are waited for first. Or just Ctrl-C
the foreground `bootstrap.sh` — it uses `exec` for compose so the signal
propagates. Data is persistent in Docker volumes (`sv-postgres-17-data`,
`sv-opensearch-data`) — the next `bootstrap.sh` comes back with the same DB +
search index. To bring the stack back without staying attached,
`bash scripts/start-stack.sh [clones|oga]` runs the bootstrap detached (log
under `sv-data/logs/`) and returns when the front door and every set's viewer
answer. The host's
switch agent (`scripts/switch-agent.sh`) keeps running across a stop; it does
nothing until the stack is back.

### Applying updates

If you edit any of the frontend (`static/src/js/**`), templates, or Python
source, `bootstrap.sh` will rebuild the affected Docker layers
automatically — no separate step needed. The upstream image is cached
until the source in the static-build stage actually changes.

### API access

Once the app is running:

- Interactive Swagger UI: <http://localhost:8000/api/docs/>
- Machine-readable OpenAPI 3.0 spec: <http://localhost:8000/api/openapi.json>

Both are served from local static assets — no external CDN.

## Deploying the product elsewhere

The product is the viewer with the translate_kit's translations in it. It has
three parts, and only the first is this repository:

| part | what | where it is on the machine that made it |
|---|---|---|
| the viewer | this repository: the forked app, the compose files, `bootstrap.sh`, the scripts | the clone of this repository |
| the corpora | the Greek texts **with the translations in them**: the kit writes each translation as a TEI file beside its Greek (`*.kit-eng1.xml`, …) and registers it in the work's `__cts__.xml`, so a corpus directory *is* the product | the `clones` set in `data-sources/` (`canonical-greekLit`, `First1KGreek`, `pta_data`: git clones of forks, the translations uncommitted until their owner commits them; the kit never commits), the `oga` set in `data-sources/oga-corpora` (a plain directory the builder wrote, 1.1 GB, not a repository), and `data-sources/kit-texts` (a plain directory) |
| the dependencies | `deps/` (lexica, Morpheus, commentaries, Typst, fonts: ~0.8 GB, all fetched by `scripts/fetch-data.sh` from pinned public sources) and the Docker images (built from source with internet) | fetched and built on each machine |

Measured 2026-12-24: 1,065 translations in the clones set (177 + 796 + 92 by
corpus) and 1,695 in the OGA set (744 + 855 + 96). The kit itself, its models
and a GPU are **not** part of a deployment: the translations are finished
files, and the TEI header of each carries its quality figures (translate_kit
`GREEK_PLAN.md`).

**1. Publish the data.** On the machine that made it:

- commit and push the three forks (`data-sources/canonical-greekLit`,
  `First1KGreek`, `pta_data`): the new `*.kit-*.xml` files and the edited
  `__cts__.xml` files are the translations and their registration.
  `corpora.conf` names these forks and their branches, so a clone of this
  repository fetches the translations as they stand at the last push; after
  a new batch of translations, push the forks again;
- make `data-sources/oga-corpora` a repository too (`git init`, commit, push;
  1.1 GB; its `README.md` (provenance, licences, what was added), its
  `.corpus-set.json`, each corpus's `.snapshot` and the corpora's own
  `license.md` and `README.md` travel with it; its links to the Latin,
  reference and `kit-texts` corpora are relative, so they point at the clones
  beside it wherever the tree is cloned; a set built before the notices or
  when those links were absolute is brought up to date with
  `python3 -I scripts/build-oga-corpora.py --relink --clones <data-sources> --out <the set>`),
  or publish it as an archive: it packs to about 290 MB
  (`tar -czf oga-corpora-v1.tar.gz oga-corpora` in `data-sources/`, with
  `sha256sum oga-corpora-v1.tar.gz > oga-corpora-v1.tar.gz.sha256`), well
  under GitHub's 2 GB per release asset, and
  `GITHUB_TOKEN=<token> bash scripts/publish-release.sh oga-v1 "OGA corpus set v1" <the two files>`
  puts both on a release of this repository as the audio packages are. Done:
  release `oga-v1` holds `oga-corpora-v1.tar.gz` (286 MB, sha256
  `508190b8…`), and `corpora.conf` names it as an archive line, so
  `fetch-data.sh` downloads, checks and unpacks it into
  `data-sources/oga-corpora` on a machine that lacks the set. A new batch of
  OGA translations means a new archive, a new release tag and a new line
  (Zenodo is the other home; the OGA corpus itself lives there);
- `data-sources/kit-texts` the same way: release `kit-texts-v1` holds
  `kit-texts-v1.tar.gz` (1.3 MB, the Muqaddimah edition and its translation),
  named in `corpora.conf` as an archive line; a re-export by the kit means a
  new archive and tag;
- the corpora are CC BY-SA 4.0 except the Patristic Text Archive, whose files
  each name their own licence in the TEI header, some of its non-Greek versions
  non-commercial (see "Licenses"); the forks keep the corpora's licence files
  and the OGA set carries copies of them.

**2. On the target machine.**

```
# Docker (Engine 20.10+ with the Compose v2 plugin; "Requirements" above), git, curl, tar, python3
git clone <this repository> scaife-local && cd scaife-local
bash scripts/fetch-data.sh --plan    # what goes where (corpora.conf names the forks and the releases of step 1)
bash scripts/fetch-data.sh           # deps + the corpora (shallow clones) + the OGA set and kit-texts (release archives); ~5 GB
bash scripts/fetch-audio.sh all      # optional: the 15 line-level audio packages, 4.4 GB (see "Audio")
bash scripts/start-stack.sh oga      # or `bash bootstrap.sh` attached; `clones` serves the live set first
```

`SCAIFE_DATA_SOURCES=<abs path>` puts the corpora elsewhere (every script
takes it). The first boot builds the images (~15 min with internet), then
each viewer indexes its set for search (~6 min each here with four indexing
workers; the OGA viewer starts once the clones viewer is healthy): budget
45–90 min; `start-stack.sh` returns when the front door and both viewers
answer. Open <http://localhost:8000/library/>. PDFs are built on demand (the
first open of a book takes seconds to a few minutes) into `sv-data/pdf/`;
that cache does not travel (it is keyed by the texts' file times), so either
let it fill, build it ahead with `scripts/pdf-backlog.sh` (hours for a whole
set), or hand out the review archive the kit's `scripts/deliver.py` makes.

**3. What a deployment needs.**

| need | detail |
|---|---|
| host OS and tools | Linux or macOS (Windows under WSL2, untested); `bash`, `git`, `curl`, `tar`, `unzip`, `python3` 3.8+ (standard library only), `sha256sum` or `shasum`, `ps`; `setsid` where it exists (the scripts fall back to `nohup` without it) |
| Docker | Engine 20.10+ with the Compose v2 plugin, 25 GB of disk and 6–8 GB of memory for both sets ("Requirements"); the scripts reach the daemon directly or through `sg docker` |
| network | internet during `fetch-data.sh` and the first image build only (GitHub, PyPI, npm, the Typst and font releases); runtime is offline, and nothing is fetched by the running viewer |
| a machine without internet | build the images on a connected machine of the same architecture and carry them: `docker save scaife-viewer-base:latest deploy-scaife-viewer:latest deploy-scaife-viewer-oga:latest deploy-morpheus:latest deploy-sv-opensearch:latest postgres:17-alpine nginx:1.28-alpine \| gzip > scaife-images.tgz`, then `docker load` on the target, copy `deps/` and the corpora, and start with `SCAIFE_NO_BUILD=1 bash scripts/start-stack.sh` (bootstrap then checks the images are present and runs `compose up --no-build`) |
| ports | 8000 (the front door), 8001 and 8002 (the viewers, loopback only), 1500 (Morpheus); all on `127.0.0.1` unless `SCAIFE_BIND=0.0.0.0`, which also makes the viewers accept any host name ("Security hardening applied", 1) |
| a shared machine | the corpus set is one choice for every reader (the front door serves one set): put `SCAIFE_CORPORA_SWITCH=off` in the viewer's environment so the Corpus set page is read-only, choose the set with `SCAIFE_CORPORA` or `scripts/switch-corpora.sh`, and give readers who want the other set its own port (8001 or 8002, through a reverse proxy of your own, with `SV_ALLOWED_HOSTS` naming the host your proxy presents: the stack has no TLS and no accounts) |
| audio (optional) | the 15 packages of the `audio-v1` release (4.4 GB down, the same on disk) fetched before the first start, or ingested by hand after ("Audio"); the bundled Homeric Hymn sample needs nothing |
| not needed | the translate_kit, Ollama, the models, a GPU |

## Offline architecture

Six containers (five without the OGA set). Images are compiled from source for
whatever architecture your machine reports (arm64 or x86_64), except the two
official ones. No image pulls from Docker Hub at runtime.

| Container | Role | Source |
|---|---|---|
| `scaife-front` | nginx front door on port 8000, forwarding to the viewer of the corpus set in use (see "Corpus sets") | official image `nginx:1.28-alpine`, `deploy/front.conf` |
| `scaife-viewer` | Django + Gunicorn + built Vue bundle, the live clones (port 8001) | `scaife/scaife-viewer-2026-08-10-001/Dockerfile` |
| `scaife-viewer-oga` | the same image serving the OGA snapshot (port 8002; only when the set exists) | the same |
| `morpheus` | Perseids Morpheus (C) + Ruby Sinatra JSON API | `deps/morpheus-combined/Dockerfile` |
| `sv-postgres` | Postgres 17 (Perseus data + ATLAS DB + local dictionaries + local commentaries) | official image |
| `sv-opensearch` | OpenSearch 2.19.2 (text search index), `analysis-icu` plugin added | `Dockerfile-opensearch` in the app |

### Features and what backs each

| Feature | Endpoint | Data path | Offline? |
|---|---|---|---|
| Read Greek/Latin texts (and the kit's Arabic Muqaddimah) | `/reader/…`, `/library/passage/…` | CTS resolver → mounted `canonical-greekLit`/`-latinLit`/`-pdlrefwk`, plus `First1KGreek`, `pta_data` and `kit-texts` when those directories are present | ✓ |
| Library browse | `/library/`, `/library/json/` | CTS resolver | ✓ |
| Text search | `/search/` | OpenSearch — full corpus indexed on first boot (1,239,772 passages with First1K and PTA; 779,099 for the three Perseus corpora alone) | ✓ |
| **Morphology** (form → lemma) | `/morpheus/?word=…&lang=…` | `morpheus` container | ✓ |
| **Dictionaries** (LSJ, Middle Liddell, Lewis & Short) | `/library/dictionaries/…` | Postgres via `sv_pdl/localdict` app | ✓ |
| **Commentaries** (Nagy et al. on Homer/Pausanias/Pindar) | `/library/commentaries/…/json/` | Postgres via `sv_pdl/localcomm` app | ✓ |
| **Audio** (line-by-line readings; Hesiod staged, see "Audio") | `/library/audio/…/json/`, `/library/audio/clip/<pkg>/<urn>/<ref>/` | Postgres via `sv_pdl/localaudio` app + mp4 files on the `/host-audio` mount | ✓ |
| **PDF export** (a whole work as a facing-page book, source left, translation right; see "PDF export") | `/library/pdf/<edition>/with/<translation>/`, `/library/pdf/<edition>/` | `sv_pdl/localpdf` app: the CTS resolver and `tei.xsl`, Typst and the fonts on the `/opt/typst` and `/opt/fonts` mounts, built files under `/sv-data/pdf` | ✓ |

### Search index coverage

**The default is a full index.** First boot runs the indexer with no
`--limit`, so every passage is searchable. This is a deliberate departure
from upstream, whose entrypoint hard-coded `--limit=1000`.

Check what you actually have at any time:

```
curl -s localhost:9200/scaife-viewer/_count
# {"count":779099,...}  <- full corpus (1239772 with First1K and PTA mounted)
# {"count":1000,...}    <- a sample; search will miss most texts
```

#### Opting into a sample instead

If you want the fastest possible first boot and don't need working search,
set a passage cap in `deploy/.env` **before** the first `bootstrap.sh`:

```
echo 'SV_INDEXER_LIMIT=1000' >> scaife/scaife-viewer-2026-08-10-001/deploy/.env
```

The trade-off: the capped passages are whichever ones the indexer walks
first, not a curated or representative selection, so coverage is arbitrary
with respect to what a reader is likely to look up. The observable symptom
is a search for a word that appears in the open text returning nothing —
the passage was not indexed, rather than search failing.
Reading, browse, dictionaries, commentaries, and morphology are unaffected
either way.

`SV_INDEXER_MAX_WORKERS` (default 4) is the other lever — lower it on a
small machine, at roughly 10x the runtime for a single worker.

#### Changing it later

Already installed, and want to switch? The `.search_indexed` sentinel means the
entrypoint will not re-index on its own — **changing `.env` alone does
nothing to an existing install.** Either re-run the indexer directly
(below), or delete `sv-data/atlas/sentinels/.search_indexed` and re-run
`bootstrap.sh`.

**Re-indexing is safe to repeat.** Documents are keyed by passage URN, so
re-running the indexer overwrites rather than duplicates — verified by
re-running at `--limit=1200` against an existing 1,000-doc index and
getting exactly 1,200 documents, not 2,200. You never need to delete the
index first, and a run that terminates partway can be repeated.

Run it directly against the already-running stack — nothing to restart,
and you see progress as it goes:

```
# omit --limit for the full corpus; add --limit=N to build a sample
docker exec -u scaife scaife-viewer \
    python manage.py indexer --max-workers=4
# one edition only (after exporting or editing its file): seconds, not minutes
docker exec -u scaife scaife-viewer \
    python manage.py indexer --max-workers=4 --urn-prefix urn:cts:greekLit:tlg0562.tlg001.kit-eng1
```

For a long run, detach it so it survives your shell, and log somewhere the
host can read (`/sv-data` is the writable bind mount):

```
docker exec -d -u scaife scaife-viewer \
    sh -c 'python -u manage.py indexer --max-workers=4 > /sv-data/fullindex.log 2>&1'
```

It prints `Committing N doc(s) to scaife-viewer` as it works, then a
per-language `Word Count Summary` and `Finished in Ns`. Watch progress from
another shell at any time:

```
curl -s localhost:9200/scaife-viewer/_count
```

Note that a sampled index is not *reduced* by re-running with a smaller
`--limit`: documents already in the index stay there. To shrink one, delete
the index first with `--delete-index` (untested here) or remove the
`deploy_sv-opensearch-data` volume and re-index.

For reference, `SV_INDEXER_LIMIT=0` is what "no limit" means to the
entrypoint, and it is the default — you only need to set it explicitly to
undo a sample you configured earlier:

```
echo 'SV_INDEXER_LIMIT=0' >> scaife/scaife-viewer-2026-08-10-001/deploy/.env
rm sv-data/atlas/sentinels/.search_indexed
bash ./bootstrap.sh
```

**How long, and how big?** Measured on a 6-CPU / 12 GiB aarch64 Colima VM,
indexing the entire corpus at `--max-workers=4`:

| | |
|---|---|
| Passages indexed | **779,099** (Perseus only; 1,239,772 with First1K and PTA, 7.7 min with 4 workers) |
| Wall time | **5 min 42 s** (`Finished in 339.92s`) |
| Resulting index | ~1 GB (`deploy_sv-opensearch-data` volume ~1.2 GB) |
| Words indexed | grc 10,837,549 · eng 21,070,271 · lat 6,748,008, plus deu/fre/ita/ara |

Worker count dominates: the same indexer at `--max-workers=1` ran at
roughly a tenth of that throughput. A single-worker rate does not
extrapolate to a parallel run.

A handful of `toc error: … has an invalid refsDecl` lines during the run
are the same benign upstream Perseus defects described under "Expected
first-boot log noise" — four of them, all Cicero and one other Latin text.

**Indexing one edition, work or author:** `--urn-prefix urn:cts:greekLit:tlg0562.tlg001.kit-eng1`
indexes only the texts under that URN (a version, work, text group or
namespace). Upstream accepts the flag but raises `NotImplementedError`; the
local change in `indexer.py` (section 8 below) implements it. Documents are
keyed by passage URN, so re-indexing an edition whose file changed overwrites
its passages in place, and the passages already indexed under the prefix are
deleted first so a shorter new edition leaves no stale hits. The 577-passage Meditations
edition takes 2.1 s (measured 2026-11-07, 4 workers); a corpus update (a translation exported
into a clone) therefore re-indexes only what changed, and the full run stays
for first boot and for a wholesale corpus change.

### Data volumes

| Feature | Rows |
|---|---|
| CTS text groups | 154 authors (Greek + Latin + reference works) |
| LSJ entries | 116,497 |
| Lewis & Short entries | 103,232 |
| Middle Liddell entries | 36,491 |
| Commentary entries | 7,656 across 14 named commentaries |
| Audio clips | 22 bundled (Homeric Hymn 27 sample); 65,073 with the 15 packages of the `audio-v1` release staged (see "Audio") |
| Searchable passages | **779,099** Perseus, **1,239,772** with First1K and PTA (full corpus, the default) |

## Changes made to the upstream app for offline operation

### 1. Frontend CDN scripts pulled locally

Upstream templates loaded jQuery from `unpkg.com`, an `IntersectionObserver`
polyfill from `polyfill.io` (a domain hijacked in 2024), and Font Awesome
icons from `use.fontawesome.com`. All replaced:

- `sv_pdl/templates/site_base.html` — jQuery URL swapped for `{% static 'vendor/jquery.min.js' %}`; the `use.fontawesome.com` script tag removed (icons are already bundled via `@fortawesome/*` npm deps).
- `static/vendor/jquery.min.js` — the file itself.
- `sv_pdl/settings.py` — `STATICFILES_DIRS` extended with `("vendor", <path>)` so `collectstatic` picks up the vendor files.

**The polyfill part of this is now retired.** It previously needed local
copies in `app.html` and a `reader/reader.html` override, but upstream
removed the `polyfill.io` script tag entirely, so both local patches and
`static/vendor/polyfill.min.js` were dropped at the 2026-08-10 resync rather
than left as an unreferenced file and a misleading licence credit. The host
is still in the test suite's forbidden list, so reintroducing it would fail
`test_no_cdn_resources_loaded_by_templates`.

### 2. Morpheus service brought in-cluster

Upstream `scaife_viewer.core.views.morpheus` proxied to
`services.perseids.org/bsp/morphologyservice/`. Replaced with a container:

- `deps/morpheus-perseids/` — cloned upstream (Perseids C fork of Morpheus, MPL 2.0).
- `deps/morpheus-perseids-api/` — cloned upstream (Ruby Sinatra JSON wrapper, MIT).
- `deps/morpheus-combined/Dockerfile` — multi-stage build. The C engine is compiled on Ubuntu 22.04 (arm64 or x86_64 — whatever the host is); gems are built in a separate stage; the runtime is `ruby:3.4.10-slim-bookworm` carrying only the bundle, the app and the Morpheus binary. The binary links against libc alone, so it runs unchanged on bookworm's newer glibc.
  Neither `morpheus-perseids` nor `morpheus-perseids-api` is tracked in this repo, so this Dockerfile is the only place their build can be pinned — `nokogiri` is held at 1.19.4 there (1.14.3 carries a critical advisory).
- `deploy/docker-compose.override.local.yml` — adds the `morpheus` service, port 1500.
- `sv_pdl/views.py` — new `morpheus_local` view calls the local service and reshapes the response to the flat `{Body: [...]}` shape the frontend expects.
- `sv_pdl/urls.py` — `/morpheus/` re-routed to `morpheus_local` instead of the upstream import.

### 3. Local dictionaries app

Upstream `dictionaries` / `dictionary_entries` views proxied to
`atlas.perseus.tufts.edu`. Replaced with a Django app backed by TEI XML
ingested at setup time:

- `sv_pdl/localdict/` (new app)
  - `models.py` — `Dictionary`, `DictionaryEntry` (headword, normalized headword, accent-stripped headword for lemma lookup, HTML intro text).
  - `betacode.py` — minimal TLG Beta Code → polytonic Greek Unicode converter (LSJ TEI is Betacode-encoded).
  - `normalize.py` — NFC and accent-strip helpers.
  - `views.py` — `dictionaries_json`, `dictionary_entries` matching the atlas API response shape.
  - `management/commands/ingest_dictionaries.py` — parses TEI from three sources:
    - LSJ from `PerseusDL/lexica/CTS_XML_TEI/perseus/pdllex/grc/lsj/` (Betacode → Unicode inline)
    - Lewis & Short from `PerseusDL/lexica/…/lat/ls/`
    - Middle Liddell from `canonical-pdlrefwk/data/viaf66541464/`
  - `migrations/0001_initial.py`.
- `sv_pdl/settings.py` — app added to `INSTALLED_APPS`.
- `sv_pdl/urls.py` — `/library/dictionaries/json/` and `/library/dictionaries/<slug>/entries/` re-routed to the local views.

### 4. Local commentaries app

Upstream `commentaries` view proxied to `atlas.perseus.tufts.edu`. Replaced
with a Django app backed by Open-Commentaries markdown files:

- `sv_pdl/localcomm/` (new app)
  - `models.py` — `Commentary`, `CommentaryEntry` (target URN + normalized textgroup+work key + zero-padded ref range for range-overlap lookup + HTML content).
  - `refs.py` — CTS URN parser + reference range/zero-pad helpers (edition-agnostic, so a commentary on `tlg0012.tlg001:1.1-1.12` matches a passage under `tlg0012.tlg001.perseus-grc2:1.5`).
  - `views.py` — `commentaries_json` matching the atlas API response shape.
  - `management/commands/ingest_commentaries.py` — parses `@urn:…` records from markdown files in three source repos, converts a subset of Markdown to HTML.
  - `migrations/0001_initial.py`.
- `sv_pdl/settings.py` — app added.
- `sv_pdl/urls.py` — `/library/commentaries/<urn>/json/` re-routed to the local view.

### 5. Docker Compose local override

`scaife/scaife-viewer-2026-08-10-001/deploy/docker-compose.override.local.yml`
(new) does the wiring:

- Adds the `morpheus` service (built from `deps/morpheus-combined/Dockerfile`).
- Runs two viewer services on the same image, `scaife-viewer` (the live clones, loopback port 8001) and `scaife-viewer-oga` (the OGA set, port 8002, profile `oga`, started once the first is healthy), both depending on `morpheus`, and `scaife-front`, nginx 1.28 on port 8000 forwarding to the one `sv-data/switch/served.conf` names (`deploy/front.conf`; see "Corpus sets").
- Sets `CTS_RESOLVER=local`, `CONTENT_MANIFEST_PATH=…/local.yaml`, `MORPHEUS_LOCAL_URL=http://morpheus:1500`, and per viewer `CTS_LOCAL_DATA_PATH` (`/sv-data/cts`, `/sv-data/cts-oga`), `ATLAS_DATA_DIR` (`/sv-data/atlas`, `/sv-data/atlas-oga`) and `OPENSEARCH_INDEX_NAME` (`scaife-viewer`, `scaife-viewer-oga`) (see "Corpus sets").
- Bind-mounts:
  - Corpora: `canonical-greekLit/data`, `canonical-latinLit/data`, `canonical-pdlrefwk/data` → `/sv-data/cts/PerseusDL-canonical-*-local/data` (read-only) in the clones viewer; the same from `SCAIFE_OGA_CORPORA` under `/sv-data/cts-oga/` in the OGA viewer (see "Corpus sets").
  - Extra corpora: `First1KGreek/data` → `/sv-data/cts/OpenGreekAndLatin-First1KGreek-local/data`, `pta_data/data` → `/sv-data/cts/PatristicTextArchive-pta_data-local/data` and `kit-texts/data` → `/sv-data/cts/translate_kit-kit-texts-local/data` (read-only). The local resolver serves every folder under `/sv-data/cts` that has a `data/` directory, so an absent clone just mounts an empty directory. `bootstrap.sh` writes the `.scaife-viewer.json` stub for each one it finds, and `local.yaml` lists them so `/content-manifest/` matches what is served. `local.yaml` is bind-mounted from the host, so an edit is seen on the next container start without an image rebuild. After adding a corpus: run `bootstrap.sh` again or store the new manifest hash in `sv-data/atlas/sentinels/.manifest_hash` yourself, then recreate the container (new mounts); the entrypoint rebuilds ATLAS and the search index only when the manifest hash changed (a changed hash with an unmounted or stale manifest would instead send it to fetch tarballs from the URL "local", which fails harmlessly and then rebuilds anyway).
  - LSJ + L&S TEI: `deps/lexica` → `/host-lexica` (read-only).
  - Commentaries: `deps/` → `/host-commentaries` (read-only).
  - Writable: `sv-data/` → `/sv-data` (sentinels + ATLAS DB).

### 6. Bootstrap script

`bootstrap.sh` stages `sv-data/`, pre-creates the `.text_repos_loaded`
sentinel (so the container's `entrypoint.sh` skips the network fetch of
tarballs from GitHub), writes `deploy/.env` with sane defaults, then runs
`docker compose up --build`. It preflights Docker, the Compose v2 plugin,
and the presence of `deps/` + `data-sources/` (auto-fetching if absent).

That `compose up` stays attached and never exits, so every rebuild leaves
one more idle compose client behind, streaming the container logs. Leave
them alone: they cost nothing, and stopping them is not harmless. On
2026-12-18 a `kill -9` of the old clients, one PID at a time, was followed
within a second by Compose's graceful project stop (SIGTERM to the viewer,
then its dependencies, each stopped twice, so at least two clients ran it),
and the whole stack was down until `bootstrap.sh` brought it back. The
clients go away on their own when the stack is restarted by a reboot; if
one has to go, restart the stack with `bootstrap.sh` right after and
check that the containers are up.

### 7. Entrypoint runs the local ingests

`deploy/entrypoint.sh` gained two sentinel-gated steps so a fresh install
comes up with dictionaries and commentaries already populated:

```sh
if [ ! -f ${SENTINEL_DIR}/.dictionaries_ingested ] && [ -d /host-lexica ]; then
    python manage.py ingest_dictionaries && touch ${SENTINEL_DIR}/.dictionaries_ingested
fi
```

...and the same for `.commentaries_ingested` / `/host-commentaries`, and
for `.audio_ingested` / `/host-audio` (see "Audio"). The
`-d` guard matters: those bind mounts exist only under the local override,
so the steps skip cleanly when the same entrypoint runs under the upstream
or CI compose files. Both commands are idempotent (`get_or_create` on the
parent row, then entries replaced), so re-running never duplicates.

### 8. Search indexes the full corpus by default

The entrypoint in the 2026-03-27 snapshot ran `python manage.py indexer
--max-workers=1 --limit=1000`, which left `/search/` covering 1,000 passages
of a 779,099-passage corpus. That suits a fast CI or preview build; for a
local reading instance it is worth indexing everything.

(Upstream has since removed the `--limit` themselves, so current `dev` also
indexes the full corpus. What remains local is the configurability.)

That cap is now configurable and inverted: `SV_INDEXER_LIMIT` defaults to
`0` (no `--limit`, index everything) and `SV_INDEXER_MAX_WORKERS` defaults
to `4` rather than `1`, since worker count dominates runtime. Setting
`SV_INDEXER_LIMIT=<N>` restores a capped sample for a faster first boot.
`bootstrap.sh` writes both as commented-out lines in `deploy/.env` so the
choice is discoverable without reading this file.

The vendored `scaife-viewer-core` indexer carries two local changes in
`packages/scaife-viewer-core/scaife_viewer/core/indexer.py`. (1) `Indexer.indexer`:
a passage whose text cannot be extracted is logged (`Error … [urn=…]`) and
skipped. Upstream re-raises, which aborts the whole dask run, so one bad
reference left every later passage unindexed — seen with the Patristic Text
Archive commentary `urn:cts:pta:pta0200.pta001.pta-com1`, whose toc has a node
deeper than its citation scheme. Covered by `sv_pdl/tests/test_indexer_skip.py`.
(2) `Indexer.prepare_passages` and `Indexer.texts`: `--urn-prefix` works
(upstream raises `NotImplementedError`). The prefix selects the texts at or
below it, matched at URN component boundaries (`…kit-eng1` does not select
`…kit-eng1-high`), and `DirectPusher.delete_under(prefix)` removes the
passages already indexed under it before the new ones are pushed (`urn` is a
keyword field, so a `prefix` query on `prefix + ":"` and `prefix + "."` is
exact). Covered by `sv_pdl/tests/test_indexer_prefix.py`; used by the
translation queue's viewer refresh (`~/bench/translate_kit/runqueue.py`).

A third local change in the vendored core, `cts/collections.py`: `Text.rtl`
renders Arabic (`ara`), Aramaic (`arc`), Persian (`per`) and Syriac (`syc`)
right to left beside upstream's Hebrew and Farsi, and `Text.human_lang`
names Arabic, Persian and Syriac. Needed for the `kit-texts` corpus (Ibn
Khaldun's Muqaddimah, `urn:cts:arabicLit:`). Covered by `sv_pdl/tests/test_rtl.py`.

A fourth, `cts/reference.py` and `cts/__init__.py`: a string that is not a
CTS URN raises `cts.InvalidURN` from `URN()` and from `collection()`.
MyCapytain refuses such a string with `ValueError("URN is empty")` or an
`IndexError`, which no view caught, so `/reader/garbage/`,
`/library/passage/garbage/json/`, the CTS API and the vector view were 500s
(and, with `DEBUG=1`, pages of traceback). The passage view already answers
`InvalidURN` with a JSON 404; `sv_pdl.middleware.InvalidURNMiddleware` turns
the ones the other views let through into a 404. Covered by
`sv_pdl/tests/test_invalid_urn.py`.

### 9. Lint made opt-in in the upstream Dockerfile

The first of four local changes to the upstream `Dockerfile` (see also
sections 10-12). The file is otherwise unmodified, so `Dockerfile-local`
can layer on top of it.

Upstream gated the image build on three style checks — `npm run lint` in the
static-build stage, then `flake8 sv_pdl` and `isort -c **/*.py` in the final
stage. An unused import therefore failed the whole build, discarding a long
image build over formatting. Each is now wrapped in a `RUN_LINT` guard that
defaults to off:

```dockerfile
ARG RUN_LINT=0
RUN if [ "$RUN_LINT" = "1" ]; then flake8 sv_pdl && isort -c **/*.py; \
    else echo "skipping flake8 + isort (build with --build-arg RUN_LINT=1 to enable)"; fi
```

`scripts/lint.sh` runs the same checks against the built image without a
rebuild. `npm run unit` was left mandatory: it tests behaviour rather than
formatting.

Note that upstream's current `dev` no longer runs `flake8`/`isort` in the
build at all — they removed both. Only the `npm run lint` guard is still a
local change.

### 10. `urllib3` pinned forward to a patched release

The second of four local changes to the upstream `Dockerfile`. Upstream
uninstalls whatever `pip` resolved and pins `urllib3==1.26.15` "to avoid
conflicts". That release is affected by three disclosure issues:

| CVE | Leak | Fixed in |
|---|---|---|
| CVE-2023-43804 | `Cookie` header on cross-origin redirect | 1.26.17 |
| CVE-2023-45803 | request body retained on a 303 redirect | 1.26.18 |
| CVE-2024-37891 | `Proxy-Authorization` on cross-origin redirect | 1.26.19 |

We pin **1.26.20** — the final release of the 1.26.x line, which carries all
three fixes. Staying on 1.26.x is deliberate: upstream pins there to avoid
resolver conflicts, and urllib3 2.7 requires Python 3.10+ while this image
is Python 3.9. Worth revisiting only if the interpreter is upgraded.

### 11. `gunicorn` and `certifi` upgraded off vulnerable pins

The third of four local changes to the upstream `Dockerfile`. It closes the
other two confirmed CVEs in the dependency set, using the same post-install
pattern:

| Package | Upstream pin | Ours | Closed |
|---|---|---|---|
| `gunicorn` | 19.9.0 | **23.0.0** | CVE-2024-1135 (HTTP request smuggling) |
| `certifi` | 2018.11.29 | **2026.7.22** | CVE-2023-37920, CVE-2022-23491 (removed-for-cause CA roots) |

`gunicorn` 23.0.0 is the newest release supporting Python 3.9 — 26.0.0
requires 3.10+. `certifi` is declared as `==2018.11.29` by
`scaife-viewer-core`, so pip warns about the conflict and proceeds, exactly
as it already does for `requests`.

Together with §10 this leaves **no known unfixed CVE** in the Python
dependency set. Re-check after any upstream resync — these are overrides on
top of upstream pins.

### 12. Base image moved to Python 3.12

The fourth local change to the upstream `Dockerfile`.

`python:3.8-alpine` is frozen at Alpine **3.20.3**: the tag stopped being
rebuilt when Python 3.8 reached end of life. The image moved to 3.9, and
then on 2026-08-14 to **`python:3.12-alpine`** as part of the Django 5.2
upgrade — Django 5.2 requires Python 3.10+. 3.12 rather than 3.13 because
it is supported by both Django 4.2 and 5.2, which kept the interpreter move
and the framework move independently revertible.

Two things this required:

- **Dropping the `typing` PyPI backport.** `MyCapytain` declares it as a
  dependency; it shadows the standard library module and breaks on modern
  interpreters. It is uninstalled after `pip install`, in the same
  post-install pattern already used for `urllib3`.
- **`six` 1.12.0 → 1.17.0.** Its `six.moves` lazy-import machinery relies on
  import internals that changed in 3.12, so `from six.moves import _thread`
  (reached via `python-dateutil`) failed outright.

The `setuptools==81.0` pin remains: newer setuptools drops `pkg_resources`,
which the vendored `scaife-viewer-core` and `scaife-viewer-atlas` still call
at import time. Replacing that with `importlib.metadata` would let the pin
go.

### 13. Search API pagination and validation fixed

Three defects in `/search/json/`, inherited from upstream and identical on
the pre-upgrade stack. Each was first *pinned* by a test in
`sv_pdl/tests/test_search_options.py` — recording the wrong behaviour so
the upgrade could be shown not to have caused it — and then fixed.

| | Was | Now |
|---|---|---|
| `type` | checked only for being non-empty, so an unknown value fell through to the reader branch and returned 200 — while the message for a *missing* type promised 'library' or 'reader' | validated against `library`/`reader`, 400 otherwise |
| page stride | `offset = (page_num - 1) * 10` with `size` caller-controlled, so `size=5` made page 2 start at result 11 and results 6-10 unreachable from any page | stride follows `size`; consecutive pages tile the result set exactly |
| empty results | `num_pages: 0` with `start_index: 1`, `end_index: 10` — "showing 1-10 of 0, page 1 of 0" | one empty page with both indices 0, matching Django's `Paginator` |

**The frontend is unaffected**, which is both why these survived and why
fixing them was safe. `static/src/js/library/search/Search.vue` never sends
`size`, so it gets the default 10 and the arithmetic is unchanged; the
reader widget sends its own explicit `offset` and does not use the
paginated branch; and the pagination control is not rendered at all when a
search returns nothing (`v-if="results.length || textGroups.length"`).
Verified against the pre-upgrade stack: for the exact parameter set the Vue
code sends, page metadata and totals are identical.

Fixing the stride meant `size` had to be validated — `size=0` would divide
by zero and `page_num=0` would ask the backend for a negative offset. Both
are now required to be positive integers, which also turns `?size=abc` from
a 500 into a 400.

The pagination half lives in the vendored `scaife-viewer-core`
(`get_pagination_info`, which gained a `per_page` argument defaulting to
10); see `packages/README.md`.

### 14. Site header no longer claims Tufts hosting

Upstream's `sv_pdl/templates/site_base.html` renders "Hosted by Tufts
University" beneath the Scaife Viewer wordmark. Nothing in this deployment
is served by Tufts, so the line now reads **"Local version"**.

Cosmetic, but it is a factual claim about who is running the service, and
it is exactly the sort of string an upstream template refresh restores
without anyone noticing. `sv_pdl/tests/test_offline_wiring.py` pins it —
against the *rendered* output rather than the file, so that the comment
naming the replaced string does not itself satisfy the check.

The home page shows no brand line at all; `homepage.html` overrides the
`site_brand` block with an empty one. That is upstream behaviour and is
unchanged.

## PDF export

Any edition can be downloaded as a printed book: a PDF in the Loeb arrangement, 5.5 × 8.5 in
portrait (the print-on-demand trim size nearest A5; `PDF_PAGE=a5` for A5), the source text (Greek, Latin or Arabic) on every left-hand page and the
chosen translation facing it on the right, the same passages on both pages of each
spread. The reader's **Export Passage** widget offers it under "Whole work as PDF":
the open text alone, or with each translation the work has, or the open pair when a
right-hand text is shown. The URL form is
`/library/pdf/<edition urn>/with/<translation urn>/` (whole works only: a passage
reference in the URN is refused) and `/library/pdf/<edition urn>/` for one text. Two
outputs: the default `pages` is the pages in order, for a print shop or a viewer's
two-page mode; `?output=sheets` is landscape sheets each carrying one spread, the
title page alone on the right of the first, for duplex printing at home.

The pages are made to Amazon KDP's paperback rules (`sv_pdl/localpdf/printrules.py` holds the
figures, checked 2026-12-12; black ink, white paper, no bleed) and to the half-inch margin
several print-on-demand services require on every side (`MARGIN_MIN_IN`, the user's rule of
2026-12-22; KDP's own 0.25 in is the loosest): the inside margin follows the page count (KDP's
0.375 in to 150 pages, 0.5 to 300, 0.625 to 500, 0.75 to 700, 0.875 to 828, each plus a
millimetre, the first band lifted to the half inch), so a book is typeset with the margin its
estimated length needs, its pages counted, and typeset again when the count asks for a wider
margin (`build.typeset`); the margins are derived from the half inch
(`printrules.margins_mm`, written into the data the template sets): inside and outside are equal,
so the text block is centred and a Greek verso does not sit against the spine while its English
recto sits against the fore-edge (the user's rule, 2026-12-22), each the larger of the gutter the
page count needs and the safe edge plus the passage number's 6 mm column and a 2 mm gap (20.7 mm
for every book up to the 0.875 in band, where both grow to 23.2 mm); the top holds the running head
wholly outside the safe edge, the bottom is 18 mm; so no ink, the running head, page numbers
and passage numbers included, comes nearer the trim than 0.5 in (the running head is always one line:
the page number has a fixed column at each side and a label wider than the rest is shortened by rule,
the verso dropping the author before the title and then the title, the recto dropping the division before
the reference range and then the range's end, and when not even the shortest form fits one line, as with
a lexicon whose division ids are its entry names, the label is left out and the page number stays, never
set smaller; and a word longer than a line can hold, which Typst cannot
hyphenate in Greek, carries soft hyphens after every ten characters, `markup.breakable_words`, so it
breaks at the margin with a hyphen instead of running into the gutter); every finished file is then
measured (`build.ink_margins_in`, `pdftotext -bbox`: the least distance from any ink to the trim
on each side over all pages, odd pages rectos) and recorded in its report (`print.margins_in`,
each volume's in `volumes`), and a side under the half inch, or an inside under the book's
gutter, makes the file "not printable" in the index's `print` column
(`printrules.margin_faults`; without the tool the report says nothing was measured and the file
is judged on the rest); a book short of 24 pages (KDP prints 24 to
828) ends with pages that say "This page intentionally left blank.", as many as bring it to 24
(a page that says so is not a blank page, so KDP's limit of ten blank pages at the end does not
apply; the user's rule); a book over 828 pages is also built as volumes of about equal length,
as few as keep each under 828 pages, cut before its division starts (`printrules.plan_volumes`,
from the measured page count: each passage's share of the pages is its share of the words), each
typeset the same way; no punctuation hangs past the text's edge (Typst's overhang is off, since
the printer measures the gutter to the ink); and every
printable file gets a plain cover (`typst/cover.typ`: back, spine and front on one page with
0.125 in bleed, white, black type, the 2 × 1.2 in barcode corner left white, spine text only
from 79 pages and only where 7.5 pt type fits the spine). The cover and the title page name
the work and the author in English when the translation's TEI header carries them (`title` and
`author` with `xml:lang="eng"`, written by the translate_kit's title stage), else by the work's
English title in `__cts__.xml`, else by the catalogue's labels (`header.english_names`); the
title page sets the catalogue's title in grey beneath the English one, and a volume's cover
carries the range of books it holds. No type size ever changes to make something fit. The hand-over set (`build_pdfs --out`) carries the covers (`.cover.pdf`) and the
volumes (`.vol<n>.pdf`, each with its cover) beside the books, and its index says what the
printer makes of each file (`print`, `volume`, `cover` columns); the viewer's own download is
the whole book. `build_pdfs --budget SECONDS` starts no new build after that long and defers
the rest to the next run: the translate_kit's queue runs the step inside its refresh, where
the GPU waits, so it passes a budget (`viewer.pdf_budget`, 180 s) and a change to the build
code (any file in `document.BUILD_FILES`, the print rules and the template among them, which
changes `TEMPLATE_VERSION` and so makes every book stale) is rebuilt run by run, or by the
backlog build beside the queue: `SCAIFE_CONTAINER=<viewer> bash scripts/pdf-backlog.sh <label>
<out> <list>` (e.g. `SCAIFE_CONTAINER=scaife-viewer-oga bash scripts/pdf-backlog.sh kit-eng1
/sv-data/pdf/oga-low ~/bench/translate_kit/works/_greek_oga/exported_urns.txt`) starts
`PDF_BACKLOG_CONTAINERS` (default 4) side containers `pdf-backlog-<n>` on the named viewer's
image, volumes, network and environment (so on its corpus set; `scaife-viewer`, the clones, is
the default, and the kit's refresh passes its own queue's), each running `build_pdfs --all-kit --label <label>
--exact --urns <list> --update --out <out>`; the queue's refresh launches it itself whenever its
budgeted build left books deferred (`viewer.pdf_backlog` in the kit's runqueue.py), a launch while
backlog containers run adds nothing, `--wait` blocks until they are gone and `--status` names
them (`scripts/test_pdf_backlog.py` covers it on a stub docker). Before a set is handed on,
`python3 scripts/check-pdf-set.py sv-data/pdf/<set> --list <list> --label <label> --builder <fingerprint>` checks it
whole: every listed translation of the set's label has a book, every book a sound report from the one build code named
(`document.TEMPLATE_VERSION`, read in the container with `python manage.py shell -c`, not a bare `python -c`), every file's measured margins within the rule and the
inside within its gutter, a cover beside every printable file and every volume part present, the index
whole and naming every file, nothing in `FAILED.txt`; exit 1 with the findings otherwise
(`scripts/test_check_pdf_set.py`); and `python3 scripts/check-blank-pages.py <folder or zip>` reads every
book page by page (pdftotext, eight at a time, about ten minutes for the OGA set) and lists the blank
pages that face a page of text, the front matter's own blank and the padding excepted: a side that ran
out of pages before the other, or a side that rendered nothing (`scripts/test_check_blank_pages.py`).
`<list>` is the queue's own
`exported_urns.txt`, written beside its QUEUE.md at every refresh and
copied into the volume by the script (`<out>-urns.txt`): the folder holds the set the list names, and a book of a pair the
list misses stays as long as the library holds that pair (a queue's refresh exported and built a work in the
minute a backlog from an earlier copy of the list started, and the backlog removed the new book, 2026-12-20);
only a pair the library no longer holds is removed;
the two builds share the cache's building markers, written as `pid@host`, the index is
written from the files in the set, and the cache never evicts a build younger than the build
timeout, a file that young or a build whose marker stands, and passes over a file another
builder's eviction took meanwhile, so they never undo each other's work (and a stale book's file one builder
removed first is no failure of the other, which finds it gone between two looks and goes on:
`collect.remove_files`, `up_to_date`, `size_of`); a book left beside a
failed build's report is set again on the next build, not handed on as failed; and a pair one
builder skipped because another held it is listed in `FAILED.txt` when it still has no book at
the run's end, so the last builder to finish never hides an earlier one's failure).

What the book contains: the title page (page 1, a recto) with author, work, the print
edition behind the digital source and the translator; an imprint page with the two
URNs, licences and the generation date; for the kit's translations an "About this
translation" page carrying the TEI header's quality record verbatim (figures and the
relative score, never a verdict); a contents page with PDF bookmarks; then the text,
opening on an even page. Passages are aligned at the deepest citation level the two
editions share (section for a Perseus Greek edition and its kit translation, chapter
for Caesar's Latin with Perseus's English, whose sections are then numbered inline);
inside a passage nothing is aligned. A spread ends where either page is full; a
passage too long for the room left is split on both sides at the foot and continues at
the top of the next spread, realigning at the next passage, and while a passage runs over
several spreads the side that would end first at full pages is paced, given on each spread
only its share of its remainder, reckoned in characters (a tail of longer words, an editor's German
after the Greek, takes more pages than its word count says), so both sides of the passage end on the
same spread and no page faces a blank one for pages on end (a commentary's chapter of fifty thousand
words once left its Greek pages blank over the whole of the English's rest: 2,625 such pages in 212
books of the OGA set before the rule; the paced page ends in white space, the type size never
changes); a side whose page is already full holds the other side too on that spread, so neither runs
ahead where the other cannot follow; what the check still finds is a passage one side has nothing for
(a division the translation leaves out, the editor's German notes after Proclus; a section the source
gives only in German, Enoch 12.6): a dash and blank pages facing the text, which is what there is
(a work that is one division of
tens of thousands of words takes as many spreads as it needs; the template fits a passage
to a page by measuring prefixes grown from a page's worth of words, never the whole
remainder for every spread, so a book of one division compiles in seconds, not hours; and
every source page is forced to a left-hand page, so a page that overflowed, such as a heading
taller than a page, costs one blank page and never shifts the pairing of the rest of the book); a
passage missing on one side leaves a dash, except where nothing is owed: a passage the edition's editor struck out
whole (TEI `del`, set in braces as the reader shows it), one without words (a hidden
placeholder line, a section that is a figure) or one with no word in the edition's own script
(an editor's Latin source reference, lacuna note or preface inside a Greek edition;
`markup.edition_script`, the language from the edition division's `xml:lang`) faces a blank,
and the report lists it apart from the missing ones (`unowed_right`); a `p` or `ab` holding
only a `title` is a heading (the stylesheet renders it as the reader's head, as the
translate_kit reads it), set above the division's first passage on both sides; the passage
number in the outer margin has a column that begins at the half-inch safe edge (a long reference
breaks after its dots and dashes and, when a part is still wider, anywhere, at the same size,
since no type size ever changes to make something fit, so no number reaches the edge; `margin-num` in the template, PDF-EXPORT-PLAN.md
§4.1 for the print-on-demand check); a whole book that only one of the two editions contains is left
out of the pair and counted in the build report (Perseus splits Diodorus over three
edition files by volume; the kit's one translation pairs with each volume for the books
both hold). The reader's own rendering (`sv_pdl/tei.xsl`) supplies the text, so
editorial marks appear as in the reader; the stylesheet takes as the edition the division
typed `edition` and also a top division of the body of any other type (First1K types an
ancient commentary `commentary`) whose `n` is the edition's CTS URN, since the library
resolves the cited text inside it, while a typed top division without the URN (an
apparatus, a praefatio, an editor's commentary beside the text) stays out; a passage is any cited part with no cited part
inside it (a prose section quoting a line of verse is one passage, the quoted line on a
line of its own), an edition's line break (`lb`) in prose is a space and a Greek word broken at it, or at a
line end of the file, with a hyphen is joined (as the translate_kit joins it before translating), while a line
break inside a verse line, a line group or a heading stays a line break, an editor's back-matter division cited as part of the work (an index of words, names or passages, addenda, corrigenda, sigla, a conspectus, a collation "varietas lectionis": labelled so in `n` or `subtype`, or headed so in Latin with no Greek word) is left out of the book with its subdivisions, as the kit leaves it out of the translation, and the report names it (`back_matter_left`), while a work's own Greek table of contents before the text stays, an editor's footnote mark set
with a closing parenthesis in a Greek edition's text ("λόγων 3) ἔφη") goes as the kit drops it before
translating (a number closing a parenthesis opened earlier stays), and a speaker label
(`speaker`) is set as the name with a colon on a line of its own on both sides, as the
translate_kit writes it in its translations. A speech the kit serves whole under its first line
because the model rendered it in fewer lines than it has names the source lines it covers
(TEI `corresp`, carried into the reader's HTML by the stylesheet): the book sets those lines
together facing the one passage, numbered as a range, instead of a dash for each; the build
report counts them (`covered_right`). Lines the edition's own citation scheme cannot cite (a
direct-child pattern misses the lines inside a speech or a line group: 1,142 of Theocritus'
2,717 lines in Perseus's edition, which the kit, following the scheme, serves under the poem)
are set all the same: the reader's rendering references every line, and a translation cited
at the poem faces the lines under it as one unit numbered as the range; the report counts the
references added (`uncited_left`, `uncited_right`, listed) and the units so folded (`folded_shallow`).
A scheme that stops above the text's divisions (First1K's *De morbis* declares one level, "chapter",
whose elements are the four books, each holding its chapters) is followed down to them: a declared
leaf the rendering has no passage of, only passages under, is set as those passages, the book is as
deep as they go, and the levels are then named by the divisions' own subtypes; the report lists the
leaves so replaced (`undeclared_left`, `undeclared_right`). The kit extends such a declaration the
same way when it cites the Greek, so the two sides meet at the divisions. The opposite shapes are met
too: a numbered division the scheme does not declare above its cited level (Perseus's Appian fragments:
a numbered chapter over the fragments, declared one level) gives the reader's rendering references of
one part more than the scheme's, so the rendering is re-keyed by the scheme's when none of the scheme's
references is rendered and dropping the same leading parts yields them all without two keys
becoming one (First1K's *De morbis*, declared one level whose elements are the books holding
the chapters, has none of its references rendered either, but its 1.1 and 2.1 would both become
"1": that is the shallow declaration's case above, and its four books once came out with 772 of
their 35,000 words) (`uncited_above_left`, `uncited_above_right`: the parts dropped); a declared leaf the rendering has no passage of, nor
passages under (a scheme citing `seg` or `cit` inside a division, which the stylesheet does not render
as parts: the PTA's sermons, First1K's Diogenes Laertius excerpts), is set as the nearest rendered
passage above it, once for a run of such leaves (`folded_up_left`, `folded_up_right`), and a rendering
with no referenced part at all is one passage that every leaf folds up to. A pair whose units have no
words on either side is a failure listed in `FAILED.txt`, never a blank book: eight were served so
before these rules (2026-12-21).
A line the editor did not number among numbered ones (an exclamation opening a speech) is set
with the numbered line before it, or with the first after it when it opens the group; a following
sibling that itself holds numbered parts is a division, not such a line, and the run ends there
(Perseus's Euripides files open with an empty hidden line numbered 0 before the first episode's
unnumbered division: the episode once went under that line, so half the play was set twice and the
English ran forty pages behind; the empty line now faces a dash). The translation's notes (the kit's uncertainty
notes; a Perseus translator's notes) are footnotes at the foot of its page, numbered afresh
on each page and each naming its passage; a note over 1,000 characters, or what passes 2,500
in one passage's notes, is left out, as are an edition's own notes (its apparatus, which the
reader opens on click), except where a passage has no word outside its notes and the translation
has words for it, at least a third as many as the notes hold: an encoder wrapped the text itself in note tags (First1K's *Parts of Animals*
4.12, the whole chapter; the kit translated it as text), and the notes are then set as the
passage's text (`notes_as_text` in the report). Where the translation has no words either, the
notes are apparatus of something the edition does not give as text (the Almagest's tables are page
images with their collation in margin notes; a chapter heading the kit set as a paragraph facing
150 words of testimonia) and stay out. The build report counts the
footnotes set and the notes left out. Type: Gentium Plus for Greek, Latin and English, Amiri for
Arabic. `PDF-EXPORT-PLAN.md` records the design and the measurements behind it;
`docs/pdf-prototype/` the host-side prototype.

How it is built: on first request, in the viewer (`sv_pdl/localpdf`), nothing
pregenerated. The app reads both editions through the CTS resolver, transforms each
file once with the reader's stylesheet, writes a Typst document in which the passages
are data, and Typst measures every passage on both sides as it packs the spreads, so
the two pages of a spread always carry the same passages (whole Chariton about 2 s,
Diodorus about 4 s, the Muqaddimah about 35 s and 2 GB of memory). A pair whose two
files together are under `PDF_SYNC_BYTES` (1.5 MB) builds inside the request; a larger
one builds in a background thread while a small waiting page reloads every 15 seconds
until the download starts. Built files live under `/sv-data/pdf` with a report beside
each (units, pages, seconds, passages missing on a side, and `builder`, the fingerprint
of the build code); the cache key includes the two files' size and modification time and
that fingerprint, so a re-exported edition, or a change to how the words are taken or set,
gets a fresh PDF on its next request, and the least recently served files go first above
`PDF_CACHE_MAX_MB` (1 GB). While a translate_kit queue serves the viewer, leave rebuilds to its refresh: it restarts the
container at every refresh, which kills a build run by hand, and it rebuilds every PDF whose
builder fingerprint differs. `python manage.py build_pdfs --all-kit` warms the cache for every kit
translation with its source edition, or with each of them when its header names several (a work whose
source text the repository keeps in several edition files, one per range of books: one book per file,
each telling the range it holds in its report's and the index's `covers`) (`--urn … --with …` for one pair; `--label PREFIX`
narrows `--all-kit` to the translations whose version label starts so, default `kit-`,
and `--exact` makes the label the whole version label, so `kit-eng1` leaves
`kit-eng1-high` out); it is optional. **A set to hand over** (`--out DIR`,
`sv_pdl/localpdf/collect.py`): every built PDF is also copied into DIR under a readable
name (`<work>.<edition>+<translation>.pdf`) as soon as it is built, so the cache's
eviction never loses one, with its build report beside it as JSON, `INDEX.csv` (one row
per PDF: author, work, the two URNs, pages, units, seconds, bytes, and the translation's
quality record, translator, date and print source from its TEI header), `FAILED.txt`
(one line per pair that did not build, with the error, or that another build held and that
still had no book when the run ended) and a `README.md` saying what
the set is and how it was made. With `--update` a PDF already in DIR that is newer than
both its texts' files and made by the current build code is kept, with its index row, and
only the rest is built; a stale one (its text re-exported, or the code changed, since) is
removed and built again, a pair that failed is
tried again on the next run, and DIR becomes exactly the set of the pairs given (a PDF
there of any other pair is removed with its report and row). `--urns FILE` (`-` for
stdin) keeps only the translations whose URN is listed, one per line; with a list, a PDF in
DIR of a pair the list misses but the library still holds stays, with its index row (two
builds from different lists never remove each other's books), and only a pair the library
no longer holds is removed. A folder that is to
hold several effort levels of one work (the Meditations at high and medium in
`/sv-data/pdf/meditations`) is built in one call with a prefix label (`--label kit-eng1-`,
no `--exact`) and both URNs on stdin; two calls with one label each leave only the second,
since each call makes the folder exactly its own set. The three folder files are
written whole or not at all (a part file replaced in one step), so a reader, or another
build ending in the same folder at the same moment, never sees a torn file: on 2026-12-22
four side builds ended within seconds of one another and INDEX.csv ended in the tail of a
longer one, an invalid byte that stopped the archive's reader. That is how the
translate_kit's queue grows the set as its translations land: after every export its
viewer refresh runs `build_pdfs --all-kit --label <that level's export label> --exact
--urns - --update --out <its directory>`, feeding it every URN the queue ever exported
(`queue.json` `viewer.pdf_out`, GREEK_PLAN.md 4.10), so the directory holds the queue's
own work and nothing else (not the `kit-texts` translations the set links through), is
the deliverable at any moment, and a run after the last export only confirms it. DIR is a
path inside the container; `/sv-data/pdf/<name>` lands in `sv-data/pdf/<name>` on the
host. Run as the `scaife` user like every manage.py call
(`docker exec -u scaife scaife-viewer python manage.py build_pdfs --all-kit --label kit-eng1 --exact --update --out /sv-data/pdf/oga-low`);
with the viewer on the `oga` corpus set the run covers the OGA set's translations. Tests:
`sv_pdl/tests/test_localpdf_collect.py`.

Dependencies: `scripts/fetch-data.sh` fetches the Typst binary for this machine's
architecture (a static musl build, pinned release and sha256) into `deps/typst/bin/`
and the Gentium Plus and Amiri font releases into `deps/fonts/`, beside DejaVu Sans
(`deps/fonts/DejaVu-2.37/`, Bitstream Vera licence) and Noto Sans Math
(`deps/fonts/NotoSansMath/`, SIL Open Font License 1.1), the fallback fonts Typst takes a
glyph from when the text font lacks it (an edition's ∠, ═, ✶ or ⊙: 101 such characters in the
OGA set, which printed as nothing before); an edition's brackets from the CJK block (〈 〉, 『 』,
［ ］) become the angle, corner and square brackets the text font has (`markup.GLYPHS`), and
the fullwidth forms of the printable ASCII characters (U+FF01–FF5E, an encoder's East Asian
keyboard's parenthesis, comma, digit or letter) and the ideographic space fold to their plain
counterparts (`markup.WIDE`), since the fonts have no glyph for them and Typst set a box of an em
whose line-end shrinking as CJK punctuation ran the word's box past the inside margin; an
editor's row of spaced dots for a lacuna gets a zero-width space after each space, since Unicode
line breaking forbids a break before a full stop even after a space and the row would otherwise
run past the margin on one line (`markup.breakable_dots`); a run of eight or more of one symbol with
nothing between (an encoder's row of hash signs, a rule of dashes) gets a zero-width space after every
fourth sign for the same reason (`markup.breakable_runs`); the compose override
mounts them read-only at `/opt/typst` and `/opt/fonts`. Gentium Plus, Amiri and Noto Sans
Math are under the SIL Open Font License 1.1, DejaVu Sans under the Bitstream Vera licence
(free; its `LICENSE` file is beside it), Typst under Apache 2.0 (see "Licenses"). Settings:
`PDF_CACHE_DIR`, `PDF_CACHE_MAX_MB`, `PDF_SYNC_BYTES`, `PDF_BUILD_TIMEOUT`, `PDF_PAGE`
(`half-letter`, the default, or `a5`), `PDF_STANDARD` (empty, or a Typst PDF standard such as
`a-2b`), `PDF_FONT_DIR`, `PDF_TYPST_BIN`. Tests: `sv_pdl/tests/test_localpdf_*.py`
(the template tests need the Typst mount; `test_localpdf_render.py` is an integration
test on the real Chariton and Muqaddimah pairs).

## Audio

The reader can play a recording of each line. One small package ships in
the repo so a fresh clone can demo it: **Homeric Hymn 27 to Artemis**, 22
clips, 1.5 MB, under `audio-samples/homeric-hymn-27-artemis/`, taken
unchanged from the hymns package of the sibling `hesiod` project. Open
<http://localhost:8000/reader/urn:cts:greekLit:tlg0013.tlg027.perseus-grc2:1-22/>
and the play icons appear beside every line. The full packages (Hesiod
alone is 155 MB; all fifteen about 4 GB) are too large for this repo, so
you download them from the `audio-v1` GitHub release, stage them on the
host, and the first boot (or a re-ingest) indexes them. The UI follows the Classics Viewer mobile app: a small play icon to the left of
the line number on every line that has a clip, tap to play, tap again to
stop, and a "Continuous audio" checkbox in the right-hand **Audio** widget
that plays the following lines until the end of the page. The widget also
shows the package's licence and attribution notice. There is no seek bar or
speed control, by design. `AUDIO-PROPOSAL.md` records the measurements
behind the design. `LATIN-AUDIO-PROPOSAL.md` is the design, not yet built, for
Latin dactylic hexameter audio from the same hesiod pipeline, to be served here
beside the Greek packages.

### Staging a package

The bundled sample is mounted read-only at `/host-audio-samples` straight
from the repo and needs no staging. Everything else lives under
`$SCAIFE_DATA_SOURCES/audio/` (`data-sources/audio/` in the repository by
default; override with `SCAIFE_AUDIO_SOURCES=/path bash bootstrap.sh`; the
directory is created if absent and bind-mounted read-only at `/host-audio`;
`bash scripts/fetch-audio.sh --where` prints the one in force). One directory per
package, holding a `package.yaml` and the clip tree:

```
data-sources/audio/
  hesiod_chamberlain_tts_female_lettered/
    package.yaml
    Hesiod/Theogony/book_1/line_1.mp4
    Hesiod/Theogony/book_1/line_929a.mp4
    …
```

The manifest maps each `Author/Work` folder to the CTS version URN it was
read from, because the mp4 tree carries no identifiers of its own. It also
says whether the text is cited `book.line` (`cited_by_book: true`) or by
line alone, and carries the package's licence and attribution notice
verbatim. The manifests for Hesiod and for every other package the same
project produced (Homeric Hymns, Odyssey, Apollonius, Theocritus, Nonnus and
others; 15 packages, about 4 GB in all) are tracked in `audio-manifests/`
as `<package>.package.yaml`; all of them map onto texts in this corpus.
They were checked against each zip's file listing and the TEI on
2026-09-30 (the counts are those of `AUDIO-PROPOSAL.md` Appendix A.2). All
15 are staged and ingested on the reference machine (fetched 2026-12-24 with
`fetch-audio.sh all`: 4.3 GB, 65,051 clips, 7.5 min to download; the ingest
of all of them takes under a minute), and clips of the Odyssey, Hesiod,
Apollonius, Nonnus and Theocritus were fetched through the front door and
both viewers byte for byte, with byte ranges; Hesiod has been played in the
reader. The release has **no Iliad**: the Homer package holds the Odyssey
(12,107 lines) and the Epigrams (109). The works covered, by package:
Apollonius (Argonautica), Aratus (Phaenomena), Bion, Callimachus (Hymns 1–6),
Colluthus, Hesiod (Theogony, Works and Days, Shield), Homer (Odyssey,
Epigrams), the Homeric Hymns (all 33), Moschus, Nonnus (Dionysiaca), Oppian
(Halieutica), Oppian of Apamea (Cynegetica), Quintus Smyrnaeus, Theocritus
(Idylls), Tryphiodorus.

The Hesiod package is the `hesiod_chamberlain_tts_female_lettered.zip`
release of the sibling `hesiod` project (CC BY-SA 4.0): a synthesized
reading in reconstructed pronunciation, AAC in MP4, mono 44.1 kHz, about
5 s and 67 KB per line, 2,352 clips matching the 2,352 `<l>` elements of
the three `perseus-grc2` editions line for line (measured 2026-09-30).

The zips are too large for the repo itself, so all 15 are attached to the
GitHub release
[`audio-v1`](https://github.com/threedlite/scaife-local/releases/tag/audio-v1)
(4.35 GB in total; no login needed). `scripts/fetch-audio.sh` downloads
the ones you name, checks each against the release's `SHA256SUMS`, unpacks
it under `data-sources/audio/` (or `$SCAIFE_AUDIO_SOURCES`) and puts the
matching manifest beside it:

```
bash scripts/fetch-audio.sh --list          # the 15 short names
bash scripts/fetch-audio.sh --where         # the directory they go to
bash scripts/fetch-audio.sh hesiod hymns    # just these
bash scripts/fetch-audio.sh all             # 4.4 GB down, the same again on disk
```

(`scripts/test_fetch_audio.py` covers the list and the destination rule.)

It is opt-in (`bootstrap.sh` never calls it), needs `curl` and `unzip`,
and skips anything already staged, so it is safe to re-run. Run it before
the first `bootstrap.sh` and the first boot ingests the packages; on a
running stack, follow it with the ingest command below. Tested on macOS
(bash 3.2) on 2026-10-01 by fetching one package; Linux and Windows are
untested. `AUDIO-RELEASE.md` gives the same steps by hand and records how
the release was made.

### Ingest

`deploy/entrypoint.sh` runs `python manage.py ingest_audio` once, gated by
`sv-data/atlas/sentinels/.audio_ingested`, when `/host-audio` is mounted.
With no `package.yaml` under the mount it is a no-op. It writes one row per
clip (path, version URN, reference) and copies nothing; the files are
served straight from the mount. After staging a package on an existing
install, run it by hand or delete the sentinel and re-run `bootstrap.sh`:

```
docker exec -u scaife scaife-viewer python manage.py ingest_audio
```

It ends with a coverage report per version URN, parsed from the mounted
TEI directly (TEI lines / clips / missing / extra). Expected for the
bundled sample and for Hesiod:

```
      urn:cts:greekLit:tlg0013.tlg027.perseus-grc2: 22 / 22 / 0 / 0
      urn:cts:greekLit:tlg0020.tlg001.perseus-grc2: 1042 / 1042 / 0 / 0
      urn:cts:greekLit:tlg0020.tlg002.perseus-grc2: 831 / 831 / 0 / 0
      urn:cts:greekLit:tlg0020.tlg003.perseus-grc2: 479 / 479 / 0 / 0
```

With all 15 packages staged the ingest records 16 packages and 65,073 clips
(the sample included), and every edition is covered line for line except
these four, measured 2026-12-24 against the clones of that day:

| edition | TEI lines | clips | missing | extra |
|---|---|---|---|---|
| Aratus, Phaenomena (`tlg0653.tlg001.perseus-grc2`) | 1,154 | 1,155 | 0 | 1 |
| Callimachus, Hymn 4 to Delos (`tlg0533.tlg018.perseus-grc3`) | 326 | 325 | 1 (line 200) | 0 |
| Quintus Smyrnaeus (`tlg2046.tlg001.perseus-grc2`) | 8,824 | 8,804 | 20 (lettered lines such as 1.57a, 13.75a–c) | 0 |
| Theocritus, Idylls (`tlg0005.tlg001.perseus-grc2`) | 2,717 | 2,617 | 100 (5.41_43, two lines of 27, and Idylls 28–30, which are not hexameter) | 0 |

A missing line simply has no play button; the rest of the page plays.

Add `--resolver-check` for a fifth column, lines the viewer's own TOC
cannot address. For the Shield that is 66: its TEI cites lines with a
direct-child XPath while 66 lines sit inside `<sp>` elements, so they are
readable inside a page but not linkable individually. Audio is unaffected
(the lookup is a page range). The fix is a one-line upstream data change,
written up in `AUDIO-PROPOSAL.md` section 11.1.

### Serving

`GET /library/audio/<passage urn>/json/` returns the clips whose reference
falls in the passage range, edition-specific, plus the package's licence
and attribution. `GET /library/audio/clip/<package slug>/<version urn>/<ref>/`
streams one clip as `audio/mp4` and honours single byte ranges (206),
which browsers request for every media load and Safari requires. Clips are
addressed by that natural key rather than a database id, so the URLs are
the same on every install and survive a re-ingest. Only paths recorded by
the ingest are ever opened. Requests count against the same 200/min rate
limit as everything else; a page in continuous mode makes about one
request per line. The JSON response sits in the site cache for up to 15
minutes; because the URLs are stable, a re-ingest only delays the
appearance of *new* clips by that long.

Verified in headless Chrome on the host: the clips decode and play. Firefox
and Safari are untested.

### 15. Local audio app

Line-by-line audio, keyed by CTS version URN + reference, served from a
read-only host mount. Not an upstream feature; nothing upstream is
replaced. See "Audio" above for staging and behaviour.

- `sv_pdl/localaudio/` (new app)
  - `models.py` — `AudioPackage` (slug, label, licence, verbatim attribution,
    root directory) and `AudioClip` (version URN, reference, zero-padded
    sort key from `localcomm.refs.ref_key`, relative path).
  - `urns.py` — passage-URN split that keeps the edition, and the TEI path
    behind a version URN on the local CTS mount.
  - `views.py` — `audio_json` (clips for a passage range) and `audio_clip`
    (addressed by package slug + version URN + reference; streams one file
    with single-range 206 support; never opens a path from the request).
  - `management/commands/ingest_audio.py` — reads `package.yaml` + mp4
    tree from `/host-audio`, idempotent, prints a TEI coverage report.
  - `migrations/0001_initial.py`.
- `sv_pdl/settings.py`, `sv_pdl/urls.py`, `sv_pdl/openapi_spec.py` — app,
  two routes, spec entries.
- `deploy/entrypoint.sh` — sentinel-gated `ingest_audio` step;
  `deploy/docker-compose.override.local.yml` — the `/host-audio:ro` mount;
  `bootstrap.sh` — `SCAIFE_AUDIO_SOURCES` (default `data-sources/audio`);
  `audio-samples/` — the tracked Hymn 27 sample package, mounted at
  `/host-audio-samples` and ingested alongside the staged ones;
  `audio-manifests/` — the tracked `package.yaml` for each of the 15 full
  packages, copied beside a package when it is staged.
- Frontend: `static/src/js/vuex/audio/` (store module),
  `reader/widgets/WidgetAudio.vue` (the `<audio>` element, continuous
  toggle, status, attribution), `reader/TextPart.vue` (per-line play/stop
  icon in the line-number gutter), `api/index.js` (`getAudio`),
  `constants.js`, `components/icons.js` (`play`, `stop`), `config.js`
  (`audio.continuous` persisted), `Reader.vue`, `_text.scss`, `_print.scss`.
- Tests: `sv_pdl/tests/test_localaudio_views.py`,
  `test_localaudio_ingest.py`, additions to `test_offline_wiring.py` and
  `test_upgrade_canaries.py`; `test/WidgetAudio.spec.js` (jest, runs in the
  image build).

### 16. Corpus-set page

`/corpora/` (`sv_pdl/localcorpora/views.py`, `templates/corpora.html`, a
"Corpus set" link in `site_base.html`'s navigation) shows which corpus set the
front door serves and moves it to the other through the host's switch agent (see
"Corpus sets"). Four routes in `sv_pdl/urls.py`: the page, `corpora/status/`
(JSON), `corpora/switch/` (POST) and `library/json/info`, which replaces
scaife_viewer.core's constant `api_version` with one that rises on every switch
so the reader drops its cached library list. Tests:
`sv_pdl/tests/test_localcorpora.py`.

### 17. Perseus running man replaced by a plain block

Upstream shows the Perseus running man in the header of every page and
large on the home page. This fork has departed from the Scaife Viewer site
(local corpora, translations, PDFs, audio, two corpus sets), so the image is
gone and a plain block stands in its place, sized and positioned as the
image was: `.brand-mark` in the header (`sv_pdl/templates/site_base.html`,
`static/src/scss/_nav.scss`) and a one-colour `linear-gradient` background
on the home hero (`static/src/scss/_home.scss`). Its colour, `$brand-mark`
(`#cd938a`), is the average of the image's opaque pixels (measured
2026-12-24), so the pages keep their weight without the mark. The two PNGs
and their webpack imports are removed. The header still names the fork
"Scaife Viewer, Local version". `sv_pdl/tests/test_site_brand.py` checks the
header and that no frontend source names the image.

### 18. The reader opens in highlight text mode

Upstream's reader opens in the Text Mode widget's "normal" mode, where a
click on a word does nothing but place the cursor. Its "highlight" mode
(`clickable` in the store) is where a click selects the word, which fills the
Dictionary and Word List widgets, and shift-click extends the selection. This
fork's reader starts in highlight mode (`static/src/js/vuex/reader/state.js`).
The choice is kept per browser in local storage (`static/src/js/config.js`),
so a browser that has already chosen "normal" keeps it until the widget is
set again. Covered by `test/WidgetTextMode.spec.js`, which runs in the image
build with `npm run unit`.

## Re-ingesting data

Corpora are mounted read-only, so nothing to re-run for text updates.
Dictionaries and commentaries are Postgres-backed and are ingested
automatically on first boot (see "Entrypoint runs the local ingests"). To
force a rebuild of those tables:

```
docker exec -u scaife scaife-viewer python manage.py ingest_dictionaries --reset
docker exec -u scaife scaife-viewer python manage.py ingest_commentaries --reset
docker exec -u scaife scaife-viewer python manage.py ingest_audio --reset
```

Use `-u scaife` so the command runs as the same user the app itself runs
as. Without it `docker exec` lands as root, because the container starts as
UID 0 to install firewall rules before `su-exec`ing down to `scaife` — any
file it then creates under the writable `/sv-data` mount is root-owned,
which the unprivileged app cannot later rewrite.

Expected output on success — if you see fewer dictionaries or zero
commentary entries, the `deps/` clones are incomplete:

```
  lsj                                         116497 entries
  lewis-and-short-latin-dictionary            103232 entries
  middle-liddell                               36491 entries
```

## Remaining external network use

None at *runtime*. During initial `docker compose up --build`:
- Base OS images are pulled once from Docker Hub (`ubuntu:22.04`, `postgres:17-alpine`, `nginx:1.28-alpine`, `node:12.13-alpine`, `python:3.8-alpine`) and the
  OpenSearch image from Docker Hub (`opensearchproject/opensearch`).
- `pip install`, `npm ci`, and `opensearch-plugin install analysis-icu`
  fetch language deps and the ES plugin.

Once the images are built, a fully offline host can run the stack with
`docker compose up` (no `--build`) and no network access: that is what
`SCAIFE_NO_BUILD=1 bash bootstrap.sh` does ("Deploying the product
elsewhere"). The page templates keep upstream's `html5shiv` script tag for
Internet Explorer 8 inside an `<!--[if lt IE 9]>` conditional comment; no
current browser reads it, so nothing is fetched from that CDN.

## Security hardening applied

The upstream Scaife Viewer deployment is intended to run behind a real
load balancer with hosts-side firewall rules. Since this local snapshot is
run on a workstation, some defaults were tightened.

### 1. Host ports bound to loopback

Upstream `deploy/docker-compose.yml` exposed ports on `0.0.0.0`, meaning any
peer on the same LAN could talk to Django, Postgres, and OpenSearch
without authentication (Postgres has a trivial `scaife/scaife` password;
ES runs with `xpack.security.enabled=false`, so it has no auth at
all). Changed to bind on `127.0.0.1` for every service — the front door 8000,
Postgres 5432, ES 9200, Morpheus 1500. (The compose default for Postgres is
5433, but the `.env` that `bootstrap.sh` writes sets `SV_POSTGRES_PORT=5432`
and that wins; check with `docker ps` rather than assuming.)

```yaml
ports:
  - ${SCAIFE_BIND:-127.0.0.1}:${SCAIFE_VIEWER_PORT:-8000}:8000
```

The env var `SCAIFE_BIND` lets you explicitly opt in to LAN exposure
(e.g. `SCAIFE_BIND=0.0.0.0 bash ./bootstrap.sh`); it applies to the front door,
Postgres, ES and Morpheus. The two viewers' own ports (8001, 8002) stay on the
loopback whatever `SCAIFE_BIND` says: the front door is the one address meant
for readers.

Django answers a request whose `Host` header it does not know with a 400, and
upstream's list is `localhost`, `127.0.0.1` and the perseus.org names, so a
LAN-exposed stack refused every request from another machine. The compose
file passes `SCAIFE_BIND` to both viewers and `sv_pdl/settings.py`
(`allowed_hosts`) accepts every host when the bind address is not a loopback
one, the local names only when it is; `SV_ALLOWED_HOSTS` (comma separated)
adds names either way, for a reverse proxy of your own in front of the
loopback stack. `sv_pdl/tests/test_allowed_hosts.py` covers the rule and
`scripts/test_compose_override.py` that both viewers receive the variables.

### 2. `.env` file permissions

`deploy/.env` (containing `DATABASE_URL` with the DB password) is written
with mode `0600` by `bootstrap.sh` so it isn't world-readable. Re-run of
bootstrap re-chmods any existing file for safety.

### 3. Non-root container

Upstream `Dockerfile` runs gunicorn as UID 0. Added `Dockerfile-local` that
`FROM`s the upstream image (built and tagged as
`scaife-viewer-base:latest` by `bootstrap.sh`) and adds a `scaife` user
(UID 1000) plus a locked-down launcher, and installs `poppler-utils`
(`pdftotext`, which the PDF build uses to measure each finished book's
margins; "PDF export"). The upstream Dockerfile carries four
local changes of its own, documented in sections 9-12; none affects the
non-root layering described here.

### 4. In-container outbound firewall (`entrypoint-locked.sh`)

`Dockerfile-local` installs `iptables` + `su-exec` and copies
`deploy/entrypoint-locked.sh` in. The compose override starts the
container with `user: "0"` + `cap_add: NET_ADMIN` — just long enough to
install the following `OUTPUT` chain, then `su-exec`s down to `scaife`:

```
ACCEPT  -o lo
ACCEPT  ctstate RELATED,ESTABLISHED
ACCEPT  -d 127.0.0.0/8
ACCEPT  -d 172.16.0.0/12
ACCEPT  -d 10.0.0.0/8
ACCEPT  -d 192.168.0.0/16
ACCEPT  -d 169.254.0.0/16
REJECT  --reject-with icmp-net-unreachable
```

Net effect: the app can reach loopback, `sv-postgres`, `sv-opensearch`,
`morpheus`, and Docker's embedded DNS at 172.16-172.31 — but **any packet
addressed to the public internet is dropped by the kernel**, with an
immediate `Network unreachable` error to the caller. This is stronger
than the earlier hostname-allowlist approach (`extra_hosts:` DNS
mapping, kept as an additional layer) because it catches unknown
hostnames, direct-IP connections, and future upstream deps I didn't audit.

Verified with:
- `wget 1.1.1.1` inside the container → `Network unreachable`
- `wget morpheus:1500/analysis/word?…` → real Morpheus JSON
- `curl http://localhost:8000/*` from the host → 200

The firewall did catch one leak I'd missed: `sv_pdl/views.py::_latest_release()`
was still calling `github.com` via the PyGithub client to display the
latest scaife-viewer release on the home page. Replaced with a stub
returning `{}`.

### 5. Dead-code proxy views removed

`sv_pdl/views.py` still had two functions (`dictionaries`,
`dictionary_entries`) that proxied to `atlas.perseus.tufts.edu` with no
`timeout=` on the `requests.get()` call. After the local dictionaries app
took over these URLs, the functions were unreachable but still present;
removed both.

### 6. Frontend widgets that hit external hosts

Three widgets (`WidgetTokenList`, `WidgetWordList`, `NewAlexandriaWidget`)
called `morph.perseus.org`, `vocab.perseus.org`, and
`chs-homer-proxy.herokuapp.com`. Each was patched to force
`enabled()` to return `false`, and — because the `passage` watcher fires
regardless of `enabled` — each fetch method now starts with an
`if (!this.enabled) return;` early exit. Belt-and-suspenders so no code
path can leak.

### Verified safe

- **XSS via commentary content.** `sv_pdl/localcomm` runs source markdown
  through `html.escape()` before re-injecting only `<em>`, `<strong>`,
  and `<p>` tags. The frontend `WidgetPerseusCommentary.vue` uses
  `v-html="entry.content"` but the payload is pre-escaped, and the source
  files themselves are trusted (open-license markdown from Open-Commentaries).
- **SQL injection.** Both new apps (`localdict`, `localcomm`) are
  ORM-only. No `raw()`, `extra()`, or string-built queries.
- **Path traversal in ingest commands.** Paths come from environment
  variables set by `bootstrap.sh` (`LEXICA_DATA_PATH`,
  `COMMENTARIES_DATA_PATH`, etc.), not from HTTP request data.

### Not fixed (accepted for offline single-user context)

- **`DEBUG=1`** in `deploy/.env`. Leaks tracebacks. Fine on loopback for a
  single user; set `DEBUG=0` + `SECRET_KEY=<random>` in `.env` and
  `SECURE_SSL_REDIRECT=0` (still — no HTTPS locally) to tighten.
- **Postgres `scaife/scaife` password.** Now only reachable via loopback,
  so not network-exploitable. Any local process on the host can still
  reach it; rotate the password if that matters for you.
- ~~**Django 2.2.28 is EOL**~~ — resolved 2026-08-14. The stack now runs
  **Django 5.2.17 on Python 3.12**, with **PostgreSQL 17** and
  **OpenSearch 2.19**. See `DJANGO-UPGRADE.md` and `DJANGO-3.2-PLAN.md` for
  how it was sequenced and what was verified at each step.

## Licenses

**Almost all of this project is Perseus / upstream code and data, not
mine.** The Scaife Viewer Django+Vue application, `scaife-viewer-core`,
`scaife-viewer-atlas`, `MyCapytain`, `Morpheus`, `PerseusDL/lexica` (LSJ +
Lewis & Short TEI), the Open Commentaries markdown, and the three Perseus
text corpora are all authored by other people and remain under their
original upstream licenses (MIT, MPL 2.0, or CC BY-SA 4.0 as noted below).

My own contributions are split across **two** grants by kind, both in
`LICENSE`:

- **MIT — software.** `bootstrap.sh`, `scripts/*.sh`, `Dockerfile-local`,
  `entrypoint-locked.sh`, the three new Django apps under `sv_pdl/localdict/`,
  `sv_pdl/localcomm/` and `sv_pdl/localaudio/`, the audio Vuex module and
  widget, the test suite under `sv_pdl/tests/`, the OpenAPI
  schema, the `licenses.html` / `swagger.html` templates, the compose
  override, and small edits to `sv_pdl/settings.py`, `sv_pdl/urls.py`,
  `sv_pdl/views.py`, `sv_pdl/context_processors.py`, `deploy/entrypoint.sh`,
  the `Dockerfile`, and three widget `.vue` files.
- **[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) —
  documentation.** This README, `CLAUDE.md`, `SBOM-*.md`,
  `UPGRADE-IMPACT.md`, and the prose on the `/licenses/` page. Reuse freely
  with credit.

The split is deliberate: MIT is written for code and grants rights that
make little sense for prose, while Creative Commons explicitly advises
against using CC licenses for software.

`LICENSE` enumerates the exact file list for each grant. The rest of the
tree is not mine to relicense.

The full breakdown of every upstream code library and every data source
(with license, source repo, and redistribution obligations) is at
<http://localhost:8000/licenses/> when the app is running, or in the tables
below.

All entries below reflect the license as declared in each repo at the time of
cloning (2026-08-10). Repos that ship with no `LICENSE` file are noted
explicitly — under default copyright law, absence of a license means "all
rights reserved" unless a repo README says otherwise.

### Main application

| Path | License | Copyright |
|---|---|---|
| Local additions (small — see `LICENSE`) | MIT | 2026 Dan Meany |
| `scaife/scaife-viewer-2026-08-10-001/` (bulk of the tree) | MIT | 2017–2020 Perseus Digital Library |

### `deps/` — dependencies and ecosystem repos

| Repo | License | Copyright | Notes |
|---|---|---|---|
| `backend` | MIT | 2017–2020 Perseus Digital Library | Licenses live in `core/LICENSE` and `atlas/LICENSE` (no top-level LICENSE) |
| `frontend` | MIT | 2017–2020 Perseus Digital Library | Top-level `package.json` declares MIT; every one of the 42 sub-packages carries its own MIT `LICENSE` |
| `scaife-widgets` | MIT | 2017–2020 Perseus Digital Library | |
| `MyCapytain` | **MPL 2.0** | (see `LICENSE.txt`) | `jacobwegner` fork used by `requirements.txt` |
| `scaife-cts-api` | MIT | 2017–2018 Perseus Digital Library | |
| `scaife-search-indexer` | MIT | 2017–2019 Perseus Digital Library | |
| `scaife-skeleton` | MIT | 2017–2020 Perseus Digital Library | |
| `scaife-stack` | MIT (placeholder) | *unspecified* | Both `frontend/LICENSE` and `backend/LICENSE` say `FIXME: Licensee?` in place of a copyright holder |
| `ogl-pdl-annotations` | MIT | 2017–2021 Perseus Digital Library | |
| `explorehomer` | MIT | 2017–2020 Perseus Digital Library | |
| `explorehomer-atlas` | MIT | 2017–2020 Perseus Digital Library | |
| `sv-mini-atlas` | MIT | 2017–2020 Perseus Digital Library | |
| `morpheus-perseids` | **MPL 2.0** | Perseids Project | C morphology engine |
| `morpheus-perseids-api` | MIT | 2018 Perseids Project | Ruby JSON wrapper around Morpheus |
| `morpheus-combined` | (local) | — | Multi-stage Dockerfile that builds Morpheus + API natively for the host architecture (arm64 or x86_64) |
| `lexica` | CC BY-SA 4.0 | Perseus Digital Library | Full LSJ (27 shards, Betacode) + Lewis & Short TEI |
| `harrington-trees` | MIT | 2018 Perseids Project | Treebank commentaries (cloned but not currently ingested) |
| `homer.opencommentaries.org` | MIT | 2026 New Alexandria Foundation | Homer commentary markdown |
| `pausanias.opencommentaries.org` | MIT | 2025 New Alexandria Foundation | Pausanias commentary markdown |
| `pindar.opencommentaries.org` | MIT | 2026 New Alexandria Foundation | Pindar commentary markdown |

### Removed

The following downstream demo/atlas repos were cloned but removed because they
shipped with no license and are not required dependencies of the main app:
`delarose`, `hmt-cite-atlas`, `readbeowulf-atlas`, `readhomer`, `treebank-atlas`.

### Summary

- **MIT**: main app + 11 original deps + 4 offline-added deps (morpheus API, harrington-trees, 3 Open-Commentaries content repos)
- **MPL 2.0**: `MyCapytain` (fork) + `morpheus-perseids` (C morphology engine)
- **CC BY-SA 4.0**: `lexica` (LSJ + L&S TEI) + all three Perseus text corpora on disk
- **Placeholder / FIXME**: `scaife-stack`

### Perseus data (dictionaries + text corpora, external to this snapshot)

Data lives inside this tree at `./data-sources/` (overridable via
`$SCAIFE_DATA_SOURCES`), copied in from `PerseusDL/*` clones. Every corpus
is under **Creative Commons Attribution-ShareAlike 4.0 International
(CC BY-SA 4.0)**:

| Repo | License | Contents |
|---|---|---|
| `PerseusDL/canonical-greekLit` | CC BY-SA 4.0 | Ancient Greek texts (Homer, Plato, tragedians, etc.) |
| `PerseusDL/canonical-latinLit` | CC BY-SA 4.0 | Latin texts (Vergil, Cicero, Ovid, etc.) |
| `PerseusDL/canonical-pdlrefwk` | CC BY-SA 4.0 | Reference works / dictionaries: Liddell–Scott–Jones, Lewis & Short, Autenrieth, Smith's dictionaries (VIAF-keyed) |
| `OpenGreekAndLatin/First1KGreek` (optional, `data-sources/First1KGreek`) | CC BY-SA 4.0 (`license.md`) | First Thousand Years of Greek: Greek prose and poetry not in Perseus (Aristotle's logical works, Galen, patristic and Byzantine authors, scholia) |
| `PatristicTextArchive/pta_data` (optional, `data-sources/pta_data`) | per file, stated in each TEI header (Creative Commons; see `LICENSE`) | Patristic Text Archive: Greek and Latin patristic texts with manuscript transcriptions and translations, `urn:cts:pta:` |
| Opera Graeca Adnotata `original_Greek_files` (optional, `data-sources/oga/original_Greek_files/`, served with `SCAIFE_CORPORA=oga`) | CC BY-SA 4.0 (the three corpora's own licences, restated in OGA's README) | The 2024 snapshot of `canonical-greekLit`, `First1KGreek` and `pta_data` that OGA annotated; see "Corpus sets" |
| `translate_kit/kit-texts` (optional, `data-sources/kit-texts`) | source texts public domain; TEI arrangement and machine translations CC BY-SA 4.0 (stated in each header) | Texts the translate_kit exports when the source has no CTS edition: the kit builds the source edition and its English translation in one chapter/section scheme. Currently Ibn Khaldun's Muqaddimah from Arabic Wikisource (`urn:cts:arabicLit:ibnkhaldun.muqaddimah`, editions `kit-ara1` and `kit-eng1`, 1,068 sections) |
| `threedlite/hesiod` — `audio-samples/homeric-hymn-27-artemis/` (tracked, 1.5 MB) and any package staged by hand under `data-sources/audio/` | CC BY-SA 4.0 | Synthesized line-by-line readings; the attribution notice (Chamberlain CC BY 4.0 recordings, Perseus texts, Perseus treebank) is kept verbatim in each `package.yaml` and shown in the reader |

CC BY-SA 4.0 obligations if you redistribute or serve these:
- **Attribution**: credit Perseus Digital Library and preserve copyright notices.
- **ShareAlike**: any adapted/derived version of these texts or dictionaries
  must be released under CC BY-SA 4.0 (or a compatible license). Code that
  merely reads or serves the data is not a derivative work; edits to the XML
  themselves are.
- **No additional restrictions**: don't apply DRM or extra legal terms that
  would prevent downstream reuse of the data.

Full license text: `<data-source>/license.md` in each corpus repo.

### MPL 2.0 obligations (`MyCapytain`)

MPL 2.0 is *file-level* copyleft. It behaves like MIT in most day-to-day cases,
with one added obligation:

- **Using `MyCapytain` as an unmodified dependency**: keep the `LICENSE.txt`
  and copyright notice. No other obligations. Surrounding Scaife code stays
  under whatever license you like.
- **Modifying any file in `MyCapytain`**: the modified files must be made
  available under MPL 2.0 (source form). Files you add alongside them —
  and the rest of your project — are not affected; MPL does not "spread"
  the way GPL does.
- **Redistributing a build that includes `MyCapytain`**: point users to where
  they can obtain the MPL-licensed source of `MyCapytain` (a link to the fork
  is sufficient).
- **Patent grant**: contributors grant a patent license covering their
  contributions; it terminates automatically if you initiate patent
  litigation over the covered code.

Full license texts are in each repo's `LICENSE` (or `LICENSE.txt`) file.
