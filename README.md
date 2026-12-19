# StarBornZH

《Starforged Legacy》非官方简体中文补丁及翻译工具，当前支持 **Steam Windows 版 0.5.0@3459**。

## 安装汉化

**[下载 v26 完整补丁](https://github.com/AreChen/StarBornZH/releases/download/v26/StarBornZH-0.5.0-Translation-v26-Package.zip)** · [发布说明与校验值](https://github.com/AreChen/StarBornZH/releases/latest)

1. 退出游戏，在 Steam 中浏览本地文件，打开 `Untitled_Space_Game\Content\Paks`。
2. 如已有同名补丁，将它们一起备份到游戏目录外。
3. 将 ZIP 内的三个 `Untitled_Space_Game-Windows_P` 文件（`.pak`、`.ucas`、`.utoc`）直接解压到该目录，重启游戏。

卸载或游戏更新时，退出游戏后移出这三个文件，保留原版文件。遇到问题请[反馈版本、操作步骤和已遮盖个人信息的截图](https://github.com/AreChen/StarBornZH/issues)。

## 接手汉化

| 我想做什么 | 从哪里开始 |
| --- | --- |
| 改译文、检查格式 | [当前译文](translations/current/) · [环境与工具下载](docs/maintain.md#准备环境) |
| 构建补丁、适配游戏更新 | [本地构建](docs/maintain.md#构建当前补丁) · [新版差异清单](docs/maintain.md#适配新版游戏) |
| 发版 | [验证与发布流程](docs/release.md) · [自动检查](https://github.com/AreChen/StarBornZH/actions/workflows/check.yml) |

只改译文无需安装游戏。构建补丁需要对应版本的本地游戏文件。
