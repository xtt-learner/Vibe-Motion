# PaperVideoStudio

Blender 4.4 CG 管线已接入 Stage 7：自动识别 `build_scene(config)`，依次调度 `still` / `draft` / `cg_final`，支持 PNG 断点续渲并自动发布下游镜头素材；仍保留独立的 `blender-render` / `blender-probe` 入口。参见 [CG 使用说明](docs/blender-cg.md)；旧 Episode 的 stage/shot 命令保持原行为。

**Autonomous AI Research Paper Video Production Studio** — 面向大众的计算机科学论文可视化讲解视频自动化生产系统。

本工作空间以 **Google Antigravity** 作为总调度器（Master Orchestrator），采用 **Agent-first** 架构（Rules + Agent Skills + Custom Subagents + 确定性渲染引擎），严禁使用 AI 文生视频充当主体画面，联合 **Manim + Blender + Remotion + FFmpeg** 实现从论文检索到最终 `1920×1080 @ 30fps` **英文旁白配音 + 上英下中双语字幕** 成片的全流程自动化交付。

---

## 1. 最简启动指令（下一期视频生产）

在 Antigravity 对话框中直接输入自然语言指令（或输入 `/produce-paper-video` 触发主技能）：

```text
请制作一期讲解论文《NeRF: Representing Scenes as Neural Radiance Fields for View Synthesis》(https://arxiv.org/abs/2003.08934) 的可视化讲解视频。
```

也可以附加时长或侧重点要求：

```text
/produce-paper-video 讲解论文 Attention Is All You Need (arXiv:1706.03762)，重点可视化自注意力矩阵 Q/K/V 的几何投影过程，时长 6 分钟。
```

---

## 2. 系统架构

### Agent 团队（`.agents/agents/`）
| Agent ID | 角色 | 核心职责 |
| :--- | :--- | :--- |
| `producer-agent` | 总导演 (Producer) | 解析用户需求、管理 14 阶段依赖门禁、维护 `state.json` 与预算安全锁 |
| `paper-researcher` | 论文研究专家 | 检索原论文与官方代码，提取背景/挑战/公式/实验并生成可溯源 `claims_ledger.yaml` |
| `script-storyboard-writer` | 科学编剧与分镜师 | 撰写面向大众的中文旁白（`narration.md`）与统一镜头表（`storyboard.yaml`） |
| `animation-director` | 动画技术导演 | 编写并渲染 Manim 数学二维动画与 Blender 三维场景/高斯椭球动画 |
| `audio-video-editor` | 声音与后期合成师 | 通过 Provider Adapter 生成配音/配乐/音效，执行 Remotion 时间轴合成与 FFmpeg 混音母带导出 |
| `independent-reviewer` | 独立科学审查与质检官 | 独立审查科学准确性、抽帧画面、字幕同步、响度峰值并出具 `quality_report.md` |

### Agent Skills（`.agents/skills/`）
1. `produce-paper-video` — 总入口调度技能（Stages 1–14 全流程）
2. `paper-research` — 论文检索与事实核查（Stages 1–2）
3. `science-script` — 中文科普叙事与旁白创作（Stage 3）
4. `storyboard-design` — 镜头设计与视觉资产规划（Stages 4–5）
5. `manim-animation` — Manim 数学与二维几何动画（Stage 6）
6. `blender-animation` — Blender 三维空间与高斯椭球动画（Stage 7）
7. `audio-production` — 可替换 TTS / BGM / SFX 生产与帧级时间轴对齐（Stages 8–9）
8. `remotion-editing` — Remotion 包装合成与 FFmpeg 混音导出（Stages 10–11）
9. `video-quality-review` — 自动化指标检测、抽帧审查与闭环修复（Stages 12–13）

---

## 3. 环境与依赖管理

- **Python 独立虚拟环境**：`.venv/`（Python 3.11 + Manim Community + Pydantic + SciPy + Edge-TTS + PyWin32）
- **Node.js 独立合成工程**：`remotion/`（Remotion 4 + React 18 + TypeScript）
- **三维与母带工具**：Blender 4.4 (`STUDIO_BLENDER_BIN`)、FFmpeg/FFprobe (`STUDIO_FFMPEG_BIN`)、TeX Live 2025 (`STUDIO_TEXLIVE_BIN_DIR`)

### 常用 CLI 命令

```powershell
# 1. 检查全部工具链与环境状态
.\.venv\Scripts\python.exe -m studio.cli env-check

# 2. 初始化新一期独立目录
.\.venv\Scripts\python.exe -m studio.cli init-episode --id 002_nerf --title "NeRF" --paper "https://arxiv.org/abs/2003.08934"

# 3. 按阶段运行或断点续跑（已完成且未改动的镜头自动跳过）
.\.venv\Scripts\python.exe -m studio.cli run-stage 001_3dgs --stage 6

# 4. 单独重渲染指定镜头
.\.venv\Scripts\python.exe -m studio.cli render-shot 001_3dgs --shot s02

# 5. 执行成片技术质检与关键帧抽样
.\.venv\Scripts\python.exe -m studio.cli qa-check 001_3dgs
```

---

## 4. 音频 Provider 与密钥安全

复制 `.env.example` 为 `.env` 即可切换音频后端（`.env` 已被 `.gitignore` 严格排除）：
- **默认零成本安全模式**（`ALLOW_PAID_APIS=false`）：
  - `TTS_PROVIDER=windows_sapi`（本地离线英文语音 `Microsoft Zira Desktop`）或 `edge_tts`（免费神经网络英文语音 `en-US-AndrewMultilingualNeural`）
  - `MUSIC_PROVIDER=local_library`（工作室 CC0 原创环境配乐库 `assets/music_library/`）或 `procedural_ambient`
  - `SFX_PROVIDER=local_library`（工作室 CC0 几何转场音效库 `assets/sfx_library/`）
- **正式商业 API 适配**：内置 `openai`、`elevenlabs`、`azure` 官方接口，受 `BudgetGuard` 保护，未设置 `ALLOW_PAID_APIS=true` 前绝不产生任何付费请求。
