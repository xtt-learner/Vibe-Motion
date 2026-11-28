# Narration Script: 3D Gaussian Splatting (Bilingual EN Voiceover + EN/ZH Subtitles)

- **Episode ID**: `001_3dgs`
- **Paper**: *3D Gaussian Splatting for Real-Time Radiance Field Rendering* (Kerbl et al., SIGGRAPH 2023, `arXiv:2308.04079`)
- **Mode**: `short_test` (Target Duration: `20–30s`)
- **Voiceover Language**: English (`en-US`)
- **Subtitles**: Bilingual Stacked (English on top, Simplified Chinese translation underneath)
- **Unverified Claims Included**: `0`

---

## Chapter 1: 3D Coordinate Frame & Single Gaussian

### Segment `s01` — 3D Coordinate System
- **Claims**: `[C02]` (Sec. 3; Sec. 4, Eq. 4)
- **Engine**: `Manim` (`ThreeDScene`)
- **Narration (EN — Spoken & Top Subtitle)**:
> First, we set up a 3D coordinate system in space.
- **Translation (ZH — Bottom Subtitle)**:
> 首先，我们在空间中建立一个三维坐标系。

### Segment `s02` — 3D Gaussian Ellipsoid Appears
- **Claims**: `[C02]` (Sec. 4, Eq. 4)
- **Engine**: `Blender` (`BLENDER_EEVEE_NEXT`)
- **Narration (EN — Spoken & Top Subtitle)**:
> At the origin, a soft glowing 3D Gaussian ellipsoid appears.
- **Translation (ZH — Bottom Subtitle)**:
> 在原点处，浮现出一个柔和发光的三维高斯椭球。

---

## Chapter 2: Differentiable Parameters & 3D Scene Reconstruction

### Segment `s03` — Position, Scale, Rotation & Opacity
- **Claims**: `[C02, C03, C04]` (Sec. 4, Eq. 4 & Eq. 6; Sec. 5.1)
- **Engine**: `Manim` (`ThreeDScene` + $\boldsymbol{\Sigma} = \mathbf{R}\mathbf{S}\mathbf{S}^T\mathbf{R}^T$)
- **Narration (EN — Spoken & Top Subtitle)**:
> We control its position, 3D scale, rotation, and opacity.
- **Translation (ZH — Bottom Subtitle)**:
> 我们可以调节它的位置、三轴尺度、旋转姿态与透明度。

### Segment `s04` — Replicating Multiple Gaussians
- **Claims**: `[C06]` (Sec. 5.2, Adaptive Control of Gaussians)
- **Engine**: `Blender` (`BLENDER_EEVEE_NEXT`)
- **Narration (EN — Spoken & Top Subtitle)**:
> Next, hundreds of shaped Gaussians replicate across space.
- **Translation (ZH — Bottom Subtitle)**:
> 接着，成百上千个不同形态的高斯在空间中复制展开。

### Segment `s05` — Forming a 3D Scene
- **Claims**: `[C06, C07, C08]` (Sec. 5.2; Sec. 6; Sec. 7.2 Table 1)
- **Engine**: `Blender` (`BLENDER_EEVEE_NEXT`)
- **Narration (EN — Spoken & Top Subtitle)**:
> Together, they reconstruct a continuous three-dimensional scene.
- **Translation (ZH — Bottom Subtitle)**:
> 它们共同拼绘出立体而连续的三维场景。
