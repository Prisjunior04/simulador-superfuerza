"""Exporta plaza.glb y objetos.glb desde plaza.blend sin volver a hornear (útil tras retoques que no muevan la luz)."""
import bpy, os
AQUI = os.path.dirname(os.path.abspath(__file__)); bpy.ops.wm.open_mainfile(filepath=f"{AQUI}/plaza.blend"); FIJOS = lambda n: n in {"suelo", "edificios", "hojas"} or n.startswith("p_") and not n.split(".")[0].endswith("_i")
for ruta, prueba in (("plaza", FIJOS), ("objetos", lambda n: not n.startswith("p_") and not FIJOS(n))):
    bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in bpy.data.objects if o.type == "MESH" and prueba(o.name)]
    bpy.ops.export_scene.gltf(filepath=f"{AQUI}/../assets/{ruta}.glb", use_selection=True, export_format="GLB", export_image_format="NONE", export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_normals=True, export_yup=True, export_animations=False)
