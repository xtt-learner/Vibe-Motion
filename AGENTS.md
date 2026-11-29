# PaperVideoStudio — Channel & Workspace Rules

PaperVideoStudio 是一个面向大众的 **计算机科学论文可视化讲解视频自动化生产工作室**。Antigravity 作为总调度器（Master Orchestrator），通过 Rules、Agent Skills 与 Custom Subagents 驱动从论文研究到成片交付的全流程。

## 1. 频道永久规范（Channel Identity & Specifications）

- **频道定位**：计算机科学前沿与经典论文的可视化深度拆解。
- **目标观众**：没有相关专业基础、但具备好奇心的普通观众。严禁堆砌未解释的学术黑话，必须通过直觉类比与空间几何让外行看懂核心思想。
- **默认语言与双语规范**：
  - **配音旁白（Voiceover）**：默认使用自然、清晰、面向大众的 **英文（English, `en-US`）**。
  - **双语字幕（Bilingual Subtitles）**：底部居中双行字幕——**上行为英文原文字幕（与英文配音严格同步），下行为对应的简体中文翻译**。章节角标、片头与片尾支持英文主标题配中文副标题。
- **默认时长**：正式节目 **5–8 分钟**（300–480 秒）；系统验证或专项测试短片可按用户指定时长（如 20–30 秒）执行。
- **视频技术参数**：
  - 分辨率：**1920×1080**（Full HD）
  - 画面比例：**16:9**
  - 帧率：**30 FPS**（恒定帧率 CFR）
  - 视频编码：H.264（`libx264`, `yuv420p`, `CRF 18`），音频编码 AAC（`192 kbps`, `48000 Hz` 立体声）
- **视觉语言与美学**：
  - 受 **3Blue1Brown** 启发的数学与科学可视化精神，但采用 **PaperVideoStudio 独立视觉识别系统**：
    - 深邃宇宙蓝黑底色（`#0B0F19` / `#111827`），绝不使用刺眼纯白背景。
    - 核心语义色板：主理青（`#38BDF8`）、高斯琥珀金（`#F59E0B`）、空间紫罗兰（`#A78BFA`）、验证翠绿（`#34D399`）、警示珊瑚红（`#FB7185`）、柔和网格灰（`#1E293B`）。
    - 动态几何图形、平滑演化的数学公式、清晰的三维空间结构与克制的 UI 标注。
  - 每一期必须使用统一的 **片头（Intro Sting）**、**章节角标**、**底部居中双层衬底字幕**、**片尾（Outro Card 含论文引用信息）** 与 **音频响度规范（目标 -16 LUFS，峰值 <= -1.0 dBTP）**。

## 2. 科学严谨性与画面红线（Scientific Rigor & Visual Red Lines）

- **禁止 AI 文生视频充当主体画面**：严禁默认调用 Sora、Runway、Kling、Pika 等 AI 文生视频模型生成主体讲解动画。所有主体视觉必须由 **Manim**（数学/公式/2D 几何）、**Blender**（3D 结构/点云/椭球/相机运动）、**Remotion**（时间轴/排版/UI/字幕合成）与 **FFmpeg**（母带混音与编码）确定性渲染生成。
- **可追溯原则**：脚本中的每一个核心技术论断、实验指标和历史背景都必须在 `research_report.md` 中追溯到原始论文页码/章节/公式或官方代码仓库。
- **零臆造原则**：绝不允许编造论文未提出的技术机制或夸大实验结论。无法确认的信息必须在 `research_report.md` 中显式标记为 `[UNVERIFIED]`，并禁止写入正式旁白。
- **公式视觉化原则**：任何多变量数学公式进入画面时，必须拆解为几何意义、颜色编码变量或空间变换动画，动画必须服务于知识理解，杜绝无意义的炫技特效。

## 3. Agent 协作与 14 阶段流水线纪律（Architecture & Pipeline）

- **核心架构**：仅使用当前 Antigravity 原生支持的 **Rules**（`AGENTS.md` + `.agents/rules/`）、**Agent Skills**（`.agents/skills/*/SKILL.md`）与 **Custom Subagents**（`.agents/agents/*.md` + `invoke_subagent`）。不使用已弃用的旧版 `.agents/workflows/`。
- **总入口技能**：收到论文标题、链接或创意后，优先激活 `produce-paper-video` 技能，由 Producer 逻辑严格按 14 个阶段推进：
  `Stage 1: Paper Research` → `Stage 2: Scientific Fact Checking` → `Stage 3: Story & Script Generation` → `Stage 4: Storyboard Design` → `Stage 5: Visual Asset Planning` → `Stage 6: Manim Animation` → `Stage 7: Blender Animation` → `Stage 8: Voice Generation` → `Stage 9: Background Music & SFX` → `Stage 10: Remotion Editing` → `Stage 11: FFmpeg Rendering` → `Stage 12: Independent Quality Review` → `Stage 13: Automatic Fix & Re-render` → `Stage 14: Final Delivery`。
- **并发与顺序边界**：无依赖的文献检索与多维度独立审查可通过 Subagents 并行执行；具有上游产物依赖的阶段（如未通过 Fact Check 不得定稿脚本、未拿到真实配音时长不得锁死最终合成时间轴）必须严格顺序执行。
- **Episode 隔离**：每期节目严格存放在 `episodes/<NNN_slug>/` 独立目录下，严禁跨期覆盖或污染素材。支持断点续跑（`state.json`）与单镜头精准重渲染（`python -m studio.cli render-shot <episode_id> --shot <shot_id>`），已完成且哈希未变的镜头不得无故重复渲染。

## 4. 权限、密钥与预算护栏（Safety & Budget Gates）

- 所有外部服务（TTS、Music、SFX）必须通过 `studio/audio/` 下的 **Provider Adapter** 调用，密钥仅存于本地 `.env`（绝不提交 Git）。
- **必须暂停并征求用户确认的四种情况**：
  1. 需要购买付费服务或触发未经批准的付费 API 费用（默认 `ALLOW_PAID_APIS=false`）。
  2. 需要用户登录或授权外部账号。
  3. 论文原始资料存在无法自行消解的关键科学矛盾。
  4. 需要将视频发布或上传到外部平台。
- 若未配置付费外部服务，允许使用明确标注来源的本地免费/离线/授权测试素材，但必须在 `production_log.md` 与 `quality_report.md` 中诚实标注，严禁伪称已调用真实付费外部 API。

## 5. Blender 4.4 CG 管线（所有 Blender 任务必读）

- **发现与路由**：开始任何 Blender 建模、运镜或渲染工作前，必须阅读 [Blender CG 管线规则](.agents/rules/blender-cg-pipeline.md) 和 [使用说明](docs/blender-cg.md)。新建电影级 CG、宏大场景、程序化环境时，使用 [produce-blender-cg 技能](.agents/skills/produce-blender-cg/SKILL.md)，优先复用 `studio/blender_cg/`。
- **新场景标准**：新 CG 脚本导出 `build_scene(config)`，由 Stage 7 自动识别并调度，`python -m studio.cli blender-render` 仍可用于独立调试。遵循“模块化 Kitbash → Geometry Nodes 实例化 → 程序化 PBR → 体积光与 AgX → still 检查光影 → draft 检查运镜 → cg_final 序列帧成片”的顺序；基础设施验证采用最小场景，不自动扩展为复杂场景设计。
- **硬件与成片**：Cycles 按 `OPTIX > CUDA > HIP > METAL > CPU` 探测并记录实际设备；使用 OIDN 与 AgX。CG 成片保留可恢复的 PNG 序列，经验证后封装为无声 H.264/yuv420p、CRF 16 镜头素材；正式节目仍遵守第 1 节的 1080p/30fps、音频与包装规范。4K/24fps 仅在用户指定时使用并显式适配。
- **兼容与隔离**：已有自渲染脚本继续走兼容路径，原命令、参数与缓存保持原行为；不得自动迁移、覆盖或重渲 `001_3dgs`、`002_sushi_biography` 等既有 Episode。Stage 7 静态识别顶层 `build_scene(config)`，也支持 `blender_mode: cg|legacy` 显式指定。新 CG 默认依次执行三档预设；可用 `run-stage <id> --stage 7 --preset still|draft|cg_final|all` 或镜头 `blender_cg` 配方选择。最终镜头自动适配并发布至 `blender/renders/<shot_id>.mp4`，供现有下游合成读取。
- **断点与依赖**：输出、日志和状态保留在当前 Episode；复用哈希未变的有效帧。外部本地资产与场景辅助脚本用 `--dependency` 声明，禁止混用不同哈希目录或并发运行同一渲染任务。创作期用单档入口先完成构图与运镜检查，再启动完整高采样成片渲染；自动三档调度的技术检查不代表美术审阅已通过。still/draft 只记为 `preview_ready`，不得推进至正式合成；只有全部最终镜头经验证才完成 Stage 7。
