#!/usr/bin/env python3
"""Blender-side builder for a mixed 3DGS-point / generated-mesh scene."""
import argparse
import math
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector


def args_after_dash():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True)
    return ap.parse_args(argv)


def material(name, color, metallic=0.0, roughness=0.65):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1.0)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return mat


def point_group(name, points, color, radius, collection):
    mesh = bpy.data.meshes.new(name + "Mesh")
    mesh.from_pydata(points.tolist(), [], [])
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    mat = material(name + "Mat", color)

    mod = obj.modifiers.new("GaussianPointInstances", "NODES")
    ng = bpy.data.node_groups.new(name + "GeometryNodes", "GeometryNodeTree")
    mod.node_group = ng
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    nodes, links = ng.nodes, ng.links
    inp = nodes.new("NodeGroupInput")
    out = nodes.new("NodeGroupOutput")
    m2p = nodes.new("GeometryNodeMeshToPoints")
    m2p.mode = "VERTICES"
    ico = nodes.new("GeometryNodeMeshIcoSphere")
    ico.inputs["Radius"].default_value = radius
    ico.inputs["Subdivisions"].default_value = 1
    inst = nodes.new("GeometryNodeInstanceOnPoints")
    setmat = nodes.new("GeometryNodeSetMaterial")
    setmat.inputs["Material"].default_value = mat
    links.new(inp.outputs["Geometry"], m2p.inputs["Mesh"])
    links.new(m2p.outputs["Points"], inst.inputs["Points"])
    links.new(ico.outputs["Mesh"], inst.inputs["Instance"])
    links.new(inst.outputs["Instances"], setmat.inputs["Geometry"])
    links.new(setmat.outputs["Geometry"], out.inputs["Geometry"])
    return obj


def add_gaussian_layer(npz_path, name, radius, offset=(0, 0, 0), crop=None, axis_order=(0, 1, 2), scale=1.0):
    data = np.load(npz_path)
    xyz, rgb, bins = data["xyz"], data["rgb"], data["color_bin"]
    if crop is not None:
        lo, hi = np.asarray(crop[0]), np.asarray(crop[1])
        keep = ((xyz >= lo) & (xyz <= hi)).all(axis=1)
        xyz, rgb, bins = xyz[keep], rgb[keep], bins[keep]
    xyz = xyz[:, axis_order] * scale
    # Put the selected proxy on the receiver plane after axis remapping.
    xyz[:, 2] -= np.percentile(xyz[:, 2], 1)
    coll = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(coll)
    for b in np.unique(bins):
        mask = bins == b
        pts = xyz[mask] + np.asarray(offset, np.float32)
        # The representative material is the actual mean DC color of this bin.
        color = np.clip(rgb[mask].mean(axis=0), 0.02, 0.98)
        point_group(f"{name}_{int(b):02d}", pts, tuple(color), radius, coll)
    return coll


def import_glb(path, prefix, location, target_height=2.1, z_rotation=0.0, override_material=None):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    objects = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError(f"No mesh in {path}")
    for i, obj in enumerate(objects):
        obj.name = f"{prefix}_{i:02d}_{obj.name}"
    # Parent all imported pieces to one empty without destroying materials.
    parent = bpy.data.objects.new(prefix, None)
    bpy.context.scene.collection.objects.link(parent)
    world_corners = []
    for obj in meshes:
        world_corners.extend([obj.matrix_world @ Vector(c) for c in obj.bound_box])
    lo = Vector((min(v.x for v in world_corners), min(v.y for v in world_corners), min(v.z for v in world_corners)))
    hi = Vector((max(v.x for v in world_corners), max(v.y for v in world_corners), max(v.z for v in world_corners)))
    extent = max(hi.x-lo.x, hi.y-lo.y, hi.z-lo.z)
    center = (lo + hi) * 0.5
    for obj in objects:
        if obj.parent is None:
            obj.parent = parent
    parent.location = Vector(location) - center
    s = target_height / max(extent, 1e-6)
    parent.scale = (s, s, s)
    parent.rotation_euler[2] = z_rotation
    if override_material is not None:
        for obj in meshes:
            obj.data.materials.clear()
            obj.data.materials.append(override_material)
            for polygon in obj.data.polygons:
                polygon.use_smooth = True
    else:
        # Generated GLBs occasionally carry metallic defaults that turn a
        # yellow diffuse texture bronze under an outdoor key light.
        for obj in meshes:
            for mat in obj.data.materials:
                if mat and mat.use_nodes:
                    bsdf = mat.node_tree.nodes.get("Principled BSDF")
                    if bsdf:
                        bsdf.inputs["Metallic"].default_value = 0.0
                        bsdf.inputs["Roughness"].default_value = 0.72
    return parent


def look_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def add_label(text, location, color):
    curve = bpy.data.curves.new(text, "FONT")
    curve.body = text
    curve.align_x = "CENTER"
    curve.size = 0.25
    curve.extrude = 0.015
    obj = bpy.data.objects.new(text, curve)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (math.radians(78), 0, 0)
    curve.materials.append(material(text + "Mat", color, metallic=0.05, roughness=0.5))


def add_garden_backdrop(image_path):
    """Use an actual held-out 3DGS render as the far-field background.

    The nearby sampled Gaussian proxy supplies parallax; this plane preserves
    the native splatter's appearance in vegetation and distant geometry.
    """
    img = bpy.data.images.load(str(image_path))
    mat = bpy.data.materials.new("Native3DGSBackdropMat")
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = img
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Strength"].default_value = 0.8
    out = nodes.new("ShaderNodeOutputMaterial")
    links.new(tex.outputs["Color"], emission.inputs["Color"])
    links.new(emission.outputs["Emission"], out.inputs["Surface"])
    bpy.ops.mesh.primitive_plane_add(size=2, location=(0, 6.8, 3.6), rotation=(math.pi/2, 0, 0))
    plane = bpy.context.object
    plane.name = "Native_Garden_3DGS_Backdrop"
    # Wide enough to remain outside the frame throughout the 48-degree camera
    # arc; the first draft exposed black world wedges at both end frames.
    plane.scale = (13.0, 6.2, 1)
    plane.data.materials.append(mat)


def main():
    args = args_after_dash()
    root = args.root
    scene_out = root / "outputs/scene"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.render.fps = 24
    scene.frame_start = 1
    scene.frame_end = 144
    scene.render.image_settings.color_mode = "RGB"

    world = bpy.data.worlds.new("GardenWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.025, 0.045, 0.025, 1)
    bg.inputs["Strength"].default_value = 0.35

    # The native garden render is used as the far field.  Instancing the whole
    # unbounded garden point set in front of the camera would incorrectly turn
    # walls, table and vegetation into one foreground blob.
    add_garden_backdrop(root / "outputs/background/3dgs/test/ours_7000/renders/00000.png")
    # In this COLMAP frame PCA axis 1 is the physical up direction.  Crop the
    # bonsai/table core, remap it to Blender Z, and use small splats so it reads
    # as an object instead of an opaque gravel mound.
    add_gaussian_layer(
        scene_out / "bonsai_points.npz", "A_Multiview_3DGS", 0.012,
        (-2.7, 0.0, 0.02), scale=1.1,
    )
    car_mat = material("ToyCarRedWood", (0.62, 0.035, 0.018), metallic=0.0, roughness=0.48)
    import_glb(
        scene_out / "asset_B.glb", "B_Text_to_3D", (0.0, 0.0, 0.04),
        target_height=1.8, z_rotation=0.0, override_material=car_mat,
    )
    import_glb(
        scene_out / "asset_C.glb", "C_Image_to_3D", (2.7, 0.0, 0.04),
        target_height=1.55, z_rotation=math.radians(90),
    )

    # A subtle receiver ground makes the placement legible without replacing the
    # reconstructed garden layer.
    bpy.ops.mesh.primitive_plane_add(size=18, location=(0, 0, -0.04))
    ground = bpy.context.object
    ground.name = "FusionGround"
    ground.data.materials.append(material("GroundMat", (0.11, 0.16, 0.07), roughness=0.95))
    add_label("A  MULTIVIEW 3DGS", (-2.7, -1.05, 0.04), (0.65, 0.95, 0.55))
    add_label("B  TEXT TO 3D", (0.0, -1.05, 0.04), (1.0, 0.55, 0.34))
    add_label("C  IMAGE TO 3D", (2.7, -1.05, 0.04), (0.4, 0.75, 1.0))

    bpy.ops.object.light_add(type="AREA", location=(0, -3, 8))
    key = bpy.context.object
    key.name = "KeyArea"
    key.data.energy = 1400
    key.data.shape = "DISK"
    key.data.size = 7
    bpy.ops.object.light_add(type="SUN", location=(0, 0, 6))
    sun = bpy.context.object
    sun.data.energy = 2.2
    sun.rotation_euler = (math.radians(25), math.radians(-20), math.radians(-25))
    bpy.ops.object.light_add(type="AREA", location=(4.5, -5.5, 4.0))
    fill = bpy.context.object
    fill.name = "WarmFill"
    fill.data.energy = 850
    fill.data.color = (1.0, 0.78, 0.58)
    fill.data.size = 5
    look_at(fill, (1.5, 0.0, 0.9))

    bpy.ops.object.camera_add(location=(0, -13.5, 4.6))
    cam = bpy.context.object
    cam.name = "FusionCamera"
    cam.data.lens = 52
    cam.data.sensor_width = 36
    scene.camera = cam
    target = Vector((0, 0.1, 1.05))
    for frame in range(scene.frame_start, scene.frame_end + 1):
        t = (frame - 1) / (scene.frame_end - 1)
        angle = math.radians(-24 + 48 * t)
        radius = 13.5 - 1.1 * math.sin(math.pi * t)
        cam.location = (radius * math.sin(angle), -radius * math.cos(angle), 4.4 + 0.45 * math.sin(2 * math.pi * t))
        look_at(cam, target)
        cam.keyframe_insert(data_path="location", frame=frame)
        cam.keyframe_insert(data_path="rotation_euler", frame=frame)
    if cam.animation_data and cam.animation_data.action:
        for fc in cam.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"

    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
    scene.render.ffmpeg.ffmpeg_preset = "GOOD"
    scene.render.filepath = str(scene_out / "final_scene.mp4")
    bpy.ops.wm.save_as_mainfile(filepath=str(scene_out / "final_scene.blend"))

    # Render a verification still before the full animation.
    scene.frame_set(72)
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(scene_out / "final_scene_preview.png")
    bpy.ops.render.render(write_still=True)
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.filepath = str(scene_out / "final_scene.mp4")
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
