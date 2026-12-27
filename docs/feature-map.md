# 异环助手 1.2.32 功能对照与验收

1.2.32 每日一条龙默认使用 3 号位真红，普通领取至本性像素不足 40 点，自动退出后领取任务积分与满分奖励。硬币记 VI 连战五局、领取与退出均已实测。退出后衔接活跃度和低余额跳过副本已通过模拟测试，尚待整轮实测。

1.2.31 已实测一咖舍入口、提取收益、确认营收报告、返回大世界与进入每日活跃度。已核对两张领取卡片的原始画面，实际领取积分和后续副本仍待验证。新增单次手动任务截图和按执行记录回看。实机截图离线回放通过了营收金额、关闭提示和积分未增加时停止的检查。

1.2.30 支持从游戏读取账号并确认绑定。国服 2560×1440 实测通过窗口捕获、UID 连续识别、左下角置顶日志、F1 打开指南和活跃度 0/100 识别。修复了红点遮挡、明亮背景和粉色领取文字的识别。登录任务 1/1 的领取按钮通过三帧预览，实际点击、积分到账和后续副本仍待验证。

1.2.29 新增每日配置账号绑定、启动前核对和按 UID 隔离的路线冷却。左下角定位参考 [GameWith 界面说明](https://gamewith.net/nte/74120)。初版使用模拟画面验证。暂不支持自动切号、持续核对或自动登录。

1.2.28 参考 [BetterGI 路线冷却总览](https://github.com/babalae/better-genshin-impact/blob/1ce92977a9e24457c2b7b88c58b614f08b7f5d13/BetterGenshinImpact/View/Controls/PuloniaRouteCooldownOverviewView.xaml)，支持三条内置路线和四类录制的间隔、每日刷新、按配置或计划筛选和批量清除。没有游戏 UID 隔离或地图材料识别。

1.2.27 参考 [BetterGI 共享设置窗口](https://github.com/babalae/better-genshin-impact/blob/1ce92977a9e24457c2b7b88c58b614f08b7f5d13/BetterGenshinImpact/View/Windows/Pulonia/PuloniaSharedSettingsWindow.xaml)，实现可复用的等待方案、分阶段引用、关联更新确认和撤销。当前仅共享识别参数，保存后生效。

1.2.26 对照 [BetterGI 一条龙高级设置](https://github.com/babalae/better-genshin-impact/blob/1ce92977a9e24457c2b7b88c58b614f08b7f5d13/BetterGenshinImpact/View/Pages/PuloniaOneDragonPage.xaml) 实现逐阶段参数来源、识别超时、有限重试和可选的指南标签重选。未实现任意失败节点的整段重跑。费用、结算和传送不会因超时重复操作。

1.2.25 参考 [BetterGI 连招选择页面](https://github.com/babalae/better-genshin-impact/blob/1ce92977a9e24457c2b7b88c58b614f08b7f5d13/BetterGenshinImpact/View/Controls/CombatStrategy/ComboView.xaml)，新增每日配置连招编辑、参数复制和离线试算。单角色固定动作循环已接入硬币记 VI。队伍识别、角色切换和条件连招仍待开发。

1.2.24 对照 [BetterGI 一条龙配置工具栏](https://github.com/babalae/better-genshin-impact/blob/1ce92977a9e24457c2b7b88c58b614f08b7f5d13/BetterGenshinImpact/View/Pages/PuloniaOneDragonPage.xaml) 增加新建、改名、删除图标和「定时与热键」。支持按配置查看记录、独立热键和定时编辑。跨配置调度仍共用原定时页面。

1.2.23 新增一咖舍前置步骤和快速运行入口。参考 [ok-nte 的一咖舍操作流程](https://github.com/BnanZ0/ok-nte/blob/main/src/coffee/runtime.py)，用本地文字检测、正反色识别和连续三帧确认定位。合成画面验证了店铺、收益、报告和返回分支，实机入口与到账待核验。没有加入商品优化和自动补货。

1.2.22 新增独立的任务积分领取。参考 [ok-nte 的每日领取流程](https://github.com/BnanZ0/ok-nte/blob/main/src/tasks/daily/DailyClaimTask.py) 与[按钮局部画面](https://github.com/BnanZ0/ok-nte/blob/main/assets/templates/f1_activity_mission_2560x1440_475_1065.png)，本地按轮廓与中文文字识别，不分发第三方截图。可见区域及分数变化已通过合成画面测试，需实机核对标签、滚动与结算弹窗。

1.2.21 增加可选的活跃度前后复查。未满时按原有预算挑战，返程只打开指南与核对奖励。仅通过离线流程验证，仍需实机核对分数区域、回程与领奖弹窗。

对照 BetterGI 的[主窗口](https://github.com/babalae/better-genshin-impact/blob/1ce92977a9e24457c2b7b88c58b614f08b7f5d13/BetterGenshinImpact/View/MainWindow.xaml)、[一条龙](https://github.com/babalae/better-genshin-impact/blob/1ce92977a9e24457c2b7b88c58b614f08b7f5d13/BetterGenshinImpact/View/Pages/OneDragonFlowPage.xaml)和[新一条龙](https://github.com/babalae/better-genshin-impact/blob/1ce92977a9e24457c2b7b88c58b614f08b7f5d13/BetterGenshinImpact/View/Pages/PuloniaOneDragonPage.xaml)。保留异环的术语和任务。对照以可观察行为为准，没有将功能覆盖率当作像素相似度。

## 主窗口与交互

| 操作 | 当前实现 | 验收方式或差距 |
| --- | --- | --- |
| [启动](https://github.com/babalae/better-genshin-impact/blob/1ce92977a9e24457c2b7b88c58b614f08b7f5d13/BetterGenshinImpact/View/Pages/HomePage.xaml) | 选择启动器、等待窗口、指定实例、三帧捕获测试、自定义横幅 | 需要手动登录和进入世界 |
| [实时触发](https://github.com/babalae/better-genshin-impact/blob/1ce92977a9e24457c2b7b88c58b614f08b7f5d13/BetterGenshinImpact/View/Pages/TriggerSettingsPage.xaml) | 交互白名单、三类提醒、间隔选择、只读预览 | 只支持两个已采集的 F 提示，不识别任意拾取文本 |
| [悬浮小窗](https://github.com/babalae/better-genshin-impact/blob/1ce92977a9e24457c2b7b88c58b614f08b7f5d13/BetterGenshinImpact/View/Pages/GuideWindowSettingsPage.xaml) | 本地攻略视频、播放和跳转、透明度、置顶、日志角落及范围、字号、即时预览 | 支持自定义播放快捷键，暂不支持网页视频 |
| [独立任务](https://github.com/babalae/better-genshin-impact/blob/1ce92977a9e24457c2b7b88c58b614f08b7f5d13/BetterGenshinImpact/View/Pages/TaskSettingsPage.xaml) | 四张折叠卡片、单项预览、启动、独立参数和恢复默认，支持三种战斗策略 | 未实现角色识别和技能冷却检测，策略仅离线回放验证 |
| [通知设置](https://github.com/babalae/better-genshin-impact/blob/1ce92977a9e24457c2b7b88c58b614f08b7f5d13/BetterGenshinImpact/View/Pages/NotificationSettingsPage.xaml) | Windows 本机通知、测试、声音、八类事件、运行摘要和接管提示 | 空选择按全部处理。暂不提供截图、Webhook、WebSocket 和第三方推送 |
| [遮罩显示与样式](https://github.com/babalae/better-genshin-impact/blob/1ce92977a9e24457c2b7b88c58b614f08b7f5d13/BetterGenshinImpact/View/Pages/CommonSettingsPage.xaml) | 拖动示例、八方向缩放、相对位置、颜色与日志边框、三项指标、重置 | 单一日志面板，未提供独立指标面板和 HTML 编辑器 |
| 主导航 | 160 逻辑像素宽，图标、两组折叠菜单、紧凑导航、键盘切换、当前项、底部设置 | 14 个页面在默认和最小尺寸切换，保留 Windows 原生标题栏 |
| 主窗口背景 | 本地图片、透明度、四种填充、旋转、取景定位、清除 | 内容区共享背景，侧栏和卡片保留实色 |
| 系统托盘 | 可选关闭到托盘，恢复、停止、退出、打开小窗设置及日志 | 使用 Windows Shell，与本机通知共用图标 |
| 默认页 | 每日任务，顶部配置、最近运行、开始与停止切换 | 咖啡店在独立页 |
| 一条龙清单 | 264–320 逻辑像素宽，状态点、摘要、勾选、固定完成后、详情开关 | 阶段根据识别页面更新，不用于判断奖励到账 |
| 完成后 | 当前页、日志或记录 | 仅每日页手动执行，不自动关机或关闭游戏 |
| 每日配置撤销 | 保留最近 30 次参数和开关修改 | 切换配置清空 |
| 任务选择 | 左侧清单、右侧详情 | 切换条目不启动任务 |
| 配置切换 | 两个初始方案，可独立编辑 | 测试切换并核对选中项 |
| 创建与复制 | 新建默认方案，或从当前方案复制 | 修改副本不影响原方案 |
| 重命名与删除 | 名称校验、删除确认、保留最后一份 | 拒绝重名、空名和非法数值 |
| 单项开关 | 活跃度、导航、进入副本、结算识别 | 按游戏页面依赖顺序执行，未开放任意拖动 |
| 从此执行 | 在更多操作里临时跳过前序 | 不覆盖原方案，须处于对应画面 |
| 参数 | 像素预留、等待秒数 | 只支持已验证费用和难度 |
| [快速运行](https://github.com/babalae/better-genshin-impact/blob/1ce92977a9e24457c2b7b88c58b614f08b7f5d13/BetterGenshinImpact/View/Pages/QuickRunPage.xaml) | 搜索、分类、固定、最近、键盘选择、单项设置、停止与重跑 | 已接入内置操作、每日配置、任务计划和本地录制，暂无角色材料数据库和队伍管理 |
| 偏好 | 游戏内日志和折叠状态 | 重启恢复，写入本地文件 |
| [快捷键](https://github.com/babalae/better-genshin-impact/blob/1ce92977a9e24457c2b7b88c58b614f08b7f5d13/BetterGenshinImpact/View/Pages/HotkeyPage.xaml) | 分组、搜索、冲突检测、窗口及可选全局快捷键、录制和视频控制 | F8 固定停止，不支持鼠标侧键 |
| 日志 | 窗口日志、置顶遮罩、查看执行记录、导出文本 | 最近 50 次，每次至多 100 行 |
| 录制 | 按钮定位、图像等待、手动预览、执行所选 | 不能编排任意键鼠宏 |
| 咖啡店 | 局数、活力、费用、锤子和结算 | 保留原 3-10 路线 |

## 任务编排与计划

参考 [BetterGI 任务计划页面](https://github.com/babalae/better-genshin-impact/blob/1ce92977a9e24457c2b7b88c58b614f08b7f5d13/BetterGenshinImpact/View/Pages/PuloniaTaskPlanPage.xaml)。

| 操作 | 当前实现 | 限制 |
| --- | --- | --- |
| 任务编排 | 添加录制和配置、启停、复制、拖动、移动、删除、撤销、从此执行 | 多套计划、嵌套分组、引用、跨组拖动。内置配置放最后 |
| 共享设置 | 计划、引用、分组和单项可设执行日、预留像素及等待秒数。跨组移动会提示上级条件变化 | 录制仅检查日期。预览可选今天及未来六天 |
| 计划触发 | 本地时间、每周或指定日期、每日配置或整份计划、启停、七天预览 | 仅限助手打开且游戏在前台，不启动登录 |
| 冲突 | 持久化分钟占用、跨重启防重、忙碌和失焦时跳过 | 默认跳过，可选同日限时补跑，不唤醒系统 |
| 导入导出 | 校验 JSON 结构、参数范围、同名另存、导入前预览 | 单份每日配置 |
| 执行记录 | 耗时、状态、关键字、当天过滤 | 只保留最近 50 次 |

## 一条龙实机验证清单

本次没有向游戏发送输入。已有界面素材来自玩家手动操作。识别测试与真实完成任务分开记录。

| 阶段 | 当前支持 | 下一项可验证行为 |
| --- | --- | --- |
| 大世界 | 检测 F1 等界面标志 | 在不同光照和分辨率核对指南是否实际打开 |
| 每日活跃度 | 识别 100 分和五个已领取标志 | 新增默认关闭的满分领奖尝试。需补充未领实机样本并核验各档反馈 |
| 材料入口 | 分类和硬币记定位、余额核对 | 覆盖余额跳变、入口不在首屏 |
| 地图 | 核对魔术舞台、40 点费用与来源 | 实测加载和传送落点偏差 |
| 幕布 | 识别传送落点和 F 提示 | 可选短按 W，需实测移动后模板缩放和遮挡 |
| 选关 | 合订本切换至硬币记 VI | 万花筒和其他难度尚未验证，不自动切换 |
| 进入 | 消耗和余额、预留阈值、低余额弹窗 | 需要余额充足时的实机过渡 |
| 战斗 | 识别 0/4、战斗、成功 | 每日配置支持 1–16 步自定义按键循环和技能间隔，需实机验证接敌、技能和失败处理 |
| 奖励点 | 奖励方向、领取纪念品提示 | 可选居中靠近及 F 交互，偏离需手动调整 |
| 领取 | 默认手动，可选普通、双倍、优先双倍，核对预留与三帧按钮状态，每局最多一次 | 已测试合成画面，缺少真实可领取和成功后样本，未核验到账 |
| 连续挑战 | 按初始余额规划 1–9 局，左右按钮轮廓、OCR 与连续帧校验，再战后复核起点 | 合成画面回放，未核实实机结算页按钮文字与样式 |
| 退出 | 默认手动，可选结算后尝试退出，核对确认页和返回大世界 | 直接从确认页启动只观察，不自动点击 |

## 公开参考与测试边界

对照 [BetterGI 秘境奖励设置](https://github.com/babalae/better-genshin-impact/blob/1ce92977a9e24457c2b7b88c58b614f08b7f5d13/BetterGenshinImpact/View/Pages/SoloTaskSettings/AutoDomainSettingsView.xaml) 和 [ok-nte 的异象界域任务](https://github.com/BnanZ0/ok-nte/blob/main/src/tasks/onetime/AnomalyTask.py) 核对策略与左右按钮顺序。[1080p 领奖识别问题](https://github.com/BnanZ0/ok-nte/issues/438)提示模板匹配分数不能证明实机领取成功。测试使用本项目的灰度模板和合成费用颜色，未打包第三方素材。自动消费只接受不超过 360 的有效余额和上限，若游戏变更则停止。

按键参考 [NTE 操作说明](https://thegameswiki.com/nte/wiki/controls-and-keybinds)，实机自定义键位需要自行核对。

参考 [ok-nte 的活跃度方法](https://github.com/BnanZ0/ok-nte/blob/main/src/tasks/daily/DailyClaimTask.py) 对亮色奖励区域的判断思路，核对[已领取标志](https://github.com/BnanZ0/ok-nte/blob/main/assets/templates/f1_activity_claimed_2560x1440_885_297.png)。本项目仍使用已有的本地模板。亮色候选以合成画面测试，未将公开项目的图像打入安装包，也没有根据其他语言或分辨率的画面推断硬币记连续领取按钮。

## 后续功能拆分

1. 任务计划已具备嵌套、组重复、跨组拖动、循环引用检查。已补齐跨计划复制子树、批量启用、按计划撤销与重做、引用定位和离线执行预览。已支持共享设置、按星期执行和未来七天预览。条件跳转仍未实现，路线冷却已支持内置任务和录制。
2. [BetterGI 调度器](https://github.com/babalae/better-genshin-impact/blob/1ce92977a9e24457c2b7b88c58b614f08b7f5d13/BetterGenshinImpact/View/Pages/ScriptControlPage.xaml)侧重脚本编排。本助手另外提供定时、跳过单次、冲突预览与可选补跑。尚无跨实例任务队列。
3. 游戏相关的自动战斗、移动和结算仍按上表验证。插件、地图追踪暂未提供入口。

## 验证命令

```powershell
python -m unittest discover -s tests
python tests/check_dashboard.py
python tests/check_window.py
python tests/test_overlay.py
python src/main.py --check
```
