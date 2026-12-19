# Starforged Legacy 0.4.1 中文化适配 v24

日期：2026-10-06。范围：[scope.md](scope.md)；时间线：[timeline.md](timeline.md)。

## 状态与适用版本

目标原版为 `0.4.1@3085`，仅从该版本的当前资产构建，未复用旧 cooked 文本资产。
v24 已构建、完成静态验证；**尚未安装，尚未游戏内确认**。
旧 v23 三件套已备份并禁用，安装等待用户确认原版 0.4.1 可启动。
0.3.3 曾有原版启动确认，不等于当前 0.4.1 已确认。

新增覆盖包括无人机强化/属性/重建时间、舰船专属能力、红隼/白嘴鸦/雷霆、
战机/轰炸机/哨戒机、新配装、空间站防御、任务和动态通知。
升级查询键 `UPGRADE`、服务标识、占位符、富文本标签和字体载荷均保留。

## Evidence

### E-001：当前原版与独立副本

- `source_ref`：`work/starforged-0.4.1/baseline.json`、`source-paks/`、`pak-original/`。
- `content_hash`：五个原版文件 SHA-256，见下表。
- `repro_command`：在仓库根目录运行 `rtk proxy python scripts/release_v24.py prepare`；已有基线只验证，不覆盖。
- `raw_excerpt`：原版 `DefaultGame.ini` 为 `ProjectVersion=0.4.1@3085`；完整 IoStore 提取 8,626 个资产、零失败；原始 PAK 解包 1,842 个文件。

| 原版文件 | SHA-256 |
| --- | --- |
| `global.utoc` | `6E7F698C4FAD6DBC35E2834A0B51E75063D01E91683C30F39A3E657AB9692BD1` |
| `global.ucas` | `FA928CE332408DAA03FA8AAA856DD37DF9EDE802B917368D8A56F6BC1E2C95F8` |
| `Untitled_Space_Game-Windows.utoc` | `70BE356B390E4EF933A3E0DF6BD33BFC4BEF905C2CD24B725B0E04879C14635E` |
| `Untitled_Space_Game-Windows.ucas` | `4FF2A1124A4555A741B2AFCC4198D9DBCDA4506DD44FAF4184D4E98C23B25187` |
| `Untitled_Space_Game-Windows.pak` | `A879D2BA9C5085143FF93C8A78A5C02BAEA34CD1470E77420D8607FD077F2360` |

### E-002：当前身份和迁移清单

- `source_ref`：`work/starforged-0.4.1/` 中的 StringTable、FText、raw 与 locres 清单及报告。
- `content_hash`：清单为可重建工作产物；原始输入受 E-001 五文件哈希约束。
- `repro_command`：`rtk proxy python scripts/release_v24.py inventory`。
- `raw_excerpt`：2,458 条表值全部映射；475 条显式新版表覆盖；3,311 个 FText 身份，含 648 处命名型属性；3,575 处 raw 编辑，544 个资产；locres 每目标 3,013 个身份。

四个旧映射资产在新版已不存在，24 个旧源文本出现项已消失/被替代，未强行套用旧资产。
旧 `Cooldown` 两个显示项变为当前一个，显式选择当前 `DT_AttributeDisplayRules` 偏移 58015。
raw 新增 1,676 处已识别 FText 属性，不批量编辑新增 TextConst 字节码。
112 个未映射候选经检查主要为开发工具、调试说明、设计时模板、纯格式、品牌、URL、版本号和单位。
保留它们不代表证明其永不显示；实际遗漏需按当前画面定位，不能宣称运行时全部汉化。

### E-003：最终静态验证与测试

- `source_ref`：`work/v24-final-verification.json`、`work/v24-roundtrip/`、`work/v24-pak-roundtrip/`。
- `content_hash`：验证报告 SHA-256 `D1321F99848B5D9C07B9109F48A705FE4DFFAECDB7EE1C90DD40BEFCBC1C9D0D`；最终三件套和 ZIP 见发布表。
- `repro_command`：

```powershell
$env:PYTHONIOENCODING = 'utf-8'
rtk proxy python scripts/release_v24.py verify
rtk proxy python -m pytest -q
```

| 验证对象 | 结果 |
| --- | --- |
| 当前资产结构 | 556 个资产、9,508 个 export 通过 |
| 回归测试 | 53 项通过（71.12 秒），覆盖命名型 FText、冲突策略和安装确认门槛 |
| IoStore 回读 | 556 份 UEXP 和 ScriptObjects 字节一致 |
| UAsset 头 | retoc 规范化 554 份头，重新结构解析通过 |
| StringTable | 12 张表、2,458 条目标值逐条回读 |
| raw 映射 | 3,575 处源值与目标值按独立迁移偏移回读 |
| StringTable 引用 | 1,093 条全部解析，零 unresolved |
| PAK 回读 | 13 个文件逐个哈希一致 |
| 字体 | 九个字体等同 v19 完整载荷，1,638 个译文字符均有字形 |
| locres | 两套各 3,013 条原文 CRC 与目标值吻合 |
| 文本键冲突 | 两个共享键在最终 locres 中不存在，分别使用已译属性 fallback |
| 排行榜后台 | `Standard`、`Endless`、`CombatCircuit` 独立出现项保持英文 |

### E-004：旧覆盖禁用与安装门槛

- `source_ref`：`work/starforged-0.4.1/baseline.json`、`work/backups/disabled-v23-for-0.4.1-20261006-181627/`。
- `content_hash`：备份三文件等同历史 v23 发布哈希；备份后逐文件核验。
- `repro_command`：`rtk proxy python scripts/release_v24.py prepare`（仅首次基线准备时备份/禁用旧三件套）。
- `raw_excerpt`：只移除已验证备份的三个精确 `_P` 文件，未改原版、存档或其他模组。

安装器默认拒绝执行；`--vanilla-confirmed` 只能在收到用户当前版本原版启动确认后使用。
尚无 v24 安装成功记录，`runtimeVerified` 保持 false。
旧 v23 备份用于留证，不能恢复到 0.4.1 作为可用汉化。

## Findings

### F-001：仅扫描 GUID 会漏掉真实显示文本

- `evidence_ids`：E-002；`status`：validated；`confidence`：高。
- `location`：`inventory_ftext_identities.py`，无人机/舰船属性、通知和 UI 的语义键。
- `impact`：增加有界 history-0 命名键扫描，要求完整三段 FString，支持 UTF-16 源值。
  排除通用 `/Assets/` 子树的 VFX 假阳性，仍不把扫描器当作完整 FText 解析器。

### F-002：一个 locres 身份不能承载两个源 CRC

- `evidence_ids`：E-002；`status`：validated；`confidence`：高。
- `location`：两份 Phase Beam 描述复用 GUID `37D0F66F4E5FC9E315F6CA90E1669C14`；
  `ShopWidget:RepairMaxFullButtonText`。
- `impact`：光束描述分别为 `Charges a beam that cuts through enemies.` 和 `Charges a piercing beam.`；
  商店当前属性为 `FULL`，旧 native 映射为 `FULL REPAIR`。v24 不把共享键加入 locres，
  仅译各自已识别属性 fallback。原生调用点未重新证实，故不声称旧 native 标签也获翻译。
  已加入回归测试；未知冲突与不符合证据的出现项拒绝处理。

### F-003：新覆盖通过静态检查，不等于实机成功

- `evidence_ids`：E-001、E-003、E-004；`status`：validated；`confidence`：高。
- `location`：v24 包、安装器和验证报告。
- `impact`：可分发已验证候选；待原版启动确认后才能安装，实际画面和启动行为仍需单独确认。

## Path

### P-001：0.4.1 迁移与发布路径

- `path_type`：solve；`start`：游戏版本更新，旧覆盖不再作为基线；`goal`：生成并验证当前版本汉化。
- `steps`：
  1. 备份并禁用旧三件套，独立复制/冻结当前五个原版文件 — E-001、E-004。
  2. 完整提取新版，按当前身份复用和显式补译 — E-002 / F-001。
  3. 按出现序号迁移旧 raw 文本，审核消失项、单独处理 CRC 冲突 — E-002 / F-002。
  4. 合并当前资产，保留当前 ScriptObjects、原版 metadata 和已验证九字体。
  5. 打包、解包回读、检查字体/源 CRC/服务标识、运行测试 — E-003。
  6. 后续：收到原版启动确认后，在游戏关闭时安装并复核原版与覆盖哈希 — E-004 / F-003。
- `residual_risks`：尚未实机确认；动态/native 新入口、fallback 身份冲突和布局仍可能需要画面回归。

## 发布与后续操作

| 发布文件 | SHA-256 |
| --- | --- |
| `Untitled_Space_Game-Windows_P.pak` | `34BDAA5F413E65D89B78F4F2342AD97CC2E46194C06D90285ED8FC22A59219A0` |
| `Untitled_Space_Game-Windows_P.ucas` | `5FF7BC799086C073AC94959A7C9E7EC4DE847A373EB207D25B0EC05C1F39F429` |
| `Untitled_Space_Game-Windows_P.utoc` | `3B07B05E10433F23B007F0CCC48B8633D4A2F6EDD80E0F2673E39CD7E6DE742A` |
| `StarBornZH-0.4.1-Translation-v24-Package.zip` | `33C9B813EF48F59DB72FE3EF472E862BF547B2E2CCC057AAB6E0F463FD864904` |

ZIP 位于 `artifacts/`，只含三个精确 `_P` 文件。构建流程和本机输入前置条件见
[发布技能参考](../.agents/skills/starforged-localization/references/build-release.md)。
需要合法游戏副本的 `work/` 输入、之前版本清单与 v19 字体；它们不提交 Git。

收到原版启动确认并完全退出游戏后，在仓库根目录运行：

```powershell
rtk proxy python scripts/release_v24.py install --vanilla-confirmed
```

安装成功后检查主菜单、排行榜、舰船/配装、无人机机库与属性、升级标题、空间站防御、
任务 HUD、任务奖励、增强件 tooltip 与动态通知。记录截图对应屏幕，不从文件校验推断显示成功。
