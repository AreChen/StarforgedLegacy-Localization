# StarforgedLegacy-Localization

**简体中文** · [English](README.en.md)

《Starforged Legacy》社区本地化工具与非官方语言补丁。当前发布的是 **Steam Windows 版 0.5.1@3555 的简体中文补丁**。

## 安装简体中文补丁

**[下载 v27 完整补丁](https://github.com/AreChen/StarforgedLegacy-Localization/releases/download/v27/StarforgedLegacy-Localization-0.5.1-zh-CN-v27-Package.zip)** · [发布说明与校验值](https://github.com/AreChen/StarforgedLegacy-Localization/releases/tag/v27)

1. 退出游戏，在 Steam 中浏览本地文件，打开 `Untitled_Space_Game\Content\Paks`。
2. 如果已有同名补丁，先将它们一起备份到游戏目录外。
3. 将 ZIP 内三个 `Untitled_Space_Game-Windows_P` 文件（`.pak`、`.ucas`、`.utoc`）直接解压到该目录，重启游戏。

卸载或游戏更新时，退出游戏后移出这三个文件，保留原版文件。一次只能安装一个语言包。[反馈问题](https://github.com/AreChen/StarforgedLegacy-Localization/issues)

## 参与本地化

| 我想做什么 | 从哪里开始 |
| --- | --- |
| 校对中文、添加其他语言 | [当前中文译文](translations/current/) · [准备工具](docs/maintain.md#准备环境) · [创建语言包](docs/maintain.md#添加其他语言) |
| 构建补丁、适配更新 | [本地构建](docs/maintain.md#构建当前补丁) · [版本差异](docs/maintain.md#适配新版游戏) |
| 发版 | [发布流程](docs/release.md) · [自动检查](https://github.com/AreChen/StarforgedLegacy-Localization/actions/workflows/check.yml) |

翻译和格式检查无需安装游戏。构建补丁需要对应版本的本地游戏文件。
