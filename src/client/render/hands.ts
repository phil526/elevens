// 28 Dec 2026: fingers. The MakeHuman bodies have three bones per finger; the captured clips carry
// no finger motion, so the hands take a pose of their own each frame, as broadcast footage shows
// them: a relaxed cascade of curled fingers when standing and walking, a loose fist when running
// hard, tight fists in a fist pump or a leaping celebration, open flat hands for claps, the
// aeroplane and a keeper's saves, an index finger up when pointing, a cupped hand at the ear.
import * as THREE from 'three';

/** Curl per finger, thumb first, 0 straight .. 1 fully closed. */
export type HandShape = readonly [number, number, number, number, number];

export const HAND_SHAPES = {
  relaxed: [0.22, 0.28, 0.36, 0.44, 0.52],
  run: [0.42, 0.55, 0.64, 0.7, 0.76],
  fist: [0.85, 1, 1, 1, 1],
  open: [0.04, 0.05, 0.05, 0.07, 0.09],
  point: [0.75, 0, 1, 1, 1],
  cup: [0.2, 0.42, 0.48, 0.54, 0.6],
} as const satisfies Record<string, HandShape>;
export type HandShapeName = keyof typeof HAND_SHAPES;

/** Bend at full curl (radians) for the three bones of a finger, and of the thumb. */
const FINGER_BEND = [1.45, 1.65, 1.1] as const;
const THUMB_BEND = [0.45, 0.75, 0.95] as const;
/** Fingers drawn in towards the middle finger (radians at the knuckle), so hands don't look splayed. */
const CLOSE_IN = [0, 0.07, 0, -0.06, -0.12] as const;

const FINGERS = ['Thumb', 'Index', 'Middle', 'Ring', 'Pinky'] as const;
/** Most a finger (and the thumb) curls on the HD bodies (28 Dec 2026), as a share of full curl. */
const CURL_MAX = 0.6;
const THUMB_MAX = 0.4;

/** Goal reactions and captured celebration clips: what the hands do (left, right). */
const REACT_HANDS: Record<string, [HandShapeName, HandShapeName]> = {
  fistPump: ['fist', 'fist'], armsUp: ['fist', 'fist'], kjump: ['fist', 'fist'], kleap: ['fist', 'fist'],
  cheera: ['fist', 'fist'], cheerb: ['fist', 'fist'], cheerc: ['fist', 'fist'],
  clap: ['open', 'open'], kclap: ['open', 'open'], highFive: ['open', 'open'], aeroplane: ['open', 'open'], kplane: ['open', 'open'],
  armsWide: ['open', 'open'], appeal: ['open', 'open'], protest: ['open', 'open'], headInHands: ['cup', 'cup'],
  cupEar: ['relaxed', 'cup'], kear: ['relaxed', 'cup'], badgeKiss: ['relaxed', 'point'], kpoint: ['relaxed', 'point'],
  pointCrowd: ['relaxed', 'point'], point: ['relaxed', 'point'], refPoint: ['relaxed', 'point'], kneelSky: ['point', 'point'],
  dance: ['run', 'run'], kdance: ['run', 'run'], kneeSlide: ['open', 'open'], kslide: ['open', 'open'],
  handsOnHips: ['relaxed', 'relaxed'], dejected: ['relaxed', 'relaxed'], urge: ['fist', 'fist'],
};

export function reactHands(kind: string | null | undefined): [HandShapeName, HandShapeName] | null {
  return (kind && REACT_HANDS[kind]) || null;
}

interface FingerBone { bone: THREE.Object3D; rest: THREE.Quaternion; curl: THREE.Vector3; close: THREE.Vector3; f: number; k: number }

export class Hands {
  private bones: FingerBone[][] = [[], []];
  /** Current curl per hand and finger (eased towards the target shape). */
  readonly curl = [new Float32Array(HAND_SHAPES.relaxed), new Float32Array(HAND_SHAPES.relaxed)];
  readonly ok: boolean;
  private q = new THREE.Quaternion();
  private q2 = new THREE.Quaternion();

  /** Reads the finger bones of a body in its bind pose; `ok` is false for bodies without fingers. */
  constructor(model: THREE.Object3D) {
    model.updateMatrixWorld(true);
    const wp = (o: THREE.Object3D) => model.worldToLocal(o.getWorldPosition(new THREE.Vector3()));
    const restChar = (o: THREE.Object3D) => {
      const q = new THREE.Quaternion();
      for (let n: THREE.Object3D | null = o; n && n !== model; n = n.parent) q.premultiply(n.quaternion);
      return q;
    };
    let found = 0;
    (['Left', 'Right'] as const).forEach((side, s) => {
      const get = (n: string) => model.getObjectByName(`${side}Hand${n}`);
      const hand = model.getObjectByName(`${side}Hand`), i1 = get('Index1'), p1 = get('Pinky1'), m1 = get('Middle1');
      if (!hand || !i1 || !p1 || !m1) return;
      const H = wp(hand), I = wp(i1).sub(H), P = wp(p1).sub(H), M = wp(m1);
      // Palm side: the back of the hand faces out from the body in the A-pose bind pose.
      const palm = s === 0 ? new THREE.Vector3().crossVectors(P, I) : new THREE.Vector3().crossVectors(I, P);
      palm.normalize();
      FINGERS.forEach((F, f) => {
        for (let k = 1; k <= 3; k++) {
          const b = get(`${F}${k}`);
          if (!b) continue;
          const next = get(`${F}${k + 1}`) ?? get(`${F}${k}`)!;
          const prev = k > 1 ? get(`${F}${k - 1}`)! : null;
          const a = wp(b);
          // Direction of this segment (the last one carries on from the one before it).
          const dir = next !== b ? wp(next).sub(a) : prev ? a.clone().sub(wp(prev)) : I.clone();
          dir.normalize();
          const curlC = new THREE.Vector3().crossVectors(dir, palm).normalize();
          // Towards the middle finger, about the palm normal.
          const toMid = M.clone().sub(wp(get(`${F}1`)!));
          const closeC = toMid.lengthSq() > 1e-8 ? new THREE.Vector3().crossVectors(dir, toMid).normalize() : new THREE.Vector3();
          const inv = restChar(b).invert();
          this.bones[s].push({ bone: b, rest: b.quaternion.clone(), curl: curlC.applyQuaternion(inv), close: closeC.applyQuaternion(inv), f, k: k - 1 });
          found++;
        }
      });
    });
    this.ok = found >= 20;
  }

  /** Ease each hand towards its shape and pose the finger bones. */
  update(dt: number, left: HandShape, right: HandShape, rate = 10) {
    if (!this.ok) return;
    const e = 1 - Math.exp(-dt * rate);
    for (let s = 0; s < 2; s++) {
      const want = s === 0 ? left : right, cur = this.curl[s];
      for (let f = 0; f < 5; f++) cur[f] += (want[f] - cur[f]) * e;
      for (const b of this.bones[s]) {
        // The HD bodies' finger bones are fitted to fingers modelled together, so they curl to a
        // loose fist at most: a full fist would pull the touching fingers apart.
        const c = cur[b.f] * (b.f === 0 ? THUMB_MAX : CURL_MAX);
        const ang = c * (b.f === 0 ? THUMB_BEND[b.k] : FINGER_BEND[b.k]);
        this.q.setFromAxisAngle(b.curl, ang);
        b.bone.quaternion.copy(b.rest).multiply(this.q);
        if (b.k === 0 && CLOSE_IN[b.f] !== 0) b.bone.quaternion.multiply(this.q2.setFromAxisAngle(b.close, Math.abs(CLOSE_IN[b.f]) * (0.5 + 0.5 * c)));
      }
    }
  }
}
