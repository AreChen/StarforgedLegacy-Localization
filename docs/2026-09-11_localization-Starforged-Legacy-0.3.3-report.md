# Starforged Legacy 0.3.3 中文化适配报告

> 日期：2026-09-11
> 对象：Starforged Legacy 0.3.3 / `Untitled_Space_Game` / UE 5.7.4
> 产物：StarBornZH v23
> 状态：已静态验证并安装；新版游戏内画面待用户确认

## 范围摘要

授权范围、只读边界和网络策略见 [scope.md](scope.md)。本次只分析用户本机 Steam
安装和本仓库副本；原版五个 PAK/IoStore 容器及 EXE/DLL 保持不变。写入游戏目录的内容
仅为用户授权的 `_P.pak/.ucas/.utoc` 覆盖三件套，没有联网或修改服务行为。

## 结论

0.3.2 的 v22 覆盖不能直接用于 0.3.3。旧覆盖使游戏在反序列化新版增强件 UI 时启动
崩溃；移除覆盖后，用户确认原版 0.3.3 可启动。v23 已从 0.3.3 原始容器重新提取，按
稳定文本身份迁移翻译，并完成以下验证：

| 检查项 | 结果 |
| --- | ---: |
| 原版容器哈希 | 5/5 匹配 0.3.3 基线 |
| 当前 StringTable | 12 个资产，2,107/2,107 条已映射 |
| 当前 raw FString | 240 个资产，1,933 处精确回写 |
| 当前 locres | Engine/Game 各 2,133 条身份 |
| 未纳入 locres 的当前候选 | 123 条，仅开发/调试、格式占位、品牌或内部枚举文本 |
| IoStore 候选 | 252 个资产，3,861 个 export |
| 打包回读 | 252 个 UEXP 逐字节一致 |
| StringTable 引用 | 999 条，0 条未解析 |
| 字体 PAK | 13 个条目；9 个字体与 v19 基线逐字节一致 |
| 字形覆盖 | 1,625 个译文字符均存在于 9 个字体 |
| 自动化测试 | 43 项通过 |

静态校验不能代替实际渲染。安装清单仍将 `runtimeVerified` 保持为 `false`，直至用户
启动 0.3.3 并检查关键画面。

## Evidence

### E-001：0.3.3 原版容器基线

- `source_ref`：`work/starforged-0.3.3/source-paks/`
- `content_hash`：由五个文件 SHA-256 组成，见下表
- `repro_command`：

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath work\starforged-0.3.3\source-paks\*
```

| 文件 | SHA-256 |
| --- | --- |
| `global.utoc` | `BA7791CEFA2C81275CDC0E66673DD5BC3AD69787FA7BDB03789CDFB6ADEA4F12` |
| `global.ucas` | `5C30C0CBD27FE0F46A8B0C6D0A75D21DB0CBC63E61B9134641A13C17B3CEA9C4` |
| `Untitled_Space_Game-Windows.utoc` | `2B225C833AC55C6AC668A24153A854BCAE9FEAEFA7D937E4DA55B5832FF446D3` |
| `Untitled_Space_Game-Windows.ucas` | `63AA6ABF629ACE389F2A9256C413B55267B7E716101E8445D36C0D042A8690F1` |
| `Untitled_Space_Game-Windows.pak` | `9BB44E9CE8C4F0B7F8367CA61136FC34DB51B85E730C4BE2E8C23C8AA98FD378` |

### E-002：旧覆盖与新版 cooked 资产不兼容

- `source_ref`：用户提供的 0.3.3 启动崩溃日志与随后原版启动确认
- `content_hash`：n/a（会话证据，不提交登录 ID 或完整崩溃转储）
- `repro_command`：游戏关闭时移除旧 `_P` 三件套，再由用户启动原版 0.3.3
- `raw_excerpt`：`WBP_Augment_Display_Horizontal`；`Bad export index 266/34`

### E-003：v23 完整静态验证

- `source_ref`：`work/v23-final-verification.json`
- `content_hash`：`34F9AD87D5CF81FC00D661AAC9A7B8A7EE2873481E7C7EC1BCF8A4EA6D4DB759`
- `repro_command`：

```powershell
rtk python scripts/verify_translation_v23.py
rtk python -m pytest -q
```

验证器检查原版哈希、资产结构、UEXP 往返字节、2,107 条表值、1,933 处 FString、
两份 2,133 条 locres、字体字节/字形、引用完整性和排行榜后台标识。

### E-004：安装结果

- `source_ref`：`work/v23-installation.json`
- `content_hash`：`FED950069097ED267813F310B83701C4C1724A51F9427BF72491E19C8E85A1FF`
- `repro_command`：

```powershell
& .\scripts\install_translation_v23.ps1
```

安装器在游戏未运行时验证了原版五个容器，写入三个 `_P` 文件，并再次校验安装哈希。
安装前不存在 `_P` 覆盖，因此没有需要备份的旧三件套。

## Findings

### F-001：旧版本 cooked 覆盖会使 0.3.3 启动崩溃

- `severity`：n/a_re
- `evidence_ids`：E-002
- `confidence`：高
- `location`：`WBP_Augment_Display_Horizontal`
- `status`：validated
- `impact`：0.3.2 v22 不能作为 0.3.3 二进制基线；恢复它会恢复崩溃风险。

### F-002：稳定身份迁移可完整覆盖新版文本

- `severity`：n/a_re
- `evidence_ids`：E-001、E-003
- `confidence`：高
- `location`：12 张 StringTable、FText/locres、240 个 raw FString 资产
- `status`：validated
- `impact`：1,868 个未变化表项安全复用；239 个新增/变化表项和当前 UI FText 使用显式
  0.3.3 覆盖，最终 2,107 条表值无漏项。

### F-003：同文显示字段与排行榜后台 ID 必须按出现序号区分

- `severity`：n/a_re
- `evidence_ids`：E-003
- `confidence`：高
- `location`：`WBP_Top_Leaderboard.uexp`
- `status`：validated
- `impact`：仅翻译七个显示出现项；独立的 `Standard`、`Endless` 查询值保持英文，避免
  再次出现汉化后排行榜不加载。

### F-004：方块字修复不需要重建字体

- `severity`：n/a_re
- `evidence_ids`：E-003
- `confidence`：高
- `location`：字体 PAK 的九个游戏字体路径
- `status`：validated
- `impact`：继续复制用户已实机确认的完整 cooked DroidSansFallback；九份载荷保持
  v19 字节，不复用会导致文字消失/OOM 的旧字体改写实验。

## Path

### P-001：0.3.3 中文化迁移路径

- `path_type`：solve
- `start`：0.3.2 覆盖使 0.3.3 启动崩溃
- `goal`：生成并安装可审计的 0.3.3 中文覆盖
- `steps`：
  1. 禁用旧 `_P` 三件套并确认原版可启动 — E-002 / F-001。
  2. 冻结五个原版容器哈希并完整提取 0.3.3 — E-001。
  3. 按 StringTable/FText 稳定身份迁移，显式翻译新增和变化文本 — E-003 / F-002。
  4. raw FString 按旧版出现序号定位，单独保护排行榜后台 ID — E-003 / F-003。
  5. 合并当前资产和 ScriptObjects，打包 IoStore；用验证字体和当前 locres 打包 PAK。
  6. 解包回读、运行 43 项测试和完整发布验证 — E-003。
  7. 在游戏关闭时安装三件套，并复核原版五个文件不变 — E-004。
- `residual_risks`：运行时字体选择、动态拼接文本和具体界面布局仍需用户在游戏内检查。

## 复现构建与验证

以下命令依赖本机 `work/` 中已冻结的合法游戏副本；提取物不在 Git 中。

```powershell
$retocPath = $env:STARFORGED_RETOC
if (!(Test-Path -LiteralPath $retocPath -PathType Leaf)) { throw 'Set STARFORGED_RETOC first.' }
rtk python scripts/verify_legacy_candidate.py work/v23-candidate --expected-assets 252
rtk python scripts/build_overlay.py work/v23-candidate `
  artifacts/StarBornZH-0.3.3-Translation-v23.utoc --retoc $retocPath --version UE5_7
rtk python scripts/verify_translation_v23.py
rtk python -m pytest -q
```

## 发布文件

| 文件 | SHA-256 |
| --- | --- |
| `Untitled_Space_Game-Windows_P.pak` | `62379D4FB20DCECF51FE524A36DF84944313FCE1B5EB13B11F1AFA4E54E2F318` |
| `Untitled_Space_Game-Windows_P.ucas` | `5C1BA78F3B26C988744D18416A5817FCBBE2FBC570EAD4BD70124DB524162590` |
| `Untitled_Space_Game-Windows_P.utoc` | `AC682E3C9FDC41EBAFCF43415AFCF04C405F00BECDA8AB4DB145FBEADC096B22` |
| `StarBornZH-0.3.3-Translation-v23-Package.zip` | `F112E90FBEB23BBB9C8EE08ADD383ED6A3C5877DD61E647BA7CFF7BCD02ADAEE` |

## Timeline 摘要

- 2026-09-11 06:25：旧 v22 覆盖移出游戏目录。
- 2026-09-11：用户确认原版 0.3.3 可启动，开始新版适配。
- 2026-09-11：完成新旧完整资产差分、当前身份清点和翻译迁移。
- 2026-09-11：252 个资产、13 个 PAK 条目、43 项测试和发布验证通过。
- 2026-09-11 07:50：v23 三件套安装完成，原版五个容器哈希保持不变。

完整项目时间线见 [timeline.md](timeline.md)。

## 后续实机检查

请启动游戏后重点检查：主菜单及排行榜、`The Broken Reach` 关卡名、任务 HUD
（Remaining、Defend Sector、Cargo Salvage 与奖励）、升级标题、增强件富文本、组件/武器/
配装名称、奖励跳过弹窗和舰船配置页。若仍有英文或布局异常，应按截图定位到具体当前身份，
不应恢复 v22 或全局替换同文字符串。
