#!/usr/bin/env bash
# Compare the exact candidate image with the pinned upstream before exercising it.
set -euo pipefail
cd "$(dirname "$0")/.."
. ./upstream.env
candidate=${1:?provide candidate image ID or pinned digest}
mkdir -p work
out=$(mktemp -d work/compare.XXXXXXXX)
echo "$out"
for label in official candidate; do
    image="$BASE"
    if [[ "$label" == candidate ]]; then image="$candidate"; fi
    docker image inspect --format '{{.Os}}/{{.Architecture}} {{json .Config.Entrypoint}} {{.Config.User}}' "$image" > "$out/$label.info"
    docker run --pull never --network none --read-only --user 1001:1001 --rm --entrypoint sh "$image" -ec '
        test "$(/jellyfin/jellyfin --version 2>&1 || true)" = "Jellyfin.Server 12.4.0.0"
        cd /jellyfin
        sha256sum /usr/lib/jellyfin-ffmpeg/ffmpeg /usr/lib/jellyfin-ffmpeg/ffprobe
        find jellyfin-web -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum
        find . -maxdepth 1 -name "*.so" -exec sha256sum {} + | LC_ALL=C sort
    ' >> "$out/$label.info"
    docker run --pull never --network none --read-only --user 1001:1001 --rm --entrypoint cat "$image" /jellyfin/jellyfin.deps.json \
        | jq -r '.libraries | keys[]' > "$out/$label.packages"
done
diff -u "$out/official.info" "$out/candidate.info"
diff -u "$out/official.packages" "$out/candidate.packages"
