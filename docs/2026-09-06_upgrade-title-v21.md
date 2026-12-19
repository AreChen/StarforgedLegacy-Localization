# v21：升级选择页标题缺失修复与工程经验固化

## 结果与验证边界

2026-09-06 已构建、静态验证并安装 v21。游戏退出后替换的三个 `_P` 文件与
验证包 SHA256 一致，5 个原版容器哈希未变。标题预期为“舰船升级”；仍待用户
重启后进入升级页确认，不能把静态回读当成实机验证。

用户最新截图证明 v20 的组件名称已显示中文，但升级页顶部出现
`<MISSING STRING TABLE ENTRY>`。这是引用键损坏，不是字体缺字。

## 根因与最小修复

资产：`Blueprints/UI_V2/Upgrade_Select/WBP_UI_Upgrade_Select`。

- 原版 FText history 11 引用 `/Game/SpaceGame/StringTables/ST_UI.ST_UI` / `UPGRADE`。
- v20 载荷中 FString 数据偏移 7467（0x1D2B）被旧 raw UI 映射改成“升级”。
- ST_UI 保留了正确英文键，值已经翻译为“舰船升级”；中文查询键不存在。
- `translations/raw-upgrade-key-v21.json` 将键恢复为 `UPGRADE`，保留中文表值。
- 删除 `raw-0.3.2-ui.json` 与 `raw-0.3.2-ui-all.json` 中引入错误的映射，加入防回归测试。
- v21 相对 v20 只改变这个资产的 UAsset/UEXP 对，导出尺寸和后续偏移一起修正。
  字体、locres、其他组件翻译和排行榜资产均未变化。

## 扩展检查

新增 `scripts/audit_stringtable_refs.py`，根据各资产真实 NameMap 解析 TableId，
不把 FName 索引 1 当成所有资产的通用常量。它识别 history 11、未编号的
`/Game/.../StringTables/...` 引用，是有明确范围的扫描器，不替代完整运行时验证。

- 扫描 467 个资产，识别 894 处引用。
- 修复后 893 处成功解析，包括升级标题。
- 余下一处 `DT_BuffUIData` → `ST_EffectInfo` / `MapModifier.EngineFailure.Description`：
  原版同样引用此键，原版 ST_EffectInfo 也没有此条目。已独立核对，属于原版遗留。
  本次不猜测值、不改 TableId、不增加掩盖错误的别名。
- 通用审计遇到任何未解析项仍返回非零；v21 验证脚本只允许上述经原版证明的精确例外。

## 构建证据

- `python -m unittest discover -s tests -v`：30 项通过（新增 6 项引用识别/映射回归测试）。
- `verify_legacy_candidate.py`：467 个资产、8,176 个 export。
- `retoc verify`：verified；最终容器提取 467 个资产，0 失败；每个 UEXP 与候选逐字节相同。
- 最终 PAK 与 v20 完全相同：沿用已验证的 9 个字体和两套 locres/locmeta，共 13 项。
- 生成三文件 ZIP：`artifacts/StarBornZH-0.3.2-Translation-v21-Package.zip`。

复现入口 `scripts/release_v21.py`：stage → build_overlay → prepare-roundtrip →
retoc to-legacy → verify；具体命令与本地输入前提见项目 skill 的 build-release 参考。
安装入口 `scripts/install_translation_v21.ps1`：严格要求已安装 v20 基线，校验新包
manifest 后备份、替换与回读；不允许游戏运行中安装，也不自动终止游戏。

## 已安装文件 SHA256

| 后缀（前缀均为 Untitled_Space_Game-Windows_P） | SHA256 |
| --- | --- |
| .pak | `373FE57871E10B8B7D781B6E399782BBFB6C97C91291672ECF36B32F725D09EE` |
| .ucas | `C185E05434EE19035BF23E6302A350785AD86330F3969B8F49FD7B60BE4E1CE4` |
| .utoc | `19E779262EAE93FFC76BCEBAEDC00A71126AC70A00F6802D5593E9BD2587C264` |

安装目录：`E:\SteamLibrary\steamapps\common\Project Starborn\Untitled_Space_Game\Content\Paks`。
回滚备份：`work/backups/starborn-before-v21-20260906-054105`，完整 v20 三件套。
安装明细与回读报告保留于被忽略的 `work/v21-installation.json` 和
`work/v21-final-verification.json`。回滚也必须退出游戏并核对三件套哈希。

## 项目指导与提交边界

- 新增 `.agents/skills/starborn-localization/SKILL.md` 和两份按需参考，把字体、
  查找键、源文 CRC、排行榜服务 ID、封包/安装/实机验证边界做成项目级技能。
- AGENTS.md 更新为 0.3.2/v21 入口，去除旧 0.2.1 路径和 239 资产/16 测试等过时基准。
- gitignore 补充字体、locres/locmeta、EXE/DLL/PDB、调试数据库、ZIP 等发布产物、
  存档、缓存及原始剪贴板截图。保留脚本、映射、测试、文档和项目 skill 可提交。
- 失败的字体实验脚本保留作历史证据，明确标记不可用于当前发布流程。
- 本地输入和生成物不随源码提交；从全新 clone 构建需重新提取原版资源并准备工具。
