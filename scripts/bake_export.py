# -*- coding: utf-8 -*-
"""Vertex-color light baking + GLB export skeleton (run inside Blender).

Recipe from the finished rooms: bake Cycles DIFFUSE light only
(DIRECT + INDIRECT, no albedo) into a FLOAT_COLOR point attribute,
store it scaled x0.5 and multiply x2 in the web material so highlights
keep headroom instead of clipping. Large flat surfaces need roughly
one vertex per 0.11 m or contact shadows turn hard/black -- subdivide
big planes before baking (see ensure_density).

Usage inside a scene script:
    import bake_export
    bake_export.bake_vertex_colors(samples=96)
    bake_export.export_glb("room.glb")

Or standalone:
    blender -b scene.blend -P bake_export.py -- --out room.glb [--samples 96]

Importing under plain CPython is safe; bpy is only touched when the
functions run. `python3 bake_export.py --help` prints usage.
"""
import argparse
import sys

BAKE_ATTR = "BakeLight"
STORE_SCALE = 0.5   # web side multiplies by 2.0


def ensure_density(objects=None, max_edge=0.11):
    """Subdivide meshes whose longest edge exceeds max_edge (approx:
    one SIMPLE subdivision pass per doubling needed). Returns count."""
    import bpy
    objs = objects or [o for o in bpy.context.scene.objects if o.type == "MESH"]
    done = 0
    for ob in objs:
        if not ob.data.polygons:
            continue
        longest = max(ob.dimensions) if ob.dimensions else 0
        levels = 0
        while longest / (2 ** levels) > max_edge * 8 and levels < 3:
            levels += 1
        if levels:
            mod = ob.modifiers.new("bake_density", "SUBSURF")
            mod.subdivision_type = "SIMPLE"
            mod.levels = levels
            bpy.context.view_layer.objects.active = ob
            bpy.ops.object.modifier_apply(modifier=mod.name)
            done += 1
    return done


def bake_vertex_colors(objects=None, samples=96, bounces=4,
                       indirect_clamp=4.0, scale=STORE_SCALE):
    """Bake diffuse light (direct+indirect, no color) to vertex colors."""
    import bpy
    scn = bpy.context.scene
    objs = objects or [o for o in scn.objects if o.type == "MESH"]
    for ob in objs:
        me = ob.data
        if BAKE_ATTR not in me.color_attributes:
            me.color_attributes.new(BAKE_ATTR, "FLOAT_COLOR", "POINT")
        me.color_attributes.active_color = me.color_attributes[BAKE_ATTR]
    scn.render.engine = "CYCLES"
    scn.cycles.device = "CPU"
    scn.cycles.samples = samples
    scn.cycles.max_bounces = bounces
    scn.cycles.sample_clamp_indirect = indirect_clamp
    scn.cycles.bake_type = "DIFFUSE"
    bake = scn.render.bake
    bake.target = "VERTEX_COLORS"
    bake.use_pass_direct = True
    bake.use_pass_indirect = True
    bake.use_pass_color = False
    bake.margin = 2
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.bake(type="DIFFUSE")
    # scale down for highlight headroom; web material multiplies back
    for ob in objs:
        attr = ob.data.color_attributes[BAKE_ATTR]
        for d in attr.data:
            d.color = (d.color[0] * scale, d.color[1] * scale,
                       d.color[2] * scale, 1.0)
    return len(objs)


def export_glb(path, normals=False, texcoords=False):
    """GLB for the web: Y-up, applied modifiers. Omitting normals gives
    flat shading per glTF spec and a smaller file (the cabin look)."""
    import bpy
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB",
                              export_yup=True, export_normals=normals,
                              export_texcoords=texcoords, export_apply=True)
    return path


def main(argv=None):
    argv = list(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv \
        else list(argv or sys.argv[1:])
    ap = argparse.ArgumentParser(
        description="Bake vertex-color light and export GLB (inside Blender).")
    ap.add_argument("--out", default="baked.glb", help="output GLB path")
    ap.add_argument("--samples", type=int, default=96)
    ap.add_argument("--no-bake", action="store_true", help="export only")
    a = ap.parse_args(argv)
    try:
        import bpy  # noqa: F401
    except ImportError:
        print("bake_export must run inside Blender: "
              "blender -b scene.blend -P bake_export.py -- --out room.glb")
        return 2
    if not a.no_bake:
        n = bake_vertex_colors(samples=a.samples)
        print(f"[bake] {n} objects baked -> {BAKE_ATTR} x{STORE_SCALE}")
    export_glb(a.out)
    print(f"[bake] exported {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
