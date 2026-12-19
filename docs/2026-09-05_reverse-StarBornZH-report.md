# StarBornZH v16/v17/v18 运行时入口恢复与覆盖包验证报告

> 历史记录，已被 [v19/v20 报告](2026-09-06_translation-v20.md) 修正。下文“当前 live”仅指当时的 v18。问号缺字的 `U+25CA` 诊断不成立；v19 完整覆盖九个字体后用户确认缺字解决。v16 原生通知未生效另有已证实的 source-hash 算法错误，v20 已修正。不要按本报告的 v17/v18 字体方案操作当前安装。

> 分析日期：2026-09-05 至 2026-09-06
> 分析人员：Codex
> 工具链：Python 3.13、pylocres 0.2、retoc、repak、Capstone/pefile 辅助脚本

公开版将私人附件路径改为 `work\captures` 下的示例路径。截图和日志未收录。工具命令假定 retoc 和 repak 已在 PATH 中。

## 1. Scope 摘要

本次工作限定在用户授权的本地《Starforged Legacy》0.3.2 安装副本和
`StarBornZH` 工作区。授权、范围和回滚约束见
[docs/scope.md](scope.md)：原始 IoStore、EXE、DLL 和原始字体保持只读；只在游戏关闭后
备份并替换 `Content/Paks` 下用户指定的 `_P` 覆盖三件套。不涉及网络、账号、反作弊、
DRM 或第三方数据传输。

本报告记录三件事：

1. 根据用户提供的 v15 实机截图，修复上一版确实漏掉的 `Hard`、货币显示名和项目本地化
   target，并把 v16 三件套安装到游戏目录。
2. 继续定位截图中的菱形问号，确认原版 `Forgotten Futurist` 有 `U+25CA` 菱形轮廓，而
   v16 CJK `Rajdhani` 替换字体缺少该码位。
3. 将该明确字形合入 5 个 Rajdhani 字体。v17 的完整字体重写先造成整套文字消失，修正
   外层长度字段后又由用户提供的日志证实会触发 Unreal Slate 字体几何 OOM；两种 v17
   方案均已废弃。随后改为保持原始字体布局的 v18 原位字形补丁，构建并实际安装 v18
   三件套。

## 2. 执行摘要

上一版 v15 的静态安装是真实的，但用户截图证明它没有覆盖截图中的全部运行时路径：
`Hard` 未进入映射，HUD 四项货币名由 native `GetCurrencyDisplayName` 从
`BP_Global_Data.CurrencyDisplayMap` 读取，装备通知还需要项目 `Game` localization target
路径。v16 已完成这些已证实入口的修复并安装；随后确认 v17 的完整字体重写会破坏 Unreal
字体加载，最终由 v18 在原始字体容器内原位补入缺失的 `U+25CA` 字形并替换 live PAK。

截至本报告结束：

- v16 IoStore：273 个包、274 个 chunk，`retoc verify` 通过；v18 沿用这套已验证的 IoStore。
- v18 V11 PAK：9 项，包含 `Engine`/`Game` 两套 locres 与 locmeta，以及 5 个保持原始
  表布局、含 `U+25CA` 菱形轮廓的 CJK Rajdhani `.ufont`。
- live `_P.pak/.ucas/.utoc` 与 v18 构建源逐项 SHA-256 相同；live `retoc verify` 通过。
- v15→v16、v16→v17 和 v16→v18 的安装前三件套均已备份，可回滚；当前 live 是 v18。
- 没有启动游戏窗口，因此“已安装、静态字形存在”不等于“我已经在游戏画面确认菱形消失”。

## 3. 用户截图证据

### E-001 — v15 实机截图仍显示英文和缺字

- observed_at: 2026-09-05
- source_type: screenshot
- source_ref: `work\captures\E-001.png`
- content_hash: `E481FC0A59DD0F851EAD04B41B59EAECF49E3DAD1D4F50BCC157227785D55DA7`
- repro_command: `Get-FileHash -Algorithm SHA256 -LiteralPath 'work\captures\E-001.png'`
- raw_excerpt: 顶部仍有 `Credits`、`Science`、`Artifacts`、`Materials`、`Hard`；装备通知仍有 `WEAPON EQUIPPED` 和 `Equipped to Weapon Slot 2`；多个 UI 位置显示白色/黄色菱形问号。
- linked_workitem: WI-002
- supersedes: none

### E-002 — 船只解锁卡仍显示五个菱形问号

- observed_at: 2026-09-05
- source_type: screenshot
- source_ref: `work\captures\E-002.png`
- content_hash: `13A80BC322104E4ED8356F5744DE18BF86250EE57C8E2E1F5C9AC679831D235F`
- repro_command: `Get-FileHash -Algorithm SHA256 -LiteralPath 'work\captures\E-002.png'`
- raw_excerpt: 卡片正文已经是中文，但两张卡片上方各有一排五个菱形问号；这说明正文翻译链路和该图标/条件链路不是同一资源入口。
- linked_workitem: WI-003
- supersedes: none

## 4. 静态逆向与修复证据

### E-003 — native 货币显示名的真实数据源已定位

- observed_at: 2026-09-05
- source_type: file + command
- source_ref: `Untitled_Space_Game-Win64-Shipping.exe`、PDB 和 `BP_Global_Data.uexp`
- content_hash: EXE SHA-256 `5E4C3B471040B503D1A888F44FA6FB584CC5BC0F7FC566B3AB4C65DA667DBEA8`
- repro_command: |
    `rtk python scripts/pdb_public_symbols.py "E:\SteamLibrary\steamapps\common\Project Starborn\Untitled_Space_Game\Binaries\Win64\Untitled_Space_Game-Win64-Shipping.pdb" | rtk rg "GetCurrencyDisplayName|GetCurrencyDisplayInfo"`
    `rtk python scripts/scan_serialized_fstrings.py work\global-data-legacy-dir\Untitled_Space_Game\Content\SpaceGame\Blueprints\Core\BP_Global_Data.uexp`
- raw_excerpt: PDB public symbol 包含 `UNativeBlueprintLibrary::GetCurrencyDisplayName`；`BP_Global_Data.uexp` 的四个运行时字符串位于原始偏移 `7850/7934/8020/8104`，分别为 `Credits/Materials/Science/Artifacts`。
- linked_workitem: WI-002
- supersedes: E-003 in the v15 report

### E-004 — v16 raw FString 修复逐条读回通过

- observed_at: 2026-09-05
- source_type: file + command
- source_ref: `translations/raw-runtime-fixes-v16.json`、`translations/raw-runtime-currency-v16.json`
- content_hash: |
    `BP_Global_Data.uexp` in v16 candidate: `CC71750241CB81A887900ADE5223BE065695E3ED4C6E7E1A9E041F5CE1A37BE8`
    `DT_DifficultyDisplayInfo.uexp` in v16 candidate: `91D9E1D4CEE3A4C00901EB4782DB9FFC15EAD28E986415A2137DE3E45DA9B425`
- repro_command: |
    `rtk python scripts/raw_fstring.py work\starforged-0.3.2\legacy-candidate-with-font-v15 translations\raw-runtime-fixes-v16.json --output work\starforged-0.3.2\hard-patched-v16-verified`
    `rtk python scripts/raw_fstring.py work\global-data-legacy-dir translations\raw-runtime-currency-v16.json --output work\global-data-currency-v16-verified`
- raw_excerpt: `CHANGED 1 ... DT_DifficultyDisplayInfo.uexp`；`CHANGED 4 ... BP_Global_Data.uexp`；脚本在长度改变后按累计偏移重新读回，目标 code points 为 `U+56F0 U+96BE`、`U+4FE1 U+7528 U+70B9`、`U+6750 U+6599`、`U+79D1 U+7814 U+70B9`、`U+9057 U+7269`。
- linked_workitem: WI-002
- supersedes: none

### E-005 — 项目 Game localization target 已生成并打入 PAK

- observed_at: 2026-09-05
- source_type: file + command
- source_ref: `work/game-locres/Game.locres`、`work/game-locres/Game.locmeta`
- content_hash: |
    `Game.locres`: `854D6E7BA65FE1E84D734EA71F2451A915D36003FA351C04AD37F31BD412F188`
    `Game.locmeta`: `B556A6B34EFE7FB3FD50E92E688EACD9AE06261010130CC8C9513A0DB40F5E8D`
- repro_command: |
    `rtk python scripts/apply_locres_mappings.py work\font-probe\Untitled_Space_Game-Windows\Engine\Content\Localization\Engine\en\Engine.locres translations\locres-0.3.2-game-runtime.json work\game-locres\Game.locres`
    `rtk python scripts/clone_locmeta_target.py work\font-probe\Untitled_Space_Game-Windows\Engine\Content\Localization\Engine\Engine.locmeta work\game-locres\Game.locmeta --old-path en/Engine.locres --new-path en/Game.locres`
- raw_excerpt: `VERIFIED locres ... added_or_present=6 namespaces=6433`；`VERIFIED locmeta ... path=en/Game.locres bytes=161`。
- linked_workitem: WI-002
- supersedes: E-003 in the v15 report

### E-006 — v16 构建、PAK 索引和 IoStore 校验通过

- observed_at: 2026-09-05
- source_type: command
- source_ref: `artifacts/StarBornZH-0.3.2-LocalizationRecovery-v16-Package.zip`
- content_hash: `0A750972A3C67FF22EAB7044113D25AA8E3CCA006B4509B41EB8B44CC52BF2CB`
- repro_command: |
    `rtk proxy retoc.exe verify artifacts\StarBornZH-0.3.2-LocalizationRecovery-v16.utoc`
    `rtk proxy repak.exe info artifacts\Untitled_Space_Game-Windows_P_FontMount-v16.pak`
    `rtk proxy repak.exe list artifacts\Untitled_Space_Game-Windows_P_FontMount-v16.pak`
- raw_excerpt: IoStore `chunks: 274`、`packages: 273`、`verified`；PAK `version: V11`、`path hash seed: FBF2761E`、`9 file entries`，列表包含两套 locres/locmeta 和五个 Rajdhani `.ufont`。
- linked_workitem: WI-002
- supersedes: E-004/E-005 in the v15 report

### E-007 — v16 已安装到 live `_P` 三件套并通过安装后校验

- observed_at: 2026-09-05
- source_type: file + command
- source_ref: `E:\SteamLibrary\steamapps\common\Project Starborn\Untitled_Space_Game\Content\Paks`
- content_hash: |
    `_P.pak`: `713297B07A17FCD4AB53988D1E199D3EC8BB053FB2BF85671F10713109F47652`
    `_P.ucas`: `3A6D01A7B70174B052A53E66C877F4730E4E83D47BED65A75A835A51ED4BAC51`
    `_P.utoc`: `2F661D59FCADD701E482DCB0649A84189808129591EA08A2611FB1436B7AA8B4`
- repro_command: |
    `rtk proxy retoc.exe verify 'E:\SteamLibrary\steamapps\common\Project Starborn\Untitled_Space_Game\Content\Paks\Untitled_Space_Game-Windows_P.utoc'`
    `rtk proxy repak.exe list 'E:\SteamLibrary\steamapps\common\Project Starborn\Untitled_Space_Game\Content\Paks\Untitled_Space_Game-Windows_P.pak'`
- raw_excerpt: live `retoc verify: verified`；PAK 索引为 9 项；安装前检查和安装后检查均显示游戏进程未运行。
- linked_workitem: WI-002
- supersedes: E-005 in the v15 report

### E-008 — v16 安装前备份存在

- observed_at: 2026-09-05
- source_type: file
- source_ref: `work/backups/starborn-0.3.2-before-v16-20260905-223058/`
- content_hash: n/a（目录；其中三件原 v15 文件分别为 24,210,561 / 2,517,987 / 34,385 bytes）
- repro_command: `Get-ChildItem -LiteralPath work\backups\starborn-0.3.2-before-v16-20260905-223058 -File`
- raw_excerpt: 备份包含 `Untitled_Space_Game-Windows_P.pak/.ucas/.utoc` 三件套。
- linked_workitem: WI-002
- supersedes: none

### E-009 — `U+25CA` 缺字根因与 v17 字体回读

- observed_at: 2026-09-05
- source_type: font file + command
- source_ref: 原版 `forgotten_futurist_rg.ufont`、v16/v17 `Rajdhani-*.ufont`
- content_hash: |
    donor `forgotten_futurist_rg.ufont`: `D1AF4D2CA69C730BB7C03C52F9AFEB930377742A38C1F590DC1FAB3B1B392B9A`
    v16 五个 Rajdhani 字体均为：`4272F53593FC9AD959A9B072EE993B063D72779DFA56CB320C5D649F27B2ABF0`
    初版 v17 五个 Rajdhani 字体均为：`FCA219E8800BAC25AA9D7EF2A0A807B2F794AF3919762BD3D3042B6EC48B6CAC`
- repro_command: |
    `rtk python scripts/merge_font_glyphs.py <base-Rajdhani.ufont> <forgotten_futurist_rg.ufont> <output-Rajdhani.ufont>`
    `rtk python -c "... TTFont(...).getBestCmap()[0x25CA] ..."`
- raw_excerpt: 原版 Forgotten Futurist cmap 将 `U+25CA` 映射到 `lozenge`；v16 五个 CJK
  Rajdhani cmap 不含该码位；v17 五个字体 read-back 均映射到 `lozenge`，且轮廓非空。
- linked_workitem: WI-003
- supersedes: E-002 的“缺字来源未定”部分

### E-010 — v17 构建、安装与 live 校验

- observed_at: 2026-09-05
- source_type: file + command
- source_ref: `artifacts/StarBornZH-0.3.2-LocalizationRecovery-v17-Package.zip`、live `Content/Paks`
- content_hash: |
    初版 v17 ZIP: `80EE53E5B1F77006BC0017A67104FA5F98B33EC4B97183796CF074641AE09BF5`
    初版 live `_P.pak`: `92065AC05C7A488FAC21F4F0EC5BF0B3D090BAB0004BC2133F5AD72ED3DB2A2D`
    live `_P.ucas`: `3A6D01A7B70174B052A53E66C877F4730E4E83D47BED65A75A835A51ED4BAC51`
    live `_P.utoc`: `2F661D59FCADD701E482DCB0649A84189808129591EA08A2611FB1436B7AA8B4`
- repro_command: |
    `rtk proxy ...\retoc.exe verify 'E:\SteamLibrary\steamapps\common\Project Starborn\Untitled_Space_Game\Content\Paks\Untitled_Space_Game-Windows_P.utoc'`
    `rtk proxy ...\repak.exe info/list 'E:\SteamLibrary\steamapps\common\Project Starborn\Untitled_Space_Game\Content\Paks\Untitled_Space_Game-Windows_P.pak'`
- raw_excerpt: live `retoc verify: verified`；PAK 为 V11、seed `FBF2761E`、9 项索引；live
  与 `work/package-v17` 三件套逐字节相同；安装前游戏进程未运行。
- linked_workitem: WI-003
- supersedes: E-007

### E-011 — 初版 v17 导致整套 UI 文字消失

- observed_at: 2026-09-06
- source_type: screenshot
- source_ref: `work\captures\v17.png`
- content_hash: `250E0124BEC6440EF4E21A11949C31B7D10B2910CF4FFE0E92519546090D0CC4`
- raw_excerpt: 游戏 Logo、背景和纹理图标仍显示，但主菜单按钮、顶部标签、右侧面板等所有
  字体文字均为空；这与初版 v17 仅替换字体 PAK 后的加载失败一致。
- linked_workitem: WI-003
- supersedes: E-010 的“v17 可直接作为当前包”结论

### E-012 — 修正版 v17 更新 UFont 长度字段并重新安装

- observed_at: 2026-09-06
- source_type: file + command
- source_ref: `scripts/merge_font_glyphs.py`、修正版 v17 PAK、live `Content/Paks`
- content_hash: |
    修正版 5 个 Rajdhani 字体均为：`8CC84D99A78B91F479F2D4E1A1B57E6A8EF33AC5DD948DC5201F70E66BF32CF8`
    修正版 v17 PAK/live `_P.pak`: `60E0FF68122EBCDE6AA095000DA98EF8A26B6CB132723A4341BA013FCC86A880`
    修正版 v17 ZIP: `5BD6DD3E7B0047B57F370C1527EA809D5CBCDE811EC1ECFB25965D55F4CB7D17`
    live `_P.ucas`: `3A6D01A7B70174B052A53E66C877F4730E4E83D47BED65A75A835A51ED4BAC51`
    live `_P.utoc`: `2F661D59FCADD701E482DCB0649A84189808129591EA08A2611FB1436B7AA8B4`
- repro_command: |
    `rtk python scripts/merge_font_glyphs.py <base-Rajdhani.ufont> <forgotten_futurist_rg.ufont> <output-Rajdhani.ufont>`
    `rtk proxy ...\retoc.exe verify 'E:\SteamLibrary\steamapps\common\Project Starborn\Untitled_Space_Game\Content\Paks\Untitled_Space_Game-Windows_P.utoc'`
- raw_excerpt: 原 v16 UFont 首 4 字节为 `len(file)-8`；增加字形后，修正版将该字段更新为
  新文件长度减 8。live `retoc verify: verified`，PAK 为 V11、9 项索引，live 与
  `work/package-v17` 三件套逐字节相同，安装时游戏进程未运行。
- backup: `work/backups/starborn-0.3.2-before-v17-corrected-20260906-001654/`
- linked_workitem: WI-003
- supersedes: E-010

### E-013 — 修正版 v17 触发 Unreal Slate 字体几何 OOM

- observed_at: 2026-09-06
- source_type: crash log supplied by user
- source_ref: `work\captures\v17-crash.txt`
- content_hash: `CB82C243D1A8281F2DF3734851E735A9304653961DAF9C508D94EE3697B62D7B`
- repro_command: `Get-Content -Raw -LiteralPath 'work\captures\v17-crash.txt'`
- raw_excerpt: `Ran out of memory allocating 140928618496 (134400.0 MiB)`；堆栈同时包含
  `FCompositeFontCache::GetFontFace()`、`TArray<UE::Slate::FPreprocessedFontGeometry>::Empty()`
  和“页面文件太小”。这说明修正版 v17 的完整 FontTools 重写让 Slate 解析到非法字体几何，
  不是普通的游戏内存不足。
- linked_workitem: WI-003
- supersedes: E-012 作为“可继续使用的字体方案”结论

### E-014 — v18 原位字形补丁通过字体结构校验

- observed_at: 2026-09-06
- source_type: font file + command
- source_ref: `scripts/patch_font_glyph_in_place.py`、`work/starforged-0.3.2/font-pak-v18-safe-input/`
- content_hash: |
    5 个输出字体均为 3,939,860 bytes，SHA-256 均为
    `31CB06348E563C2E38432BB5C2D64CC65ED16C5446A0791D281158582F8BD011`
    （字体文件同源、仅文件名不同）；v18 PAK：
    `E93E16C7130C0ABB3F7EDAF4E8925F9EF6C46698A683F1914A21F9E4CD9336CD`
- repro_command: |
    `rtk python scripts/patch_font_glyph_in_place.py <v16-Rajdhani.ufont> <forgotten_futurist_rg.ufont> <v18-Rajdhani.ufont>`
    静态验证：比较文件长度、外层 prefix/trailer、所有 sfnt 表 offset/length、`vhea/vmtx`，
    检查目录校验和、全局 `0xB1B0AFBA`，并用 FontTools read-back `U+25CA -> lozenge`。
- raw_excerpt: 5 个字体均报告 `U+25CA->lozenge gid=34444 slot=44`；只修改
  `cmap/glyf/hmtx/head`，原始文件长度、尾部和垂直度量保持不变。
- linked_workitem: WI-003
- supersedes: E-012 的完整重写方案

### E-015 — v18 PAK 构建并实际安装到 live `_P` 三件套

- observed_at: 2026-09-06
- source_type: file + command
- source_ref: `artifacts/StarBornZH-0.3.2-LocalizationRecovery-v18-Package.zip`、live `Content/Paks`
- content_hash: |
    v18 ZIP: `F2038DB3DE57B44ED614A2B9EA52B0851822E9B61E14B6C2420255121C1CD6F6`
    live `_P.pak`: `E93E16C7130C0ABB3F7EDAF4E8925F9EF6C46698A683F1914A21F9E4CD9336CD`
    live `_P.ucas`: `3A6D01A7B70174B052A53E66C877F4730E4E83D47BED65A75A835A51ED4BAC51`
    live `_P.utoc`: `2F661D59FCADD701E482DCB0649A84189808129591EA08A2611FB1436B7AA8B4`
- repro_command: |
    `rtk proxy ...\retoc.exe verify 'E:\SteamLibrary\steamapps\common\Project Starborn\Untitled_Space_Game\Content\Paks\Untitled_Space_Game-Windows_P.utoc'`
    `rtk proxy ...\repak.exe info/list 'E:\SteamLibrary\steamapps\common\Project Starborn\Untitled_Space_Game\Content\Paks\Untitled_Space_Game-Windows_P.pak'`
    安装前备份 v16 后，逐项比较 live 与 `work/package-v18/` 的 SHA-256。
- raw_excerpt: `retoc verify: verified`；PAK 为 V11、seed `FBF2761E`、9 项索引；live 三件套
  与 v18 package 逐字节相同；安装前确认游戏进程未运行。
- backup: `work/backups/starborn-0.3.2-before-v18-20260906-015220/`
- linked_workitem: WI-003
- supersedes: E-012 作为 live 安装结论

## 5. Findings

### F-001 — v15 的“未生效”由真实入口漏项造成，而不是安装动作缺失

- severity: n/a_re
- category: reverse_algo
- status: validated
- evidence_ids: [E-001, E-003, E-004]
- location: `DT_DifficultyDisplayInfo`、`BP_Global_Data.CurrencyDisplayMap`、`RewardAcquisition` localization target
- impact: v15 确实装入了覆盖包，但只改 Engine locres 和已有静态映射无法覆盖截图中的全部运行时路径。
- confidence: high
- repro_steps:
  1. 对照 E-001 的截图，确认英文和菱形仍在。
  2. 对照 v15 映射，确认 `Hard` 没有条目且货币 native 显示名不来自静态 UI DataTable。
  3. 用 E-004 的真实 asset offsets 和 E-005 的 Game target 生成 v16。
- remediation: 已在 v16 完成；仍需用户启动游戏确认画面结果。

### F-002 — v16 已完成已证实入口的静态修复并安装

- severity: n/a_re
- category: design
- status: validated
- evidence_ids: [E-003, E-004, E-005, E-006, E-007, E-008]
- location: v16 candidate、V11 PAK、live `_P` 三件套
- impact: `Hard`、四项 native 货币名和 `RewardAcquisition` 的项目/引擎本地化路径均已进入游戏实际读取的覆盖包；原始主容器未修改。
- confidence: high
- repro_steps:
  1. 从 v15 candidate 复制到新的 v16 工作区。
  2. 用 `raw_fstring.py` 运行 E-004 两条命令，检查逐条 read-back。
  3. 生成 Game locres/locmeta，把非 cooked 文件和字体放入 V11 PAK。
  4. 运行 `build_overlay.py`、`retoc verify`、`repak info/list`。
  5. 关闭游戏，备份 E-008，再复制 v16 三件套并复核 E-007 哈希。
- remediation: 启动游戏做人工回归；不要在游戏运行时替换 PAK。

### F-003 — 截图中的菱形问号与缺失 `U+25CA` 字形相符

- severity: n/a_re
- category: false_positive
- status: validated_static
- evidence_ids: [E-001, E-002, E-009]
- location: 船只解锁卡、HUD 奖励/威胁显示和可能的图标字体链路
- impact: v16 CJK Rajdhani 缺少原版 Forgotten Futurist 中存在的 `U+25CA` `lozenge` 轮廓；Unreal 对该码位显示缺字替代符号，与截图中的重复“菱形+问号”一致。v18 只在原始字体布局内合入这一明确字形，没有批量重写字体 cmap。
- confidence: high（静态证据）；runtime_visual_confirmation: pending
- repro_steps:
  1. 对照 E-002 确认正文中文与菱形来自不同链路。
  2. 检查 `WBP_Ship_Unlock_Display_Entry`、`UUnlockDisplayEntry` 和 `UShipSelectButtonEntry` 的字体/控件引用。
  3. 比较原始和 CJK cmap，确认 `U+25CA` 只在原版 Forgotten Futurist 存在，并在 v18 五个 Rajdhani 中逐个 read-back。
- remediation: v18 已完成原位字体修复并安装；启动游戏确认画面。若仍有缺字，再依据新截图继续定位，不把静态匹配当作 runtime 结论。

### F-004 — v17 完整字体重写会导致整套文字消失或 Unreal 字体几何 OOM

- severity: n/a_re
- category: verification_gap
- status: rejected
- evidence_ids: [E-009, E-011, E-012, E-013]
- location: `scripts/merge_font_glyphs.py` 生成的完整重写 `.ufont`、初版/修正版 v17 PAK
- impact: 初版 v17 只更新了 sfnt 内容，没有同步 UFont 外层长度字段；Unreal 拒绝加载字体文件，因此菜单和其他 UI 文字全部为空。修正长度字段后，E-013 证明 Unreal Slate 在字体几何预处理时发生约 131.25 GiB 的非法分配并崩溃。两种完整重写产物均已停止使用。
- confidence: high
- remediation: 已恢复到稳定的 v16 基础，并改用 F-006 的原位补丁方案；v17 产物仅保留作历史审计和回滚证据。

### F-005 — v18 已安装，但最终画面仍需用户回归

- severity: n/a_re
- category: verification_gap
- status: open
- evidence_ids: [E-011, E-013, E-014, E-015]
- location: live `_P` 三件套与用户运行环境
- impact: 当前可以确认 v18 原位字体、容器索引、安装路径和哈希均正确；但尚未取得 v18 启动后的新截图，不能从静态工具输出替代 Unreal 实际加载字体后的画面证据。
- confidence: high（文件级）；runtime_visual_confirmation: pending
- remediation: 用户完全退出 Steam 游戏后重新启动，检查菜单文字是否保持可见、HUD 英文是否翻译、船只解锁卡菱形是否正常；若仍异常，提供 v18 启动后的截图或新日志。

### F-006 — v18 原位修改保留 Unreal 原始字体容器结构

- severity: n/a_re
- category: design
- status: validated_static
- evidence_ids: [E-013, E-014, E-015]
- location: 5 个 CJK Rajdhani `.ufont`、v18 V11 PAK、live `_P.pak`
- impact: v18 不重新序列化完整字体；每个字体保持原始文件长度、外层 prefix/trailer、sfnt 表 offset/length、glyph 数量和垂直度量，仅复用一个未映射 glyph 槽并更新目标 cmap、轮廓、水平度量和校验值，针对 E-013 暴露的 FontTools 重写风险做了结构性规避。
- confidence: high（静态结构和容器级）；runtime_visual_confirmation: pending
- remediation: 启动游戏做最终人工回归；若仍出现缺字或新崩溃，保留 v18 现场并根据新证据继续定位，不回到 v17 完整重写方案。

## 6. Path

### P-001 — 从用户截图到 v18 live 覆盖包

- path_type: callflow
- start: v15 游戏画面中的英文/菱形证据
- goal: 已证实的运行时文本入口进入 live `_P` 覆盖包，并保留可回滚状态
- steps:
  1. action: 从 E-001/E-002 区分“上一版未覆盖”与“菱形来源未定位”； evidence: E-001, E-002 — finding: F-001, F-003
  2. action: 从 EXE/PDB 定位 `GetCurrencyDisplayName`，再在 `BP_Global_Data.uexp` 验证四个显示名； evidence: E-003 — finding: F-001
  3. action: 按真实 FString offset 写入 `Hard` 和四项货币名，并对长度变化后的偏移逐条读回； evidence: E-004 — finding: F-002
  4. action: 将 6 条 RewardAcquisition 条目写入 Game locres，同时保留 Engine locres，并生成对应 locmeta； evidence: E-005 — finding: F-002
  5. action: 构建 IoStore 和 V11 PAK，校验索引/容器； evidence: E-006 — finding: F-002
  6. action: 游戏关闭后备份 v15，安装 v16，复核 live hash 和 retoc； evidence: E-007, E-008 — finding: F-002
  7. action: 比较原版 Forgotten Futurist 与 CJK Rajdhani cmap，合入 `U+25CA`，构建 v17 PAK； evidence: E-009 — finding: F-003
  8. action: 游戏关闭后备份 v16，安装初版 v17；用户截图发现整套文字消失； evidence: E-011 — finding: F-004
  9. action: 修正 UFont 首 4 字节长度字段并重装 v17；用户日志随后显示 Slate 字体几何 OOM；恢复 v16 并废弃完整重写方案； evidence: E-012, E-013 — finding: F-004
  10. action: 从 v16 输入复制字体，使用 `patch_font_glyph_in_place.py` 原位复用未映射 glyph 槽，构建 v18 PAK；证实表布局/校验和/解包内容； evidence: E-014 — finding: F-006
  11. action: 游戏关闭后备份 v16，安装 v18，复核 live hash、`retoc verify` 和 PAK 索引； evidence: E-015 — finding: F-005, F-006
- residual_risks: v18 尚未取得启动后的截图；仍需 runtime visual confirmation，确认文字保持可见且 `U+25CA` 在目标控件中显示正确。

## 7. 数据流图

```mermaid
flowchart LR
    screenshot[用户 v15 截图] --> diagnosis[区分漏翻入口与缺字入口]
    native[GetCurrencyDisplayName] --> global[BP_Global_Data.CurrencyDisplayMap]
    global --> rawfix[四项 raw FString 修复]
    difficulty[DT_DifficultyDisplayInfo] --> rawfix2[Hard -> 困难]
    notify[RewardAcquisition native FText] --> locres[Engine + Game locres]
    rawfix --> iostore[v16 IoStore]
    rawfix2 --> iostore
    locres --> pak[V11 PAK]
    fonts[5 个 CJK Rajdhani + U+25CA] --> pak
    iostore --> live[live _P.utoc/.ucas]
    pak --> live2[live _P.pak]
    live --> runtime[用户启动游戏]
    live2 --> runtime
    runtime -->|待人工确认| result[英文是否消失 / 菱形是否仍在]
    glyph[原版 Forgotten Futurist U+25CA] --> merge[原位复用 glyph 槽并更新 cmap]
    merge --> pak
```

实线是本次已经构建并安装的路径；虚线是因为证据不足而暂缓的分支。

## 8. 复现与回滚

在仓库根目录、游戏完全退出时，可重建已证实修复：

```powershell
rtk python scripts\raw_fstring.py `
  work\starforged-0.3.2\legacy-candidate-with-font-v15 `
  translations\raw-runtime-fixes-v16.json `
  --output work\starforged-0.3.2\hard-patched-v16-verified

rtk python scripts\raw_fstring.py `
  work\global-data-legacy-dir `
  translations\raw-runtime-currency-v16.json `
  --output work\global-data-currency-v16-verified

rtk python scripts\build_overlay.py `
  work\starforged-0.3.2\legacy-candidate-with-font-v16 `
  artifacts\StarBornZH-0.3.2-LocalizationRecovery-v16.utoc `
  --retoc "retoc.exe"

rtk proxy "repak.exe" `
  pack --version V11 --mount-point ../../../ --path-hash-seed 4226971166 `
  work\starforged-0.3.2\font-pak-v16-input `
  artifacts\Untitled_Space_Game-Windows_P_FontMount-v16.pak
```

不要再使用 `merge_font_glyphs.py` 生成 v17；该完整字体重写方案已由 E-011/E-013 证明
不适合 Unreal 运行时。要重建当前安全的 v18 字体 PAK，从 v16 输入复制一份工作区，
对 5 个 Rajdhani 文件执行原位补丁，再用相同的 V11 参数打包；IoStore 的 `.ucas/.utoc`
沿用已经验证的 v16 版本：

```powershell
$base = 'work\starforged-0.3.2\font-pak-v16-input\Untitled_Space_Game\Content\SpaceGame\Blueprints\UI\Fonts\Rajdhani'
$safe = 'work\starforged-0.3.2\font-pak-v18-safe-input\Untitled_Space_Game\Content\SpaceGame\Blueprints\UI\Fonts\Rajdhani'
$donor = 'work\font-probe\Untitled_Space_Game-Windows\Untitled_Space_Game\Content\SpaceGame\Blueprints\UI\Fonts\forgotten_futurist_rg.ufont'
Copy-Item -Path 'work\starforged-0.3.2\font-pak-v16-input\*' -Destination 'work\starforged-0.3.2\font-pak-v18-safe-input' -Recurse -Force
foreach ($font in Get-ChildItem -LiteralPath $base -Filter '*.ufont') {
  rtk python scripts\patch_font_glyph_in_place.py (Join-Path $base $font.Name) $donor (Join-Path $safe $font.Name)
}

rtk proxy "repak.exe" `
  pack --version V11 --mount-point ../../../ --path-hash-seed 4226971166 `
  work\starforged-0.3.2\font-pak-v18-safe-input `
  artifacts\Untitled_Space_Game-Windows_P_FontMount-v18.pak
```

回滚时保持游戏关闭，将以下备份三件套复制回 live Paks 目录：

```text
work\backups\starborn-0.3.2-before-v16-20260905-223058\Untitled_Space_Game-Windows_P.pak
work\backups\starborn-0.3.2-before-v16-20260905-223058\Untitled_Space_Game-Windows_P.ucas
work\backups\starborn-0.3.2-before-v16-20260905-223058\Untitled_Space_Game-Windows_P.utoc
```

v17 修正版的失败备份仍保留，但不应作为当前回滚目标：

```text
work\backups\starborn-0.3.2-before-v17-corrected-20260906-001654\Untitled_Space_Game-Windows_P.pak
work\backups\starborn-0.3.2-before-v17-corrected-20260906-001654\Untitled_Space_Game-Windows_P.ucas
work\backups\starborn-0.3.2-before-v17-corrected-20260906-001654\Untitled_Space_Game-Windows_P.utoc
```

当前 v18 的安装前备份为：

```text
work\backups\starborn-0.3.2-before-v18-20260906-015220\Untitled_Space_Game-Windows_P.pak
work\backups\starborn-0.3.2-before-v18-20260906-015220\Untitled_Space_Game-Windows_P.ucas
work\backups\starborn-0.3.2-before-v18-20260906-015220\Untitled_Space_Game-Windows_P.utoc
```

## 9. Timeline 摘要

完整项目时间线见 [docs/timeline.md](timeline.md)。本次追加节点：

1. 用户截图确认 v15 仍有 `Credits/Science/Artifacts/Materials`、`Hard`、装备通知英文和多处菱形问号。
2. 通过 PDB/native 数据流确认货币显示名来自 `BP_Global_Data.CurrencyDisplayMap`，并发现 `Hard` 是上一版映射漏项。
3. 生成并读回验证 `Hard`、四项货币名、Game locres 和 Game locmeta。
4. 构建 v16 IoStore/V11 PAK，关闭游戏后备份 v15 并安装 v16。
5. live 三件套哈希、retoc、repak 索引均通过；游戏内画面尚待用户启动确认。
6. 确认原版 `U+25CA` 菱形轮廓缺失于 v16 CJK Rajdhani；v17 完整重写尝试先造成整套
   文字消失，修正长度字段后又触发 Slate 字体几何 OOM，恢复 v16 并废弃 v17。
7. 在原始字体布局内原位复用未映射 glyph 槽，构建 v18；字体结构、PAK 解包和 IoStore
   校验全部通过。
8. 游戏关闭后备份 v16，实际安装 v18，live 三件套与 v18 package 逐项 hash 相同；
   游戏内画面仍待用户启动确认。

## 10. 附件

- v18 分发包 `artifacts/StarBornZH-0.3.2-LocalizationRecovery-v18-Package.zip`
- v17 历史失败分发包 `artifacts/StarBornZH-0.3.2-LocalizationRecovery-v17-Package.zip`
- v16 分发包 `artifacts/StarBornZH-0.3.2-LocalizationRecovery-v16-Package.zip`
- [v16 raw Hard 映射](../translations/raw-runtime-fixes-v16.json)
- [v16 raw 货币映射](../translations/raw-runtime-currency-v16.json)
- [v16 Game locres 映射](../translations/locres-0.3.2-game-runtime.json)
- [locres 应用脚本](../scripts/apply_locres_mappings.py)
- [locmeta 克隆脚本](../scripts/clone_locmeta_target.py)
- [v18 原位字体字形补丁脚本](../scripts/patch_font_glyph_in_place.py)
- [v17 历史完整字体合入脚本](../scripts/merge_font_glyphs.py)
- 安装前备份目录 `work/backups/starborn-0.3.2-before-v16-20260905-223058/`
- 初版 v17 故障备份目录 `work/backups/starborn-0.3.2-v17-failed-20260906-001236/`
- 修正版 v17 安装前备份目录 `work/backups/starborn-0.3.2-before-v17-corrected-20260906-001654/`
- v18 安装前备份目录 `work/backups/starborn-0.3.2-before-v18-20260906-015220/`
