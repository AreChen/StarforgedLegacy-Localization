# Starforged Legacy 汉化可行性分析报告

> 分析日期：2026-08-22
>
> 目标：用户授权的本地 Steam 安装《Starforged Legacy》（内部项目名 `Untitled_Space_Game`）
>
> 工作区：本仓库根目录
>
> 授权范围：[scope.md](scope.md)

## 结论先行

静态证据表明：这个游戏可以进行汉化，且已经完成了两类 cooked 文本资产的中文写回和
UE5.7 IoStore overlay 构建验证。

- 第一阶段最适合处理 `Content/SpaceGame/StringTables/` 下的 12 个 StringTable，已
  解析出 1538 条 UTF-8 文本。
- 第二阶段可以处理 DataTable 等其他 cooked 资产；已从 327 个 DataTable 资产中
  扫描到 20609 条候选字符串，并用精确偏移映射成功改写一条任务文本。
- 两个探针包都通过 `retoc verify`，并在生成的 `.ucas` 中找到中文 UTF-8 字节。
- 尚未完成游戏启动后的挂载优先级、字体回退和屏幕显示确认，因此当前结论是“静态可行”，
  不是“已经在游戏内生效”。

建议先完成 StringTable 翻译并做一次最小 overlay 的运行时测试，再扩大到 DataTable、
UI Blueprint 和其他资产。

## 1. 目标概况

| 属性 | 观察结果 |
|---|---|
| Steam 显示名 | Starforged Legacy |
| 内部项目名 | `Untitled_Space_Game` |
| 构建版本 | `0.2.1@2839` |
| Unreal 版本 | UE5.7.4（可执行文件嵌入路径） |
| 容器 | 未加密 IoStore，主 `.utoc/.ucas` + `global.utoc/.ucas` |
| 压缩 | 主容器使用 Oodle；探针 overlay 为未压缩新容器 |
| 游戏 locres | 当前版本未发现游戏侧 `.locres/.locmeta` |
| 文化配置 | `InternationalizationPreset=English`，只 staging `en` |
| 主要文本入口 | StringTable、DataTable，以及后续需检查的 UI/其他 cooked 资产 |

## 2. Evidence

### E-001 — UE5.7.4 与游戏身份

- title: 可执行文件和嵌入路径确认目标身份
- observed_at: 2026-08-22
- source_type: file
- source_ref: `Untitled_Space_Game/Binaries/Win64/Untitled_Space_Game-Win64-Shipping.exe`
- content_hash: n/a（原始安装文件保持只读）
- repro_command:

  ```powershell
  $gameExe = 'GAME_ROOT\Untitled_Space_Game\Binaries\Win64\Untitled_Space_Game-Win64-Shipping.exe'
  (Get-Item $gameExe).VersionInfo | Select-Object CompanyName,ProductName,FileVersion,ProductVersion,InternalName
  rtk rg -a -n -m 5 'Unreal_Engines|UE5-CL' $gameExe
  ```

- raw_excerpt: `ProductName=Starforged Legacy`、`InternalName=Untitled_Space_Game`、
  `UE5-CL-0`，并出现 `Unreal_Engines-5.7.4` 路径。
- linked_workitem: WI-001
- supersedes: none

### E-002 — IoStore 可被 retoc 读取和验证

- title: 主容器结构和 global ScriptObjects 可用
- observed_at: 2026-08-22
- source_type: command
- source_ref: `Untitled_Space_Game/Content/Paks/Untitled_Space_Game-Windows.utoc/.ucas`
- content_hash: n/a（原始安装文件保持只读）
- repro_command:

  ```powershell
  $retoc = $env:STARFORGED_RETOC
  $utoc = 'GAME_ROOT\Untitled_Space_Game\Content\Paks\Untitled_Space_Game-Windows.utoc'
  rtk proxy $retoc info $utoc
  rtk proxy $retoc verify $utoc
  ```

- raw_excerpt: 主容器约 12285 chunks、7306 packages，版本为
  `ReplaceIoChunkHashWithIoHash`；`verify` 返回 `verified`。使用 Paks 目录而不是只传主
  `.utoc` 时，`global.utoc` 会一起提供 ScriptObjects。
- linked_workitem: WI-002
- supersedes: none

### E-003 — 当前版本不是 locres 主路线

- title: 游戏侧没有发现 locres 资源，配置只 staging 英文
- observed_at: 2026-08-22
- source_type: file
- source_ref: `Manifest_UFSFiles_Win64.txt`、`Untitled_Space_Game/Config/DefaultGame.ini`
- content_hash: n/a
- repro_command:

  ```powershell
  $gameRoot = 'GAME_ROOT'
  $repak = 'PATH_TO_REPAK'
  rtk rg -n -i 'locres|locmeta|InternationalizationPreset|CulturesToStage|LocalizationTarget' "$gameRoot\Manifest_UFSFiles_Win64.txt" "$gameRoot\Untitled_Space_Game\Content\Paks"
  rtk proxy $repak get "$gameRoot\Untitled_Space_Game\Content\Paks\Untitled_Space_Game-Windows.pak" 'Untitled_Space_Game/Config/DefaultGame.ini'
  ```

- raw_excerpt: 清单中可见的是 Engine/插件英文 locres；未发现 `Untitled_Space_Game` 游戏
  侧 locres。配置包含 `InternationalizationPreset=English`、`-CulturesToStage=en` 和
  `+CulturesToStage=en`。
- linked_workitem: WI-003
- supersedes: none

### E-004 — StringTable 提取与清单

- title: 12 个 StringTable 可按 UE5.7 转换并结构化解析
- observed_at: 2026-08-22
- source_type: command
- source_ref: `work/starforged-0.2.1/legacy-stringtables`、`work/starforged-0.2.1/stringtables.jsonl`
- content_hash: n/a（工作区中间产物）
- repro_command:

  ```powershell
  $retoc = $env:STARFORGED_RETOC
  $gamePaks = 'GAME_ROOT\Untitled_Space_Game\Content\Paks'
  rtk proxy $retoc to-legacy --version UE5_7 --no-shaders --filter ST_ $gamePaks 'work\starforged-0.2.1\legacy-stringtables'
  rtk python scripts\stringtable.py inventory work\starforged-0.2.1\legacy-stringtables --output work\starforged-0.2.1\stringtables.jsonl
  ```

- raw_excerpt: `Extracted 12 (0 failed)`；`tables=12 entries=1538`。12 个表覆盖 UI、教程、
  任务信息、技能、增强件、效果、奖励、地图修正和 Narrative Events。
- linked_workitem: WI-004
- supersedes: none

### E-005 — StringTable 中文写回探针

- title: UTF-8 中文和长度变化可以进入 UE5.7 overlay
- observed_at: 2026-08-22
- source_type: command
- source_ref: `artifacts/StarBornZH-CJK-Probe.utoc/.ucas`
- content_hash: `StarBornZH-CJK-Probe.utoc=585117B732CAF5674273E0A3006CFB7AE8AE6F59733968143FB69D16F86598D0`；
  `StarBornZH-CJK-Probe.ucas=E18DEAA406AFC8B7D3EBEF2FC89AA54C8987F19BA94DAD61215C5234072BD4C7`
- repro_command:

  ```powershell
  rtk python scripts\stringtable.py apply work\starforged-0.2.1\legacy-stringtables tests\fixtures\cjk_probe_mapping.json --output work\starforged-0.2.1\legacy-cjk-probe
  rtk python scripts\build_overlay.py work\starforged-0.2.1\legacy-cjk-probe artifacts\StarBornZH-CJK-Probe.utoc --version UE5_7
  rtk proxy $env:STARFORGED_RETOC verify artifacts\StarBornZH-CJK-Probe.utoc
  rtk proxy $env:STARFORGED_RETOC list --path --package artifacts\StarBornZH-CJK-Probe.utoc
  rtk python -c "from pathlib import Path; d=Path('artifacts/StarBornZH-CJK-Probe.ucas').read_bytes(); needles={'normal':'普通'.encode('utf8'),'hard':'困难模式'.encode('utf8'),'locked':'抢先体验可用'.encode('utf8')}; print({k:d.find(v) for k,v in needles.items()}); assert all(d.find(v)>=0 for v in needles.values())"
  ```

- raw_excerpt: `CHANGED 3`；overlay 包含 `ST_UIMenus.uasset`；`verify` 返回 `verified`；
  `.ucas` 中中文字节位置为 `normal=1938`、`hard=1982`、`locked=2078`。
- linked_workitem: WI-005
- supersedes: none

### E-006 — DataTable 是第二类文本入口

- title: DataTable cooked 文件中含任务标题、选项和奖励文本
- observed_at: 2026-08-22
- source_type: command
- source_ref: `work/starforged-0.2.1/legacy-datatables`、`work/starforged-0.2.1/datatables-strings.jsonl`
- content_hash: n/a（工作区中间产物）
- repro_command:

  ```powershell
  $gamePaks = 'GAME_ROOT\Untitled_Space_Game\Content\Paks'
  rtk proxy $env:STARFORGED_RETOC to-legacy --version UE5_7 --no-shaders --filter DT_ $gamePaks 'work\starforged-0.2.1\legacy-datatables'
  rtk python scripts\extract_binary_strings.py work\starforged-0.2.1\legacy-datatables --output work\starforged-0.2.1\datatables-strings.jsonl
  ```

- raw_excerpt: `Extracted 272 (0 failed)`；目录中有 544 个 legacy 文件，扫描得到
  `files=544 records=20609`，其中 `DT_Mission_Display_Info.uexp` 含
  `Defend the Station`、`Ignore the call`、`Weapon and Currency`、
  `Engage Rogue AI`、`Get to the Research Station!` 等可见文本。
- linked_workitem: WI-006
- supersedes: none

### E-007 — DataTable 精确偏移写回探针

- title: 不依赖完整 UAssetAPI 解析时仍可安全改写已确认的 FString
- observed_at: 2026-08-22
- source_type: command
- source_ref: `artifacts/StarBornZH-DataTable-CJK-Probe.utoc/.ucas`
- content_hash: `StarBornZH-DataTable-CJK-Probe.utoc=F71D48424E6457A31F6BE8BC2843686AF2A20C59735E983B1C26EC14C0E38A6D`；
  `StarBornZH-DataTable-CJK-Probe.ucas=04F7C0583DFD7C2067B3ADE9BF518C26F6ACBF20D715DBA8C67DD3BE71373AA0`
- repro_command:

  ```powershell
  rtk python scripts\raw_fstring.py work\starforged-0.2.1\legacy-datatables tests\fixtures\datatable_cjk_probe_mapping.json --output work\starforged-0.2.1\legacy-datatable-cjk-probe
  rtk python scripts\build_overlay.py work\starforged-0.2.1\legacy-datatable-cjk-probe artifacts\StarBornZH-DataTable-CJK-Probe.utoc --version UE5_7
  rtk proxy $env:STARFORGED_RETOC verify artifacts\StarBornZH-DataTable-CJK-Probe.utoc
  rtk proxy $env:STARFORGED_RETOC list --path --package artifacts\StarBornZH-DataTable-CJK-Probe.utoc
  rtk python -c "from pathlib import Path; d=Path('artifacts/StarBornZH-DataTable-CJK-Probe.ucas').read_bytes(); n='保卫空间站'.encode('utf8'); print('target_pos',d.find(n)); assert d.find(n)>=0"
  ```

- raw_excerpt: `CHANGED 1`；目标 `DT_Mission_Display_Info.uasset` 被打入 overlay；
  `verify` 返回 `verified`；`.ucas` 中 `保卫空间站` 的位置为 `10137`。
- linked_workitem: WI-007
- supersedes: none

### E-008 — bundled UAssetAPI 的 UE5.7 解析限制

- title: 完整 DataTable 结构化解析尚不能直接依赖当前 bundled UAssetAPI
- observed_at: 2026-08-22
- source_type: command
- source_ref: `work/uasset-probe`、外部 UAssetAPI.dll
- content_hash: n/a
- repro_command:

  ```powershell
  rtk dotnet build work\uasset-probe\UAssetProbe.csproj --nologo --verbosity minimal
  rtk dotnet run --project work\uasset-probe\UAssetProbe.csproj --no-build -- 'work\starforged-0.2.1\legacy-stringtables\Untitled_Space_Game\Content\SpaceGame\StringTables\ST_UIMenus.uasset'
  rtk dotnet run --project work\uasset-probe\UAssetProbe.csproj --no-build -- 'work\starforged-0.2.1\legacy-datatables\Untitled_Space_Game\Content\SpaceGame\DataTables\Missions\DT_Mission_Display_Info.uasset'
  ```

- raw_excerpt: 5.7 probe 对 StringTable 报 `System.ArgumentOutOfRangeException`，对任务
  DataTable 报 `System.OutOfMemoryException`；因此没有把它当作当前主写回路径。
- linked_workitem: WI-008
- supersedes: none

### E-009 — 工程脚本自测

- title: StringTable 与 raw FString 写回脚本通过本地单元测试
- observed_at: 2026-08-22
- source_type: command
- source_ref: `tests/`
- content_hash: n/a
- repro_command:

  ```powershell
  rtk python -m unittest discover -s tests -v
  rtk python -m py_compile scripts\stringtable.py scripts\build_overlay.py scripts\extract_binary_strings.py scripts\raw_fstring.py tests\test_stringtable.py tests\test_raw_fstring.py
  ```

- raw_excerpt: `Ran 5 tests ... OK`；Python 语法检查通过。
- linked_workitem: WI-009
- supersedes: none

## 3. Findings

### F-001 — UE5.7 IoStore overlay 汉化路线可行

- title: 可通过 cooked 资产 overlay 进行汉化
- severity: info
- category: other
- status: validated（静态验证）
- evidence_ids: [E-001, E-002, E-004, E-005]
- location: `scripts/build_overlay.py`、`artifacts/StarBornZH-CJK-Probe.*`
- impact: 不需要依赖 ASA 的 `ShooterGame.locres`/CRC 方案；可针对这个 UE5.7 游戏生成独立候选覆盖包。
- confidence: high
- repro_steps:
  1. 用 Paks 目录让 `retoc` 同时看到主容器和 `global.utoc`。
  2. 只提取 `ST_` 资产并生成 exact-source 映射。
  3. 回写后执行 `to-zen`、`verify` 和包路径/字节检查。
- remediation: n/a for pure RE
- optional_attack:

### F-002 — StringTable 是优先级最高的第一批文本入口

- title: 菜单、教程、技能、任务和随机事件已集中在可解析 StringTable 中
- severity: info
- category: reverse_algo
- status: validated
- evidence_ids: [E-004, E-005, E-009]
- location: `Untitled_Space_Game/Content/SpaceGame/StringTables/*.uasset/.uexp`
- impact: 1538 条记录可以用结构化 key/source/target 映射管理；保留 key 和占位符后，批量翻译的风险最低。
- confidence: high
- repro_steps:
  1. 运行 `scripts/stringtable.py inventory`。
  2. 对 `translations/` 中的映射执行 `scripts/stringtable.py apply`。
  3. 用 `scripts/build_overlay.py` 构建并验证。
- remediation: n/a for pure RE
- optional_attack:

### F-003 — DataTable 可走精确偏移 fallback，但需要人工审校

- title: DataTable 文本可静态写回，但不能把所有二进制候选都当成可翻译文本
- severity: info
- category: reverse_algo
- status: validated（单条探针）
- evidence_ids: [E-006, E-007, E-008]
- location: `scripts/raw_fstring.py`、`DT_Mission_Display_Info.uexp`
- impact: 任务显示文本等第二类入口可以继续覆盖；但扫描结果含 FName、ID、路径和调试字符串，必须按 asset+offset+exact source 建映射，不能全量替换。
- confidence: medium
- repro_steps:
  1. 用 `extract_binary_strings.py` 找候选文本。
  2. 人工确认目标字段和 offset，记录 exact source。
  3. 用 `raw_fstring.py` 检查 FString 长度和 NUL 后再写回。
  4. 单资产构建 overlay 并验证。
- remediation: n/a for pure RE
- optional_attack:

### F-004 — 当前尚未完成运行时确认

- title: overlay 挂载优先级和中文字体仍是运行时残留风险
- severity: info
- category: design
- status: candidate
- evidence_ids: [E-005, E-007]
- location: Steam Paks 加载顺序、游戏 UI 字体回退链
- impact: 静态包合法且含中文，不等于游戏一定会读取该 overlay 或正确绘制 CJK；错误时可能表现为英文未覆盖、方框或缺字。
- confidence: high
- repro_steps:
  1. 备份原始安装目录和存档。
  2. 在关闭游戏时，以不覆盖原文件的方式放置最小 probe overlay。
  3. 启动后检查难度选择和任务文本，并记录日志/截图。
- remediation: 运行时确认后再决定最终文件名、挂载位置和字体策略。
- optional_attack:

## 4. Path

### P-001 — 从原始容器到可验证汉化 overlay

- title: Starforged Legacy 文本覆盖调用路径
- path_type: callflow
- start: 只读 `Untitled_Space_Game/Content/Paks/`
- goal: 得到可由用户运行时测试的中文候选 overlay
- steps:
  1. action: 将主 `.utoc/.ucas` 与 `global.utoc/.ucas` 作为 retoc 输入 — evidence: E-001, E-002 — finding: F-001
  2. action: `to-legacy --version UE5_7` 提取 StringTable 或 DataTable — evidence: E-004, E-006 — finding: F-002, F-003
  3. action: 生成包含 exact source 的翻译映射，并保留 key、路径、占位符和 offset 约束 — evidence: E-004, E-006 — finding: F-002, F-003
  4. action: 用 `stringtable.py` 或 `raw_fstring.py` 只写入工作区副本 — evidence: E-005, E-007 — finding: F-002, F-003
  5. action: `to-zen` 生成 overlay，执行 `verify`、包路径检查和中文字节检查 — evidence: E-005, E-007, E-009 — finding: F-001
  6. action: 用户在备份后启动游戏确认挂载和字体效果 — evidence: none yet — finding: F-004
- residual_risks: 运行时挂载顺序、中文字体回退、尚未覆盖的 UI Blueprint/其他 cooked FText，以及 UAssetAPI 对 UE5.7 的解析兼容性。

流程图源码见 [localization-pipeline.mmd](localization-pipeline.mmd)。

## 5. 可复现工作流

所有命令均应在本仓库根目录执行；输入游戏目录保持只读。

### 5.1 首批 StringTable

```powershell
$gamePaks = 'GAME_ROOT\Untitled_Space_Game\Content\Paks'
rtk proxy $env:STARFORGED_RETOC to-legacy --version UE5_7 --no-shaders --filter ST_ $gamePaks 'work\starforged-0.2.1\legacy-stringtables'
rtk python scripts\stringtable.py inventory work\starforged-0.2.1\legacy-stringtables --output work\starforged-0.2.1\stringtables.jsonl
rtk python scripts\stringtable.py apply work\starforged-0.2.1\legacy-stringtables translations\mapping.json --output work\starforged-0.2.1\legacy-translated
rtk python scripts\build_overlay.py work\starforged-0.2.1\legacy-translated artifacts\StarBornZH-Windows_P.utoc --version UE5_7
```

### 5.2 DataTable 精确映射

```powershell
rtk proxy $env:STARFORGED_RETOC to-legacy --version UE5_7 --no-shaders --filter DT_ $gamePaks 'work\starforged-0.2.1\legacy-datatables'
rtk python scripts\extract_binary_strings.py work\starforged-0.2.1\legacy-datatables --output work\starforged-0.2.1\datatables-strings.jsonl
rtk python scripts\raw_fstring.py work\starforged-0.2.1\legacy-datatables translations\datatable-mapping.json --output work\starforged-0.2.1\legacy-datatable-translated
rtk python scripts\build_overlay.py work\starforged-0.2.1\legacy-datatable-translated artifacts\StarBornZH-DataTable-Windows_P.utoc --version UE5_7
```

## 6. 工程产物

- [README.md](../README.md)：工程说明和快速开始。
- [stringtable.py](../scripts/stringtable.py)：12 个 StringTable 的清单与 exact-source 写回。
- [raw_fstring.py](../scripts/raw_fstring.py)：已确认 FString 偏移的窄范围 fallback 写回。
- [extract_binary_strings.py](../scripts/extract_binary_strings.py)：ASCII/UTF-16LE 候选扫描。
- [build_overlay.py](../scripts/build_overlay.py)：UE5.7 `to-zen`、`verify` 和容器信息输出。
- [cjk_probe_mapping.json](../tests/fixtures/cjk_probe_mapping.json)：StringTable 中文探针。
- [datatable_cjk_probe_mapping.json](../tests/fixtures/datatable_cjk_probe_mapping.json)：DataTable 中文探针。
- `work/`：提取物、清单和中间文件，已被 Git 忽略。
- `artifacts/`：两个静态验证 probe overlay，已被 Git 忽略。

## 7. 遗留问题与下一步

1. 为 1538 条 StringTable 记录建立正式翻译映射，先从菜单、教程和系统选择界面开始。
2. 在不安装正式包的情况下，用最小 probe 进行一次用户侧启动测试，确定 overlay 文件名/加载优先级。
3. 检查 Rajdhani、forgotten_futurist 等游戏自带 UI 字体与 DroidSansFallback/LastResort 的回退关系。
4. 逐类确认 DataTable 中哪些候选是显示文本，再建立 asset+offset+source 映射；不要对扫描结果做无审校批量替换。
5. 若后续需要完整结构化编辑 DataTable，优先寻找支持 UE5.7 的 UAssetAPI 构建或实现专用解析器；当前 bundled 版本的失败已记录在 E-008。

## 8. Assumptions

- `retoc` 生成的 overlay 将由游戏加载器与原始主容器共同使用；探针被单独解包时缺少原始 global ScriptObjects 不代表 overlay 不能作为覆盖包使用。
- 运行时语言设置和字体加载规则尚未通过实际启动观察确认，后续用户启动测试是必要的闭环。
