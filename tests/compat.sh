#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
. ./upstream.env
candidate=${1:?provide local image ID or pinned digest}
docker image inspect "$candidate" >/dev/null
docker image inspect "$BASE" >/dev/null
root="$PWD"
mkdir -p work
cd "$(mktemp -d "$root/work/compat.XXXXXXXX")"
echo "$PWD"
mkdir -p config cache media/Orbit
chown 1001:1001 config cache media media/Orbit
export LAB_PASSWORD="$(openssl rand -hex 16)"
docker run --pull never --rm --network none --user 1001:1001 -v "$PWD/media:/media" \
    --entrypoint /usr/lib/jellyfin-ffmpeg/ffmpeg "$BASE" -loglevel error \
    -f lavfi -i color=size=160x90:rate=1 -f lavfi -i sine=frequency=440:sample_rate=44100 \
    -t 1200 -c:v libx264 -threads 1 -preset ultrafast -c:a aac '/media/Orbit/Orbit (2020).mkv'
printf '1\n00:07:00,000 --> 00:07:03,000\nSample\n' > 'media/Orbit/Orbit (2020).zh.srt'
for phase in init write verify; do
    image="$BASE"
    if [[ "$phase" == write ]]; then image="$candidate"; fi
    cid=$(docker run --pull never --rm -d --network none --user 1001:1001 --cpus 2 --memory 1g \
        -v "$PWD/config:/config" -v "$PWD/cache:/cache" -v "$PWD/media:/media:ro" "$image")
    trap 'docker stop -t 30 "$cid" >/dev/null || true' EXIT
    pid=$(docker inspect -f '{{.State.Pid}}' "$cid")
    nsenter -t "$pid" -n python3 "$root/tests/compat.py" "$phase"
    docker stop -t 30 "$cid" >/dev/null
    trap - EXIT
done
