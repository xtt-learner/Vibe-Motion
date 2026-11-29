"""Deterministic, eased camera rigs. Coordinates and distances use scene units."""
import math
import bpy


def create_cinematic_camera(name, lens_mm=35.0, fstop=2.8, focus_target=None):
    if focus_target is None:
        focus_target = bpy.data.objects.new(name + " Focus", None)
        bpy.context.collection.objects.link(focus_target)
    elif not isinstance(focus_target, bpy.types.Object):
        point = focus_target
        focus_target = bpy.data.objects.new(name + " Focus", None)
        bpy.context.collection.objects.link(focus_target)
        focus_target.location = point
    data = bpy.data.cameras.new(name)
    data.lens = lens_mm
    data.dof.use_dof, data.dof.aperture_fstop = True, fstop
    data.dof.focus_object = focus_target
    camera = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(camera)
    track = camera.constraints.new("TRACK_TO")
    track.target, track.track_axis, track.up_axis = focus_target, "TRACK_NEGATIVE_Z", "UP_Y"
    bpy.context.scene.camera = camera
    return camera


def _ease(obj):
    for curve in obj.animation_data.action.fcurves:
        for key in curve.keyframe_points:
            key.interpolation = "BEZIER"
            key.handle_left_type = key.handle_right_type = "AUTO_CLAMPED"


def animate_camera_dolly(camera, start, end, frame_start=1, frame_end=60):
    if frame_end <= frame_start:
        raise ValueError("Camera end frame must be greater than start frame")
    for frame, location in ((frame_start, start), (frame_end, end)):
        camera.location = location
        camera.keyframe_insert(data_path="location", frame=frame)
    _ease(camera)
    return camera


def animate_camera_orbit(camera, center=(0, 0, 0), radius=10, height=4,
                         start_angle_deg=-30, end_angle_deg=30, frame_start=1, frame_end=60):
    if frame_end <= frame_start:
        raise ValueError("Camera end frame must be greater than start frame")
    pivot = bpy.data.objects.new(camera.name + " Orbit", None)
    bpy.context.collection.objects.link(pivot)
    pivot.location = center
    camera.parent = pivot
    camera.location = (radius, 0, height)
    track = next((c for c in camera.constraints if c.type == "TRACK_TO"), None)
    if track:
        track.target.location = center
    for frame, angle in ((frame_start, start_angle_deg), (frame_end, end_angle_deg)):
        pivot.rotation_euler.z = math.radians(angle)
        pivot.keyframe_insert(data_path="rotation_euler", frame=frame)
    _ease(pivot)
    return pivot


def add_subtle_camera_drift(camera, strength=0.025, scale=45.0, seed=17):
    if not camera.animation_data or not camera.animation_data.action:
        camera.keyframe_insert(data_path="location", frame=1)
    for curve in camera.animation_data.action.fcurves:
        if curve.data_path == "location":
            noise = curve.modifiers.new("NOISE")
            noise.strength, noise.scale = strength, scale
            noise.phase = seed + curve.array_index * 11
            noise.blend_type = "ADD"
    return camera
