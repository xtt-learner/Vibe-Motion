# Remotion Timeline & Props Contract

`episodes/<episode_id>/remotion/props.json` supplies the `PaperEpisode` composition in `remotion/src/compositions/PaperEpisode.tsx`:

```json
{
  "episodeId": "001_3dgs",
  "fps": 30,
  "width": 1920,
  "height": 1080,
  "totalFrames": 780,
  "intro": {
    "enabled": true,
    "durationInFrames": 66,
    "badge": "PAPER VIDEO STUDIO · 论文可视化",
    "headline": "3D Gaussian Splatting",
    "subheadline": "实时辐射场渲染的几何密码"
  },
  "shots": [
    {
      "shotId": "s01",
      "chapter": "01 空间基准",
      "videoSrc": "episodes/001_3dgs/s01.mp4",
      "startFrame": 66,
      "durationInFrames": 150,
      "subtitle": "想要在计算机里重建真实三维世界，我们先建立一个三维空间坐标系。",
      "calloutLabel": "三维空间坐标 x ∈ ℝ³"
    }
  ],
  "outro": {
    "enabled": true,
    "durationInFrames": 69,
    "takeaway": "成千上万个可微三维高斯椭球，让实时照片级三维重建成为现实",
    "citation": "Kerbl et al., SIGGRAPH 2023"
  }
}
```
