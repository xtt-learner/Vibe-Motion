# Directing a Blender shot

Use the brief and actual images. A render log can establish settings, duration and device. It cannot establish what the audience will see first.

## Design the frame before polishing assets

1. State the **event** in ordinary language. Pick the dominant shape, a secondary scale cue, and one detail that must survive a change. If references exist, identify a concrete relationship to study, such as the size of the foreground silhouette against the horizon. Work from the brief when there is no reference.
2. Describe how the frame changes. Put the intended reading order and a visible failure in `visual_goal`, then the camera position, lens and transition in `camera`. Keep continuous action in one shot when requested. An intensity percentage describes attention. Derive framing from the beat. A close-up can show a face or hand while an approaching foreground shape still carries the danger.
3. Use the minimum set that can prove the idea. A side profile exposes shape, the delivery view exposes scale and overlaps. Follow any requested isolated-model review first. For a new direction with only two tests, put both on the **same hardest instant**. Compare materially different staging with proxy geometry and a simple key light, holding the action and time fixed. For example, compare a clear horizon behind a figure with a foreground ridge cutting across its path. If the user mandated two distinct frames, preserve both and use existing imagery or viewport blocking for alternatives.
4. Choose by the stated visual goal. Describe what would disqualify each option. Keep the less elaborate version if extra work weakens the reading. Spend detail only on objects that contribute at delivery size. If the primary uncertainty is optical, test a small representative material patch in the intended lighting early.

## Review the images

Read the pictures before the production team's evaluation. Inspect individual PNGs as well as the sequence. Review only the views you can open. With a color PNG alone, report its visible contrast and keep any grayscale check pending. File names, pixel statistics and director notes cannot stand in for a viewing.

| View | Question | Evidence to note |
| --- | --- | --- |
| Small color frame | What did you see first, then second? | Name the shapes and their locations. Check silhouette, direction and negative space. |
| Grayscale | What still draws the eye without hue? | Look for competing bright patches, lost edge separation, merged depth planes and exposure jumps. |
| Native pixels | What makes the illusion break? | Inspect contact edges, texture size, repetitive instancing, disconnected particles and denoiser smearing. |
| Ordered frames | What changes as the action develops? | Check scale, sight lines, lighting and screen direction across the beats. Only playback can establish timing or flicker. |

For numbered PNGs use the bundled helper from the repo root, in the project Python environment. Example for a local episode called `case` with two existing previews:

```sh
python .agents/skills/produce-blender-cg/scripts/inspect_stills.py case preview/f075.png preview/f215.png --focus 0.67 0.60
```

Open the **printed PNG**. It lives under that episode's `reports/still_review/`. Focus is normalized from the top left. The right column is a native 384×216 window. Move it to the defect. Small sources are padded. The grayscale column is a display-space aid. Never use it as a linear-light measurement.

For an existing alternative add `--compare blender/renders/shot/still/<hash>/frames` with the real path. A is the input, B the second version. Select 1–12 numbered files from one directory, either `fNNN.png` or `frame_NNNN.png`. Pair only the same shot, instant, resolution and color transform. Check the job settings and intended variable separately. The helper only matches frame numbers and dimensions. It never renders or updates state. For unnumbered turnarounds or a read-only task, inspect originals directly.

## Repair the cause

Prioritize a broken visual premise, then lost action or contact, then surface polish. Pick **one** cause for a controlled revision. Reuse the original as A. For B, lock frame, seed, exposure, lens, render settings and all unrelated controls. Change only the chosen variable or related subsystem. Check the same region and full frame together. Distinguish proposed work from observed improvement.

| Visible symptom | First useful test |
| --- | --- |
| The small object becomes the whole story | Check its bright area and silhouette in grayscale. Test occlusion or camera offset while retaining the required gesture. Avoid imposing a universal screen fraction. |
| Waves, dunes or buildings repeat in even rows | Break the large envelope first. Vary group spacing, orientation and interruption. Keep fine noise fixed until the repetition disappears at thumbnail size. |
| Water resembles coated plastic | Separate large mass, crossing mid-scale forms and fine glints. Inspect reflections against the light source, foam attachment and crest thickness. Test one layer in isolation. |
| Spray looks like confetti or rain like an overlay | Inspect a native crop. Compare droplet profile, projected size, speed and fading with depth. Look for a connected source at the contact line. More samples address stochastic noise. They preserve a polygon silhouette. |
| A character looks posed or weightless | Trace the load from the contact points through hips and shoulders to the grip. Check hat, face, hand and line against the background at shot size. |
| A fog bank or glow erases the scene | Compare with that effect disabled. Preserve the depth cue when bringing it back. Check a bright and dark beat before accepting. |

## Record a decision

Use the existing episode report when scoped to write it. For advice only, reply in chat. Include **frame or path, first read, localized evidence, artistic decision, protected detail, one next test and visible success condition**. State technical readiness separately. Use “unverified” for missing pixels, missing motion or a second version that has yet to render. If the primary intent fails, call for revision even after expensive runs. When a user limits the phase or number of attempts, stop there and report the remaining problem.

Example of a decision from one frame:

> f215 needs a spray revision. The silhouette and warm lamp read against the sky. Beside the bow, the bright flecks have identical flat triangular faces at full size. Keep the lamp and camera. Test smaller rounded droplets at the same impact frame. Accept if the spray reads as a continuous burst that breaks up into fine drops and the hand remains readable. B is untested.

A visible wave's height requires a local crest and trough tied to the frame. A mesh-wide range and a working buoyancy rig prove neither its local height nor its apparent size. **preview_ready** records a pipeline state. The visual decision belongs in the review.
