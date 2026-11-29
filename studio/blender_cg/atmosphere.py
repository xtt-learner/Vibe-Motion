"""Physical sky, local environment maps and bounded volumetric atmosphere."""
import math
from pathlib import Path
import bpy


def _world(scene):
    if scene.world is None:
        scene.world = bpy.data.worlds.new("CG World")
    scene.world.use_nodes = True
    tree = scene.world.node_tree
    tree.nodes.clear()
    background = tree.nodes.new("ShaderNodeBackground")
    output = tree.nodes.new("ShaderNodeOutputWorld")
    tree.links.new(background.outputs[0], output.inputs["Surface"])
    return tree, background


def setup_nishita_sky(scene, sun_elevation_deg, sun_rotation_deg, air_density=1.5, dust_density=2.0):
    tree, background = _world(scene)
    sky = tree.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "NISHITA"
    sky.sun_elevation = math.radians(sun_elevation_deg)
    sky.sun_rotation = math.radians(sun_rotation_deg)
    sky.air_density, sky.dust_density = air_density, dust_density
    tree.links.new(sky.outputs["Color"], background.inputs["Color"])
    return sky


def setup_hdri_world(scene, hdri_path, strength=1.0, rotation_z_deg=0.0):
    path = Path(hdri_path).resolve()
    if not path.is_file() or path.suffix.lower() not in (".hdr", ".exr"):
        raise ValueError(f"Expected a local .hdr or .exr environment map: {path}")
    tree, background = _world(scene)
    coord = tree.nodes.new("ShaderNodeTexCoord")
    mapping = tree.nodes.new("ShaderNodeMapping")
    mapping.inputs["Rotation"].default_value[2] = math.radians(rotation_z_deg)
    texture = tree.nodes.new("ShaderNodeTexEnvironment")
    texture.image = bpy.data.images.load(str(path), check_existing=True)
    background.inputs["Strength"].default_value = strength
    tree.links.new(coord.outputs["Generated"], mapping.inputs["Vector"])
    tree.links.new(mapping.outputs["Vector"], texture.inputs["Vector"])
    tree.links.new(texture.outputs["Color"], background.inputs["Color"])
    return texture


def add_volume_box(name, size=(200, 200, 80), location=(0, 0, 40), density=0.008, anisotropy=0.65):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    box = bpy.context.object
    box.name, box.dimensions = name, size
    material = bpy.data.materials.new(name + " Volume")
    material.use_nodes = True
    tree = material.node_tree
    tree.nodes.clear()
    volume = tree.nodes.new("ShaderNodeVolumePrincipled")
    volume.inputs["Density"].default_value = density
    volume.inputs["Anisotropy"].default_value = anisotropy
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(volume.outputs["Volume"], output.inputs["Volume"])
    box.data.materials.append(material)
    box.display_type = "WIRE"
    return box
