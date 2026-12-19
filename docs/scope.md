# Scope

## Authorization

本次分析基于用户提供的本机 Steam 游戏安装目录和本仓库工作区。分析对象是本地已安装的
《Starforged Legacy》文件，未涉及第三方服务、联网资产或其他用户数据。

## In scope

- 识别 Unreal Engine 版本、IoStore/PAK 结构和本地化入口。
- 在工作区提取和分析 cooked 资产。
- 在工作区副本上验证英文到中文的 StringTable/DataTable 写回。
- 使用 `retoc` 静态构建并验证候选 IoStore overlay。

## Out of scope

- 修改、替换或自动安装 Steam 游戏目录中的原始 PAK、UTOC、UCAS、EXE、DLL 或原始字体；本次仅在用户明确授权的范围内安装 `_P` 覆盖三件套，原始主容器、EXE、DLL 和原始字体保持只读。
- 绕过联网服务、反作弊或 DRM。
- 未经用户运行确认就宣称游戏内显示已经修复。

## Network profile

早期分析在本地离线完成。公开仓库提供源码、翻译对照、测试和维护文档。GitHub Release 单独提供适配指定版本的汉化覆盖包和校验值。原版主容器、可执行文件、个人截图、崩溃日志和本地备份均不发布。

## Evidence handling

原始游戏目录和外部参考工程仅作为只读输入；提取物、探针映射和生成容器都写入本工程的
`work/` 或 `artifacts/`，这些目录由 `.gitignore` 排除。
