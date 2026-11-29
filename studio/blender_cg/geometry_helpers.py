"""Hard surface finishing and non-realized collection scattering for Blender 4.4."""
import bpy


def add_bevel_and_weighted_normal(obj, width=0.02, segments=2):
    bevel = obj.modifiers.new("CG Bevel", "BEVEL")
    bevel.width, bevel.segments = width, segments
    bevel.limit_method = "ANGLE"
    bevel.harden_normals = True
    normal = obj.modifiers.new("CG Weighted Normal", "WEIGHTED_NORMAL")
    normal.keep_sharp = True
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def scatter_collection_with_geonodes(emitter_obj, collection, density=0.1, scale_range=(0.8, 1.2), seed=42):
    """Density is instances per surface unit squared; keep kitbash sources unlinked.

    Children should have their base at the origin and local Z pointing upward.
    Instances remain instances (no Realize Instances memory expansion).
    """
    if density < 0 or not 0 < scale_range[0] <= scale_range[1]:
        raise ValueError("Expected density >= 0 and a positive ordered scale range")
    group = bpy.data.node_groups.new("CG Scatter " + emitter_obj.name, "GeometryNodeTree")
    group.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    group.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    nodes, links = group.nodes, group.links
    source, output = nodes.new("NodeGroupInput"), nodes.new("NodeGroupOutput")
    points = nodes.new("GeometryNodeDistributePointsOnFaces")
    points.distribute_method = "RANDOM"
    points.inputs["Density"].default_value = density
    points.inputs["Seed"].default_value = seed
    info = nodes.new("GeometryNodeCollectionInfo")
    info.inputs["Collection"].default_value = collection
    info.inputs["Separate Children"].default_value = True
    info.inputs["Reset Children"].default_value = True
    instances = nodes.new("GeometryNodeInstanceOnPoints")
    instances.inputs["Pick Instance"].default_value = True
    scale = nodes.new("FunctionNodeRandomValue")
    scale.data_type = "FLOAT"
    scale.inputs["Min"].default_value, scale.inputs["Max"].default_value = scale_range
    scale.inputs["Seed"].default_value = seed
    rotation = nodes.new("FunctionNodeRandomValue")
    rotation.data_type = "FLOAT_VECTOR"
    rotation.inputs["Min"].default_value = (0, 0, -3.141593)
    rotation.inputs["Max"].default_value = (0, 0, 3.141593)
    rotation.inputs["Seed"].default_value = seed + 1
    join = nodes.new("GeometryNodeJoinGeometry")
    for src, dst in ((source.outputs["Geometry"], points.inputs["Mesh"]),
                     (points.outputs["Points"], instances.inputs["Points"]),
                     (info.outputs["Instances"], instances.inputs["Instance"]),
                     (scale.outputs["Value"], instances.inputs["Scale"]),
                     (rotation.outputs["Value"], instances.inputs["Rotation"]),
                     (source.outputs["Geometry"], join.inputs["Geometry"]),
                     (instances.outputs["Instances"], join.inputs["Geometry"]),
                     (join.outputs["Geometry"], output.inputs["Geometry"])):
        links.new(src, dst)
    modifier = emitter_obj.modifiers.new("CG Collection Scatter", "NODES")
    modifier.node_group = group
    return modifier
