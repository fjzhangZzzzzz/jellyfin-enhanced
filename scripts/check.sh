#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
. ./upstream.env
mkdir -p work
curl -fsSL --retry 3 --proto '=https' "https://codeload.github.com/jellyfin/jellyfin/tar.gz/$UPSTREAM" -o work/jf.tgz
curl -fsSL --retry 3 --proto '=https' "https://builds.dotnet.microsoft.com/dotnet/Sdk/$SDK/dotnet-sdk-$SDK-linux-x64.tar.gz" -o work/sdk.tgz
docker pull --platform linux/amd64 "$BASE"
bash scripts/publish.sh candidate
cmp LICENSE work/candidate/src/LICENSE
bash scripts/image.sh candidate "$(git rev-parse HEAD)"
image=$(cat work/candidate/image.id)
bash scripts/compare.sh "$image"
sudo bash tests/compat.sh "$image"
sudo bash tests/trial.sh "$image" off observe seed restart enforce
