#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
. ./upstream.env
mode=${1:?baseline or candidate}
case "$mode" in baseline|candidate) ;; *) exit 2 ;; esac
revision=${2:?full product commit}
[[ "$revision" =~ ^[0-9a-f]{40}$ ]]
dir="work/$mode/image"
test -x "$dir/server/jellyfin"
test ! -e "$dir/server/jellyfin-web"
test -z "$(find "$dir" -type l -print -quit)"
docker image inspect "$BASE" >/dev/null
docker build --provenance=false --network none --pull=false --platform linux/amd64 \
    --build-arg "RELEASE=${RELEASE:-dev}" --build-arg "BASE=$BASE" --build-arg "UPSTREAM=$UPSTREAM" --build-arg "REVISION=$revision" \
    --iidfile "work/$mode/image.id" -f Dockerfile "$dir"
docker image inspect --format '{{.Id}} {{.Size}}' "$(cat "work/$mode/image.id")"
