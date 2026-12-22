# Translate Starforged Legacy

[简体中文](maintain.md) · **English**

## Setup

Use [Git](https://git-scm.com/downloads/win), [Python 3.13](https://www.python.org/downloads/windows/) and PowerShell on Windows. If you plan to contribute a pull request, fork the repository and clone your fork instead.

```powershell
git clone https://github.com/AreChen/StarforgedLegacy-Localization.git
cd StarforgedLegacy-Localization
py -3.13 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements.txt
& $py scripts/maintain.py check --all
& $py -m pytest -q
```

The commands below use the same PowerShell window. Set `$py` again if you start a new session.

## Add a language

Choose a language tag, for example `fr`, `es-ES` or `pt-BR`. Check for an existing directory under `translations/locales/` before initializing. Simplified Chinese (`zh-CN`) lives in `translations/current/` and provides the shared source identities.

```powershell
& $py scripts/maintain.py init --locale fr
```

This creates `translations/locales/fr/` once. It starts with English text and substitutes ASCII for two unsupported arrows. Open the files in a UTF-8 editor. Each JSONL line is a separate record. Edit only `target` and keep the order intact.

| File | How to identify a string |
| --- | --- |
| `stringtable.jsonl` | Asset and lookup key, including menus, tutorials and events |
| `raw.jsonl` | Asset, source and occurrence, including display fallbacks |
| `locres.jsonl` | Namespace, key and source, including native prompts and dynamic labels |
| `compat.json` | Translate the values of both drone bay labels. Keep the keys unchanged. |

For example, find `SkillTree` and `Requires` in `locres.jsonl` and change the target from `REQUIRES` to `PRÉREQUIS`. Check related fallbacks in the other files. Preserve placeholders such as `{0}` and `{Destination}`, line breaks, rich-text tags, percent signs and plural syntax. Avoid global replacements. A label like `Standard` can also be a leaderboard identifier.

```powershell
& $py scripts/maintain.py check --locale fr
& $py -m pytest -q
```

Checks allow unfinished English text to support work in progress. Review remaining English strings manually. Commit only your language directory for translation changes. CI checks all languages and runs tests without game assets.

## Build a local pack

Install [RTK](https://github.com/rtk-ai/rtk/releases), [retoc 0.1.5](https://github.com/trumank/retoc/releases/tag/v0.1.5) and [repak 0.2.3](https://github.com/trumank/repak/releases/tag/v0.2.3) on PATH. Alternatively pass `--retoc` and `--repak` with the executable paths. Follow retoc's upstream instructions if it requests an Oodle dependency. Use a short checkout path and allow space for a full extraction per run.

```powershell
$game = 'D:\SteamLibrary\steamapps\common\Project Starborn'  # Change to your Steam folder
& $py scripts/maintain.py build --locale fr --game $game
```

This reads Steam build **0.5.1@3555** and writes to a unique `work/build-*/` directory. After `Verified local package`, find the ZIP and `SHA256SUMS.txt` under its `artifacts/` folder. Follow the [installation steps](../README.en.md#install-the-simplified-chinese-pack) with your own ZIP.

Each pack replaces the game's English resources. Install one at a time. Changing the README language only switches documentation. The Chinese pack uses DroidSansFallback. Other languages use the game's nine original Western font faces. Builds stop if a face lacks a required glyph. Additional scripts may need separate font, shaping or right-to-left layout work. Do not disable glyph checks.

## Game updates

Remove the previous overlay while the game is closed and verify that the base game launches. For a compatible UE5.7 build, run:

```powershell
& $py scripts/maintain.py diff --locale fr --game $game
```

Review `work/diff-*/summary.json` and the adjacent files. This command creates review lists without altering the translation or game.

1. Check added or changed keys, removed sources and unusual paths in `table-review.json`. Validate new table formats before extending `stringtable.table_path`.
2. Compare `raw-candidates.json` and `raw-review.json` with the new assets. Matching occurrence counts alone cannot establish the intended context. Inspect `extra-review.json` for invariant and empty-namespace properties.
3. Review `ftext-review.json` against `ftext-identities.json`. Check native text and alternate branches separately. See [troubleshooting](../.agents/skills/starforged-localization/references/troubleshooting.md).
4. Port the shared source identities and all locale catalogs together. Review the version, font hashes, compatibility labels and skill widget checks in `scripts/maintain.py`. Only after review, update `translations/current/baseline.json` using the new original file hashes, review records and `identity_hash` for each catalog. Never reuse old asset offsets without verification.

## Release checklist

Run checks on a clean commit and wait for [CI](https://github.com/AreChen/StarforgedLegacy-Localization/actions/workflows/check.yml). Build each language locally. Review the verification report, then test skills, the map, HUD, leaderboard, upgrades and drone bays in game. Document known gaps.

Create a new tag on the tested commit. Draft a GitHub Release with the exact game build, language, installation and rollback instructions. Attach the verified ZIP and its checksums. Never upload the original containers, executables or workspace. After publishing, re-download the ZIP, compare its SHA-256 and update both README links.
