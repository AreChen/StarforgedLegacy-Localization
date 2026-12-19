# 0.5.0@3459 v26：原生动态界面漏译

用户截图确认 v25 可进入技能树、星图和战斗，也证实仅靠表值清点不能检测所有动态英文。

- 当前版本原生文本清点与分支复核见 `scripts/release_v26.py` 和
  `translations/0.5.0-native/`。只读核对本机游戏版本，绝不改写 EXE。
  共享函数尾部的备选文案需要单独核实，不能把最后一组参数当作全部分支。
- 两套 locres 各从 3,958 增至 4,760 条。新增 802 个身份，涉及 94 个命名空间、
  754 个不同源串；两套相同内容只计一次。另核实 PlayerReport.MenuEntry 的原生大小写。
  范围包括技能树、反馈、跃迁、星图、护送目标、强化类别、配装、舰船概览、
  无人机、合作与结算。保留按键和复数格式符，未对服务标识做全局替换。
- 技能提示框把 None 传给 GetSkillCategoryDisplayName，回退显示了枚举名。
  在新生成的副本中只改该处固定宽度的表参数，指向已有 ST_Skills。
  成品较 v25 多一个名称，原有 102 个导入引用完全相同，UEXP 除该参数外一致。
  动态检查 SkillType.ShipSystem、PassiveBonus、Unlock、BonusAugment，不修改枚举。
- 765 个资产逐字节回读 UEXP，2,167 个静态表引用全部解析。
  九份原字体不变，覆盖 1,911 个字符。主游戏容器哈希未变。
- 当前版本需保留 v25 工作区映射和回读结果。按 inventory、stage、build、verify 顺序执行
  `scripts/release_v26.py`，构建需传 retoc 和 repak，未授权或游戏未退出不得安装。
  v25 本地备份为 `work/backups/before-v26-install-20261220-005838`。
  v26 安装文件与验证包一致，截图涉及的实际显示待玩家重启确认。
