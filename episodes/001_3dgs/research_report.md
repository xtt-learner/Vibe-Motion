# Research Report: 3D Gaussian Splatting for Real-Time Radiance Field Rendering

## 1. Bibliographic Metadata
- **Title**: *3D Gaussian Splatting for Real-Time Radiance Field Rendering*
- **Authors & Institutions**:
  - **Bernhard Kerbl** (Inria, Université Côte d'Azur)
  - **Georgios Kopanas** (Inria, Université Côte d'Azur)
  - **Thomas Leimkühler** (Max Planck Institute for Informatics)
  - **George Drettakis** (Inria, Université Côte d'Azur)
- **Venue & Year**: *ACM Transactions on Graphics (TOG)*, Vol. 42, No. 4, Article 139 (Proceedings of **ACM SIGGRAPH 2023**), August 2023
- **arXiv / DOI**: `arXiv:2308.04079` (`https://arxiv.org/abs/2308.04079`) | DOI: `10.1145/3592433`
- **Official Project Page**: `https://repo-sam.inria.fr/fungraph/3d-gaussian-splatting/`
- **Official Code Repository**: `https://github.com/graphdeco-inria/gaussian-splatting`

---

## 2. Research Background & Prior Bottlenecks
- **Continuous Neural Radiance Fields (NeRF) & Volumetric Ray-Marching Bottleneck** (*Sec. 1, Introduction; Sec. 2.2, Neural Rendering and Radiance Fields*):
  - Prior state-of-the-art novel-view synthesis methods—most notably **NeRF** (Mildenhall et al., 2020) and **Mip-NeRF360** (Barron et al., 2022)—represent a 3D scene implicitly as a continuous volumetric radiance field parameterized by Multi-Layer Perceptrons (MLPs).
  - Rendering each pixel in NeRF requires **stochastic volumetric ray-marching** (*Sec. 2.2, Eq. 1–2*): casting a camera ray into 3D space and querying the MLP at hundreds of sampled 3D points along the ray (including costly sampling and empty-space queries) to numerically integrate volume density $\sigma$ and directional radiance $\mathbf{c}$.
  - Consequently, achieving top visual quality on unbounded real-world scenes with **Mip-NeRF360** requires roughly **48 hours** of training and renders at only **0.06–0.14 FPS** at 1080p resolution (*Sec. 1; Sec. 7, Table 1*)—three orders of magnitude slower than interactive real-time display.
- **Speed–Quality Trade-off in Accelerated Grid/Hash Representations** (*Sec. 1; Sec. 2.2; Table 1*):
  - Explicit voxel grids (**Plenoxels**, Fridovich-Keil et al., 2022) and multi-resolution hash encodings (**Instant-NGP**, Müller et al., 2022) drastically shorten training to **5–28 minutes**, but still rely on volumetric ray marching. On unbounded 360° scenes at 1080p, Instant-NGP renders at **~9.4–11.7 FPS** and Plenoxels at **~6.8 FPS**, while suffering noticeable drops in reconstruction fidelity (**25.59 dB** and **23.08 dB** PSNR on Mip-NeRF360 vs. **27.69 dB** for Mip-NeRF360; *Table 1*) due to empty-space traversal, grid resolution limits, and aliasing.
  - Traditional point-based rendering (*Sec. 2.1; Sec. 2.2*) is fast on GPUs, but sparse points from Structure-from-Motion (SfM) or Multi-View Stereo (MVS) produce holes, aliasing, or view inconsistency without a continuous, differentiable 3D primitive and adaptive densification scheme.

---

## 3. Core Challenge
- **Fundamental Trade-off Addressed** (*Sec. 1; Sec. 3*):
  - How to achieve **real-time novel-view rendering ($\ge 30$ FPS, reaching $100+$ FPS at $1920\times 1080$ / 1080p resolution)** and **fast optimization (tens of minutes on a single GPU)** on complex, unbounded real-world scenes **without sacrificing the state-of-the-art visual quality of Mip-NeRF360**.
  - Kerbl et al. observe (*Sec. 2.2, Eq. 1–3; Sec. 3*) that NeRF's continuous volume rendering equation and classical point-based $\alpha$-blending share the **exact same image-formation alpha-compositing model**, motivate dropping continuous neural fields altogether, and combine three tightly coupled pillars:
    1. **Unstructured, explicit anisotropic 3D Gaussians** as a flexible, differentiable volumetric primitive that models 3D geometry without empty-space grid overhead (*Sec. 4*).
    2. **Interleaved optimization and adaptive density control** (cloning, splitting, pruning) starting directly from sparse SfM camera-calibration points (*Sec. 5*).
    3. **A visibility-aware, $16\times 16$ tile-based GPU differentiable rasterizer** using fast global radix sorting and front-to-back $\alpha$-blending (*Sec. 6*).

---

## 4. Core Method & Mathematical Formulation

### 4.1 Representation / Data Structure: Explicit 3D Gaussian Primitives (*Sec. 3; Sec. 4*)
Instead of an implicit neural network or dense voxel grid, the scene is represented as an unstructured set of **anisotropic 3D Gaussians** in world space, initialized at the sparse point cloud produced for free during Structure-from-Motion (SfM / COLMAP) camera calibration (*Sec. 3; Sec. 4*). Visually and geometrically, each 3D Gaussian acts like a soft, translucent, colored 3D ellipsoid in space (*pedagogical analogy grounded in Sec. 4, Eq. 4 & Eq. 6*), explicitly parameterized by **59 learnable scalar parameters** (with degree-3 Spherical Harmonics):
1. **3D Center Position (Mean)** $\boldsymbol{\mu} \in \mathbb{R}^3$ (3 floats).
2. **Anisotropic 3D Scale** $\mathbf{s} \in \mathbb{R}^3$ (3 floats, stored in log-space with exponential activation for positivity; *Sec. 5.1*).
3. **3D Orientation (Rotation Quaternion)** $\mathbf{q} \in \mathbb{R}^4$ (4 floats, normalized to a unit quaternion to represent a valid 3D rotation; *Sec. 4; Sec. 5.1*).
4. **Opacity** $\alpha \in [0, 1]$ (1 float, optimized via a sigmoid activation function to stay strictly within $[0, 1)$; *Sec. 4; Sec. 5.1*).
5. **View-Dependent Appearance (Spherical Harmonics, SH)** coefficients (up to SH degree $l=3$, i.e., $(3+1)^2 = 16$ basis coefficients $\times 3$ RGB color channels $= 48$ floats, encoding directional radiance $\mathbf{c}$ without any neural network evaluation; *Sec. 4; Sec. 5.1*).

---

### 4.2 Key Equations & Symbol Table

#### (A) Continuous Volume Rendering vs. Point-Based $\alpha$-Blending (*Sec. 2.2, Eq. 1–3; Sec. 4*)
NeRF accumulates pixel color $C$ along a ray by sampling $N$ intervals (*Sec. 2.2, Eq. 1–2*):
$$C = \sum_{i=1}^{N} T_i \left(1 - \exp(-\sigma_i \delta_i)\right) \mathbf{c}_i, \qquad T_i = \exp\left(-\sum_{j=1}^{i-1} \sigma_j \delta_j\right) \tag{Eq. 1–2}$$

3DGS uses the mathematically equivalent **ordered point-based $\alpha$-blending** formulation over $\mathcal{N}$ depth-sorted 2D-projected Gaussians overlapping a pixel (*Sec. 2.2, Eq. 3; Sec. 4*):
$$C = \sum_{i \in \mathcal{N}} \mathbf{c}_i \alpha_i \prod_{j=1}^{i-1} (1 - \alpha_j) = \sum_{i \in \mathcal{N}} \mathbf{c}_i \alpha_i T_i, \qquad T_i = \prod_{j=1}^{i-1} (1 - \alpha_j) \tag{Eq. 3}$$
Here, effective per-pixel splat opacity $\alpha_i$ is obtained by evaluating the projected 2D Gaussian $G'_{2\text{D}}$ at the pixel coordinate and multiplying by the Gaussian's learned opacity parameter $\alpha \in [0, 1]$ (*Sec. 4*).

#### (B) 3D Gaussian Spatial Definition (*Sec. 4, Eq. 4*)
In world space, each unnormalized 3D Gaussian primitive centered at position (mean) $\boldsymbol{\mu} \in \mathbb{R}^3$ with 3D covariance matrix $\boldsymbol{\Sigma} \in \mathbb{R}^{3\times 3}$ is defined as:
$$G(\mathbf{x}) = \exp\left(-\frac{1}{2}(\mathbf{x} - \boldsymbol{\mu})^T \boldsymbol{\Sigma}^{-1} (\mathbf{x} - \boldsymbol{\mu})\right) \tag{Eq. 4}$$
*(Note: In Sec. 4, Eq. 4 of the paper text, $\mathbf{x}$ is written in mean-centered local coordinates as $G(\mathbf{x}) = e^{-\frac{1}{2}\mathbf{x}^T \boldsymbol{\Sigma}^{-1}\mathbf{x}}$ after noting the Gaussian is centered at point/mean $\boldsymbol{\mu}$; the explicit shifted form $(\mathbf{x}-\boldsymbol{\mu})$ is mathematically identical and clearer for geometric visualization.)*

#### (C) EWA Camera Projection of 3D Covariance to 2D Image Plane (*Sec. 4, Eq. 5*)
To render 3D Gaussians onto a 2D camera image plane, Kerbl et al. adopt the Elliptical Weighted Average (**EWA splatting**) projection of Zwicker et al. (2001). Given world-to-camera viewing transformation matrix $\mathbf{W} \in \mathbb{R}^{3\times 3}$ (rotational part of extrinsic matrix) and the Jacobian $\mathbf{J} \in \mathbb{R}^{3\times 3}$ of the affine approximation of the perspective projective transformation, the camera-space covariance matrix $\boldsymbol{\Sigma}'$ is:
$$\boldsymbol{\Sigma}' = \mathbf{J} \mathbf{W} \boldsymbol{\Sigma} \mathbf{W}^T \mathbf{J}^T \tag{Eq. 5}$$
Dropping the third row and third column of $\boldsymbol{\Sigma}'$ yields the $2\times 2$ screen-space covariance matrix $\boldsymbol{\Sigma}'_{2\text{D}} \in \mathbb{R}^{2\times 2}$ possessing the exact same planar Gaussian structure as planar EWA points (*Sec. 4*).

#### (D) Positive Semi-Definite Covariance Factorization (*Sec. 4, Eq. 6*)
A raw $3\times 3$ covariance matrix $\boldsymbol{\Sigma}$ has physical meaning only if it is **symmetric positive semi-definite (PSD)**, which unrestricted gradient descent easily violates by producing invalid matrices with negative eigenvalues. Kerbl et al. factor $\boldsymbol{\Sigma}$ identically to the configuration of an anisotropic 3D ellipsoid (*Sec. 4, Eq. 6*):
$$\boldsymbol{\Sigma} = \mathbf{R} \mathbf{S} \mathbf{S}^T \mathbf{R}^T \tag{Eq. 6}$$
where $\mathbf{S} = \operatorname{diag}(s_x, s_y, s_z) \in \mathbb{R}^{3\times 3}$ is a diagonal scaling matrix built from scaling vector $\mathbf{s} \in \mathbb{R}^3$, and $\mathbf{R} \in SO(3) \subset \mathbb{R}^{3\times 3}$ is an orthogonal 3D rotation matrix analytically converted from normalized unit quaternion $\mathbf{q} \in \mathbb{R}^4$. Because $\mathbf{v}^T (\mathbf{R}\mathbf{S}\mathbf{S}^T\mathbf{R}^T)\mathbf{v} = \|\mathbf{S}^T\mathbf{R}^T\mathbf{v}\|_2^2 \ge 0$ for all $\mathbf{v} \in \mathbb{R}^3$, $\boldsymbol{\Sigma}$ is guaranteed positive semi-definite throughout optimization.

#### (E) Photometric & Structural Training Loss (*Sec. 5.1, Eq. 7*)
Parameters $(\boldsymbol{\mu}, \mathbf{s}, \mathbf{q}, \alpha, \text{SH})$ are optimized via stochastic gradient descent against ground-truth training views using a weighted combination of $\mathcal{L}_1$ photometric error and a Structural Dissimilarity ($\text{D-SSIM}$) term (*Sec. 5.1, Eq. 7*):
$$\mathcal{L} = (1 - \lambda)\mathcal{L}_1 + \lambda \mathcal{L}_{\text{D-SSIM}}, \qquad \lambda = 0.2 \tag{Eq. 7}$$

#### Comprehensive Symbol Table

| Symbol | Dimension / Domain | Geometric / Physical Meaning | Paper Citation |
| :--- | :--- | :--- | :--- |
| $\mathbf{x}$ | $\mathbb{R}^3$ | 3D query point in world coordinates | Sec. 4, Eq. 4 |
| $\boldsymbol{\mu}$ | $\mathbb{R}^3$ | 3D center position (mean) of a Gaussian ellipsoid in world space | Sec. 4, Eq. 4 |
| $\boldsymbol{\Sigma}$ | $\mathbb{R}^{3\times 3}$ (PSD) | 3D world-space covariance matrix governing ellipsoid shape & orientation | Sec. 4, Eq. 4, Eq. 6 |
| $\mathbf{s}$ | $\mathbb{R}^3$ | 3D anisotropic scaling vector $(s_x, s_y, s_z)^T$ along local principal axes | Sec. 4, Eq. 6 |
| $\mathbf{S}$ | $\mathbb{R}^{3\times 3}$ | Diagonal 3D scaling matrix $\operatorname{diag}(s_x, s_y, s_z)$ | Sec. 4, Eq. 6 |
| $\mathbf{q}$ | $\mathbb{R}^4$ ($\|\mathbf{q}\|_2 = 1$) | Unit quaternion encoding 3D orientation of the Gaussian ellipsoid | Sec. 4, Eq. 6 |
| $\mathbf{R}$ | $SO(3) \subset \mathbb{R}^{3\times 3}$ | 3D orthogonal rotation matrix analytically derived from $\mathbf{q}$ | Sec. 4, Eq. 6 |
| $\mathbf{W}$ | $\mathbb{R}^{3\times 3}$ | World-to-camera viewing transformation matrix | Sec. 4, Eq. 5 |
| $\mathbf{J}$ | $\mathbb{R}^{3\times 3}$ | Jacobian of the affine approximation of perspective projection | Sec. 4, Eq. 5 |
| $\boldsymbol{\Sigma}'$ | $\mathbb{R}^{3\times 3}$ ($\to \mathbb{R}^{2\times 2}$) | Projected covariance in camera/ray coordinates (top-left $2\times 2$ is 2D splat covariance) | Sec. 4, Eq. 5 |
| $\alpha$ | $[0, 1]$ | Learned intrinsic scalar opacity of a 3D Gaussian; $\alpha_i$ is evaluated 2D splat opacity | Sec. 2.2, Eq. 3; Sec. 4 |
| $\mathbf{c}_i$ | $\mathbb{R}^3$ | View-dependent RGB color evaluated from Spherical Harmonics (degree $\le 3$) | Sec. 2.2, Eq. 3; Sec. 4 |
| $T_i$ | $[0, 1]$ | Accumulated transmittance $\prod_{j=1}^{i-1}(1 - \alpha_j)$ reaching the $i$-th sorted splat | Sec. 2.2, Eq. 3 |
| $\lambda$ | $\mathbb{R}$ ($\lambda = 0.2$) | Loss weight balancing pixel-wise $\mathcal{L}_1$ and structural $\mathcal{L}_{\text{D-SSIM}}$ | Sec. 5.1, Eq. 7 |

---

### 4.3 Optimization, Adaptive Density Control & Tile-Based Rasterization Pipeline

1. **Initialization from SfM Sparse Point Cloud** (*Sec. 3; Sec. 5.1*):
   - Optimization starts from the sparse 3D point cloud generated by COLMAP SfM. Initial isotropic scales are set based on the mean distance to the three nearest neighbor points (*Sec. 5.1*).
2. **Adaptive Density Control: Clone, Split, and Prune** (*Sec. 5.2, Fig. 4*):
   - After an initial warm-up (first 500 iterations), every **100 iterations** (up to 15,000 iterations) the optimizer inspects the average magnitude of view-space positional gradients. Regions where the average gradient exceeds threshold $\tau_{\text{pos}} = 0.0002$ indicate geometric mismatch (*Sec. 5.2*):
     - **Clone (Under-reconstruction)**: Small Gaussians (scale below threshold) in regions missing geometric structure are **duplicated (cloned)**—creating an identical copy and moving it along the positional gradient direction to fill empty structure.
     - **Split (Over-reconstruction)**: Large, blurry Gaussians (scale above threshold) spanning fine high-frequency geometry are **split** into **two smaller Gaussians** whose scales are divided by $\phi = 1.6$, with new positions sampled from the original 3D Gaussian PDF.
     - **Prune & Periodic Opacity Reset**: Gaussians that become nearly transparent ($\alpha < \epsilon_\alpha$, with $\epsilon_\alpha \approx 0.005$ or $1/255$) or abnormally huge in world/view space are pruned. Every **3,000 iterations**, opacities $\alpha$ are reset close to zero so legitimate surface Gaussians rapidly recover opacity via gradients while spurious "floaters" near cameras stay low-opacity and get pruned (*Sec. 5.2*).
3. **Fast $16\times 16$ Tile-Based Differentiable Rasterizer** (*Sec. 6*):
   - Screen space is partitioned into **$16 \times 16$ pixel tiles**.
   - **Frustum Culling & Guard Band**: Only Gaussians whose 99% confidence ellipsoid intersects the view frustum are kept, rejecting extreme near-plane / far-outside splats (*Sec. 6*).
   - **Single Global GPU Radix Sort**: Each Gaussian overlapping $k$ screen tiles instantiates $k$ 64-bit keys packing `[32-bit tile ID | 32-bit view-space depth]`. A single fast GPU **Radix Sort** orders all instances simultaneously by tile and front-to-back depth—completely eliminating expensive per-pixel sorting (*Sec. 6*).
   - **Shared-Memory Tile Traversal & Early Stopping**: One CUDA thread block per $16\times 16$ tile cooperatively loads sorted Gaussian parameters into shared memory, and each pixel thread accumulates $\mathbf{c}_i \alpha_i T_i$ front-to-back (*Eq. 3*). When accumulated opacity saturates ($T_i < 10^{-4}$), the pixel thread stops early. During backpropagation, threads traverse the tile list back-to-front in shared memory, recovering intermediate $T_i$ recursively (`T_{i-1} = T_i / (1 - \alpha_{i-1})`) with **zero hard limit** on the number of blended Gaussians receiving gradients (*Sec. 6*).

---

## 5. Experiments & Quantitative Benchmarks

- **Datasets & Evaluation Protocol** (*Sec. 7.1; Sec. 7.2, Table 1*):
  - Evaluated across **13 real-world scenes** spanning three benchmark suites:
    1. **Mip-NeRF360** (9 unbounded indoor/outdoor 360° scenes from Barron et al., 2022; evaluated at ~1080p-scale test resolutions, downsampled $2\times$ for indoor / $4\times$ for outdoor following standard Mip-NeRF360 protocol, ~1.0–1.6 MP / 1080p-class).
    2. **Tanks & Temples** (2 large outdoor scenes: *Truck* and *Train* from Knapitsch et al., 2017).
    3. **Deep Blending** (2 indoor scenes: *Playroom* and *DrJohnson* from Hedman et al., 2018).
  - **Hardware**: All timing and FPS benchmarks run by the authors (*Plenoxels*, *INGP-Base*, *INGP-Big*, *Ours-7K*, *Ours-30K*) were measured on a single **NVIDIA RTX A6000 GPU** (*Sec. 7.1; Table 1*). (*Mip-NeRF360* quality/48h training figures marked with $\dagger$ on the Mip-NeRF360 dataset are reported from the original Barron et al. publication, normalized to equivalent single-GPU/TPU compute hours as noted in *Sec. 7.2, Table 1*.)

### Table 1 Quantitative Summary (*Sec. 7.2, Table 1*)

#### (A) Mip-NeRF360 Dataset (9 Unbounded Scenes)
| Method | SSIM $\uparrow$ | PSNR (dB) $\uparrow$ | LPIPS $\downarrow$ | Train Time $\downarrow$ | Render Speed (FPS) $\uparrow$ | Memory |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Plenoxels** | 0.626 | 23.08 | 0.463 | 25m 49s | 6.79 | 2.1 GB |
| **INGP-Base** | 0.671 | 25.30 | 0.371 | 5m 37s | 11.7 | 13 MB |
| **INGP-Big** | 0.699 | 25.59 | 0.331 | 7m 30s | 9.43 | 48 MB |
| **Mip-NeRF360** | $0.792^\dagger$ | $27.69^\dagger$ | $0.237^\dagger$ | 48h | 0.06 | 8.6 MB |
| **3DGS (Ours-7K)** | 0.770 | 25.60 | 0.279 | **6m 25s** | **160 FPS** | 523 MB |
| **3DGS (Ours-30K)** | **0.815** | 27.21 | **0.214** | 41m 33s | **134 FPS** | 734 MB |

#### (B) Tanks & Temples Dataset (2 Scenes) & Deep Blending Dataset (2 Scenes)
| Dataset | Method | SSIM $\uparrow$ | PSNR (dB) $\uparrow$ | LPIPS $\downarrow$ | Train Time $\downarrow$ | Render Speed (FPS) $\uparrow$ | Memory |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Tanks & Temples** | **INGP-Big** | 0.745 | 21.92 | 0.305 | 6m 59s | 14.4 | 48 MB |
| **Tanks & Temples** | **Mip-NeRF360** | 0.759 | 22.22 | 0.257 | 48h | 0.14 | 8.6 MB |
| **Tanks & Temples** | **3DGS (Ours-7K)** | 0.767 | 21.20 | 0.280 | **4m 14s** | **197 FPS** | 411 MB |
| **Tanks & Temples** | **3DGS (Ours-30K)** | **0.841** | **23.14** | **0.183** | 26m 54s | **154 FPS** | 411 MB |
| **Deep Blending** | **INGP-Big** | 0.817 | 24.96 | 0.390 | 8m 00s | 2.79 | 48 MB |
| **Deep Blending** | **Mip-NeRF360** | 0.901 | 29.40 | 0.245 | 48h | 0.09 | 8.6 MB |
| **Deep Blending** | **3DGS (Ours-7K)** | 0.875 | 27.78 | 0.317 | **4m 40s** | **172 FPS** | 172 MB |
| **Deep Blending** | **3DGS (Ours-30K)** | **0.903** | **29.41** | **0.243** | 36m 02s | **137 FPS** | 676 MB |

- **Key Takeaways from Experiments** (*Sec. 7.2; Sec. 7.3 Ablations, Table 3*):
  - **Real-Time Speedup**: `Ours-30K` renders at **134–154 FPS** (more than **1,000$\times$–2,200$\times$ faster** than Mip-NeRF360's 0.06–0.14 FPS, and **10$\times$–49$\times$ faster** than Instant-NGP-Big), while `Ours-7K` already reaches Instant-NGP quality in **4–6.5 minutes** at **160–197 FPS**.
  - **Quality Leadership**: `Ours-30K` outperforms Mip-NeRF360 on **SSIM** and **LPIPS** across **all three benchmark datasets** (e.g., 0.815 vs. 0.792 SSIM on Mip-NeRF360; +0.92 dB PSNR on Tanks & Temples; 29.41 dB PSNR on Deep Blending).
  - **Ablation Confirmations** (*Sec. 7.3, Table 3*): Initializing from SfM points, enabling both Clone and Split, allowing full anisotropic covariance (rather than isotropic spheres), using Spherical Harmonics, and allowing unlimited gradient splats in the rasterizer each contribute measurable PSNR improvements.

---

## 6. Known Limitations & Unverified Items

### 6.1 Explicit Paper Limitations (*Sec. 7.4, Limitations*)
1. **Artifacts in Poorly Observed Regions & Elongated Splotches**: In regions scarcely seen during capture or far from training views, 3DGS can exhibit elongated, needle-like or "splotchy" Gaussian artifacts where NeRF's continuous MLP inductive bias interpolates more smoothly (*Sec. 7.4*).
2. **View-Dependent Popping Artifacts**: Because the tile rasterizer sorts Gaussians once per frame using a single per-splat view-space depth key (rather than exact per-pixel ray-ellipsoid intersection sorting) and uses coarse guard-band culling, rotating the camera can occasionally cause abrupt depth-order flips ("popping") on large overlapping Gaussians (*Sec. 7.4*).
3. **Memory & Storage Footprint**: Storing millions of explicit 3D Gaussians (59 floats $\approx 236$ bytes per Gaussian uncompressed) consumes **~411–734 MB** of GPU/disk memory for full 30K models, substantially larger than compact implicit MLPs like Mip-NeRF360 (**8.6 MB**) or Instant-NGP (**13–48 MB**) (*Sec. 7.2, Table 1; Sec. 7.4*).
4. **Static Scenes & Known Cameras**: The original SIGGRAPH 2023 method assumes static scenes without dynamic motion or relighting, and relies on pre-calibrated camera poses (e.g., COLMAP SfM).

### 6.2 `[UNVERIFIED]` Items (Strictly Excluded from Definitive Narration Assertions)
- `[UNVERIFIED]` **Single Fixed Gaussian Count Across Scenes**: While the paper notes scene models typically range from roughly 1 million to 5 million Gaussians (corresponding to 172 MB–734 MB in Table 1), exact final Gaussian counts vary significantly scene-by-scene and should not be stated in narration as a single fixed constant for all scenes.
- `[UNVERIFIED]` **Consumer Gaming GPU FPS Numbers**: All FPS figures in Table 1 (134–197 FPS) were benchmarked on a workstation **NVIDIA RTX A6000** GPU; frame rates on consumer laptop or mid-range desktop GPUs are not reported in Table 1 and must not be cited as paper benchmarks.
