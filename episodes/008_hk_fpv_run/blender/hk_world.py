"""Hong Kong virtual set. All dimensions in metres; source attribution in the manifest."""
import json
import math
from pathlib import Path
from math import sin, cos
import bpy
import bmesh
from mathutils import Vector
from studio.blender_cg.paths import resolve_asset_path
from studio.blender_cg.atmosphere import setup_nishita_sky, add_volume_box
from studio.blender_cg.render_setup import setup_cinematic_compositor

LOOKDEV_CONFIG = {
    "hk1980_origin": (834328., 816113., 0.),
    "context_texture_edge": 1024,
    "landmarks": {
        "causeway_bay": (2800, -385),
        "wanchai_hkcec": (1530, 0),
        "admiralty_boc": (357, -507),
        "exchange_square": (0, 0),
        "sheung_wan": (-900, 370),
        "kennedy_town": (-3200, 16),
    },
    # Golden side-backlight (+16 deg NNW shift from 139 -> 123 deg, 7.5 deg elevation)
    "sun_elevation": 7.5,
    "sun_rotation": 123.0,
    "sun_size": 1.15,
    "sky_strength": 0.25,
    "air_density": 1.32,
    "dust_density": 1.78,
    "mist_density": 0.000010,
    "solar_disc_strength": 0.0,
    "sun_energy": 4.25,
    "key_color": (1.0, 0.55, 0.21),
    "disc_radiance": (28.0, 12.5, 3.6),
    "sun_corona": (7.8, 2.85, 0.72),
    "sun_aureole": (2.5, 0.85, 0.20),
    "exposure": -0.42,
    "diffuse_sky_fill": (0.42, 0.68, 1.15, 1.0),
    # Photogrammetry color & procedural PBR facade derivation
    "photo_saturation": 1.25,
    "photo_value": 1.18,
    "photo_curve_points": ((0.0, 0.020), (0.22, 0.190), (0.62, 0.72), (1.0, 1.0)),
    "glass_roughness_range": (0.08, 0.16),
    "matte_roughness_range": (0.68, 0.82),
    "glass_coat_weight": 0.55,
    "glass_coat_roughness": 0.10,
    "glass_specular": 0.65,
    "matte_specular": 0.42,
    "facade_bump_strength": 0.05,
    "facade_bump_distance": 0.025,
    "pane_warp_strength": 0.002,
    "window_lit_ratio": 0.0,
    "window_emission_strength": 0.0,
    "window_warm_color": (1.0, 0.54, 0.16, 1.0),
    "window_cool_color": (0.74, 0.88, 1.0, 1.0),
    # High-altitude sunset fire clouds & coastal mist (Nishita pre-exposure HDR scale)
    "horizon_radiance": (15.2, 5.85, 2.15, 1.0),
    "horizon_cool_radiance": (2.75, 2.52, 5.35, 1.0),
    "cloud_opacity": 0.88,
    "cloud_scales": (0.58, 2.25),
    "cloud_warm_color": (24.5, 8.2, 1.60, 1.0),
    "cloud_mid_color": (12.6, 3.55, 1.22, 1.0),
    "cloud_rose_color": (4.65, 2.05, 3.60, 1.0),
    "cloud_cool_color": (2.25, 2.08, 4.55, 1.0),
    "mist_color": (0.96, 0.64, 0.36, 1.0),
    # Tonemapping & bloom
    "highlight_knee": 1.90,
    "highlight_limit": 7.8,
    "bloom_strength": 0.22,
    "glare_threshold": 1.65,
    # Dynamic Victoria Harbour water & shoreline cleanup (1.4m restores West Kowloon ICC shore)
    "water_level_m": 1.4,
    "water_span_m": 26000,
    "water_roughness": 0.135,
    "water_coat_weight": 0.58,
    "water_coat_roughness": 0.08,
    "wave_scales": (0.095, 0.44, 1.55),
    "water_color": (0.014, 0.052, 0.078),
    "water_bump": (0.86, 0.50, 0.26),
    "coast_bounds": (-4800., -1400., 4400., 1200.),
    "offshore_mesh_ceiling": 38.0,
    "spike_crop_box": (85.0, 115.0, 175.0, 205.0, 52.0),
}
HK_LANDMARKS = LOOKDEV_CONFIG["landmarks"]

FPV_FLIGHT_CONFIG = {'fps': 30,
 'gravity': 9.81,
 'sigma_frames': 12.0,
 'action_sigma_frames': 3.0,
 'clearance_m': 38.0,
 'shutter': 0.18,
 'speed_limit': 100.0,
 'coast_bank_limit': 34.0,
 'tangential_acceleration': 12.0,
 'release': [230.0, 0.0, 445.0],
 'release_velocity_xy': [-50.0, 50.0],
 'apex_height': 470.0,
 'pullout_height': 180.0,
 'climb_seconds': 13.0,
 'west_entry_speed': 45.0,
 'turn_radius': 130.0,
 'turn_bank': 28.0,
 'brake_seconds': 5.0,
 'retreat_seconds': 8.0,
 'retreat_tau': 1.0,
 'hold_seconds': 2.0,
 'approach': [[3000, 230, 135],
              [2500, 350, 68],
              [1600, 350, 68],
              [750, 330, 68],
              [350, 330, 68],
              [230, 155, 65]],
 'west': [[-500, 665.0, 68],
          [-1500, 870, 68],
          [-2300, 800, 68],
          [-2900, 400, 68],
          [-3320, 190, 58]],
 'frames': 4429}
L = LOOKDEV_CONFIG


def _sun_vector():
    az, el = map(math.radians, (L["sun_rotation"], L["sun_elevation"]))
    return Vector((cos(az) * cos(el), sin(az) * cos(el), sin(el))).normalized()


def material(name, color, rough=.5, metal=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    for k, v in (("Base Color", (*color, 1)), ("Roughness", rough), ("Metallic", metal)):
        p.inputs[k].default_value = v
    return m


def island_shoreline():
    """Keep the photographed land; let the animated water show through the water apron."""
    group = bpy.data.node_groups.new("HK Island | shoreline opacity", "ShaderNodeTree")
    limit = group.interface.new_socket(name="Offshore ceiling", in_out="INPUT", socket_type="NodeSocketFloat")
    limit.default_value = L["offshore_mesh_ceiling"]
    group.interface.new_socket(name="Opacity", in_out="OUTPUT", socket_type="NodeSocketFloat")
    geom = group.nodes.new("ShaderNodeNewGeometry")
    project = group.nodes.new("ShaderNodeVectorMath")
    project.operation = "MULTIPLY_ADD"
    x0, y0, x1, y1 = L["coast_bounds"]
    project.inputs[1].default_value = (1 / (x1 - x0), 1 / (y1 - y0), 0.)
    project.inputs[2].default_value = (-x0 / (x1 - x0), -y0 / (y1 - y0), 0.)
    group.links.new(geom.outputs["Position"], project.inputs[0])
    mask = group.nodes.new("ShaderNodeTexImage")
    mask.image = bpy.data.images.load(str(Path(__file__).with_name("harbour_land_mask.png")))
    mask.image.colorspace_settings.name = "Non-Color"
    mask.extension = "EXTEND"
    group.links.new(project.outputs[0], mask.inputs["Vector"])
    xyz = group.nodes.new("ShaderNodeSeparateXYZ")
    group.links.new(geom.outputs["Position"], xyz.inputs[0])
    high = group.nodes.new("ShaderNodeMath")
    high.operation = "GREATER_THAN"
    inputs = group.nodes.new("NodeGroupInput")
    group.links.new(inputs.outputs["Offshore ceiling"], high.inputs[1])
    group.links.new(xyz.outputs["Z"], high.inputs[0])
    solid = group.nodes.new("ShaderNodeMath")
    solid.operation = "MAXIMUM"
    group.links.new(mask.outputs["Color"], solid.inputs[0])
    group.links.new(high.outputs[0], solid.inputs[1])
    out = group.nodes.new("NodeGroupOutput")
    group.links.new(solid.outputs[0], out.inputs["Opacity"])
    return group


def _math(tree, op, a=None, b=None, clamp=False):
    node = tree.nodes.new("ShaderNodeMath")
    node.operation = op
    node.use_clamp = clamp
    if a is not None:
        if isinstance(a, (int, float)):
            node.inputs[0].default_value = float(a)
        else:
            tree.links.new(a, node.inputs[0])
    if b is not None and len(node.inputs) > 1:
        if isinstance(b, (int, float)):
            node.inputs[1].default_value = float(b)
        else:
            tree.links.new(b, node.inputs[1])
    return node.outputs[0]


def _vmath(tree, op, a=None, b=None, c=None):
    node = tree.nodes.new("ShaderNodeVectorMath")
    node.operation = op
    if op == "SCALE":
        if isinstance(a, (tuple, list, Vector)):
            node.inputs[0].default_value = tuple(a)
        elif a is not None:
            tree.links.new(a, node.inputs[0])
        if isinstance(b, (int, float)):
            node.inputs["Scale"].default_value = float(b)
        elif b is not None:
            tree.links.new(b, node.inputs["Scale"])
        return node.outputs["Vector"]
    for idx, val in ((0, a), (1, b), (2, c)):
        if val is None or idx >= len(node.inputs):
            continue
        if isinstance(val, (tuple, list, Vector)):
            node.inputs[idx].default_value = tuple(val)
        else:
            tree.links.new(val, node.inputs[idx])
    return node.outputs["Value" if op == "DOT_PRODUCT" else "Vector"]


def _map_range(tree, val, fmin, fmax, tmin, tmax, interp="SMOOTHERSTEP", clamp=True):
    node = tree.nodes.new("ShaderNodeMapRange")
    node.clamp = clamp
    node.interpolation_type = interp
    tree.links.new(val, node.inputs["Value"])
    node.inputs["From Min"].default_value = fmin
    node.inputs["From Max"].default_value = fmax
    node.inputs["To Min"].default_value = tmin
    node.inputs["To Max"].default_value = tmax
    return node.outputs["Result"]


def _lerp_scalar(tree, a, b, fac):
    diff = _math(tree, "SUBTRACT", b, a)
    scaled = _math(tree, "MULTIPLY", diff, fac)
    return _math(tree, "ADD", a, scaled)


def city_pbr_group():
    """Shared procedural PBR shader enhancer for Hong Kong photogrammetry atlases."""
    group = bpy.data.node_groups.new("HK City | Photogrammetry PBR", "ShaderNodeTree")
    iface = group.interface
    iface.new_socket(name="Photo", in_out="INPUT", socket_type="NodeSocketColor")
    iface.new_socket(name="Base Color", in_out="OUTPUT", socket_type="NodeSocketColor")
    iface.new_socket(name="Roughness", in_out="OUTPUT", socket_type="NodeSocketFloat")
    iface.new_socket(name="Specular", in_out="OUTPUT", socket_type="NodeSocketFloat")
    iface.new_socket(name="Coat Weight", in_out="OUTPUT", socket_type="NodeSocketFloat")
    iface.new_socket(name="Normal", in_out="OUTPUT", socket_type="NodeSocketVector")
    iface.new_socket(name="Coat Normal", in_out="OUTPUT", socket_type="NodeSocketVector")
    iface.new_socket(name="Emission Color", in_out="OUTPUT", socket_type="NodeSocketColor")
    iface.new_socket(name="Emission Strength", in_out="OUTPUT", socket_type="NodeSocketFloat")

    gin = group.nodes.new("NodeGroupInput")
    gout = group.nodes.new("NodeGroupOutput")
    photo = gin.outputs["Photo"]

    # 1. Color richness: Hue/Saturation/Value + soft contrast S-curve
    hsv = group.nodes.new("ShaderNodeHueSaturation")
    hsv.inputs["Hue"].default_value = 0.5
    hsv.inputs["Saturation"].default_value = L["photo_saturation"]
    hsv.inputs["Value"].default_value = L["photo_value"]
    group.links.new(photo, hsv.inputs["Color"])

    curves = group.nodes.new("ShaderNodeRGBCurve")
    pts = L["photo_curve_points"]
    c_curve = curves.mapping.curves[3]
    c_curve.points[0].location = pts[0]
    c_curve.points[1].location = pts[-1]
    for pt in pts[1:-1]:
        c_curve.points.new(pt[0], pt[1])
    curves.mapping.update()
    group.links.new(hsv.outputs["Color"], curves.inputs["Color"])
    group.links.new(curves.outputs["Color"], gout.inputs["Base Color"])

    # 2. Curtain-wall glass vs concrete/mountain/foliage mask
    luma_node = group.nodes.new("ShaderNodeRGBToBW")
    group.links.new(photo, luma_node.inputs["Color"])
    luma = luma_node.outputs["Val"]

    sep_rgb = group.nodes.new("ShaderNodeSeparateColor")
    sep_rgb.mode = "RGB"
    group.links.new(photo, sep_rgb.inputs["Color"])
    r_ch, g_ch, b_ch = sep_rgb.outputs["Red"], sep_rgb.outputs["Green"], sep_rgb.outputs["Blue"]

    dark_ramp = group.nodes.new("ShaderNodeValToRGB")
    dark_ramp.color_ramp.interpolation = "EASE"
    dark_ramp.color_ramp.elements[0].position = 0.03
    dark_ramp.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
    dark_ramp.color_ramp.elements[1].position = 0.52
    dark_ramp.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    mid_el = dark_ramp.color_ramp.elements.new(0.27)
    mid_el.color = (0.82, 0.82, 0.82, 1.0)
    group.links.new(luma, dark_ramp.inputs["Fac"])

    cool_diff = _math(group, "SUBTRACT", b_ch, _math(group, "MULTIPLY", r_ch, 0.88))
    cool_glass = _map_range(group, cool_diff, 0.006, 0.055, 0.0, 1.0)
    raw_glass = _math(group, "MAXIMUM", dark_ramp.outputs["Color"], cool_glass, clamp=True)

    green_excess = _math(group, "SUBTRACT", g_ch, _math(group, "MAXIMUM", r_ch, b_ch))
    not_green = _map_range(group, green_excess, 0.012, 0.052, 1.0, 0.0)

    geom = group.nodes.new("ShaderNodeNewGeometry")
    sep_n = group.nodes.new("ShaderNodeSeparateXYZ")
    group.links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])
    abs_nz = _math(group, "ABSOLUTE", sep_n.outputs["Z"])
    abs_nx = _math(group, "ABSOLUTE", sep_n.outputs["X"])
    vert_wall = _math(group, 'LESS_THAN', abs_nz, .65)

    sep_p = group.nodes.new("ShaderNodeSeparateXYZ")
    group.links.new(geom.outputs["Position"], sep_p.inputs["Vector"])
    elev_gate = _map_range(group, sep_p.outputs["Z"], 6.0, 16.0, 0.10, 1.0)
    arch_gate = _math(group, "MULTIPLY", _math(group, "MULTIPLY", not_green, vert_wall), elev_gate)

    # World-coordinate high-frequency floor spandrel & vertical mullion grid (1.6m x 3.7m bays)
    bay_pos = _vmath(group, "MULTIPLY", geom.outputs["Position"], (.5, .5, 1/3.3))
    bay_cell = _vmath(group, "FLOOR", bay_pos)
    bay_frac = _vmath(group, "FRACTION", bay_pos)
    bf_xyz = group.nodes.new("ShaderNodeSeparateXYZ")
    group.links.new(bay_frac, bf_xyz.inputs["Vector"])

    pane_z = _math(group, "MULTIPLY",
                   _math(group, "GREATER_THAN", bf_xyz.outputs["Z"], 0.12),
                   _math(group, "LESS_THAN", bf_xyz.outputs["Z"], 0.88))
    pane_x = _math(group, "MULTIPLY",
                   _math(group, "GREATER_THAN", bf_xyz.outputs["X"], 0.07),
                   _math(group, "LESS_THAN", bf_xyz.outputs["X"], 0.93))
    pane_y = _math(group, "MULTIPLY",
                   _math(group, "GREATER_THAN", bf_xyz.outputs["Y"], 0.07),
                   _math(group, "LESS_THAN", bf_xyz.outputs["Y"], 0.93))
    abs_ny = _math(group,'ABSOLUTE',sep_n.outputs['Y'])
    axis_weight = _math(group,'DIVIDE',abs_nx,_math(group,'ADD',abs_nx,abs_ny))
    pane_h = _lerp_scalar(group, pane_x, pane_y, axis_weight)
    pane_raw = _math(group, "MULTIPLY", pane_z, pane_h)
    pane_mask = _map_range(group, pane_raw, 0.0, 1.0, 0.34, 1.0, interp="LINEAR")

    glass_mask = _math(group, "MULTIPLY", arch_gate, pane_raw, clamp=True)

    # 3. Roughness, Specular IOR Level & Clearcoat outputs
    pane_rand = group.nodes.new("ShaderNodeTexWhiteNoise")
    pane_rand.noise_dimensions = "3D"
    group.links.new(bay_cell, pane_rand.inputs["Vector"])

    glass_rough = _map_range(group, pane_rand.outputs["Value"], 0.0, 1.0,
                             L["glass_roughness_range"][0], L["glass_roughness_range"][1], interp="LINEAR")
    matte_rough = _map_range(group, luma, 0.0, 1.0,
                             L["matte_roughness_range"][1], L["matte_roughness_range"][0], interp="LINEAR")
    final_rough = _lerp_scalar(group, matte_rough, glass_rough, glass_mask)
    group.links.new(final_rough, gout.inputs["Roughness"])

    spec_out = _lerp_scalar(group, L["matte_specular"], L["glass_specular"], glass_mask)
    group.links.new(spec_out, gout.inputs["Specular"])

    coat_out = _math(group, "MULTIPLY", glass_mask, L["glass_coat_weight"], clamp=True)
    group.links.new(coat_out, gout.inputs["Coat Weight"])

    # 4. Facade bump relief + per-window-pane thermal micro-warpage for broken-gold shimmer
    bump_h = _math(group, 'MULTIPLY', pane_raw, vert_wall)
    bump = group.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = L["facade_bump_strength"]
    bump.inputs["Distance"].default_value = L["facade_bump_distance"]
    group.links.new(bump_h, bump.inputs["Height"])
    group.links.new(bump.outputs["Normal"], gout.inputs["Normal"])

    warp_centered = _vmath(group, "SUBTRACT", pane_rand.outputs["Color"], (0.5, 0.5, 0.30))
    warp_amp = _math(group, "MULTIPLY", glass_mask, L["pane_warp_strength"])
    warp_vec = _vmath(group, "SCALE", warp_centered, warp_amp)
    coat_norm = _vmath(group, "NORMALIZE", _vmath(group, "ADD", bump.outputs["Normal"], warp_vec))
    group.links.new(coat_norm, gout.inputs["Coat Normal"])
    # Photo color stays intact; only clean frame seams and restrained corner AO darken it.
    ao=group.nodes.new('ShaderNodeAmbientOcclusion');ao.inputs['Distance'].default_value=10.
    seams=_lerp_scalar(group,.85,1.,pane_raw)
    color_gate=_lerp_scalar(group,.93,seams,vert_wall)
    color_gate=_math(group,'MULTIPLY',color_gate,_map_range(group,ao.outputs['AO'],0,1,.88,1.,interp='LINEAR'))
    group.links.new(_vmath(group,'SCALE',curves.outputs['Color'],color_gate),gout.inputs['Base Color'])
    grain=group.nodes.new('ShaderNodeTexNoise');grain.inputs['Scale'].default_value=22.
    group.links.new(geom.outputs['Position'],grain.inputs['Vector'])
    ground_rough=_map_range(group,grain.outputs['Fac'],0,1,.68,.82,interp='LINEAR')
    group.links.new(_lerp_scalar(group,ground_rough,final_rough,vert_wall),gout.inputs['Roughness'])

    # 5. Ultra-fine dusk interior office pinpoints (6.5% ONLY on dark shaded vertical facades)
    win_pos = _vmath(group, "MULTIPLY", geom.outputs["Position"], (1.15, 1.15, 0.52))
    win_cell = _vmath(group, "FLOOR", win_pos)
    win_frac = _vmath(group, "FRACTION", win_pos)
    win_hash = group.nodes.new("ShaderNodeTexWhiteNoise")
    win_hash.noise_dimensions = "3D"
    group.links.new(win_cell, win_hash.inputs["Vector"])

    is_lit = _math(group, "LESS_THAN", win_hash.outputs["Value"], L["window_lit_ratio"])
    wf_xyz = group.nodes.new("ShaderNodeSeparateXYZ")
    group.links.new(win_frac, wf_xyz.inputs["Vector"])
    wz = _math(group, "MULTIPLY",
               _math(group, "GREATER_THAN", wf_xyz.outputs["Z"], 0.24),
               _math(group, "LESS_THAN", wf_xyz.outputs["Z"], 0.76))
    wx = _math(group, "MULTIPLY",
               _math(group, "GREATER_THAN", wf_xyz.outputs["X"], 0.20),
               _math(group, "LESS_THAN", wf_xyz.outputs["X"], 0.80))
    wy = _math(group, "MULTIPLY",
               _math(group, "GREATER_THAN", wf_xyz.outputs["Y"], 0.20),
               _math(group, "LESS_THAN", wf_xyz.outputs["Y"], 0.80))
    wh = _lerp_scalar(group, wx, wy, abs_nx)
    win_aperture = _math(group, "MULTIPLY", wz, wh)

    dark_win = _map_range(group, luma, 0.02, 0.18, 1.0, 0.0)
    sun_vec = tuple(_sun_vector())
    sun_ndot = _vmath(group, "DOT_PRODUCT", geom.outputs["Normal"], sun_vec)
    shaded_wall = _map_range(group, sun_ndot, -0.14, 0.06, 1.0, 0.0)
    strict_vert = _map_range(group, abs_nz, 0.12, 0.28, 1.0, 0.0)
    above_podium = _map_range(group, sep_p.outputs["Z"], 15.0, 28.0, 0.0, 1.0)
    cam_data = group.nodes.new("ShaderNodeCameraData")
    dist_gate = _map_range(group, cam_data.outputs["View Distance"], 95.0, 175.0, 0.0, 1.0)

    wh_rgb = group.nodes.new("ShaderNodeSeparateColor")
    wh_rgb.mode = "RGB"
    group.links.new(win_hash.outputs["Color"], wh_rgb.inputs["Color"])
    cool_pick = _math(group, "LESS_THAN", wh_rgb.outputs["Red"], 0.22)
    em_col = group.nodes.new("ShaderNodeMixRGB")
    em_col.inputs[1].default_value = L["window_warm_color"]
    em_col.inputs[2].default_value = L["window_cool_color"]
    group.links.new(cool_pick, em_col.inputs[0])
    group.links.new(em_col.outputs["Color"], gout.inputs["Emission Color"])

    dimmer = _map_range(group, wh_rgb.outputs["Green"], 0.0, 1.0, 0.30, 1.0, interp="LINEAR")
    lit_gate = is_lit
    for factor in (win_aperture, dark_win, shaded_wall, strict_vert, above_podium,
                   not_green, dist_gate, dimmer, L["window_emission_strength"]):
        lit_gate = _math(group, "MULTIPLY", lit_gate, factor)
    group.links.new(lit_gate, gout.inputs["Emission Strength"])
    return group


def load_hongkong_city():
    """Assemble exclusively the measured, textured geometry listed in the shot manifest."""
    manifest = resolve_asset_path("3d/hongkong/manifest.json")
    catalog = json.loads(manifest.read_text("utf-8"))
    if catalog.get("tier") != 1 or not catalog.get("models"):
        raise ValueError("This shot requires the prepared Hong Kong Planning Department model catalog")
    objects = []
    footprints = []
    total_photos = 0
    import numpy as np
    route_file=Path(__file__).with_name('spiral_motion.npz')
    if route_file.exists():
        with np.load(route_file) as motion:route_data=motion['positions']
    else:
        route=json.loads(Path(__file__).with_name('urban_route.json').read_text('utf-8'))
        route_data=np.array(route['approach']['points']+route['west']['points'])
    for entry in catalog["models"]:
        path = manifest.parent / entry["path"]
        # Distance is to the entire approved route, not to a Central landmark.
        bounds=entry['bounds_hk1980'];origin=L['hk1980_origin']
        lo=np.array(bounds[:2])-np.array(origin[:2]);hi=np.array(bounds[2:4])-np.array(origin[:2])
        near_route=bool(np.min(np.linalg.norm(np.maximum(np.maximum(lo-route_data[:,:2],route_data[:,:2]-hi),0),axis=1))<=500)
        full=manifest.parent/'official/full_detail'/(entry['id']+'.blend')
        if (near_route or entry['id'].startswith('tile_+')) and full.exists():path=full
        if path.suffix == ".blend":
            with bpy.data.libraries.load(str(path)) as (available, loaded):
                loaded.objects = available.objects
            imported = [ob for ob in loaded.objects if ob]
            for ob in imported:
                bpy.context.collection.objects.link(ob)
        else:
            before = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=str(path), import_pack_images=True)
            imported = list(set(bpy.data.objects) - before)
        meshes = [ob for ob in imported if ob.type == "MESH"]
        if not meshes:
            raise ValueError(f"No renderable mesh in {entry['id']}")
        offset = Vector(tuple(a - b for a, b in zip(entry["offset"], L["hk1980_origin"])))
        for ob in imported:
            if ob.parent is None:
                ob.location += offset
        photos = {node.image for ob in meshes for mat in ob.data.materials if mat and mat.use_nodes
                  for node in mat.node_tree.nodes if node.type == "TEX_IMAGE" and node.image}
        if not photos or any(not im.packed_file for im in photos):
            raise ValueError(f"Missing embedded photograph in {entry['id']}")
        for im in photos:
            im.colorspace_settings.name = "sRGB"
            if not near_route and entry["detail"] == "context" and max(im.size) > L["context_texture_edge"]:
                scale = L["context_texture_edge"] / max(im.size)
                im.scale(*(max(1, round(v * scale)) for v in im.size))
        # 8GB still-review budget: retain all restored geometry and source files.
        # Only the newly restored distant Kowloon/western libraries get 4K
        # in-memory image copies; accepted CWB images/sharp caches stay untouched.
        if entry['id'].startswith('tile_+') or entry['id'] in {'tile_7_27','tile_9_28'}:
            for im in list(photos):
                if max(im.size)<=4096:continue
                original_size=list(im.size);ratio=4096/max(im.size)
                _=im.pixels[0]  # materialize the packed buffer before scaling
                im.scale(*(max(1,round(v*ratio)) for v in original_size));im.update();im.pack()
                assert max(im.size)==4096,'Render mip did not resize the image buffer'
                print('[REVIEW MIP]',entry['id'],original_size,'to',list(im.size),'source file unchanged',flush=True)
        total_photos += len(photos)
        for ob in meshes:
            ob["survey_tile"] = entry["id"]
            if near_route:
                for modifier in list(ob.modifiers):
                    if modifier.type=='DECIMATE':ob.modifiers.remove(modifier)
                for mat in ob.data.materials:
                    if mat and mat.use_nodes:
                        for node in mat.node_tree.nodes:
                            if node.type=='TEX_IMAGE' and node.image:
                                node.interpolation='Linear'
                                cache=manifest.parent/'textures_sharp'/entry['id']/(Path(node.image.filepath).stem+'.png')
                                if cache.exists():node.image=bpy.data.images.load(str(cache),check_existing=True)
                                node.image.colorspace_settings.name='sRGB'
        objects.extend(meshes)
        footprints.append((entry, meshes))
    bpy.context.view_layer.update()
    for entry, meshes in footprints:
        bounds = entry["bounds_hk1980"]
        x, y, _ = L["hk1980_origin"]
        for ob in meshes:
            corners = [ob.matrix_world @ Vector(p) for p in ob.bound_box]
            cx = x + (min(p.x for p in corners) + max(p.x for p in corners)) * .5
            cy = y + (min(p.y for p in corners) + max(p.y for p in corners)) * .5
            if not (bounds[0] - 1 <= cx <= bounds[2] + 1 and bounds[1] - 1 <= cy <= bounds[3] + 1):
                raise ValueError(f"Misregistered tile {entry['id']}: {(cx, cy)} vs {bounds}")

    surfaces = {m for ob in objects for m in ob.data.materials if m and m.use_nodes}
    island_mats = {m for ob in objects if not ob["survey_tile"].startswith("tile_+")
                   for m in ob.data.materials if m}
    apron_tiles = {"tile_7_28", "tile_8_29"} | {f"tile_{col}_31" for col in range(10, 19)}
    raised_aprons = {m for ob in objects if ob["survey_tile"] in apron_tiles
                     for m in ob.data.materials if m}
    coast = island_shoreline()
    pbr = city_pbr_group()
    upgraded_mats = 0
    for mat in surfaces:
        tree = mat.node_tree
        for shader in [node for node in tree.nodes if node.type == "BSDF_PRINCIPLED"]:
            shader.inputs["Metallic"].default_value = 0.0
            shader.inputs["Coat Roughness"].default_value = L["glass_coat_roughness"]
            if mat in island_mats:
                opacity = tree.nodes.new("ShaderNodeGroup")
                opacity.node_tree = coast
                if mat in raised_aprons:
                    opacity.inputs["Offshore ceiling"].default_value = 90.0
                tree.links.new(opacity.outputs[0], shader.inputs["Alpha"])
            color = shader.inputs["Base Color"]
            tex_node = (color.links[0].from_node if color.is_linked and color.links[0].from_node.type == "TEX_IMAGE"
                        else next((n for n in tree.nodes if n.type == "TEX_IMAGE" and n.image), None))
            if tex_node is not None:
                enhancer = tree.nodes.new("ShaderNodeGroup")
                enhancer.node_tree = pbr
                tree.links.new(tex_node.outputs["Color"], enhancer.inputs["Photo"])
                tree.links.new(enhancer.outputs["Base Color"], shader.inputs["Base Color"])
                tree.links.new(enhancer.outputs["Roughness"], shader.inputs["Roughness"])
                tree.links.new(enhancer.outputs["Specular"], shader.inputs["Specular IOR Level"])
                tree.links.new(enhancer.outputs["Coat Weight"], shader.inputs["Coat Weight"])
                tree.links.new(enhancer.outputs["Normal"], shader.inputs["Normal"])
                tree.links.new(enhancer.outputs["Coat Normal"], shader.inputs["Coat Normal"])
                if L["window_emission_strength"] > 0.0 and L["window_lit_ratio"] > 0.0:
                    tree.links.new(enhancer.outputs["Emission Color"], shader.inputs["Emission Color"])
                    tree.links.new(enhancer.outputs["Emission Strength"], shader.inputs["Emission Strength"])
                else:
                    shader.inputs["Emission Strength"].default_value = 0.0
                upgraded_mats += 1
            else:
                shader.inputs["Base Color"].default_value = (0.14, 0.16, 0.19, 1.0)
                shader.inputs["Roughness"].default_value = 0.45

    stats = dict(
        official_tiles=len(catalog["models"]), obj_tiles=catalog["obj_tiles"],
        context_tiles=catalog["context_tiles"], meshes=len(objects),
        photo_atlases=total_photos, pbr_materials=upgraded_mats,
    )
    stats["polygons"] = sum(len(ob.data.polygons) for ob in objects)
    stats["triangles"] = sum(len(ob.data.loops) - 2 * len(ob.data.polygons) for ob in objects)
    print("[HK CITY]", stats, flush=True)
    return objects, stats


def prepare_single_original_ifc(city):
    """Keep one measured IFC exterior and protect all original geometry below Z40."""
    from ifc_single_original import build_single_original_ifc
    pbr=bpy.data.node_groups.get('HK City | Photogrammetry PBR')
    return build_single_original_ifc(city,pbr if pbr is not None else city_pbr_group())


def clean_photogrammetry_spikes(objects):
    """Strip shredded high-altitude boundary ribbons & floating spike scraps in memory after BVH."""
    x0, y0, x1, y1, z_cut = L["spike_crop_box"]
    removed_faces = 0
    touched_tiles = []
    for ob in objects:
        if ob.get('survey_tile','').startswith('tile_+'):
            continue
        if ob.name.startswith("node"):
            continue
        # Both original sheets contain the real Two IFC tower. The former
        # seam rectangle enclosed its complete facade and crown.
        preserve_ifc=ob["survey_tile"] in {"tile_20_28", "tile_20_29"}
        if preserve_ifc:
            print(f"[LANDMARK RESTORED] {ob['survey_tile']} retains the original Two IFC mesh",flush=True)
        mw = ob.matrix_world
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bad = []
        for f in bm.faces:
            vws = [mw @ v.co for v in f.verts]
            if preserve_ifc and any(80<=p.x<=175 and 100<=p.y<=215 for p in vws):
                continue
            zs = [p.z for p in vws]
            max_z, min_z = max(zs), min(zs)
            if max_z <= z_cut:
                continue
            cx = sum(p.x for p in vws) / len(vws)
            cy = sum(p.y for p in vws) / len(vws)
            in_seam_box = (x0 <= cx <= x1 and y0 <= cy <= y1)
            edges = [(vws[i] - vws[(i + 1) % len(vws)]).length for i in range(len(vws))]
            extreme_sliver = (max(edges) > 85.0 and (max_z - min_z) > 65.0)
            if in_seam_box or extreme_sliver:
                bad.append(f)
        if bad:
            bmesh.ops.delete(bm, geom=bad, context="FACES")
            loose_verts = [v for v in bm.verts if not v.link_faces]
            if loose_verts:
                bmesh.ops.delete(bm, geom=loose_verts, context="VERTS")
            bm.to_mesh(ob.data)
            ob.data.update()
            removed_faces += len(bad)
            touched_tiles.append((ob["survey_tile"], len(bad)))
        bm.free()
    print(f"[HK CLEAN] removed_spike_faces={removed_faces} tiles={touched_tiles}", flush=True)
    return removed_faces


def complete_boc_masts(city):
    """Anchor the two missing mast details to the existing photographed roof."""
    from mathutils.bvhtree import BVHTree
    # Restrict the roof query to the measured BOC sheet.
    source=next(ob for ob in city if ob["survey_tile"]=="tile_21_26")
    import numpy as np
    coords=np.empty(len(source.data.vertices)*3,np.float32)
    source.data.vertices.foreach_get("co",coords)
    coords=coords.reshape(-1,3)
    matrix=np.array(source.matrix_world,dtype=float)
    coords=coords @ matrix[:3,:3].T+matrix[:3,3]
    offset=coords[:,:2]-np.array((344.32,-479.99))
    u=offset @ np.array((.9617,-.2741))
    v=offset @ np.array((-.2756,-.9613))
    footprint=coords[(u>=0)&(u<=53.2)&(v>=0)&(v<=53.2)]
    ground=float(footprint[:,2].min())
    source.data.calc_loop_triangles()
    tree=BVHTree.FromPolygons([source.matrix_world @ v.co for v in source.data.vertices],
                             [tuple(t.vertices) for t in source.data.loop_triangles],all_triangles=True)
    paint=material("BOC | satin aluminium mast",(.67,.68,.65),.46,.12)
    added=[]
    for index,(x,y) in enumerate(((354.,-527.),(365.,-530.)),1):
        roof=tree.ray_cast(Vector((x,y,450)),Vector((0,0,-1)))[0]
        if roof is None or roof.z<290:
            raise ValueError("BOC mast anchor does not meet the measured roof")
        bottom=roof.z-.4
        top=ground+367.4
        mesh=bpy.data.meshes.new(f"BOC mast {index}")
        bm=bmesh.new()
        bmesh.ops.create_cone(bm,cap_ends=True,cap_tris=False,segments=16,
                             radius1=.47,radius2=.16,depth=top-bottom)
        bm.to_mesh(mesh)
        bm.free()
        mast=bpy.data.objects.new(f"BOC | roof mast {index}",mesh)
        bpy.context.collection.objects.link(mast)
        mast.location=(x,y,(bottom+top)/2)
        mesh.materials.append(paint)
        mast["survey_tile"]="BOC_mast_detail"
        added.append(mast)
        print(f"[BOC DETAIL] mast={index} roof={roof.z:.3f} base_datum={ground:.3f} "
              f"tip={top:.3f} total_height=367.4",flush=True)
    return added


def harbour_ferry(scene, count):
    """A double-ended, two-deck harbour ferry for scale in the final wide shot."""
    hull = material("Ferry | bottle green hull", (.027, .14, .105), .35)
    trim = material("Ferry | painted cream", (.76, .73, .62), .52)
    glass = material("Ferry | blue shaded windows", (.036, .096, .105), .18)
    verts, faces, slots = [], [], []

    def body(rings, slot):
        start = len(verts)
        for length, beam, z in rings:
            for x, y in ((1, 0), (.88, .72), (.65, 1), (-.65, 1), (-.88, .72),
                         (-1, 0), (-.88, -.72), (-.65, -1), (.65, -1), (.88, -.72)):
                verts.append((x * length, y * beam, z))
        for r in range(len(rings) - 1):
            for i in range(10):
                a = start + 10 * r
                j = (i + 1) % 10
                faces.append((a + i, a + j, a + 10 + j, a + 10 + i))
                slots.append(slot)
        top = start + 10 * (len(rings) - 1)
        faces.append(tuple(range(top, top + 10)))
        slots.append(slot)

    body([(14, 3.1, -.8), (17, 4.4, 1.5), (16.8, 4.4, 2.0)], 0)
    for z, length in ((2.0, 15.2), (4.35, 12.9)):
        body([(length, 3.9, z), (length, 3.9, z + .55)], 1)
        body([(length - .15, 3.65, z + .55), (length - .35, 3.55, z + 1.95)], 2)
        for x in range(-8, 9, 2):
            for side in (-1, 1):
                base = len(verts)
                verts.extend([(x + dx, side * y, h) for dx, y, h in
                              ((-.09, 3.69, z + .54), (.09, 3.69, z + .54),
                               (.09, 3.59, z + 1.96), (-.09, 3.59, z + 1.96))])
                faces.append(tuple(range(base, base + 4)))
                slots.append(1)
        body([(length + .15, 4.05, z + 1.97), (length + .15, 4.05, z + 2.23)], 1)
    mesh = bpy.data.meshes.new("Double-ended passenger ferry")
    mesh.from_pydata(verts, [], faces)
    for mat in (hull, trim, glass):
        mesh.materials.append(mat)
    mesh.polygons.foreach_set("material_index", slots)
    ferry = bpy.data.objects.new("Harbour ferry | 34 m", mesh)
    scene.collection.objects.link(ferry)
    ferry.rotation_euler.z = math.radians(12)
    wz = L["water_level_m"]
    for frame, x, y in ((1, -3160, 404), (count, -3055, 426)):
        ferry.location = (x, y, wz)
        ferry.keyframe_insert(data_path="location", frame=frame)


def harbour(scene, count):
    sun_vec = _sun_vector()
    nishita_rot_deg = math.degrees(math.atan2(-sun_vec.x, -sun_vec.y))
    sky = setup_nishita_sky(scene, L["sun_elevation"], nishita_rot_deg, L["air_density"], L["dust_density"])
    sky.sun_size = math.radians(L["sun_size"])
    sky.sun_intensity = L["solar_disc_strength"]
    sky.sun_disc = False

    key = bpy.data.lights.new("Western sun", "SUN")
    key.energy = L["sun_energy"]
    key.color = L["key_color"]
    key.angle = math.radians(L["sun_size"])
    obj = bpy.data.objects.new("Western sun", key)
    scene.collection.objects.link(obj)
    obj.rotation_euler = (-sun_vec).to_track_quat("-Z", "Y").to_euler()

    world = scene.world.node_tree
    background = world.nodes.get("Background")
    background.inputs["Strength"].default_value = L["sky_strength"]

    tc = world.nodes.new("ShaderNodeTexCoord")
    ray = tc.outputs["Generated"]
    sun_dot = _vmath(world, "DOT_PRODUCT", ray, tuple(sun_vec))

    elevation = world.nodes.new("ShaderNodeSeparateXYZ")
    world.links.new(ray, elevation.inputs["Vector"])
    dz = elevation.outputs["Z"]

    # 1. Directional golden coastal horizon mist blended onto Nishita sky dome FIRST
    hz_az = _map_range(world, sun_dot, -0.40, 0.92, 0.0, 1.0)
    hz_color = world.nodes.new("ShaderNodeMixRGB")
    hz_color.inputs[1].default_value = L["horizon_cool_radiance"]
    hz_color.inputs[2].default_value = L["horizon_radiance"]
    world.links.new(hz_az, hz_color.inputs[0])

    haze = _map_range(world, dz, -0.012, 0.125, 0.0, 1.0)
    clear_sky = world.nodes.new("ShaderNodeMixRGB")
    world.links.new(haze, clear_sky.inputs[0])
    world.links.new(hz_color.outputs["Color"], clear_sky.inputs[1])
    world.links.new(sky.outputs["Color"], clear_sky.inputs[2])

    # 2. Perspective-foreshortened high-altitude golden sunset fire clouds OVER the sky dome
    denom = _math(world, "ADD", _math(world, "MAXIMUM", dz, 0.0), 0.075)
    cu = _math(world, "DIVIDE", elevation.outputs["X"], denom)
    cv = _math(world, "DIVIDE", elevation.outputs["Y"], denom)
    cloud_uv = world.nodes.new("ShaderNodeCombineXYZ")
    world.links.new(cu, cloud_uv.inputs["X"])
    world.links.new(cv, cloud_uv.inputs["Y"])

    uv_macro = _vmath(world, "MULTIPLY", cloud_uv.outputs["Vector"], (0.42, 1.05, 1.0))
    n_macro = world.nodes.new("ShaderNodeTexNoise")
    n_macro.inputs["Scale"].default_value = L["cloud_scales"][0]
    n_macro.inputs["Detail"].default_value = 5.5
    n_macro.inputs["Roughness"].default_value = 0.60
    n_macro.inputs["Distortion"].default_value = 0.28
    world.links.new(uv_macro, n_macro.inputs["Vector"])

    uv_wispy = _vmath(world, "ADD",
                      _vmath(world, "MULTIPLY", cloud_uv.outputs["Vector"], (0.72, 2.75, 1.0)),
                      (4.1, -2.3, 0.0))
    n_wispy = world.nodes.new("ShaderNodeTexNoise")
    n_wispy.inputs["Scale"].default_value = L["cloud_scales"][1]
    n_wispy.inputs["Detail"].default_value = 7.5
    n_wispy.inputs["Roughness"].default_value = 0.68
    n_wispy.inputs["Distortion"].default_value = 0.45
    world.links.new(uv_wispy, n_wispy.inputs["Vector"])

    raw_cloud = _math(world, "ADD",
                      _math(world, "MULTIPLY", n_macro.outputs["Fac"], 0.60),
                      _math(world, "MULTIPLY", n_wispy.outputs["Fac"], 0.40))
    cloud_ramp = world.nodes.new("ShaderNodeValToRGB")
    cloud_ramp.color_ramp.interpolation = "EASE"
    cloud_ramp.color_ramp.elements[0].position = 0.43
    cloud_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    cloud_ramp.color_ramp.elements[1].position = 0.69
    cloud_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    world.links.new(raw_cloud, cloud_ramp.inputs["Fac"])

    alt_low = _map_range(world, dz, 0.015, 0.068, 0.0, 1.0)
    alt_high = _map_range(world, dz, 0.52, 0.92, 1.0, 0.35)
    cloud_alpha = _math(world, "MULTIPLY",
                        _math(world, "MULTIPLY", cloud_ramp.outputs["Color"], alt_low),
                        _math(world, "MULTIPLY", alt_high, L["cloud_opacity"]), clamp=True)

    # Chromatic fire-cloud gradient: blazing amber-orange near sun -> rose-violet -> twilight blue
    sun_prox = _map_range(world, sun_dot, -0.30, 0.95, 0.0, 1.0, interp="LINEAR")
    fire_ramp = world.nodes.new("ShaderNodeValToRGB")
    fire_ramp.color_ramp.interpolation = "EASE"
    fire_ramp.color_ramp.elements[0].position = 0.0
    fire_ramp.color_ramp.elements[0].color = L["cloud_cool_color"]
    fire_ramp.color_ramp.elements[1].position = 1.0
    fire_ramp.color_ramp.elements[1].color = L["cloud_warm_color"]
    e_rose = fire_ramp.color_ramp.elements.new(0.40)
    e_rose.color = L["cloud_rose_color"]
    e_mid = fire_ramp.color_ramp.elements.new(0.72)
    e_mid.color = L["cloud_mid_color"]
    world.links.new(sun_prox, fire_ramp.inputs["Fac"])

    # Rim-lit thin cloud wisps glow blazing gold while thicker cloud cores show twilight relief
    rim_gain = _math(world, "SUBTRACT", 1.32, _math(world, "MULTIPLY", cloud_ramp.outputs["Color"], 0.52))
    cloud_radiance = world.nodes.new("ShaderNodeMixRGB")
    cloud_radiance.blend_type = "MULTIPLY"
    cloud_radiance.inputs[0].default_value = 1.0
    world.links.new(fire_ramp.outputs["Color"], cloud_radiance.inputs[1])
    world.links.new(rim_gain, cloud_radiance.inputs[2])

    sky_with_clouds = world.nodes.new("ShaderNodeMixRGB")
    world.links.new(cloud_alpha, sky_with_clouds.inputs[0])
    world.links.new(clear_sky.outputs["Color"], sky_with_clouds.inputs[1])
    world.links.new(cloud_radiance.outputs["Color"], sky_with_clouds.inputs[2])
    base = sky_with_clouds.outputs["Color"]

    # 3. Soft multi-stage solar aureole, corona & feathered solar orb
    for spread, inner_ratio, color in (
        (16.0, 0.06, L["sun_aureole"]),
        (3.5, 0.14, L["sun_corona"]),
        (L["sun_size"] * 0.62, 0.48, L["disc_radiance"]),
    ):
        falloff = _map_range(world, sun_dot,
                             cos(math.radians(spread)),
                             cos(math.radians(spread * inner_ratio)), 0.0, 1.0)
        add = world.nodes.new("ShaderNodeMixRGB")
        add.blend_type = "ADD"
        world.links.new(falloff, add.inputs[0])
        world.links.new(base, add.inputs[1])
        add.inputs[2].default_value = (*color, 1.0)
        base = add.outputs["Color"]
    world.links.new(base, background.inputs["Color"])

    # Cool sapphire hemispherical skylight fill in shaded canyons (diffuse transport only)
    light_path = world.nodes.new("ShaderNodeLightPath")
    fill = world.nodes.new("ShaderNodeBackground")
    fill.inputs["Color"].default_value = L["diffuse_sky_fill"]
    fill.inputs["Strength"].default_value = 1.05
    extra = world.nodes.new("ShaderNodeAddShader")
    world.links.new(background.outputs[0], extra.inputs[0])
    world.links.new(fill.outputs[0], extra.inputs[1])
    transport = world.nodes.new("ShaderNodeMixShader")
    world.links.new(light_path.outputs["Is Diffuse Ray"], transport.inputs[0])
    world.links.new(background.outputs[0], transport.inputs[1])
    world.links.new(extra.outputs[0], transport.inputs[2])
    output = next(n for n in world.nodes if n.type == "OUTPUT_WORLD")
    world.links.new(transport.outputs[0], output.inputs["Surface"])

    fog = add_volume_box("Dusk air over Kowloon", (14000, 1500, 360), (0, 2250, 175), L["mist_density"], .55)
    fog.data.materials[0].node_tree.nodes.get("Principled Volume").inputs["Color"].default_value = L["mist_color"]

    # Silky 3-scale Victoria Harbour water surface with rich broken-gold wavelets
    m = material("Harbour | wind against tide", L["water_color"], L["water_roughness"], 0.24)
    t = m.node_tree
    p = t.nodes.get("Principled BSDF")
    p.inputs["IOR"].default_value = 1.333
    p.inputs["Specular IOR Level"].default_value = 0.65
    p.inputs["Coat Weight"].default_value = L["water_coat_weight"]
    p.inputs["Coat Roughness"].default_value = L["water_coat_roughness"]

    geomnode = t.nodes.new("ShaderNodeNewGeometry")
    wave_aniso = ((0.40, 1.38, 1.0), (0.48, 1.55, 1.0), (0.60, 1.90, 1.0))
    wave_dist = (1.95, 0.38, 0.075)
    last = None
    for i, scale_value in enumerate(L["wave_scales"]):
        stretch = _vmath(t, "MULTIPLY", geomnode.outputs["Position"], wave_aniso[i])
        n = t.nodes.new("ShaderNodeTexNoise")
        n.noise_dimensions = "4D"
        n.inputs["Scale"].default_value = scale_value
        n.inputs["Detail"].default_value = 3.0
        n.inputs["Roughness"].default_value = 0.55
        t.links.new(stretch, n.inputs["Vector"])
        for f, v in ((1, 0.1), (count, 2.2 + i * 0.85)):
            n.inputs["W"].default_value = v
            n.inputs["W"].keyframe_insert(data_path="default_value", frame=f)
        b = t.nodes.new("ShaderNodeBump")
        b.inputs["Strength"].default_value = L["water_bump"][i]
        b.inputs["Distance"].default_value = wave_dist[i]
        t.links.new(n.outputs["Fac"], b.inputs["Height"])
        if last:
            t.links.new(last, b.inputs["Normal"])
        last = b.outputs["Normal"]
    t.links.new(last, p.inputs["Normal"])
    t.links.new(last, p.inputs["Coat Normal"])

    # Seamless directional horizon melt on distant water
    distance = t.nodes.new("ShaderNodeCameraData")
    veil = _map_range(t, distance.outputs["View Distance"], 2800.0, 11500.0, 0.0, 1.0)
    neg_inc = _vmath(t, "SCALE", geomnode.outputs["Incoming"], -1.0)
    w_sun_dot = _vmath(t, "DOT_PRODUCT", neg_inc, tuple(sun_vec))
    w_az = _map_range(t, w_sun_dot, -0.40, 0.92, 0.0, 1.0)
    w_hz_col = t.nodes.new("ShaderNodeMixRGB")
    w_hz_col.inputs[1].default_value = L["horizon_cool_radiance"]
    w_hz_col.inputs[2].default_value = L["horizon_radiance"]
    t.links.new(w_az, w_hz_col.inputs[0])

    horizon_light = t.nodes.new("ShaderNodeEmission")
    t.links.new(w_hz_col.outputs["Color"], horizon_light.inputs["Color"])
    horizon_light.inputs["Strength"].default_value = L["sky_strength"]
    horizon_water = t.nodes.new("ShaderNodeMixShader")
    t.links.new(veil, horizon_water.inputs[0])
    t.links.new(p.outputs[0], horizon_water.inputs[1])
    t.links.new(horizon_light.outputs[0], horizon_water.inputs[2])
    t.links.new(horizon_water.outputs[0], next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"])

    s = L["water_span_m"] / 2
    wz = L["water_level_m"]
    mesh = bpy.data.meshes.new("Water at harbour datum")
    mesh.from_pydata([(-s - 2100, -s, wz), (s - 2100, -s, wz), (s - 2100, s, wz), (-s - 2100, s, wz)],
                     [], [(0, 1, 2, 3)])
    mesh.materials.append(m)
    water = bpy.data.objects.new("Victoria Harbour | tidal surface", mesh)
    scene.collection.objects.link(water)
    harbour_ferry(scene, count)

    comp = setup_cinematic_compositor(scene, L["glare_threshold"], 7, .05)
    glow = next(n for n in comp.nodes if n.type == "GLARE")
    glow.inputs["Strength"].default_value = L["bloom_strength"]
    image = glow.inputs["Image"].links[0].from_socket
    lum = comp.nodes.new("CompositorNodeRGBToBW")
    comp.links.new(image, lum.inputs[0])

    def scalar(operation, source, value):
        node = comp.nodes.new("CompositorNodeMath")
        node.operation = operation
        comp.links.new(source, node.inputs[0])
        node.inputs[1].default_value = value
        return node.outputs[0]

    excess = scalar("MAXIMUM", scalar("SUBTRACT", lum.outputs[0], L["highlight_knee"]), 0.)
    divisor = scalar("ADD", scalar("DIVIDE", excess, L["highlight_limit"]), 1.)
    gain = comp.nodes.new("CompositorNodeMath")
    gain.operation = "DIVIDE"
    gain.inputs[0].default_value = 1.
    comp.links.new(divisor, gain.inputs[1])
    compress = comp.nodes.new("CompositorNodeMixRGB")
    compress.blend_type = "MULTIPLY"
    compress.inputs[0].default_value = 1.
    comp.links.new(image, compress.inputs[1])
    comp.links.new(gain.outputs[0], compress.inputs[2])
    comp.links.new(compress.outputs[0], glow.inputs["Image"])
    scene["cg_exposure"] = L["exposure"]
