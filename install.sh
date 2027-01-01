#!/bin/sh
# Build blood-scraper from this checkout and install it for your coding agents.
#
#   ./install.sh              build, then install the command and the skill
#   ./install.sh --dry-run    print what would change
#   ./install.sh --uninstall  remove the command and the skill
set -eu

root=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
bin="$HOME/.local/bin/blood-scraper"
skill=web-research-scrape
mode=install
[ "$#" -le 1 ] || { echo "give one option at a time" >&2; exit 2; }
case "${1:-}" in
  "") ;;
  --dry-run) mode=dry ;;
  --uninstall) mode=remove ;;
  *) sed -n '2,6p' "$0" >&2; exit 2 ;;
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
put() { mkdir -p "$1"; cp "$root/skills/$skill/SKILL.md" "$1/SKILL.md"; }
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
[ "$mode" = install ] || exit 0

blood=$(command -v blood || true)
[ -n "$blood" ] || blood="$HOME/.blood/bin/blood"
if [ ! -x "$blood" ]; then
  echo "Blood is not installed. Install version 0.0.28, then run this script again:" >&2
  echo "  curl -fsSL https://blood-lang.org/install.sh | sh -s -- --version 0.0.28" >&2
  exit 1
fi

(cd "$root/src" && "$blood" build --release)
mkdir -p "$(dirname "$bin")"
cp "$root/src/blood_scraper" "$bin.new"
mv "$bin.new" "$bin"
each_target put
"$bin" version
if ! "$bin" doctor; then
  echo "Installed, but the check above failed, so reading pages will not work yet." >&2
  exit 1
fi
echo "Start a new agent session to load the skill."
