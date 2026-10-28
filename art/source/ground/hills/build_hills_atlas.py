#!/usr/bin/env python3
"""Bake the hill-relief lighting atlas used by ios/WebGame/index.html.

Run from the repository root:

    blender -b -P art/source/ground/hills/build_hills_atlas.py

The scene contains one 18 x 18 board of 1-tile terrain patches.  The board is
rendered top-down in a single orthographic pass, which makes the atlas cheap to
rebuild and keeps every cell on exactly the same texel grid.  Each patch is a
subdivided height field whose four corner heights are one of the 81 ordered
combinations of 0..2. Four copies of every combination retain the renderer's
four-phase atlas layout.

The lighting is deliberately baked through a vertex-colour attribute rather
than through lamp shadows.  Interior vertices use the normal of their own
bilinear patch.  Vertices on a cell border use a canonical normal derived only
from the two heights of that shared edge.  Two neighbours therefore interpolate
the same colour along their shared edge, even when their opposite corners are
different.  This is the property that prevents a lighting seam without needing
to know anything outside the four-corner key.

The grayscale cell uses sRGB 50% as neutral, so soft-light changes only
brightness over the game's existing grass albedo. The canvas renderer clips
the exact fractional hill diamond and draws this cell once.
"""

from __future__ import annotations

import os

import bpy
from mathutils import Vector


ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
HERE = os.path.dirname(os.path.abspath(__file__))

GRID = 18
SLOT = 113
GUTTER = 6
CONTENT = SLOT - GUTTER * 2      # 101 px
PHASES = 4
PATTERN_TILES = 2
ATLAS_PX = GRID * SLOT           # 2034 px
MARGIN = GUTTER / CONTENT
PITCH = SLOT / CONTENT           # one tile plus its two gutters
SPAN = GRID * PITCH
SEGMENTS = 16
EDGE_FEATHER = 0.30
HEIGHT_SCALE = 8.0 / 64.0        # ELEV_PX / world-tile width

ATLAS = os.path.join(ROOT, "ios", "WebGame", "img", "ground_hill_atlas.jpg")
BLEND = os.path.join(HERE, "hills_atlas.blend")

SLOPE_CONTRAST = 2.8
HEIGHT_CONTRAST = 0.07

# L points from the landscape toward the sun.  Its horizontal direction is
# screen-left in the game's 2:1 projection (screen x = u-v), with a high sun so
# flat ground stays close to the original texture value.
SUN = Vector((-0.62, 0.62, 0.82)).normalized()


def bucket_heights(bucket: int) -> tuple[int, int, int, int]:
    h00 = bucket % 3
    h10 = (bucket // 3) % 3
    h11 = (bucket // 9) % 3
    h01 = (bucket // 27) % 3
    return h00, h10, h11, h01


def bilinear(h00, h10, h11, h01, u, v):
    return (
        h00 * (1 - u) * (1 - v)
        + h10 * u * (1 - v)
        + h01 * (1 - u) * v
        + h11 * u * v
    )


def edge_normal(edge: str, h00, h10, h11, h01):
    """Canonical normal for a shared edge, using only that edge's endpoints."""
    if edge == "left":
        dz = (h01 - h00) * HEIGHT_SCALE
        n = Vector((0.0, dz, 1.0))
    elif edge == "right":
        dz = (h11 - h10) * HEIGHT_SCALE
        n = Vector((0.0, dz, 1.0))
    elif edge == "top":
        dz = (h10 - h00) * HEIGHT_SCALE
        n = Vector((-dz, 0.0, 1.0))
    else:
        dz = (h11 - h01) * HEIGHT_SCALE
        n = Vector((-dz, 0.0, 1.0))
    return n.normalized()


def patch_normal(h00, h10, h11, h01, u, v):
    dzdu = ((h10 - h00) * (1 - v) + (h11 - h01) * v) * HEIGHT_SCALE
    dzdv = ((h01 - h00) * (1 - u) + (h11 - h10) * u) * HEIGHT_SCALE
    return Vector((-dzdu, dzdv, 1.0)).normalized()


def shade_for_normal(n, height, height_relief=1.0):
    diffuse = max(0.0, n.dot(SUN))
    encoded = min(
        0.94,
        max(
            0.06,
            0.5
            + SLOPE_CONTRAST * (diffuse - SUN.z)
            + HEIGHT_CONTRAST * height_relief * (height - 1.0),
        ),
    )
    linear = encoded / 12.92 if encoded <= 0.04045 else ((encoded + 0.055) / 1.055) ** 2.4
    return (linear, linear, linear, 1.0)


def vertex_shade(h00, h10, h11, h01, u, v, z):
    """Feather the canonical edge normal into the patch normal.

    A vertex exactly on one shared edge uses only that edge's normal; a vertex
    exactly where four tiles meet uses the flat normal, because each tile sees a
    different pair of physical edges there and height alone is the only value
    they all share.  Inwards, the edge normal is feathered over 0.30 of a tile.
    The mesh has explicit vertices at u/v = 0 and 1, so the rasterised shared
    edge is interpolated from matching canonical endpoints.
    """
    uc = min(1.0, max(0.0, u))
    vc = min(1.0, max(0.0, v))
    edge_eps = 1e-9
    on_left, on_right = uc <= edge_eps, uc >= 1.0 - edge_eps
    on_top, on_bottom = vc <= edge_eps, vc >= 1.0 - edge_eps
    if (on_left or on_right) and (on_top or on_bottom):
        # Four tiles meet here and each sees a different pair of physical edges.
        # A flat normal is the only value all four can compute from their own
        # four corners; anything else makes the shared corner disagree.
        return shade_for_normal(Vector((0.0, 0.0, 1.0)), z / HEIGHT_SCALE, 0.0)
    if on_left:
        return shade_for_normal(edge_normal("left", h00, h10, h11, h01), z / HEIGHT_SCALE, 0.0)
    if on_right:
        return shade_for_normal(edge_normal("right", h00, h10, h11, h01), z / HEIGHT_SCALE, 0.0)
    if on_top:
        return shade_for_normal(edge_normal("top", h00, h10, h11, h01), z / HEIGHT_SCALE, 0.0)
    if on_bottom:
        return shade_for_normal(edge_normal("bottom", h00, h10, h11, h01), z / HEIGHT_SCALE, 0.0)
    distances = (
        ("left", uc),
        ("right", 1.0 - uc),
        ("top", vc),
        ("bottom", 1.0 - vc),
    )
    normals = []
    total = 0.0
    for edge, distance in distances:
        t = min(1.0, max(0.0, distance / EDGE_FEATHER))
        weight = 1.0 - t * t * (3.0 - 2.0 * t)
        if weight > 0.0:
            normals.append((weight, edge_normal(edge, h00, h10, h11, h01)))
            total += weight
    if total > 0.0:
        edge = sum((weight * normal for weight, normal in normals), Vector()) / total
        edge.normalize()
        blend = min(1.0, total)
        n = (1.0 - blend) * patch_normal(h00, h10, h11, h01, u, v) + blend * edge
        n.normalize()
    else:
        n = patch_normal(h00, h10, h11, h01, u, v)
    edge_distance = min(uc, 1.0 - uc, vc, 1.0 - vc)
    t = min(1.0, max(0.0, edge_distance / EDGE_FEATHER))
    height_relief = t * t * (3.0 - 2.0 * t)
    return shade_for_normal(n, z / HEIGHT_SCALE, height_relief)


def make_patch(name, center_x, center_y, h00, h10, h11, h01, phase_x, phase_y):
    coords = [-MARGIN] + [i / SEGMENTS for i in range(SEGMENTS + 1)] + [1.0 + MARGIN]
    n = len(coords) - 1
    verts = []
    uvs = []
    colors = []
    for v in coords:
        for u in coords:
            uc = min(1.0, max(0.0, u))
            vc = min(1.0, max(0.0, v))
            z = bilinear(h00, h10, h11, h01, uc, vc) * HEIGHT_SCALE
            verts.append(
                (
                    center_x + (u - 0.5),
                    center_y + (0.5 - v),
                    z,
                )
            )
            uvs.append(
                ((phase_x + u) / PATTERN_TILES, (phase_y + v) / PATTERN_TILES)
            )
            colors.append(vertex_shade(h00, h10, h11, h01, u, v, z))

    faces = []
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i
            b = a + 1
            c = a + (n + 1)
            d = c + 1
            faces.append((a, c, d, b))

    mesh = bpy.data.meshes.new(name + "Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.validate()
    mesh.update()

    uv_layer = mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        poly.use_smooth = True
        for loop_index in poly.loop_indices:
            vertex_index = mesh.loops[loop_index].vertex_index
            uv_layer.data[loop_index].uv = uvs[vertex_index]

    color = mesh.color_attributes.new(name="Shade", type="FLOAT_COLOR", domain="POINT")
    for i, rgba in enumerate(colors):
        color.data[i].color = rgba

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(MATERIAL)
    return obj


def build_material():
    mat = bpy.data.materials.new("HillAtlasBake")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    shade = nodes.new("ShaderNodeVertexColor")
    shade.layer_name = "Shade"
    emit = nodes.new("ShaderNodeEmission")
    emit.inputs["Strength"].default_value = 1.0
    out = nodes.new("ShaderNodeOutputMaterial")
    links.new(shade.outputs["Color"], emit.inputs["Color"])
    links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return mat


def reset_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for datablocks in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras):
        for block in list(datablocks):
            if block.users == 0:
                datablocks.remove(block)


reset_scene()
MATERIAL = build_material()
if PHASES * 81 != GRID * GRID:
    raise ValueError("atlas grid must hold exactly four phases of 81 corner keys")

for cell in range(GRID * GRID):
    row, col = divmod(cell, GRID)
    phase = cell // 81
    bucket = cell % 81
    phase_x = phase % 2
    phase_y = phase // 2
    h00, h10, h11, h01 = bucket_heights(bucket)
    cx = (col + 0.5) * PITCH - SPAN * 0.5
    cy = SPAN * 0.5 - (row + 0.5) * PITCH
    make_patch(
        "hill_%02d_%02d_p%d" % (row, col, phase),
        cx,
        cy,
        h00,
        h10,
        h11,
        h01,
        phase_x,
        phase_y,
    )

camera_data = bpy.data.cameras.new("AtlasCamera")
camera_data.type = "ORTHO"
camera_data.ortho_scale = SPAN
camera = bpy.data.objects.new("AtlasCamera", camera_data)
bpy.context.collection.objects.link(camera)
camera.location = (0.0, 0.0, 10.0)
camera.rotation_euler = (0.0, 0.0, 0.0)
bpy.context.scene.camera = camera

scene = bpy.context.scene
# Pick the EEVEE identifier by version: Blender renamed it to BLENDER_EEVEE_NEXT in 4.2 and
# back to BLENDER_EEVEE in 5.0, so a hard-coded string stops this bake on some releases.
for _engine in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try:
        scene.render.engine = _engine
        break
    except TypeError:
        continue
else:
    raise RuntimeError("no EEVEE render engine available in Blender %s" % bpy.app.version_string)
scene.render.resolution_x = ATLAS_PX
scene.render.resolution_y = ATLAS_PX
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "JPEG"
scene.render.image_settings.color_mode = "RGB"
scene.render.image_settings.quality = 92
scene.render.filepath = ATLAS
scene.render.film_transparent = False
scene.render.image_settings.color_depth = "8"
scene.view_settings.look = "None"
scene.view_settings.view_transform = "Standard"
scene.view_settings.exposure = 0.0
scene.view_settings.gamma = 1.0
scene.world.color = (0.12, 0.15, 0.09)

# The 6 px bands around each 101 px content cell are unused overscan.  The
# content itself is one tile; filtering stays inside it, away from a neighbour.
for obj in bpy.data.objects:
    if obj.type == "MESH":
        obj.data.update()

bpy.ops.wm.save_as_mainfile(filepath=BLEND)
bpy.ops.render.render(write_still=True)

print("WROTE", ATLAS)
print("SCENE", BLEND)
print("CELL", CONTENT, "SLOT", SLOT, "ATLAS", ATLAS_PX)
