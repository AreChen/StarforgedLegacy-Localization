# v19/v20：缺字恢复与漏翻批量修复

当前：v20 已安装到用户授权的 `_P.pak/.ucas/.utoc` 位置。v19 字体效果由用户确认；v20 的新翻译已通过结构与打包回读验证，尚未完成游戏内画面确认。

## 修复内容与依据

| 问题 | 定位与处理 | 证据 |
| --- | --- | --- |
| 汉字显示方块/菱形问号 | v19 使用未重新序列化的完整 cooked DroidSansFallback 字体，覆盖五个 Rajdhani 和四个 Forgotten Futurist 路径。v20 原样保留。 | 用户最新反馈“刚刚的方块字问题解决了”；九个字体 byte-for-byte 相同 |
| 排行榜不显示 | v19 从原版精确修改七处显示文本，保留 Standard、Endless、CombatCircuit 查询 ID；v20 不再改排行榜资产。 | `stage_recovery_v19.py` 的非显示字节与 ID 检查；v20 leaderboard export 等于 v19 |
| 装备与配装英文 | 名称、说明来自 DataAssets，而不只是 StringTable；补上武器、护盾、船体、驱动、核心和配装预设。 | 新提取的 1,070 个 DataAsset 与 1,727 个 Blueprint；`raw-display-v20.json` 精确原文/偏移 |
| 通知已写映射但仍英文 | `pylocres.entry_hash` 是 CityHash，不能用于 FText source hash。应使用 `FCrc::StrCrc32<TCHAR>`：每个 UTF-16 code unit 零扩展至 32 位后计算 CRC32。 | 原版 Engine English locres 有 55,304 条原文/CRC 一致；测试锁定三个已知原版常量及代理项处理 |
| 动态弹窗、Start Run、CLASSIFIED | 从原生调用和 Blueprint localized EX_TextConst 获取确切 namespace/key/source，生成正确 CRC 的 locres；不修改 Blueprint 字节码跳转。 | `audit_v20_sources.py`、`prepare_v20_mappings.py`、最终打包 locres 回读 |
| 旧对局可能仍保存英文名 | 原版 GUID FText 的 namespace/key/source 同时进入 locres，覆盖保存的原始文本身份；不改存档。 | 原版 history-0 FText 身份解析，冲突即拒绝 |

v18 的 `U+25CA` 诊断没有解释实际中文缺字，不应继续沿用。v17 字体重序列化导致的文字消失/OOM 方案继续废弃。

## 本轮范围

- 504 处新增资产文本，涉及 223 个资产；保留已有中文，不重置 v19 的其他修改。
- 2,038 个唯一运行时 namespace/key 映射，分别放入 Game 和 Engine 本地化目标。其中含既有翻译的原始身份，并非声称新增了 4,076 条独立译文。
- 覆盖截图中的 Auto Cannon、Standard Missile、Medium Shield Generator、Afterburners、Ironclad Core、Standard Hull、RELENTLESS/GAUNTLET/BULWARK/WASTELAND、Range、Salvage、ANOMALY、Skip Reward、装备通知及 Start Run。
- 新提取的 DataAsset GUID 文本清单 420 项均有译文来源。剩余审计清单主要是开发调试、编辑器占位、品牌、版本格式和内部注释，不声称全游戏绝无英文。
- 未修改账号、遥测选择、存档、原版 EXE/DLL/容器；隐私界面仅翻译文案，没有触发任何设置操作。

## 验证证据

| 检查 | 结果/本地记录 |
| --- | --- |
| 单元测试 | 24 项通过，包含原版 source CRC 常量检查 |
| Legacy 结构 | 467 个资产、8,176 个 export；`work/v20-legacy-verification.json` |
| IoStore | retoc verify 为 verified；467 个包、468 个 chunk |
| IoStore round-trip | 467 个 export 文件逐字节与构建输入相同，0 提取失败 |
| PAK round-trip | 13 个文件逐字节与输入相同 |
| 翻译回读 | 504 个 raw 目标及 2,038 个 locres 键/CRC/译文验证通过 |
| 截图回归源文 | 21 个核心源文身份均在实际打包资源中 |
| 字体 | 九个文件与 v19 相同，1,133 个可见译文字符有 glyph；零宽空格属于旧版字节码补齐控制符，不计为可见字形 |
| 安装 | 三件套与 package SHA256 一致；原版五个容器文件 hash 未变 |
| 实机 | v19 字体已由用户确认；后续截图确认 v20 组件名称中文显示，同时暴露升级标题引用错误，已在 v21 修复；其余场景仍需回归 |

汇总记录：最终静态验证 `work/v20-final-verification.json`、安装记录 `work/v20-installation.json`。这些记录不把静态成功冒充画面确认。

## 产物与回滚

分发包：`artifacts/StarBornZH-0.3.2-Translation-v20-Package.zip`。只包含三个 `_P` 文件。不要使用 retoc 生成的 347 字节空壳 PAK 覆盖真正的字体/翻译 PAK。

安装位置：`E:\SteamLibrary\steamapps\common\Project Starborn\Untitled_Space_Game\Content\Paks`。

本次安装前的 v19 备份：`work/backups/starborn-before-v20-20260906-051245`。如需回滚，先完全退出游戏，再将该备份目录中的三个 `_P` 文件复制回上述 Paks 目录。无需操作原版无 `_P` 后缀的容器，也无需清空存档。

## 复现入口

以下命令要求保留 `work/v19-candidate`、`work/v19-pak-input` 和三组原版提取目录；生成目录必须未被占用，脚本会拒绝无意覆盖。

```powershell
rtk proxy python scripts\prepare_v20_mappings.py
rtk proxy python scripts\stage_translation_v20.py
rtk proxy python scripts\build_overlay.py work\v20-candidate artifacts\StarBornZH-0.3.2-Translation-v20.utoc --retoc retoc.exe
rtk proxy repak.exe pack --version V11 --mount-point ../../../ --path-hash-seed 4226971166 work\v20-pak-input artifacts\Untitled_Space_Game-Windows_P_FontMount-v20.pak
```

把真正的 PAK 与生成的 UCAS/UTOC 重命名为 `_P` 三件套，在隔离目录配上原版 global 元数据，执行 retoc to-legacy 和 repak unpack 后，运行 `rtk proxy python scripts\verify_translation_v20.py`。安装脚本另核验游戏已退出、live 是已知 v19、备份成功，以及安装后各项 hash。

## 用户启动后的回归点

1. 舰船配置：配装标题、描述、组件名、开始战斗按钮。
2. 奖励选择：组件名、射程、跳过奖励的标题与正文，金额保持动态。
3. 战斗 HUD：增强件已装备/已应用于组件、打捞物与异常现象标记。
4. 继续旧对局：组件列表带编号的名称仍应正确；无须删档。
5. 字体与排行榜：不出现新的缺字/空白；列表查询仍使用原版 ID。
