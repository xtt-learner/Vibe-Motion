---
name: produce-ue5-story
description: 制作 engine 为 ue5_story 的剧情短片。用于多角色配音定时、UE5 三维场景与白边纸片人、Sequencer 排镜及无声母版交接。论文和 Blender CG 继续使用原管线。
---

# UE5 剧情片工作规范

## 1. 资产与 Git 边界

- 在仓库外建立独立 UE5 工程。优先读 `UE5_PROJECT_DIR`，否则用本期 `episode_config.yaml` 的 `ue5_project_dir`。解析真实路径，确认打开的是该工程并且位于 Vibe-Motion 仓库之外。
- 禁止把 `.uproject`、`.uasset`、`.umap`、Fab / Megascans 模型、`Saved/`、`Intermediate/`、`DerivedDataCache/` 放进仓库。
- 仓库只保留本期轻量配置、分镜、音频和混音配置、时间表、`episodes/<id>/ue5/` 编辑器脚本及 `assets/2d/<episode>/` 清单与透明 PNG。音频生成物和渲染缓存只在本期本地落盘，不提交。禁止覆盖其他分期。

## 2. RTX 4060 Laptop · 8 GB

- 关闭 Hardware Ray Tracing，启用 Software Lumen 和 Mesh Distance Fields。在项目设置生效后，渲染前执行以下控制台命令。

```text
r.Lumen.HardwareRayTracing 0
r.Streaming.PoolSize 3500
r.Lumen.Reflections.Allow 1
```

- 3500 MB 是贴图流送池预算。另看 `stat streaming` 和 `stat RHI`，先测最重镜头，显存紧张时降低贴图分辨率和采样。禁止无保护地全开 4K 高倍超采样。
- Movie Render Queue (MRQ) 按 1920×1080、30 fps 输出无声母版或可恢复的 PNG 序列到 `episodes/<id>/renders/`。帧数、帧率、范围以锁定表为准。

## 3. 三维实景与白边纸片人

- 每个独立切片为 1024×1024 透明 PNG，脚底居中，Pivot 为 Bottom Center (0.5, 0)，实心白色外描边 4–6 px。派生表情在清单中标出复用源和材质参数。
- 角色材质必须为 Masked + Two Sided + Default Lit，纹理 Alpha 接 Opacity Mask。禁用 Unlit。承载平面开启 Cast Shadows，在彩色 Lumen 光源和地面上检查受光、接触和投影。
- 以脚底为锚，按台词节奏高频挤压拉伸（Squash & Stretch），辅以 Z 轴微摇摆。表情轨使用阶梯键，0 帧硬切，保持脚底和轮廓稳定。

## 4. 先声后画与后期交接

1. 在本期 `storyboard.yaml` 逐场写 `dialogues`、`speaker`、`sprite_cue`、`light_preset` 和 `sfx_cue`。无对白用空列表。通过 Studio 的 Provider Adapter 调用免费或已授权的音源，记录真实音色与降级。
2. 分镜确认后依次运行 `python -m studio.cli run-stage <id> --stage 8` 和 `--stage 9`。以实测 WAV 定时，每场取 `ceil(30 × max(分镜秒数, 人声秒数 + 0.8))`。核对 `audio/timeline.json` 和 `ue5/ue5_shot_timing_sheet.md`，统一从帧 0 开始，结束帧不含。
3. 锁定后再进 Sequencer 按表摆镜头。如台词或音色变化，重跑 8–9 并更新标记。UE5 只交付无声画面。没有核验过的母版时停在 Stage 9。
4. 将匹配全片帧数的无声 H.264 / yuv420p 母版放在 `renders/visual_master.mp4`。交接后复用 Studio Stage 11 的混音、BGM Ducking、−16 LUFS 响度标准化和 AAC 编码，再单独运行 `python -m studio.cli qa-check <id>`，检查峰值不超过 −1.0 dBTP。
