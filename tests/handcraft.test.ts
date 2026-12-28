import { readFileSync } from 'node:fs';
import * as THREE from 'three';
import { describe, expect, it } from 'vitest';
import { HandcraftPlayer, handcraftFor, type HandBank } from '../src/client/render/handcraft';

const bank = JSON.parse(readFileSync(new URL('../public/models/handcraft.json', import.meta.url), 'utf8')) as HandBank & { credit: string };

/** A model with two hands hanging down, palms facing the body, five straight three-bone fingers each. */
function rig() {
  const model = new THREE.Group();
  for (const [side, sx] of [['Left', 1], ['Right', -1]] as const) {
    const hand = new THREE.Object3D(); hand.name = `${side}Hand`; hand.position.set(0.3 * sx, 0.9, 0); model.add(hand);
    ['Thumb', 'Index', 'Middle', 'Ring', 'Pinky'].forEach((F, f) => {
      let parent: THREE.Object3D = hand;
      for (let k = 1; k <= 3; k++) {
        const b = new THREE.Object3D(); b.name = `${side}Hand${F}${k}`;
        if (k === 1) b.position.set(0, -0.08, f === 0 ? 0.035 : 0.025 - f * 0.017); else b.position.set(0, -0.03, 0);
        parent.add(b); parent = b;
      }
    });
  }
  return model;
}

describe('Handcraft finger clips (28 Dec 2026)', () => {
  it('ships the baked clips with the credit line', () => {
    expect(bank.schema).toBe('handcraft-curl/1');
    expect(bank.credit).toContain('Handcraft by Kevin Ngo (MIT licence)');
    for (const name of ['Rest', 'Point', 'Catch', 'Fatigue', 'Halt', 'Beckon']) {
      const c = bank.clips[name];
      expect(c, name).toBeTruthy();
      expect(c.l.length).toBe(c.frames * 45);
      expect(c.r.length).toBe(c.frames * 45);
    }
  });
  it('maps football moments to clips', () => {
    expect(handcraftFor('pointCrowd')).toEqual([null, 'Point']);
    expect(handcraftFor('catch')).toEqual(['Catch', 'Catch']);
    expect(handcraftFor('dejected')).toEqual(['Fatigue', 'Fatigue']);
    expect(handcraftFor('fistPump')).toBeNull();
    for (const pair of ['point', 'urge', 'protest', 'stretch', 'kneelSky'].map(handcraftFor)) for (const c of pair!) if (c) expect(bank.clips[c]).toBeTruthy();
  });
  it('curls the fingers towards the palm, and a point leaves the index straighter than the rest', () => {
    const model = rig();
    const hp = new HandcraftPlayer(model, bank);
    expect(hp.ok).toBe(true);
    model.updateMatrixWorld(true);
    const tip = (n: string) => model.getObjectByName(n)!.getWorldPosition(new THREE.Vector3());
    const rest = tip('RightHandMiddle3').clone();
    hp.pose(1, 'Point', 1.0);
    model.updateMatrixWorld(true);
    const idx = model.getObjectByName('RightHandIndex1')!.quaternion.angleTo(new THREE.Quaternion());
    const mid = model.getObjectByName('RightHandMiddle1')!.quaternion.angleTo(new THREE.Quaternion());
    expect(mid).toBeGreaterThan(idx);
    expect(tip('RightHandMiddle3').distanceTo(rest)).toBeGreaterThan(0.005);
  });
  it('fades a clip in and swaps clips through zero weight', () => {
    const model = rig();
    const hp = new HandcraftPlayer(model, bank);
    for (let i = 0; i < 30; i++) hp.update(1 / 30, 'Rest', 'Point');
    expect(hp.playing).toEqual(['Rest', 'Point']);
    hp.update(1 / 30, 'Rest', 'Catch');
    expect(hp.playing[1]).toBe('Point');
    for (let i = 0; i < 30; i++) hp.update(1 / 30, 'Rest', 'Catch');
    expect(hp.playing[1]).toBe('Catch');
  });
});
