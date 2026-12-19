# Starforged Legacy 0.5.0@3459 中文化 v25

原版已由用户确认能进主菜单。v24 三个覆盖文件已校验并备份至
`work/backups/disabled-v24-for-0.5.0-20261220`，不应在 0.5.0 上混用。
v25 已安装并校验，尚未验证汉化版实机表现。

## 适配内容

- 冻结五个原版容器，UE5_7 全量转换 10,923 个资产，失败 0。原始 PAK 解出 1,842 项。
- 17 张表共 4,161 条原始记录，含不在 StringTables 目录内的
  `DataTables/Codex/ST_Codex_Enemies` 93 条。按资产路径识别，不能仅凭表内名称判断。
- 新增及改写的合作、帮助、异星、地图交互、任务、剧情、增强件及显示文本保留英文与中文对照。
  统一观察者、无人机舱、单局条件等译法。轰炸机的 attack run 按语境用“突袭”，不再写成“攻击航程”。
- 在原版 BP_Global_Data 的 8242、8287 处确认仍有两个引用，0.5.0 原版 ST_UI 无相应值。
  根据 0.4.1 同键语义补回 DroneBay.Category（所有无人机舱）和 DroneBay.Fighter.Category（战机舱）。
  仅覆盖包的 ST_UI 从 217 增至 219 条，尾部字节未变。保留 UPGRADE 查询键，值为“舰船升级”。
- 识别无键固定文本和命名空间为空的属性，补齐武器配对、确认购买、升级按钮、结算和解锁条件。
  12 组资产共享键及两组商店旧原生键冲突以当前精确属性为准，省略相应 locres 键。
  3 个不再匹配的旧原生身份另行记录。126 个未映射候选主要是格式串、品牌、调试注释、占位文本和表引用表达式。
- 保留九份 v19 完整字体，得分箭头改用可显示的 →。排行榜显示文本与后台 ID 分离。

## 验证与安装

- 61 项测试通过。765 个资产、13,593 个 export 结构检查通过。retoc verify 通过。
  765 份 UEXP 和 ScriptObjects 解包与候选逐字节一致；760 个 UAsset 头经格式转换规范化。
- 6,832 处精确 FString，Engine/Game 两份 locres 各验证 3,958 个身份的源 CRC 和译文。
  2,167 条表引用全部解析。9 份字体均覆盖 1,887 个不同字符。PAK 共 13 项。
- 打包回读确认 Standard、Endless、CombatCircuit 分别保留在 3309、3344、3420；
  仅指本版本对应的排行榜资产，不可复用偏移。
- 安装前后核验五个原版文件未变，三个安装文件与构建产物一致。
  证据为 `work/v25-final-verification.json` 和 `work/v25-installation.json`。
  ZIP SHA-256：`7B152A2632107AE2208305FBD11194ECCA27E11343C07BDAEEAC8A815F037BEE`。
- 实机待验：启动、排行榜数据、合作大厅及观战、图鉴、无人机分类、升级标题、商店修理、异星任务和退出弹窗。

## 复现

准备当前版本的 source-paks、baseline.json、legacy-all、pak-original 及上一版的映射和源资产；
保留 v19-pak-input。使用 scripts/release_v25.py 依次运行 extract、inventory、stage、
build --retoc 路径 --repak 路径、verify。extract 指对已解包的资产做清点和迁移。
输出目录须全新。只分发 ZIP 内的 _P 三件套，不能用 retoc 自带的空壳 PAK。
用户确认原版且授权安装后才可在游戏关闭时执行 install --vanilla-confirmed。
