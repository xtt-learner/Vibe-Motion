"""Procedural PBR factories using object coordinates; colors are linear RGB(A)."""
import bpy


def _rgba(color):
    return (*color[:3], color[3] if len(color) > 3 else 1.0)


def _base(name, color):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    tree = material.node_tree
    tree.nodes.clear()
    shader = tree.nodes.new("ShaderNodeBsdfPrincipled")
    shader.inputs["Base Color"].default_value = _rgba(color)
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(shader.outputs["BSDF"], output.inputs["Surface"])
    coord = tree.nodes.new("ShaderNodeTexCoord")
    return material, tree, shader, coord.outputs["Object"]


def _noise(tree, coord, scale, detail=4):
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = detail
    tree.links.new(coord, noise.inputs["Vector"])
    return noise.outputs["Fac"]


def _ramp(tree, value, low, high, positions=(0.25, 0.75)):
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    for element, color, position in zip(ramp.color_ramp.elements, (low, high), positions):
        element.color, element.position = _rgba(color), position
    tree.links.new(value, ramp.inputs["Fac"])
    return ramp.outputs["Color"]


def _bump(tree, value, shader, strength=0.25, distance=0.07):
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = distance
    tree.links.new(value, bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])


def make_weathered_stone(name, base_color=(0.18, 0.22, 0.28), roughness_range=(0.55, 0.95), moss_amount=0.0):
    material, tree, shader, coord = _base(name, base_color)
    noise = _noise(tree, coord, 2.5, 5)
    voronoi = tree.nodes.new("ShaderNodeTexVoronoi")
    voronoi.inputs["Scale"].default_value = 24
    tree.links.new(coord, voronoi.inputs["Vector"])
    relief = tree.nodes.new("ShaderNodeMath")
    relief.operation = "MULTIPLY"
    tree.links.new(noise, relief.inputs[0])
    tree.links.new(voronoi.outputs["Distance"], relief.inputs[1])
    _bump(tree, relief.outputs[0], shader)
    rough = _ramp(tree, noise, (roughness_range[0],) * 3, (roughness_range[1],) * 3)
    tree.links.new(rough, shader.inputs["Roughness"])
    color = _ramp(tree, noise, tuple(c * 0.32 for c in base_color[:3]), base_color)
    ao = tree.nodes.new("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value = 1.2
    ao.only_local = True
    dirty = tree.nodes.new("ShaderNodeMixRGB")
    dirty.blend_type = "MULTIPLY"
    dirty.inputs[0].default_value = 0.7
    tree.links.new(color, dirty.inputs[1])
    tree.links.new(ao.outputs["Color"], dirty.inputs[2])
    if moss_amount > 0:
        moss = tree.nodes.new("ShaderNodeMixRGB")
        mask = tree.nodes.new("ShaderNodeMath")
        mask.operation = "LESS_THAN"
        mask.inputs[1].default_value = min(1, moss_amount)
        tree.links.new(noise, mask.inputs[0])
        tree.links.new(mask.outputs[0], moss.inputs[0])
        tree.links.new(dirty.outputs[0], moss.inputs[1])
        moss.inputs[2].default_value = (0.06, 0.12, 0.025, 1)
        tree.links.new(moss.outputs[0], shader.inputs["Base Color"])
    else:
        tree.links.new(dirty.outputs[0], shader.inputs["Base Color"])
    return material


def make_worn_metal(name, base_color=(0.2, 0.24, 0.3), edge_wear=0.4):
    """Pointiness edge wear is Cycles-only and needs a sufficiently detailed mesh."""
    material, tree, shader, coord = _base(name, base_color)
    shader.inputs["Metallic"].default_value = 1
    shader.inputs["Anisotropic"].default_value = 0.45
    mapping = tree.nodes.new("ShaderNodeVectorMath")
    mapping.operation = "MULTIPLY"
    mapping.inputs[1].default_value = (2, 2, 180)
    tree.links.new(coord, mapping.inputs[0])
    brushed = _noise(tree, mapping.outputs[0], 3)
    _bump(tree, brushed, shader, strength=0.12, distance=0.008)
    geometry = tree.nodes.new("ShaderNodeNewGeometry")
    wear = _ramp(tree, geometry.outputs["Pointiness"], (0.0,) * 3, (min(1, max(0, edge_wear)),) * 3, (0.48, 0.55))
    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.inputs[1].default_value = _rgba(base_color)
    mix.inputs[2].default_value = (0.65, 0.7, 0.75, 1)
    tree.links.new(wear, mix.inputs[0])
    tree.links.new(mix.outputs[0], shader.inputs["Base Color"])
    rough = _ramp(tree, brushed, (0.2,) * 3, (0.5,) * 3)
    tree.links.new(rough, shader.inputs["Roughness"])
    return material


def make_wet_ground(name, base_color=(0.025, 0.04, 0.065)):
    material, tree, shader, coord = _base(name, base_color)
    pools = _noise(tree, coord, 0.35, 3)
    rough = _ramp(tree, pools, (0.045,) * 3, (0.68,) * 3, (0.42, 0.6))
    tree.links.new(rough, shader.inputs["Roughness"])
    shader.inputs["Coat Weight"].default_value = 0.65
    shader.inputs["Coat Roughness"].default_value = 0.07
    _bump(tree, _noise(tree, coord, 28, 2), shader, strength=0.15, distance=0.015)
    return material


def make_procedural_windows(name, emission_color=(1.0, 0.5, 0.12), strength=8.0, lit_ratio=0.35):
    """Quantized object-space cells, hashed per cell, with inset window margins."""
    material, tree, shader, coord = _base(name, (0.012, 0.02, 0.035))
    shader.inputs["Roughness"].default_value = 0.3
    scale = tree.nodes.new("ShaderNodeVectorMath")
    scale.operation = "MULTIPLY"
    scale.inputs[1].default_value = (2, 2, 2.8)
    tree.links.new(coord, scale.inputs[0])
    floor = tree.nodes.new("ShaderNodeVectorMath")
    floor.operation = "FLOOR"
    tree.links.new(scale.outputs[0], floor.inputs[0])
    white = tree.nodes.new("ShaderNodeTexWhiteNoise")
    tree.links.new(floor.outputs[0], white.inputs["Vector"])
    lit = tree.nodes.new("ShaderNodeMath")
    lit.operation = "LESS_THAN"
    lit.inputs[1].default_value = min(1, max(0, lit_ratio))
    tree.links.new(white.outputs["Value"], lit.inputs[0])
    fraction = tree.nodes.new("ShaderNodeVectorMath")
    fraction.operation = "FRACTION"
    tree.links.new(scale.outputs[0], fraction.inputs[0])
    separate = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(fraction.outputs[0], separate.inputs[0])
    # Z is vertical. Select the varying horizontal coordinate per facade.
    borders = []
    for axis in ("X", "Y", "Z"):
        low = tree.nodes.new("ShaderNodeMath")
        low.operation = "GREATER_THAN"
        low.inputs[1].default_value = 0.12
        high = tree.nodes.new("ShaderNodeMath")
        high.operation = "LESS_THAN"
        high.inputs[1].default_value = 0.88
        tree.links.new(separate.outputs[axis], low.inputs[0])
        tree.links.new(separate.outputs[axis], high.inputs[0])
        band = tree.nodes.new("ShaderNodeMath")
        band.operation = "MULTIPLY"
        tree.links.new(low.outputs[0], band.inputs[0])
        tree.links.new(high.outputs[0], band.inputs[1])
        borders.append(band.outputs[0])
    normals = tree.nodes.new("ShaderNodeSeparateXYZ")
    texcoord = next(n for n in tree.nodes if n.type == "TEX_COORD")
    tree.links.new(texcoord.outputs["Normal"], normals.inputs[0])
    weight = tree.nodes.new("ShaderNodeMath")
    weight.operation = "ABSOLUTE"
    tree.links.new(normals.outputs["X"], weight.inputs[0])
    horizontal = tree.nodes.new("ShaderNodeMixRGB")
    tree.links.new(weight.outputs[0], horizontal.inputs[0])
    tree.links.new(borders[0], horizontal.inputs[1])
    tree.links.new(borders[1], horizontal.inputs[2])
    result = lit.outputs[0]
    for mask in (horizontal.outputs[0], borders[2]):
        mul = tree.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        tree.links.new(result, mul.inputs[0])
        tree.links.new(mask, mul.inputs[1])
        result = mul.outputs[0]
    power = tree.nodes.new("ShaderNodeMath")
    power.operation = "MULTIPLY"
    power.inputs[1].default_value = strength
    tree.links.new(result, power.inputs[0])
    shader.inputs["Emission Color"].default_value = _rgba(emission_color)
    tree.links.new(power.outputs[0], shader.inputs["Emission Strength"])
    return material
