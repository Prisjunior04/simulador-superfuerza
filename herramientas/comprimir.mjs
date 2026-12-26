// Paso 7: comprime los GLB con cuantización + meshopt (three.js los lee con MeshoptDecoder).
//   npm i @gltf-transform/core @gltf-transform/extensions @gltf-transform/functions meshoptimizer
//   node comprimir.mjs entrada.glb salida.glb
import { NodeIO, PropertyType } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { weld, dedup, prune, meshopt, resample, simplifyPrimitive } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder, MeshoptSimplifier } from 'meshoptimizer';
import fs from 'node:fs';
// El cuerpo del héroe se aligera donde la superficie es lisa; la cara (con expresiones) no se toca.
const ALIGERAR = { cuerpo: { ratio: .70, error: .0006 } };
const [, , ent, sal] = process.argv, UV = /fracturas/.test(ent) ? 16 : 14;      // las fracturas llevan la UV repartida en 0..1: necesitan más bits
await MeshoptEncoder.ready; await MeshoptDecoder.ready; await MeshoptSimplifier.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
const doc = await io.read(ent);
await doc.transform(weld());
for (const m of doc.getRoot().listMeshes()) { const a = ALIGERAR[m.getName()]; if (a) for (const p of m.listPrimitives()) { const n = p.getIndices().getCount() / 3; simplifyPrimitive(p, { simplifier: MeshoptSimplifier, ...a }); console.log(m.getName(), n, '->', p.getIndices().getCount() / 3, 'triángulos'); } }
// Pistas que el juego no usa: escalas, posiciones (salvo la pelvis) y los huesos que mueven los muelles.
for (const a of doc.getRoot().listAnimations()) for (const c of a.listChannels()) { const n = c.getTargetNode()?.getName() ?? '', p = c.getTargetPath(); if (p === 'scale' || /^(faja|coleta)/.test(n) || (p === 'translation' && n !== 'pelvis')) { const s = c.getSampler(); c.dispose(); s.dispose(); } }
await doc.transform(dedup({ propertyTypes: [PropertyType.ACCESSOR, PropertyType.TEXTURE] }),   // sin fusionar materiales: su nombre elige el sombreador
  weld(), resample({ tolerance: 1e-4 }), prune({ keepAttributes: true, keepLeaves: true }),
  meshopt({ encoder: MeshoptEncoder, level: 'medium', quantizePosition: 15, quantizeNormal: 10, quantizeTexcoord: UV, quantizeColor: 8, quantizeWeight: 8 }));
await io.write(sal, doc);
console.log(sal.split('/').pop(), (fs.statSync(ent).size / 1024 | 0) + ' KB -> ' + (fs.statSync(sal).size / 1024 | 0) + ' KB');
