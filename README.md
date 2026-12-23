<div align="center">
<img src="docs/icon.png" width="76" alt="咖啡杯图标">

# 异环助手 · NTE Assistant

Windows 10 / 11 x64　·　咖啡店「店长特供」3-10　·　简体中文

**[⬇ 下载 ZIP 安装包](https://github.com/wjYe3908/NTE-Assistant/releases/download/v1.1.0/Coffee-Setup-1.1.0.zip)**　 · 　[直接下载 EXE](https://github.com/wjYe3908/NTE-Assistant/releases/download/v1.1.0/Coffee-Setup-1.1.0.exe)　 · 　[源码 ZIP](https://github.com/wjYe3908/NTE-Assistant/archive/refs/tags/v1.1.0.zip)

[版本说明与文件校验](https://github.com/wjYe3908/NTE-Assistant/releases/tag/v1.1.0)　 · 　[使用说明](#快速上手)　 · 　[反馈问题](https://github.com/wjYe3908/NTE-Assistant/issues)

</div>

ZIP 内含 `Coffee-Setup-1.1.0.exe`，解压后双击安装。已下载 EXE 的用户无需再下 ZIP。两种安装包均约 52 MiB，无需安装 Python。

> [!IMPORTANT]
> 本项目为非官方工具。自动运行会向游戏发送键鼠输入，领取奖励时会消耗活力。请先确认游戏规则允许使用自动化工具，并在首次运行时看护一局。按 **F8** 或切出游戏即可停止，已发出的操作无法撤回。

## 快速上手

1. 安装后从桌面或开始菜单打开「异环助手」。使用简体中文、16:9 窗口或无边框模式，建议 1920×1080 或 2560×1440。
2. 手动进入「店长特供」，选择 **3-10 钢！琴！家！**，确认营业界面有左侧锤子。助手不会寻路、选关或更换店员。
3. 点击 **识别预览 15 秒**。确认左下角日志显示的关卡和活力与游戏一致。预览不会发送键鼠输入。
4. 设置最多局数、保留活力和单局上限，点击 **自动运行**。游戏需保持前台，运行时请勿移动窗口或操作鼠标。

<p align="center"><img src="docs/gui.png" width="560" alt="助手主界面，包含局数、活力设置、预览和运行日志"></p>

### 从哪里启动

| 启动画面 | 助手会执行的操作 |
| --- | --- |
| 柜台已高亮「店长特供」 | 按 F 进入，游戏需默认选中 3-10 |
| 3-10 关卡页 | 读取余额、开始营业、按订单点锤子、核对费用并领取、复查余额 |
| 已在营业中 | 只接管本局锤子，结算时停止，不领取、不开新局 |

默认最多 **1 局**，保留 **0 点**，单局上限 **48 点**。例如开局有 622 点，结算费用为 48 点，保留 574 点时可以领取，保留 575 点时会停在结算页。费用在结算时读取，可能打完才发现超限。当前仅识别上限为 700 的活力显示。

## 常见问题

**看不到日志或识别结果一直是未知？**  
改用窗口或无边框模式，保持游戏无遮挡。日志显示在游戏所在屏幕的左下角，鼠标可穿透。若数字与游戏不符，请停止自动运行。

**为什么会请求管理员权限？**  
助手默认以普通权限打开。当游戏以管理员权限运行时，自动操作可能需要同等权限。确认 Windows 提示后，重新点击自动运行。安装程序和助手未签名，若系统策略阻止运行，请联系管理员。

**如何卸载？**  
到 Windows「设置 → 应用 → 已安装的应用」中找到「异环助手」并卸载。

## 开发和测试

使用带 Tk 的 Windows Python 3.13。克隆仓库后在根目录执行以下命令。

```powershell
python -m pip install -r requirements.txt
python src/main.py --check
python src/main.py
```

- `src/coffee.py` 负责识别和营业流程，`src/runtime.py` 负责前台截图、输入与停止控制。任务注册表位于 `src/main.py`。
- `python tests/test_overlay.py` 检查日志位置、置顶、穿透和焦点。`tests/replay.py` 依赖特定本地测试录屏及其余额、时间断言，公开仓库不含该录屏。
- 构建安装包需另行安装 PyInstaller 和 NSIS 3，将 `makensis.exe` 加入 PATH，再运行 `packaging/build.ps1`。生成的安装程序位于 `release/`。

## 许可

原创代码采用 [MIT 许可证](LICENSE)。游戏名称、界面截图及识别模板中的游戏素材归各自权利人所有。第三方库与模型遵循各自的许可条款。

