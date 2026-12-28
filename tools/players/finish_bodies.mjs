// Turns Blender's body exports (tools/players/make_bodies.py) into the game's body files.
//
//   node tools/players/finish_bodies.mjs <dir with body-x-raw.glb and body-x-kit.png> [keys]
//
// The clips and the game measure the skeleton the way the old bodies had it: an Armature node
// scaled 0.01 with the joints in centimetres (realplayer.ts compares Hips heights between the body
// and the clips' rigs). The mesh stays in metres, so each inverse bind matrix gains the 100x scale.
import { copyFileSync } from 'node:fs';
import { NodeIO } from '@gltf-transform/core';

const dir = process.argv[2];
const keys = (process.argv[3] ?? 'abc').split('');
const OUT = new URL('../../public/models/', import.meta.url).pathname;
const io = new NodeIO();

for (const k of keys) {
  const doc = await io.read(`${dir}/body-${k}-raw.glb`);
  const root = doc.getRoot();
  const arm = root.listNodes().find((n) => n.getName() === 'Armature');
  if (!arm) throw new Error('no Armature node');
  arm.setScale([0.01, 0.01, 0.01]);
  const skin = root.listSkins()[0];
  const joints = new Set(skin.listJoints());
  for (const j of joints) j.setTranslation(j.getTranslation().map((v) => v * 100));
  const ibm = skin.getInverseBindMatrices();
  const a = ibm.getArray().slice();
  for (let i = 0; i < a.length; i += 16) for (let c = 0; c < 4; c++) for (let r = 0; r < 3; r++) a[i + c * 4 + r] *= 100;
  ibm.setArray(a);
  for (const m of root.listMaterials()) m.setDoubleSided(false);
  for (const n of root.listNodes()) if (n.getMesh()) n.setName('char1');
  await io.write(`${OUT}body-${k}.glb`, doc);
  copyFileSync(`${dir}/body-${k}-kit.png`, `${OUT}body-${k}-kit.png`);
  console.log('wrote', `body-${k}.glb`, joints.size, 'joints');
}
