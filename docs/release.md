# 发版清单

[English release checklist](maintain.en.md#release-checklist)

新构建的 ZIP 文件名包含游戏版本、语言标签和补丁版本。按实际发布语言修改标题和下载链接，同步更新中英文首页。已发布的 v26 中文 ZIP 沿用原附件名。提交前运行 `python scripts/maintain.py check --all`，并核对英文占位译文和各语言字形。

## 合并前

- [自动检查](../.github/workflows/check.yml) 在拉取请求、推送 main、推送 v 开头的标签和手动运行时执行。它使用 Windows 和 Python 3.13，检查文本身份、占位符、富文本并运行测试。任务只有读取仓库权限。
- 维护者在本机按[构建指南](maintain.md#构建当前补丁)生成 ZIP。CI 不接收游戏原件、字体、个人存档或本地提取结果。
- 检查验证报告中的原版容器哈希、UEXP 回读、字体覆盖、两套 locres、排行榜标识和表引用。未解析引用应为零。若 PAK 或 ZIP 的哈希与另一轮构建不同，分别核对解包内容和当次报告。
- 在游戏中检查主菜单、排行榜、技能树锁定与满级、星图跃迁、任务 HUD、升级标题、武器与无人机说明。记录未实测项。更新 README 的版本和下载链接。

## 创建发布草稿

合并后切到对应的干净 main，等待 CI 通过。以下命令使用 [GitHub CLI](https://cli.github.com/)，先运行 `gh auth login`。设置新标签、游戏版本和本次构建目录。不要复用已公开的标签。

```powershell
$tag = 'v27'  # 示例，须与本次构建和 README 一致
$version = '0.5.0'
$dir = 'work\build-替换为本次时间戳'
$report = Get-Content "$dir\work\$tag-final-verification.json" -Raw | ConvertFrom-Json
$zip = Get-Item -LiteralPath $report.packageZip -ErrorAction Stop
$sum = Get-Item -LiteralPath "$dir\artifacts\SHA256SUMS.txt" -ErrorAction Stop
if ($report.translationVersion -ne $tag -or $report.gameVersion -ne $version) { throw '版本不一致' }
$hash = (Get-FileHash $zip.FullName -Algorithm SHA256).Hash
if ($hash -ne $report.packageZipSha256 -or (Get-Content $sum.FullName) -ne "$hash  $($zip.Name)") { throw '校验失败' }
if (git status --porcelain) { throw '请先提交改动' }
git tag $tag
if ($LASTEXITCODE) { throw '创建标签失败' }
git push origin "refs/tags/$tag"
if ($LASTEXITCODE) { throw '推送标签失败' }
gh release create $tag $zip.FullName $sum.FullName --verify-tag --draft --title "Starforged Legacy $version 简体中文补丁 $tag" --generate-notes
```

## 公开前后

1. 检查标签对应的提交与构建源码一致。打开 GitHub 草稿，补充支持的游戏构建号、改动、安装卸载、已知问题、实测范围和本次 ZIP 的 SHA-256。
2. 确认附件只有 ZIP 和校验文件。ZIP 根目录仅含同名 `_P.pak`、`_P.ucas`、`_P.utoc`。标签检查通过后，在 GitHub 点击 **Publish release**。
3. 用公开链接重新下载，在 PowerShell 用 `Get-FileHash` 对照 ZIP 与当次验证报告，确认 README 下载链接可用。发现错误时另发修订版，保留已发布文件的校验记录。
