#!/bin/sh
# Install blood-scraper for your coding agents.
#
#   sh install.sh               download the release, check it, and install the command and the skill
#   sh install.sh --dry-run     print what would change
#   sh install.sh --build       build from this checkout instead, with Blood
#   sh install.sh --uninstall   remove the command and the skill
set -eu

version=0.1.0
# The release files must match these. They are part of the repository, so a changed release does not install.
sha256_macos_arm64=e834929cdecd6b2367631c5e32611de0b92c03f5ce976c29bced743fa3a77b87
sha256_linux_x86_64=00da1b6172af29f9a2f64459468573ce368c79741501ce20f03bfdbd4f90c485
sha256_linux_arm64=6d568f957fd7217e12331cd5a892f3ae4a3d9683bff158b0782e78b1a643cd82

bin="$HOME/.local/bin/blood-scraper"
skill=web-research-scrape
repo=https://github.com/KalarisLabs/blood-scraper

die() { echo "$*" >&2; exit 1; }

# A function runs only when the shell has read all of it, so a cut-off download does nothing.
main() {

[ "$#" -le 1 ] || { echo "give one option at a time" >&2; exit 2; }
mode=download
case "${1:-}" in
  "") ;;
  --dry-run) mode=dry ;;
  --build) mode=build ;;
  --uninstall) mode=remove ;;
  *) echo "options: --dry-run, --build, --uninstall" >&2; exit 2 ;;
esac

# Claude Code reads ~/.claude/skills. Codex, Cursor, OpenCode, Gemini CLI, Copilot and Pi read ~/.agents/skills.
targets=""
[ ! -d "$HOME/.claude" ] || targets="$HOME/.claude/skills/$skill"
for d in .agents .codex .cursor .config/opencode .gemini .copilot .pi; do
  if [ -d "$HOME/$d" ]; then
    targets="$targets
$HOME/.agents/skills/$skill"
    break
  fi
done

each_target() {
  printf '%s\n' "$targets" | while IFS= read -r t; do [ -z "$t" ] || "$1" "$t"; done
}
show() { echo "  $1/SKILL.md"; }
put() { mkdir -p "$1"; cp "$from/SKILL.md" "$1/SKILL.md"; }
drop() { rm -f "$1/SKILL.md"; rmdir "$1" 2>/dev/null || true; }

if [ "$mode" = remove ]; then
  rm -f "$bin"
  each_target drop
  echo "Removed blood-scraper. Saved pages are still in ~/.cache/blood-scraper."
  exit 0
fi

echo "Files to install:"
echo "  $bin"
each_target show
[ -n "$targets" ] || echo "  (no agent found, so no skill)"
[ "$mode" != dry ] || exit 0

from=$(mktemp -d)
trap 'rm -rf "$from"' EXIT
trap 'exit 1' HUP INT TERM

if [ "$mode" = build ]; then
  root=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
  [ -f "$root/src/package.blood" ] || die "--build needs a checkout of $repo"
  blood=$(command -v blood || true)
  [ -n "$blood" ] || blood="$HOME/.blood/bin/blood"
  if [ ! -x "$blood" ]; then
    echo "Blood is not installed. Install version 0.0.28, then run this script again:" >&2
    die "  curl -fsSL https://blood-lang.org/install.sh | sh -s -- --version 0.0.28"
  fi
  (cd "$root/src" && "$blood" build --release)
  cp "$root/src/blood_scraper" "$from/blood-scraper"
  cp "$root/skills/$skill/SKILL.md" "$from/SKILL.md"
else
  case "$(uname -sm)" in
    "Darwin arm64") system=macos-arm64 want=$sha256_macos_arm64 ;;
    "Linux x86_64") system=linux-x86_64 want=$sha256_linux_x86_64 ;;
    "Linux aarch64") system=linux-arm64 want=$sha256_linux_arm64 ;;
    *) die "There is no release for $(uname -sm). It supports Apple Silicon Macs, and Linux on x86-64 or ARM." ;;
  esac
  [ -n "$want" ] || die "This version has no release yet. Use --build."
  name="blood-scraper-$version-$system.tar.gz"
  echo "Downloading $name"
  curl -fsSL --proto '=https' --retry 2 --connect-timeout 20 -o "$from/$name" "$repo/releases/download/v$version/$name" \
    || die "The download failed."
  if command -v sha256sum >/dev/null 2>&1; then got=$(sha256sum "$from/$name"); else got=$(shasum -a 256 "$from/$name"); fi
  [ "${got%% *}" = "$want" ] || die "The download does not match its checksum, so nothing was installed."
  tar -xzf "$from/$name" -C "$from"
fi

mkdir -p "$(dirname "$bin")"
cp "$from/blood-scraper" "$bin.new"
chmod 755 "$bin.new"
mv "$bin.new" "$bin"
each_target put
"$bin" version || die "The command does not run on this system. On Linux it needs glibc 2.35 or later."
if ! "$bin" doctor; then
  die "Installed, but the check above failed, so reading pages will not work yet."
fi
echo "Start a new agent session to load the skill."
}

main "$@"
