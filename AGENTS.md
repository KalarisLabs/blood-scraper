# For coding agents

## If the user asked you to install blood-scraper

1. Run `curl -fsSL https://raw.githubusercontent.com/KalarisLabs/blood-scraper/main/install.sh | sh -s -- --dry-run` and show the user the list of files.
2. After the user agrees, run `curl -fsSL https://raw.githubusercontent.com/KalarisLabs/blood-scraper/main/install.sh | sh`. It downloads the release, checks its hash, and needs no compiler.
3. Check that `doctor` reports `network: ok`.
4. Tell the user to start a new session.

## If you only need to read a web page

Follow [`skills/web-research-scrape/SKILL.md`](skills/web-research-scrape/SKILL.md).

## If you are changing this repo

- The engine is in `src/`. Run `blood check`, `blood test`, and `blood lint` there.
- `judge.blood` and `core.blood` stay free of I/O. `next_step` in `core.blood` is the only place that picks the next step.
- Add a test with a recorded page for every wrong verdict you fix.
- Blood 0.0.28 builds it. `./install.sh --build` installs your checkout.
- To release, work on a branch. Change the version in `install.sh`, `src/package.blood`, and `src/main.blood`, and empty the three hashes in `install.sh`. Push a `v` tag for that commit. When the release is published, put its hashes in `install.sh`. Only then merge, because people install from `main`.
- Read [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) before you add a module. Do not add bot-protection workarounds.
