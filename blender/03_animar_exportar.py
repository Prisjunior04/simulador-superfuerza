"""Paso 3: esqueleto, animaciones y exportación a ../assets/heroe.glb + heroe.blend.

Las animaciones están en poses.py. Para cambiar solo animaciones usa 08_movimiento.py: no hace falta rehacer el modelo.
"""
import os, sys, pickle
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI)
import bpy, numpy as np
import poses
from poses import NOM, HU
D = pickle.load(open(f"{AQUI}/datos/heroe_pintado.pkl", "rb"))
IDX = {h[0]: i for i, h in enumerate(D["huesos"])}
poses.iniciar({h[0]: (h[1], np.array(h[2], float), np.array(h[3], float)) for h in D["huesos"]})

if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
    ar = bpy.data.armatures.new("Esqueleto"); ao = bpy.data.objects.new("Heroe", ar); sc.collection.objects.link(ao); bpy.context.view_layer.objects.active = ao; bpy.ops.object.mode_set(mode="EDIT")
    for n in NOM:
        b = ar.edit_bones.new(n); b.head, b.tail = HU[n][1], HU[n][2]
        if HU[n][0]: b.parent = ar.edit_bones[HU[n][0]]
    bpy.ops.object.mode_set(mode="OBJECT")
    def material(n, ruta, alfa=False):
        m = bpy.data.materials.new(n); m.use_nodes = True; nt = m.node_tree; t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(ruta); b = nt.nodes["Principled BSDF"]; nt.links.new(t.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .9
        if alfa: nt.links.new(t.outputs[1], b.inputs["Alpha"]); m.surface_render_method = "BLENDED"
        return m
    def malla(n, V, F, uvl, W, mat, N=None, color=None):
        me = bpy.data.meshes.new(n); me.from_pydata(V.tolist(), [], F); me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(uvl).ravel()); me.shade_smooth()
        if color is not None: a = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", np.c_[color, np.ones(len(V))].ravel()); me.color_attributes.active_color = a
        if N is not None: me.normals_split_custom_set_from_vertices(N.tolist())
        me.materials.append(mat); o = bpy.data.objects.new(n, me); sc.collection.objects.link(o); o.parent = ao; md = o.modifiers.new("Esqueleto", "ARMATURE"); md.object = ao
        for i, h in enumerate(NOM):
            q = np.nonzero(W[:, IDX[h]] > .004)[0]
            if len(q):
                g = o.vertex_groups.new(name=h)
                for v in q: g.add([int(v)], float(W[v, IDX[h]]), "REPLACE")
        return o
    ruta = f"{AQUI}/datos/heroe_color.png"; mats = (material("heroe", ruta), material("cara", ruta)); Fc = np.array([D["cara"][f[0]] for f in D["F"]]); ini = np.r_[0, np.cumsum([len(f) for f in D["F"]])]
    for nom, m_, sel in (("cuerpo", mats[0], False), ("cara", mats[1], True)):      # la cara va aparte: es la única malla con expresiones
        v = np.nonzero(D["cara"] == sel)[0]; mapa = -np.ones(len(D["V"]), int); mapa[v] = np.arange(len(v)); fs = np.nonzero(Fc == sel)[0]; F = [tuple(int(mapa[i]) for i in D["F"][f]) for f in fs]; UV = np.concatenate([D["uv"][ini[f]:ini[f + 1]] for f in fs])
        o = malla(nom, D["V"][v], F, UV, D["W"][v], m_, D["N"][v], D["color"][v])
        if sel:
            o.shape_key_add(name="sereno")
            for k, d in D["formas"].items(): b = o.shape_key_add(name=k); b.data.foreach_set("co", (D["V"][v] + d[v]).ravel()); b.value = 0
    poses.escribir_clips(ao, poses.CLIPS, sc)
    bpy.ops.file.pack_all(); bpy.ops.wm.save_as_mainfile(filepath=f"{AQUI}/heroe.blend", compress=True)
    poses.exportar_glb(f"{AQUI}/../assets/heroe.glb")
    print("GLB", os.path.getsize(f"{AQUI}/../assets/heroe.glb") // 1024, "KB")
