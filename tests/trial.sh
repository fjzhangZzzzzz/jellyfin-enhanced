#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
. ./upstream.env
root="$PWD"
candidate=${1:?image ID}
mkdir -p work
cd "$(mktemp -d "$root/work/trial.XXXXXXXX")"
echo "$PWD"
mkdir -p config cache proof media/Movies/Orbit fixtures
chown 1001:1001 config cache fixtures
export LAB_PASSWORD="$(openssl rand -hex 16)"
for codec in aac ac3; do
    docker run --pull never --rm --network none --user 1001:1001 -v "$PWD/fixtures:/test" \
        --entrypoint /usr/lib/jellyfin-ffmpeg/ffmpeg "$BASE" -loglevel error \
        -f lavfi -i color=size=320x180:rate=10 -f lavfi -i sine=frequency=440:sample_rate=48000 \
        -t 25 -c:v libx264 -threads 1 -preset ultrafast -c:a "$codec" -b:a 96k "/test/$codec.mkv"
    ln -s "fixtures/$codec.mkv" "$codec.mkv"
done
docker run --pull never --rm --network none --user 1001:1001 -v "$PWD/fixtures:/test" \
    --entrypoint /usr/lib/jellyfin-ffmpeg/ffmpeg "$BASE" -loglevel error \
    -f lavfi -i color=size=320x180:rate=10 -f lavfi -i sine=frequency=440:sample_rate=8000 \
    -t 25 -c:v ffv1 -threads 1 -c:a pcm_s16le /test/ffv1.mkv
ln -s fixtures/ffv1.mkv ffv1.mkv
for mode in init "${@:2}"; do
    image="$candidate"
    if [[ "$mode" == init ]]; then image="$BASE"; fi
    setting=$mode
    if [[ "$mode" == seed || "$mode" == restart ]]; then setting=enforce; fi
    cid=$(docker run --pull never --rm -d --network none --user 1001:1001 --cpus 2 --memory 1g \
        -e JF_STRM_MODE="$setting" -e JF_STRM_PATHS=/media/Movies/=/example/Movies/ -e JF_STRM_ORIGIN=http://127.0.0.1:5244 -v "$PWD/config:/config" -v "$PWD/cache:/cache" \
        -v "$PWD/proof:/proof:ro" -v "$PWD/media:/media:ro" "$image")
    trap 'docker logs "$cid" 2>&1 | grep "^StrmReuse " | tail -35 || true; docker stop -t 30 "$cid" >/dev/null || true' EXIT
    pid=$(docker inspect -f '{{.State.Pid}}' "$cid")
    nsenter -t "$pid" -n python3 "$root/tests/trial.py" "$mode"
    if [[ "$mode" == enforce ]]; then
        for seg in /cache/segment0.ts /cache/segment-1.ts; do
            docker exec "$cid" /usr/lib/jellyfin-ffmpeg/ffprobe -v error -show_entries stream=codec_name -of csv=p=0 "$seg" | sort -u
            docker exec "$cid" /usr/lib/jellyfin-ffmpeg/ffmpeg -v error -xerror -i "$seg" -t 0.2 -f null -
        done
    fi
    docker logs "$cid" 2>&1 | grep "^StrmReuse " || true
    docker stop -t 30 "$cid" >/dev/null
    trap - EXIT
done
