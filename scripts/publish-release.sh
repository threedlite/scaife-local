#!/usr/bin/env bash
# Publish files as the assets of a GitHub release with curl and a token: no browser, no `gh`.
#
#   GITHUB_TOKEN=<token> bash scripts/publish-release.sh <tag> "<title>" <file>...
#
# The release is looked up by tag in the repository `origin` points at (RELEASE_REPO=owner/name names
# another). A tag with no release gets one, created as a draft on RELEASE_TARGET (default: the current
# branch), so nothing is public until every file is up; a release that exists already, draft or
# published, receives the files. Each file is uploaded as an asset under its own name, the size GitHub
# reports is checked against the file, and the release is published (the draft flag cleared) only when
# every upload checked out. An asset of the same name already in the release stops the run unless
# --replace is given, which deletes it first. Prints each asset's download URL; exits 1 on any failure,
# 2 on usage. The token needs the `repo` scope (classic) or `contents: write` (fine-grained) on the
# repository; make one at https://github.com/settings/tokens. `git credential fill` is tried for
# github.com when GITHUB_TOKEN is unset (a stored https login is a token too).
# Tests: scripts/test_publish_release.py (a stub curl).
set -u
REPLACE=0
args=()
for a in "$@"; do case "$a" in --replace) REPLACE=1 ;; *) args+=("$a") ;; esac; done
set -- "${args[@]+"${args[@]}"}"
if [ $# -lt 3 ]; then echo "usage: GITHUB_TOKEN=<token> $0 [--replace] <tag> \"<title>\" <file>..." >&2; exit 2; fi
TAG="$1"; TITLE="$2"; shift 2
for f in "$@"; do [ -f "$f" ] || { echo "ERROR: $f is not a file" >&2; exit 2; }; done

cd "$(dirname "$0")/.."
REPO="${RELEASE_REPO:-$(git remote get-url origin 2>/dev/null | sed -E 's#^(https://github\.com/|git@github\.com:)##; s#\.git$##')}"
case "$REPO" in */*) ;; *) echo "ERROR: no GitHub repository found in origin; set RELEASE_REPO=owner/name" >&2; exit 2 ;; esac
TARGET="${RELEASE_TARGET:-$(git branch --show-current 2>/dev/null)}"
API="${GITHUB_API:-https://api.github.com}"
UPLOADS="${GITHUB_UPLOADS:-https://uploads.github.com}"

TOKEN="${GITHUB_TOKEN:-}"
if [ -z "$TOKEN" ] && command -v git >/dev/null 2>&1; then
  TOKEN="$(printf 'protocol=https\nhost=github.com\n\n' | GIT_TERMINAL_PROMPT=0 git credential fill 2>/dev/null | sed -n 's/^password=//p' | head -1)"
fi
if [ -z "$TOKEN" ]; then
  echo "ERROR: no token. Put a GitHub personal access token with the repo scope in GITHUB_TOKEN" >&2
  echo "       (https://github.com/settings/tokens), or store your https login with git so 'git credential fill' has it" >&2
  exit 2
fi

TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
api() {   # method url [curl args...] -> body in $TMP/body, status printed
  local method="$1" url="$2"; shift 2
  curl -sS -o "$TMP/body" -w '%{http_code}' -X "$method" -H "Authorization: Bearer $TOKEN" -H "Accept: application/vnd.github+json" "$@" "$url"
}
field() { python3 -I -c 'import json,sys; v=json.load(open(sys.argv[1])); print(v.get(sys.argv[2], ""))' "$TMP/body" "$1"; }
asset_id() {   # id of the asset named $1 in the release body, or ""
  python3 -I -c 'import json,sys; v=json.load(open(sys.argv[1])); print(next((a["id"] for a in v.get("assets", []) if a["name"] == sys.argv[2]), ""))' "$TMP/body" "$1"
}
json_str() { python3 -I -c 'import json,sys; print(json.dumps(sys.argv[1]))' "$1"; }

st="$(api GET "$API/repos/$REPO/releases/tags/$TAG")"
CREATED=0
if [ "$st" = 404 ]; then
  echo "[publish-release] no release for tag $TAG; creating a draft on $TARGET"
  body="{\"tag_name\": $(json_str "$TAG"), \"target_commitish\": $(json_str "$TARGET"), \"name\": $(json_str "$TITLE"), \"draft\": true}"
  st="$(api POST "$API/repos/$REPO/releases" -H "Content-Type: application/json" --data "$body")"
  [ "$st" = 201 ] || { echo "ERROR: creating the release failed (HTTP $st): $(cut -c1-300 "$TMP/body")" >&2; exit 1; }
  CREATED=1
elif [ "$st" != 200 ]; then
  echo "ERROR: looking up the release failed (HTTP $st): $(cut -c1-300 "$TMP/body")" >&2; exit 1
fi
ID="$(field id)"; DRAFT="$(field draft)"
cp "$TMP/body" "$TMP/release"
echo "[publish-release] release $TAG (id $ID, draft $DRAFT) in $REPO"

for f in "$@"; do
  name="$(basename "$f")"; size="$(wc -c < "$f" | tr -d ' ')"
  cp "$TMP/release" "$TMP/body"; existing="$(asset_id "$name")"
  if [ -n "$existing" ]; then
    if [ "$REPLACE" = 1 ]; then
      st="$(api DELETE "$API/repos/$REPO/releases/assets/$existing")"
      [ "$st" = 204 ] || { echo "ERROR: deleting the old asset $name failed (HTTP $st)" >&2; exit 1; }
      echo "[publish-release] replaced: $name"
    else
      echo "ERROR: the release already has an asset named $name; pass --replace to replace it" >&2; exit 1
    fi
  fi
  echo "[publish-release] uploading $name ($size bytes)"
  st="$(api POST "$UPLOADS/repos/$REPO/releases/$ID/assets?name=$name" -H "Content-Type: application/octet-stream" --data-binary "@$f")"
  [ "$st" = 201 ] || { echo "ERROR: uploading $name failed (HTTP $st): $(cut -c1-300 "$TMP/body")" >&2; exit 1; }
  got="$(field size)"
  [ "$got" = "$size" ] || { echo "ERROR: GitHub holds $got bytes of $name, the file has $size; the release stays a draft" >&2; exit 1; }
  echo "[publish-release] ok: $(field browser_download_url)"
done

if [ "$DRAFT" = "True" ]; then
  st="$(api PATCH "$API/repos/$REPO/releases/$ID" -H "Content-Type: application/json" --data '{"draft": false}')"
  [ "$st" = 200 ] || { echo "ERROR: publishing the release failed (HTTP $st): $(cut -c1-300 "$TMP/body")" >&2; exit 1; }
  echo "[publish-release] published: $(field html_url)"
else
  echo "[publish-release] the release was already published; the assets are live"
fi
