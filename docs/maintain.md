# 接手汉化

**简体中文** · [English](maintain.en.md)

## 准备环境

从仓库根目录打开 Windows PowerShell。以下命令面向普通维护者。使用本项目 Agent 时，按 [AGENTS.md](../AGENTS.md) 给外部命令加 RTK 前缀。

| 工具 | 用途 |
| --- | --- |
| [Python 3.13](https://www.python.org/downloads/windows/) 和 [Git](https://git-scm.com/downloads/win) | 校对、运行测试、提交改动 |
| [retoc 0.1.5](https://github.com/trumank/retoc/releases/tag/v0.1.5) | 转换和验证 UE5.7 IoStore |
| [repak 0.2.3](https://github.com/trumank/repak/releases/tag/v0.2.3) | 解包及重建字体和运行时文本 PAK |
| [RTK](https://github.com/rtk-ai/rtk/releases) | 构建脚本通过 `rtk proxy` 调用以上两个工具 |
| [GitHub CLI](https://cli.github.com/) | 可选，用于[发版](release.md) |

只改译文需要第一行。首次配置后在同一窗口执行后续命令。

```powershell
git clone https://github.com/AreChen/StarforgedLegacy-Localization.git
cd StarforgedLegacy-Localization
py -3.13 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements.txt
& $py scripts/maintain.py check
& $py -m pytest -q
```

## 修改译文

搜索 [translations/current](../translations/current/) 中的英文原文或现有中文，每行是一条 JSON。只改 `target`，以 UTF-8 保存。一次提交尽量只处理同一组问题。

| 文件 | 定位方式 | 典型内容 |
| --- | --- | --- |
| `stringtable.jsonl` | 资产路径和 `key` | 菜单、教程、图鉴、事件 |
| `raw.jsonl` | 资产路径、原文、出现序号和偏移 | 资产属性、无键文案、显示回退 |
| `locres.jsonl` | `namespace`、`key` 和原文 | 动态通知、任务、格式串、文本参数 |

例如技能树的 REQUIRES 在 `locres.jsonl` 中对应 `SkillTree` / `Requires`。同一原文在其他界面可能另有含义。若修改装备说明，请同时检查对应的属性回退。不要全局替换 `Standard` 等排行榜标识。保留 `{0}`、`{Destination}`、复数语法、百分号、换行和标签。

运行 `check` 和测试后再提交。检查失败时按文件和行号修正。仅修改译文无需更新 `baseline.json`。其他版本目录与脚本保留作迁移证据，当前构建读取的是 `current/`。

## 添加其他语言

以法语为例。首次运行 `init` 会在 `translations/locales/fr/` 创建独立目录，使用英文原文作为初始译文。已有目录不会被覆盖。

```powershell
& $py scripts/maintain.py init --locale fr
& $py scripts/maintain.py check --locale fr
& $py scripts/maintain.py check --all
```

翻译三个 JSONL 文件的 `target` 和 `compat.json` 中的两个无人机舱分类值。不要编辑中文目录。格式检查允许暂时保留英文，发布前仍需人工核查翻译进度。构建与差异检查命令也可加 `--locale fr`，省略时默认使用简体中文。

每个语言包单独覆盖游戏的英文资源。其他语言默认使用游戏原有西文字体，缺字会阻止构建。新文字系统需另行验证字体、排版和阅读方向。README 的语言切换只影响文档。

## 构建当前补丁

准备匹配的 Steam 版 **0.5.1@3555**。将 RTK、retoc 和 repak 放入 PATH。也可以用 `--retoc` 和 `--repak` 指定两个工具的完整路径。若 retoc 提示缺少 Oodle，请按其上游说明配置本地依赖。建议使用短路径克隆项目，给每次全量提取预留足够空间。

```powershell
$game = 'D:\SteamLibrary\steamapps\common\Project Starborn'  # 改成自己的游戏根目录
& $py scripts/maintain.py build --game $game
```

脚本只读游戏目录，从五个原版容器重建资源，核验 EXE、游戏版本和字体哈希。无需旧游戏、旧汉化或他人的工作目录。每次构建独立输出到 `work/build-时间戳/`：

- `artifacts/` 下的 ZIP 和 `SHA256SUMS.txt` 用于测试和发布。
- `work/v27-final-verification.json` 记录回读结果。只有命令成功并输出 `Verified local package` 才算完成。
- 脚本不会自动安装。退出游戏后按 [README](../README.md) 安装 ZIP 里的三件套。不要单独使用 retoc 生成的空壳 PAK。

## 适配新版游戏

游戏更新后退出游戏，备份并移出旧补丁，确认原版能启动。下面的命令在 UE5.7 格式下盘点差异，不安装补丁。

```powershell
& $py scripts/maintain.py diff --game $game
```

打开输出的 `work/diff-时间戳/summary.json`，按下列顺序检查。候选数包含占位文本、调试值和共享键。即使拿当前版作对照，`ST_RegionHeader` 等名称相似的资产也会列入待查路径。

1. **文本表**。查看 `table-review.json` 的新增、改写、移除和未识别路径。遇到新的表目录，验证结构后更新 `stringtable.table_path` 并补测试。用 `stringtables.jsonl` 的真实资产、键和原文做新基线。
2. **资产文本**。`raw-candidates.json` 按资产、原文和出现序号重定位。即使次数相同也要核对用途，尤其是排行榜。`raw-review.json` 记录次数变化或消失的文本。`extra-review.json` 检查空命名空间和无键属性。不要把所有 FString 当作显示文案。
3. **动态文本**。`ftext-review.json` 含新增、变更和共享键候选。用 `ftext-identities.json` 核对调用资产，再单独核对当前 EXE 中的原生文本与其他分支。工具不会推断新版原生调用。参见[漏译排查](../.agents/skills/starforged-localization/references/troubleshooting.md)。
4. **更新构建入口**。新版适配仍涉及代码审核。以 `scripts/maintain.py` 的 `build` 为入口，更新版本号、补丁标签和三个 JSONL。复核 `V25.additions` 的两个 DroneBay 键、`verify_skill_call` 的原版技能表参数和 `verify_widget` 的名称与导入检查。上游已修复的特例应移除并补相应测试。
5. **冻结新基线**。从本次提取的 `baseline.json` 获取版本、五容器和 EXE 哈希，另核实字体路径及哈希。按实际排查结果更新 `rawReview`、`locresReview`。核准身份后，用 `maintain.identity_hash` 对各 JSONL 的记录列表重新计算 `identityHashes`。保留原文，遇到共享键冲突时审核全部调用点。不要通过清空报告或跳过断言强行构建。
6. 重新运行检查、构建和[发版验证](release.md)。只提交审核后的文本、代码、文档和测试。原始提取物、工具二进制与安装包留在 Git 之外。
