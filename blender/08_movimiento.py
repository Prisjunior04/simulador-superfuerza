"""Paso 8: rehace SOLO las animaciones sobre heroe.blend y exporta ../assets/heroe.glb.

El modelo, el rig, los materiales y las expresiones se leen de heroe.blend y no se tocan.
    python3 08_movimiento.py            (con bpy instalado)
    blender -b -P 08_movimiento.py      (Blender de escritorio)
Después: node ../herramientas/comprimir.mjs ../assets/heroe.glb /tmp/heroe.glb && mv /tmp/heroe.glb ../assets/heroe.glb
"""
import os, sys
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI)
import bpy, numpy as np
import poses
bpy.ops.wm.open_mainfile(filepath=f"{AQUI}/heroe.blend"); ao = bpy.data.objects["Heroe"]
poses.iniciar({b.name: (b.parent.name if b.parent else "", np.array(b.head_local, float), np.array(b.tail_local, float)) for b in ao.data.bones})
poses.escribir_clips(ao, poses.MOVIMIENTO)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=f"{AQUI}/heroe.blend", compress=True)
poses.exportar_glb(f"{AQUI}/../assets/heroe.glb")
print("GLB", os.path.getsize(f"{AQUI}/../assets/heroe.glb") // 1024, "KB ·", ", ".join(f"{n} {d:.2f} s" for n, (d, _) in poses.MOVIMIENTO.items()), "· zancadas", {k: round(v, 3) for k, v in poses.ZANCADA.items()})
