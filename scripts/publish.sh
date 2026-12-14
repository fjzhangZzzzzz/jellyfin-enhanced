#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
. ./upstream.env
mode=${1:?baseline or candidate}
case "$mode" in baseline|candidate) ;; *) exit 2 ;; esac
root="$PWD/work"
export DOTNET_ROOT="$root/sdk" DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1
export DOTNET_CLI_HOME="$root/home" NUGET_PACKAGES="$root/packages" DOTNET_PROCESSOR_COUNT=2
export PATH="$DOTNET_ROOT:$PATH"
src="$root/$mode/src"
mkdir -p "$root" "$root/home"
echo "$SOURCE_SHA256  $root/jf.tgz" | sha256sum -c -
echo "$SDK_SHA512  $root/sdk.tgz" | sha512sum -c -
if [[ ! -x "$DOTNET_ROOT/dotnet" ]]; then
    mkdir -p "$DOTNET_ROOT"
    tar -xzf "$root/sdk.tgz" -C "$DOTNET_ROOT"
fi
mkdir -p "$root/$mode"
mkdir "$src"
tar -xzf "$root/jf.tgz" -C "$src" --strip-components=1 "jellyfin-$UPSTREAM"
if [[ "$mode" == candidate ]]; then
    for patch in "$PWD"/patches/*.patch; do
        (cd "$src"; export GIT_CEILING_DIRECTORIES="$root"; git apply --check "$patch"; git apply "$patch")
    done
fi
if [[ "$mode" == candidate ]]; then test -s "$src/MediaBrowser.Controller/Providers/StrmReuse.cs"; fi
if [[ -d locks ]]; then
    cp -r locks/. "$src/"
    restore=(--locked-mode)
elif [[ "$mode" == baseline && "${BOOTSTRAP_LOCKS:-0}" == 1 ]]; then
    restore=(--use-lock-file)
else
    echo "Reviewed NuGet locks required" >&2
    exit 1
fi
cd "$src"
test "$(dotnet --version)" = "$SDK"
project=Jellyfin.Server/Jellyfin.Server.csproj
dotnet restore "$project" -r linux-x64 "${restore[@]}" -p:SelfContained=true -m:1
dotnet publish "$project" --no-restore -c Release -r linux-x64 --self-contained true -o "$root/$mode/image/server" -m:1 -p:UseSharedCompilation=false
test "$("$root/$mode/image/server/jellyfin" --version 2>&1 || true)" = "Jellyfin.Server 12.4.0.0"
jq -e '[.runtimeOptions.includedFrameworks[].version] == ["10.0.14","10.0.14"]' "$root/$mode/image/server/jellyfin.runtimeconfig.json"
