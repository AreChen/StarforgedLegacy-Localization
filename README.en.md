# StarforgedLegacy-Localization

[简体中文](README.md) · **English**

Community localization tools and unofficial language packs for *Starforged Legacy*. The only published pack is **Simplified Chinese for Steam on Windows, build 0.5.1@3555**.

## Start a translation

Clone the repository, follow [setup](docs/maintain.en.md#setup), then run these commands in the same PowerShell window. Replace `fr` with your language tag.

```powershell
& $py scripts/maintain.py init --locale fr
& $py scripts/maintain.py check --locale fr
```

Edit the English starter text in `translations/locales/fr/`. You can translate and run checks without owning a local game installation. Building a pack requires the matching game files.

[Translation and build guide](docs/maintain.en.md) · [Game updates](docs/maintain.en.md#game-updates) · [Release checklist](docs/maintain.en.md#release-checklist) · [CI](https://github.com/AreChen/StarforgedLegacy-Localization/actions/workflows/check.yml)

## Install the Simplified Chinese pack

**[Download v27](https://github.com/AreChen/StarforgedLegacy-Localization/releases/download/v27/StarforgedLegacy-Localization-0.5.1-zh-CN-v27-Package.zip)** · [Release notes and checksums](https://github.com/AreChen/StarforgedLegacy-Localization/releases/tag/v27)

1. Close the game. In Steam, browse local files and open `Untitled_Space_Game\Content\Paks`.
2. Back up any existing files with the same names outside the game directory.
3. Extract the three `Untitled_Space_Game-Windows_P` files (`.pak`, `.ucas`, `.utoc`) into that folder and restart the game.

Install one language pack at a time. To uninstall or prepare for a game update, close the game and move only those three files out of the folder. [Report an issue](https://github.com/AreChen/StarforgedLegacy-Localization/issues).
