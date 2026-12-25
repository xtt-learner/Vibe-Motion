# Two IFC 本地静帧检查

从仓库根目录运行，使用 Blender 4.4 自带 Python。以下命令只出静帧和计时报告，不启动整段动画，不覆盖预览和交接文件。

```powershell
blender --background --factory-startup --python-exit-code 1 --python episodes/008_hk_fpv_run/tools/render_ifc_material_review.py -- --profile compare --frames 330
```

省略 `--` 及后面的参数会依次渲染 330、310、256、343 帧，使用 balanced。第 330 帧上限 128 采样，其余上限 64。全部使用 1920×1080、2K 贴图上限、原镜头快门、AgX 和 OIDN 色彩/反照率/法线输入。

| --profile | 采样 | OIDN | 总反弹 / 漫反射 / 光泽 |
| --- | --- | --- | --- |
| baseline | 固定 | CPU | 8 / 4 / 4 |
| balanced | 自适应，阈值 0.02 | 显存充足时请求 GPU | 8 / 4 / 4 |
| fast | 自适应，阈值 0.02 | 显存充足时请求 GPU | 4 / 2 / 2 |

`compare` 默认只比较第 330 帧。每个机位先做一次不保存的单采样预热，再在同一场景下按表中顺序渲染。目录 `blender/renders/ifc_material_review/<时间>/` 下按档保存 PNG，`timings.json` 分列场景准备、预热、帧耗时和回退记录。帧耗时包含降噪、合成、写盘和可能的重试。比较前请检查实际追踪设备、重试和画质。GPU 降噪字段记录的是请求值。fast 可能改变玻璃倒影和楼谷阴影。

单卡笔记本上按 nvidia-smi 返回的空闲显存选择设备。低于 3950 MiB 时使用 CPU，达到 5100 MiB 时允许 OptiX 搭配 GPU 降噪。查询失败时按项目默认顺序探测设备，并保留 CPU 降噪。GPU 降噪失败会优先保留 GPU 追踪，显存仍不足再回退到 CPU。

## 输入和缓存

- 当前分支提交渲染源码。完整城市场景依赖本地项目数据。将原项目的 `camera_pre_kowloon.json`、`cwb_camera_locked.json`、`spiral_motion.npz` 和 `harbour_land_mask.png` 保留在本期 `blender/`。共享素材位于 `assets/3d/hongkong/`，也可用 `VIBE_ASSETS_DIR` 指向 assets 目录。需要 manifest.json、清单列出的模型、official/full_detail、official/corridor_index.json、osm_hk_corridor.json 与已生成的 textures_sharp。
- `--cache auto` 默认在本期 `blender/renders/ifc_cache/city.blend` 保留一个已通过检查的本地快照。写入前要求可用磁盘至少 5 GiB。只使用自己生成的缓存。切勿并行运行多个相同检查任务。
- 命中时从快照载入相机和城市，重新运行 `ifc_curtain.make_palette()` 并按材质角色替换。调光和改色放在该函数内。楼层分布、几何、镜头、其他场景代码或 Blender 构建变化会触发重建。小文件采用内容哈希，大模型与锐化图依据路径、大小和修改时间判定。保留原时间戳和大小替换资产时使用 `--cache refresh`。用 `--cache off` 禁止读取和写入。
- 此入口与 Stage 7 及原 draft / cg_final 独立。无需城市数据即可运行下面的测试。

```powershell
python -m unittest discover -s tests -p test_ifc_review.py
blender --background --factory-startup --python-exit-code 1 --python episodes/008_hk_fpv_run/tools/smoke_ifc_review.py
```
