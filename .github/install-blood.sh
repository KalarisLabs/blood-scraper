#!/bin/sh
# Installs Blood for the workflows. The hashes are here, so a changed download stops the build.
set -eu
version=0.0.28
case "$(uname -s)-$(uname -m)" in
  Darwin-arm64) system=macos-arm64 sha256=67037f4b13d6e8eacfd9f320dac2a02f9f6fe393263bed06d02ba281db2d9ee1 ;;
  Linux-x86_64) system=linux-x86_64 sha256=6722f48ec0407017595c0539682077132385607710f1657e3766884a6483365b ;;
  Linux-aarch64) system=linux-arm64 sha256=657610f36a2c0b04148a651f2f1308f58ef304e11f2991a4b7e0ad2207db1bce ;;
  *) echo "No Blood build for this system." >&2; exit 1 ;;
esac
file=$(mktemp)
curl -fsSL --proto '=https' --retry 3 -o "$file" \
  "https://github.com/anomalyco/blood/releases/download/v$version/blood-$version-$system.tar.gz"
echo "$sha256  $file" | shasum -a 256 -c -
mkdir -p "$HOME/.blood/default"
tar -xzf "$file" -C "$HOME/.blood/default"
echo "$HOME/.blood/default" >> "$GITHUB_PATH"
