# PaperVideoStudio 环境配置报告 (Environment Report)

- **检测时间**：`2026-11-28`
- **工作空间根目录**：`E:\vibe-motion`
- **操作系统**：Windows (`win32 / amd64`)
- **总调度平台**：Google Antigravity (`ANTIGRAVITY_LS_VERSION = hub-2.36.0`)

---

## 一、核心工具链版本与验证状态

| 组件模块 | 可执行路径 / 环境位置 | 实测版本 | 独立运行验证 | 备注 |
| :--- | :--- | :--- | :---: | :--- |
| **Python 虚拟环境** | `E:\vibe-motion\.venv\Scripts\python.exe` | `Python 3.11.2` | **PASS** | 独立虚拟环境，未覆盖或污染系统已有 Python |
| **Manim 数学动画引擎** | `E:\vibe-motion\.venv` (`python -m manim`) | `Manim Community v0.22.1` | **PASS** | 含 `manimpango 0.7.1`, `pycairo 1.29.2`, `moderngl 5.13.0` |
| **LaTeX 数学排版** | `E:\texlive\2025\bin\windows\pdflatex.exe` | `pdfTeX 3.141592653 (TeX Live 2025)` | **PASS** | 配合 `dvisvgm 3.4.3` 渲染矢量数学公式 |
| **Blender 三维引擎** | `E:\Blender\blender.exe` | `Blender 4.4.0` (`05377985c527`) | **PASS** | 无头模式 `-b --factory-startup`，`BLENDER_EEVEE_NEXT` |
| **Node.js 运行时** | `C:\Users\xtt\AppData\Local\Programs\nodejs-portable\node-v24.16.0-win-x64\node.exe` | `v24.16.0` (`npm 12.0.2`) | **PASS** | 独立服务于 `remotion/` 合成子工程 |
| **Remotion 视频合成** | `E:\vibe-motion\remotion` | `@remotion/cli 4.0.276` + `@remotion/renderer 4.0.276` | **PASS** | 绑定本地 `chrome.exe` 免额外远程下载 |
| **FFmpeg 母带导出** | `F:\anaconda\Library\bin\ffmpeg.exe` | `ffmpeg 4.3.1` (`libx264`, `aac`, `ebur128`) | **PASS** | 支持动态压限 ducking、`-16 LUFS` 响度标准化 |
| **FFprobe 媒体诊断** | `F:\anaconda\Library\bin\ffprobe.exe` | `ffprobe 4.3.1` | **PASS** | 用于自动质检流编码、帧率、分辨率与时长 |

完整的精确包版本锁定清单保存在：
- Python 锁定文件：[requirements.lock.txt](file:///e:/vibe-motion/requirements.lock.txt)
- Node/Remotion 锁定文件：[package-lock.json](file:///e:/vibe-motion/remotion/package-lock.json)
- 自动化探针快照：[environment_status.json](file:///e:/vibe-motion/environment_status.json)

---

## 二、音频 Provider 与密钥预算安全状态

配置文件：[`.env.example`](file:///e:/vibe-motion/.env.example) / 本地 [`.env`](file:///e:/vibe-motion/.env)（已加入 [`.gitignore`](file:///e:/vibe-motion/.gitignore) 防止泄露）：

1. **预算安全门禁 (`BudgetGuard`)**：
   - `ALLOW_PAID_APIS=false`（默认关闭一切收费调用）
   - `MAX_EPISODE_BUDGET_USD=0.00`
2. **当前激活的零成本本地/授权 Provider**：
   - **英文旁白 (`TTS_PROVIDER`)**：`windows_sapi`（Windows 本地离线英文语音 `Microsoft Zira Desktop - English (United States)`，零外部请求、零费用；同时内置免费神经网络语音 `edge_tts` 以及受预算锁保护的 `openai`、`elevenlabs`、`azure` 官方接口适配器）。
   - **背景音乐 (`MUSIC_PROVIDER`)**：`local_library`（工作室原生合成并置于 `assets/music_library/cosmos_lydian_theme.wav` 的 CC0 原创环境配乐，同时支持 `procedural_ambient` 与用户自定义音频 `custom_file`）。
   - **转场音效 (`SFX_PROVIDER`)**：`local_library`（`assets/sfx_library/` 下的 CC0 原创几何与章节音效 `whoosh_soft`、`pop_spawn`、`chime_focus`、`pulse_complete`）。

---

## 三、Windows 沙箱运行说明

在 Antigravity Windows 终端沙箱（AppContainer）下：
- **沙箱内直接运行**：Python 流水线调度、Manim 渲染、LaTeX 公式编译、音频混音、FFmpeg 母带导出与 FFprobe 质检。
- **需在沙箱外执行 (`BypassSandbox: true`)**：Blender 4.4（需初始化系统 GPU/OpenGL 驱动）、Windows SAPI COM 语音合成（需读取系统注册表语音库）与 Remotion Headless Chrome（需启动本地浏览器渲染进程）。
