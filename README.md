# StarBornZH

《Starforged Legacy》非官方简体中文补丁、翻译对照与本地化工具。适用于 Windows Steam 版 **0.5.0@3459**。

## 下载与安装

**[下载 v26 完整汉化包](https://github.com/AreChen/StarBornZH/releases/download/v26/StarBornZH-0.5.0-Translation-v26-Package.zip)** · [发布说明与校验文件](https://github.com/AreChen/StarBornZH/releases/tag/v26)

1. 完全退出游戏。在 Steam 中浏览游戏本地文件，进入 `Untitled_Space_Game\Content\Paks`。
2. 如果已有同名补丁，将原有的三件套一起备份到游戏目录外。
3. 从下载的 ZIP 中解出 `Untitled_Space_Game-Windows_P.pak`、`.ucas` 和 `.utoc` 三个文件，直接放进上述目录。无需先安装 v25。GitHub 的 Source code 压缩包仅含源码。
4. 重启游戏。卸载时退出游戏，将上述三个 `_P` 文件一起移出。请保留所有原版文件。游戏更新后请先移出旧补丁，等对应版本适配后再装。

ZIP SHA-256 为 `D7348CDFC06014CAC7C97C46C3C4F19B804E54A91EC85AA4FAE7FE2C99E79ACD`。

发现漏译、方块字或闪退时，请在 [Issues](https://github.com/AreChen/StarBornZH/issues) 提供游戏版本、补丁版本、界面入口、触发条件和截图。请遮盖账号信息，避免上传完整崩溃转储。

## 参与维护

翻译见 [0.5.0 文本](translations/0.5.0/) 和 [动态界面](translations/0.5.0-native/)。请保留原文、格式参数和查询键。先读 [AGENTS.md](AGENTS.md) 与[项目级 skill](.agents/skills/starborn-localization/SKILL.md)。

本地使用 Windows 和 Python 3.13。安装 `requirements.txt` 中的依赖后，运行 `python -m pytest -q` 可在无游戏文件的环境中测试。构建还需要本地游戏、retoc、repak、RTK、旧版映射与回读目录。源码仓库不含这些输入，详见[构建清单](.agents/skills/starborn-localization/references/build-release.md)。

## 当前结论

**0.5.0@3459 最新热修为 v26**。补充动态界面原生文本，修正技能树分类表参数。
已安装并核对三件套，实机复测待确认。见 [v26 报告](docs/2026-12-20_localization-v26-native-ui.md)。
分发包为 `artifacts/StarBornZH-0.5.0-Translation-v26-Package.zip`。下文 v25 为基础版本。

可以汉化，而且文本入口比预期清晰：

- 游戏是 Unreal Engine 5.7.4。
- 主内容使用未加密 IoStore：`Untitled_Space_Game-Windows.utoc/.ucas`，另有
  `global.utoc/.ucas`。
- 原始版本没有游戏侧项目 `.locres/.locmeta`，`DefaultGame.ini` 只打包了英文文化；v16
  另外放入了 `Game` 目标的 `.locres/.locmeta`，并保留 `Engine` 目标资源以覆盖原生通知。
- 已从 IoStore 成功转换出 17 个 `StringTable` 资产；其中包含菜单、教程、增强件、
  技能、任务、地图修正、奖励和大量随机事件文本。
- 原始 `StringTable` 资产可以用 `retoc` 做 Zen → Legacy → Zen round-trip，且
  `retoc verify` 通过。这意味着可以走“提取 → 翻译 → 回写 StringTable → 新 IoStore
  覆盖包”的路线，不需要把 ASA 的 `ShooterGame.locres` 机制硬套过来。

v25 基于 0.5.0 的 10,923 个资产重新提取，17 张表的 4,161 条原始记录全部映射，另补回原版仍引用的两个无人机舱分类键。玩家在 v25 的技能树、星图和战斗界面发现的漏译已纳入 v26 排查。详见 [v25 适配报告](docs/2026-12-20_localization-Starforged-Legacy-0.5.0-report.md)。

v24 从新版五个原始容器重新完整提取 8,626 个资产。12 张 StringTable 共 2,458 条值全部映射，显式翻译 475 条新增/变更文本；补充无人机、舰船专属能力、配装、通知等命名型 FText，最终应用 3,575 处精确 FString 和每套 locres 的 3,013 个身份。556 个资产、9,508 个 export 完成结构校验，556 份 UEXP 逐字节回读一致；1,093 条表引用全部解析。排行榜后台 `Standard`、`Endless`、`CombatCircuit` 保持英文。九个字体原样保留 v19 载荷，覆盖全部译文的 1,638 个不同字符。详见 [v24 适配报告](docs/2026-10-06_localization-Starforged-Legacy-0.4.1-report.md)。

历史 v23 基于原版 0.3.3 完整提取和迁移，处理了旧 0.3.2 v22 覆盖造成的反序列化启动崩溃。它的 252 个资产和 2,107 条表值只适用于该旧版本，不应直接装回 0.4.1。详见 [v23 报告](docs/2026-09-11_localization-Starforged-Legacy-0.3.3-report.md)。

v19 将原版完整 cooked DroidSansFallback 字体载荷覆盖到全部九个实际字体路径，用户已确认方块字问题解决；v20–v25 原样保留这九个文件。此前 v18 将问号误判为需要补 `U+25CA` 的诊断已被后续证据推翻，v17/v18 不应作为修复基础。

v20 补齐装备、组件、配装名称和说明、交互标记、按钮及动态弹窗。关键修复是把 locres 的原文哈希从错误的 CityHash 改为 Unreal `FCrc::StrCrc32<TCHAR>`，已与原版英文资源的 55,304 个条目吻合。旧通知翻译“存在但不生效”不能仅归因于本地化路径。详见 [v19/v20 修复报告](docs/2026-09-06_translation-v20.md)。用户后续截图已确认组件名称中文显示，但不等于所有新增译文都完成实机验证。

v21 修复升级选择页标题的 `<MISSING STRING TABLE ENTRY>`：恢复被误译的查询键 `UPGRADE`，保留表值“舰船升级”。仅改一个资产，字体/locres PAK 与 v20 完全相同；467 个资产回读一致、30 项测试通过，已安装，标题画面待重启确认。详见 [v21 报告](docs/2026-09-06_upgrade-title-v21.md)。后续维护先读 [AGENTS.md](AGENTS.md) 和[项目技能](.agents/skills/starborn-localization/SKILL.md)。

v22 修复“停滞断裂”“停滞爆炸”的富文本标签乱序与描述措辞，并阻止同步脚本再把新增标签堆到句首。只改两条表值；39 项测试和 467 资产回读通过，已安装，实际 tooltip 画面待重启确认。详见 [v22 修复记录](docs/2026-09-06_richtext-v22.md)。

早期基础翻译规模（不是当前容器规模）：

- 12 个 StringTable，1,538 条映射。
- 21 个 DataTable，1,410 条精确 FString 映射。
- 合计 2,948 条文本；所有映射均通过源文本、偏移、占位符和回读校验。
- 33 个 IoStore 包、34 个 chunk；字体使用独立的 5 文件 CJK `.ufont` PAK。

## 目录

```text
StarBornZH/
├─ scripts/       StringTable 解析、映射应用和 IoStore 构建辅助
├─ tests/         不依赖游戏文件的格式测试
├─ translations/ 活跃映射与示例（只放文本，不放 cooked 资产）
├─ work/          本地提取和中间文件（Git ignored）
├─ artifacts/     构建出的候选容器（Git ignored）
└─ reports/       分析报告（Git ignored）
```

## 当前候选包

| 内容 | 工程文件 | 说明 |
| --- | --- | --- |
| StringTable 映射 | `translations/mapping.json` | 1,538 条，含术语和语义审校修正 |
| DataTable 映射 | `translations/raw_mapping.json` | 1,410 条，按精确 FString 偏移回写 |
| 本轮资产增补 | `translations/raw-display-v20.json` | 504 处精确文本，223 个资产 |
| 本轮运行时翻译 | `translations/locres-v20-game.json` / `locres-v20-engine.json` | 每个目标 2,038 条，含既有翻译的原始身份映射 |
| 标题引用修复 | `translations/raw-upgrade-key-v21.json` | 恢复 UPGRADE 查询键，防止再次误译 |
| 富文本修复 | `translations/stringtable-richtext-v22.json` | 停滞断裂、停滞爆炸的图标/颜色标签归位 |
| 0.3.3 StringTable 覆盖 | `translations/stringtable-0.3.3-overrides.json` | 249 个新版新增/变更与富文本修正；最终当前表 2,107/2,107 已映射 |
| 0.3.3 FText 覆盖 | `translations/locres-0.3.3-overrides.json` | 新增、变更及可见 UI 的当前 namespace/key/source 身份 |
| 0.3.3 FString 策略 | `translations/raw-0.3.3-occurrence-overrides.json` | 22 个经审查的当前全出现项；其余按旧版出现序号迁移 |
| 0.4.1 StringTable 覆盖 | `translations/stringtable-0.4.1-overrides.json` | 475 条新增/变更译文；最终表 2,458/2,458 已映射 |
| 0.4.1 显示文本覆盖 | `translations/display-0.4.1-overrides.json` | 无人机、舰船、配装、UI 与通知；只应用于已识别的当前 FText |
| 0.5.0 新增与校对 | `translations/0.5.0/`、`translations/0.5.0-*.json` | 游戏文本、无键属性译文和共享键证据 |
| 当前迁移与发布脚本 | `scripts/release_v25.py`、`scripts/release_v26.py` | 先做 v25 迁移和回读，再核对 v26 动态文案与技能分类 |
| 文本 IoStore | `artifacts/StarBornZH-0.5.0-Translation-v26.utoc/.ucas` | 765 个包、13,593 个 export |
| 中文字体与翻译 PAK | `artifacts/Untitled_Space_Game-Windows_P_FontMount-v26.pak` | 九个 v19 原样字体、两套当前 locres/locmeta，共 13 项 |
| 完整安装包 | `artifacts/StarBornZH-0.5.0-Translation-v26-Package.zip` | 三个文件均使用游戏要求的 `_P` 名称 |

安装目标位置：

```text
GAME_ROOT\Untitled_Space_Game\Content\Paks\Untitled_Space_Game-Windows_P.pak
GAME_ROOT\Untitled_Space_Game\Content\Paks\Untitled_Space_Game-Windows_P.utoc
GAME_ROOT\Untitled_Space_Game\Content\Paks\Untitled_Space_Game-Windows_P.ucas
```

## v16 运行时恢复包（历史记录，通知哈希错误已于 v20 修正）

用户提供的 v15 实机截图证明：上一版虽然装入了覆盖包，但截图中的货币名、`Hard` 和装备通知仍未完全生效。v16 针对已定位的真实入口补了以下内容：

- `translations/raw-runtime-fixes-v16.json`：将 `DT_DifficultyDisplayInfo` 中真正运行时读取的 `Hard` 改为 `困难`。
- `translations/raw-runtime-currency-v16.json`：将 native `GetCurrencyDisplayName` 所读取的 `BP_Global_Data.CurrencyDisplayMap` 四项显示名改为 `信用点`、`材料`、`科研点`、`遗物`。
- `translations/locres-0.3.2-game-runtime.json`：把 `RewardAcquisition` 的 6 条装备/升级通知同时写入项目 `Game` locres；`Engine` locres 仍保留在 PAK 中。
- `scripts/clone_locmeta_target.py`：从原始 metadata 副本生成 `Game.locmeta`，不改写原始文件。
- `scripts/raw_fstring.py`：增加长度变化后的逐条 read-back 校验，避免多条 UTF-16 替换后偏移漂移而误报成功。

v16 的 IoStore 是 273 个包、274 个 chunk，`retoc verify` 通过；V11 PAK 有 9 项：两套 locres、两套 locmeta 和 5 个 CJK Rajdhani 字体。分发包为
`artifacts/StarBornZH-0.3.2-LocalizationRecovery-v16-Package.zip`，SHA-256 为
`0A750972A3C67FF22EAB7044113D25AA8E3CCA006B4509B41EB8B44CC52BF2CB`。

v16 已在游戏关闭状态下实际覆盖到：

```text
E:\SteamLibrary\steamapps\common\Project Starborn\Untitled_Space_Game\Content\Paks\Untitled_Space_Game-Windows_P.pak
E:\SteamLibrary\steamapps\common\Project Starborn\Untitled_Space_Game\Content\Paks\Untitled_Space_Game-Windows_P.ucas
E:\SteamLibrary\steamapps\common\Project Starborn\Untitled_Space_Game\Content\Paks\Untitled_Space_Game-Windows_P.utoc
```

安装后的 SHA-256 分别为：

| 文件 | 大小 | SHA-256 |
| --- | ---: | --- |
| `_P.pak` | 28,721,070 | `713297B07A17FCD4AB53988D1E199D3EC8BB053FB2BF85671F10713109F47652` |
| `_P.ucas` | 2,538,111 | `3A6D01A7B70174B052A53E66C877F4730E4E83D47BED65A75A835A51ED4BAC51` |
| `_P.utoc` | 34,481 | `2F661D59FCADD701E482DCB0649A84189808129591EA08A2611FB1436B7AA8B4` |

安装前的 v15 三件套备份在
`work/backups/starborn-0.3.2-before-v16-20260905-223058/`。v16 的 IoStore 仍作为 v18 的已验证基础；当前 live 的字体 PAK 已由 v18 替换，v16 三件套和安装前备份仍保留用于审计与回滚。

## v17 字体修复尝试（2026-09-05 至 2026-09-06，已废弃）

v17 首次确认了截图中“菱形+问号”的静态来源：原版 `forgotten_futurist_rg.ufont` 含有 `U+25CA`（`lozenge`）轮廓，而 v16 的 5 个 CJK `Rajdhani` 替换字体缺少该码位。原先使用 `scripts/merge_font_glyphs.py` 完整重写字体文件的方案不可用：初版没有同步 `.ufont` 外层长度字段，导致菜单文字全部消失；修正长度字段后，用户提供的崩溃日志显示 Unreal 在 `FCompositeFontCache::GetFontFace()` 预处理字形几何时尝试分配约 131.25 GiB 并 OOM。v17 的 PAK、ZIP 和备份仅作为失败尝试留档，不应继续安装。

历史 v17 分发包为 `artifacts/StarBornZH-0.3.2-LocalizationRecovery-v17-Package.zip`，SHA-256 为
`5BD6DD3E7B0047B57F370C1527EA809D5CBCDE811EC1ECFB25965D55F4CB7D17`。其中 IoStore 沿用已经通过 `retoc verify` 的 v16 三件套，只替换字体 PAK；v17 PAK 为 V11、9 项索引，SHA-256 为
`60E0FF68122EBCDE6AA095000DA98EF8A26B6CB132723A4341BA013FCC86A880`。

该历史包曾在游戏进程未运行时覆盖到同一 live 路径，随后已回滚；对应的失败备份见下文。当前 live 不再是 v17。

## v18 字体原位修复尝试（历史记录，诊断已被 v19 推翻）

以下为当时的构建/安装记录，不代表当前状态。**不要按本节重建或回滚当前版本**；当前 0.5.0 候选是 v25，字体基线仍为用户确认正常的 v19。修复缺字不需要补 `U+25CA`。

v18 保留每个原始 CJK `Rajdhani` `.ufont` 的文件长度、外层长度字段、sfnt 表偏移、尾部、垂直度量和 glyph 数量，不再用 FontTools 重新序列化整个字体。`scripts/patch_font_glyph_in_place.py` 从 Forgotten Futurist 生成缩放后的 `lozenge` 轮廓，然后在原始文件中复用一个未映射且大小刚好足够的 glyph 槽（gid 34444、44 字节），把原来未使用的 `U+25CB` cmap 入口改为 `U+25CA`，并同步修改 `glyf`、`hmtx`、`cmap`、`head` 校验值。5 个输出均为 3,939,860 字节，sfnt 全局校验和为 `0xB1B0AFBA`，表布局与 v16 完全一致。

v18 分发包为 `artifacts/StarBornZH-0.3.2-LocalizationRecovery-v18-Package.zip`，SHA-256 为
`F2038DB3DE57B44ED614A2B9EA52B0851822E9B61E14B6C2420255121C1CD6F6`。字体 PAK 为 V11、9 项索引，SHA-256 为
`E93E16C7130C0ABB3F7EDAF4E8925F9EF6C46698A683F1914A21F9E4CD9336CD`。

v18 已在游戏进程未运行时实际覆盖到同一 live 路径。安装后的三件套哈希为：

| 文件 | 大小 | SHA-256 |
| --- | ---: | --- |
| `_P.pak` | 28,721,070 | `E93E16C7130C0ABB3F7EDAF4E8925F9EF6C46698A683F1914A21F9E4CD9336CD` |
| `_P.ucas` | 2,538,111 | `3A6D01A7B70174B052A53E66C877F4730E4E83D47BED65A75A835A51ED4BAC51` |
| `_P.utoc` | 34,481 | `2F661D59FCADD701E482DCB0649A84189808129591EA08A2611FB1436B7AA8B4` |

替换 v16 前的三件套备份在
`work/backups/starborn-0.3.2-before-v18-20260906-015220/`。安装后 `retoc verify` 返回 `verified`，PAK 解包后的 9 个文件逐个与 v18 源文件 SHA-256 相同。当前仍需用户重新启动游戏检查：菜单文字应保持可见，HUD 中的英文入口应继续使用 v16 的翻译，原先的菱形问号则应使用新增的 `U+25CA` 轮廓。

当前 v18 已完成容器、字体结构、PAK 解包和安装后文件级校验；当前环境仍没有代替用户完成游戏内画面回归，因此不把静态校验冒充成最终画面确认。

安装前的旧测试覆盖文件已备份到：

```text
work/backups/20260822-full-ui-overlay/
```

## 工具位置

`scripts/build_overlay.py` 不再硬编码本机工具路径。运行前请将本机
`retoc.exe` 路径设置到 `STARFORGED_RETOC`，或通过 `--retoc` 显式传入。
外部参考项目只作为只读参考，不属于本仓库。

## 第一次提取

以下命令将输出写到本工程的 `work/`，不会修改游戏目录。按当前环境约定，外部命令用
`rtk` 包装：

```powershell
New-Item -ItemType Directory -Force .\work\starforged-0.2.1 | Out-Null
$env:STARFORGED_RETOC = 'PATH_TO_RETOC'
rtk proxy $env:STARFORGED_RETOC `
  to-legacy --version UE5_7 --no-shaders `
  'GAME_ROOT\Untitled_Space_Game\Content\Paks' `
  '.\work\starforged-0.2.1\legacy-stringtables'
```

实际执行时应加 `--filter ST_`，先只提取字符串表；完整资产提取会占用大量空间。

```powershell
rtk python .\scripts\stringtable.py inventory `
  .\work\starforged-0.2.1\legacy-stringtables `
  --output .\work\starforged-0.2.1\stringtables.jsonl
```

映射格式见 `translations/mapping.example.json`。每一项必须至少包含：

```json
{
  "asset": "Untitled_Space_Game/Content/SpaceGame/StringTables/ST_UIMenus.uexp",
  "key": "SystemSelect.Difficulty.Normal",
  "source": "NORMAL",
  "target": "普通"
}
```

回写只针对工作区副本：

```powershell
rtk python .\scripts\stringtable.py apply `
  .\work\starforged-0.2.1\legacy-stringtables `
  .\translations\mapping.json `
  --output .\work\starforged-0.2.1\legacy-translated
```

再按 `UE5_7` 转回 Zen 并验证：

```powershell
rtk python .\scripts\build_overlay.py `
  .\work\starforged-0.2.1\legacy-translated `
  .\artifacts\StarBornZH-Windows_P.utoc
```

## 重新生成当前全量映射

在已有提取结果的前提下，先应用统一术语和审校覆盖：

```powershell
rtk python .\scripts\apply_overrides.py `
  .\work\starforged-0.2.1\stringtables-merged.json `
  --terms .\translations\term-overrides.json `
  --identity .\translations\overrides.json `
  --identity .\translations\style-overrides.json `
  --output .\translations\mapping.json

rtk python .\scripts\apply_overrides.py `
  .\work\starforged-0.2.1\datatables-merged.json `
  --terms .\translations\term-overrides.json `
  --identity .\translations\raw-overrides.json `
  --output .\translations\raw_mapping.json
```

然后执行完整静态校验和构建：

```powershell
rtk python .\scripts\merge_stringtable_mappings.py `
  .\work\starforged-0.2.1\stringtables-full.jsonl `
  .\translations\mapping.json `
  --output .\work\starforged-0.2.1\stringtables-canonical-validated.json `
  --report .\work\starforged-0.2.1\stringtables-canonical-report.json

rtk python .\scripts\merge_raw_fstring_mappings.py `
  .\work\starforged-0.2.1\datatables-serialized.jsonl `
  .\translations\raw_mapping.json `
  --output .\work\starforged-0.2.1\datatables-canonical-validated.json

rtk python .\scripts\stringtable.py apply `
  .\work\starforged-0.2.1\legacy-stringtables `
  .\translations\mapping.json `
  --output .\work\starforged-0.2.1\legacy-stringtables-translated

rtk python .\scripts\raw_fstring.py `
  .\work\starforged-0.2.1\legacy-datatables `
  .\translations\raw_mapping.json `
  --output .\work\starforged-0.2.1\legacy-datatables-translated-full
```

将两个 translated 目录合并到一个新的工作区后，使用 `scripts/build_overlay.py` 生成
`StarBornZH-Full.utoc/.ucas`。`retoc verify` 必须通过；`.pak` 只保留字体 PAK，不能用
`retoc` 生成的空壳 `.pak` 覆盖字体 PAK。

## 实机验证和回滚

请完全退出游戏后再启动候选包，至少检查：主菜单、星系选择、任务卡/任务板、剧情事件、
增强件/技能、地图修正、奖励选择、通知和船只选择。若发现崩溃或文本错位，先退出游戏，
再用备份恢复 `_P` 三个文件：

```powershell
$live = 'GAME_ROOT\Untitled_Space_Game\Content\Paks'
$backup = '.\work\backups\20260822-full-ui-overlay'
Copy-Item -LiteralPath ($backup + '\Untitled_Space_Game-Windows_P.pak') -Destination ($live + '\Untitled_Space_Game-Windows_P.pak') -Force
Copy-Item -LiteralPath ($backup + '\Untitled_Space_Game-Windows_P.utoc') -Destination ($live + '\Untitled_Space_Game-Windows_P.utoc') -Force
Copy-Item -LiteralPath ($backup + '\Untitled_Space_Game-Windows_P.ucas') -Destination ($live + '\Untitled_Space_Game-Windows_P.ucas') -Force
```

## 约束

游戏原始 IoStore、可执行文件和原始字体保持只读。当前仅替换了用户授权的 `_P` 生成覆盖
文件，并保留了可恢复备份；任何新版本都应先关闭游戏、重新提取并重新验证，不能直接改写
原始主容器。
