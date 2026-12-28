// 28 Dec 2026: finger animation from Handcraft.
// Hand animations: Handcraft by Kevin Ngo (MIT licence), github.com/kevintngo/handcraft (af2c578).
//
// Handcraft's clips were baked to a rig-free "curl" format (public/models/handcraft.json, schema
// handcraft-curl/1, 30 fps): per frame and finger bone, a rotation vector relative to the bind pose
// in a basis built from the hand itself (x along the bone, z the palm normal, y = z cross x), so any
// skeleton with three bones per finger and near-straight fingers at rest can play them. This layer
// sits over render/hands.ts: Hands sets each finger's shape for the frame, then a clip, where one
// fits the moment (pointing, a keeper's catch, a manager beckoning, a tired player), is blended
// over it with its own weight, eased in and out.
import * as THREE from 'three';

export interface HandBank {
  schema: 'handcraft-curl/1';
  fps: number;
  clips: Record<string, { frames: number; loop: boolean; l: number[]; r: number[]; events?: { t: number; label: string }[] }>;
}

const FINGERS = ['Thumb', 'Index', 'Middle', 'Ring', 'Pinky'] as const;
const MAX_BLEND = 0.55;

/** Non-looping clips stop here (seconds) while the moment lasts, before their own "relax" ending. */
const HOLD: Record<string, number> = { Point: 2.3, Halt: 1.8, Beckon: 2.5, Catch: 1.4, Approve: 1.6 };

interface Bone { bone: THREE.Object3D; rest: THREE.Quaternion; x: THREE.Vector3; y: THREE.Vector3; z: THREE.Vector3 }

export class HandcraftPlayer {
  private sides: (Bone | null)[][] = [[], []];
  private q = new THREE.Quaternion();
  private t = new THREE.Quaternion();
  private a = new THREE.Vector3();
  /** Per hand: the clip playing, its time and its weight. */
  private state = [{ clip: null as string | null, want: null as string | null, t: 0, w: 0, target: 0 }, { clip: null as string | null, want: null as string | null, t: 0, w: 0, target: 0 }];
  readonly ok: boolean;

  constructor(model: THREE.Object3D, private bank: HandBank, private phase = 0) {
    model.updateMatrixWorld(true);
    const wp = (o: THREE.Object3D) => model.worldToLocal(o.getWorldPosition(new THREE.Vector3()));
    const restChar = (o: THREE.Object3D) => {
      const q = new THREE.Quaternion();
      for (let n: THREE.Object3D | null = o; n && n !== model; n = n.parent) q.premultiply(n.quaternion);
      return q;
    };
    let found = 0;
    (['Left', 'Right'] as const).forEach((Side, s) => {
      const get = (F: string, k: number) => model.getObjectByName(`${Side}Hand${F}${k}`);
      const hand = model.getObjectByName(`${Side}Hand`), i1 = get('Index', 1), p1 = get('Pinky', 1);
      if (!hand || !i1 || !p1) return;
      const H = wp(hand), I = wp(i1).sub(H), P = wp(p1).sub(H);
      const palm = (s === 0 ? new THREE.Vector3().crossVectors(P, I) : new THREE.Vector3().crossVectors(I, P)).normalize();
      for (const F of FINGERS) for (let k = 1; k <= 3; k++) {
        const b = get(F, k);
        if (!b) { this.sides[s].push(null); continue; }
        const at = wp(b), next = get(F, k + 1), prev = k > 1 ? get(F, k - 1) : null;
        const x = next ? wp(next).sub(at) : prev ? at.clone().sub(wp(prev)) : I.clone();
        x.normalize();
        const z = palm.clone().addScaledVector(x, -palm.dot(x)).normalize();
        const y = new THREE.Vector3().crossVectors(z, x);
        const inv = restChar(b).invert();
        this.sides[s].push({ bone: b, rest: b.quaternion.clone(), x: x.applyQuaternion(inv), y: y.applyQuaternion(inv), z: z.applyQuaternion(inv) });
        found++;
      }
    });
    this.ok = bank.schema === 'handcraft-curl/1' && found >= 20;
  }

  has(clip: string) { return !!this.bank.clips[clip]; }

  /**
   * Call after Hands.update each frame: which clip each hand wants (null for none) and how much
   * of it. A change of clip fades the old one out before the new one starts from its beginning.
   */
  update(dt: number, left: string | null, right: string | null, wl = 1, wr = 1) {
    if (!this.ok) return;
    for (let s = 0; s < 2; s++) {
      const st = this.state[s];
      const want = s === 0 ? left : right;
      st.want = want && this.bank.clips[want] ? want : null;
      st.target = s === 0 ? wl : wr;
      if (st.clip !== st.want) {
        st.w = Math.max(0, st.w - dt * 6);
        if (st.w <= 0.02) { st.clip = st.want; st.t = this.bank.clips[st.want ?? '']?.loop ? this.phase : 0; st.w = 0; }
      } else if (st.clip) st.w += (st.target - st.w) * (1 - Math.exp(-dt * 7));
      if (!st.clip) continue;
      st.t += dt;
      const c = this.bank.clips[st.clip];
      const t = c.loop ? st.t : Math.min(st.t, HOLD[st.clip] ?? Infinity);
      // At most a little over half of the captured curl: the HD bodies' fingers are modelled touching
      // and tear apart in a full fist (28 Dec 2026).
      if (st.w > 0.01) this.pose(s, st.clip, t, Math.min(1, st.w) * MAX_BLEND);
    }
  }

  /** Pose one hand (0 left, 1 right) at time t of a clip, blended by w over the bones' current rotation. */
  pose(s: number, clip: string, t: number, w = 1) {
    const bones = this.sides[s], c = this.bank.clips[clip];
    if (!bones?.length || !c) return false;
    const n = c.frames, data = s === 0 ? c.l : c.r;
    let f = t * this.bank.fps;
    f = c.loop ? ((f % (n - 1)) + (n - 1)) % (n - 1) : Math.min(Math.max(f, 0), n - 1);
    const f0 = Math.floor(f), f1 = Math.min(f0 + 1, n - 1), u = f - f0;
    bones.forEach((b, i) => {
      if (!b) return;
      const o0 = (f0 * 15 + i) * 3, o1 = (f1 * 15 + i) * 3;
      const vx = data[o0] + (data[o1] - data[o0]) * u, vy = data[o0 + 1] + (data[o1 + 1] - data[o0 + 1]) * u, vz = data[o0 + 2] + (data[o1 + 2] - data[o0 + 2]) * u;
      const a = this.a.set(0, 0, 0).addScaledVector(b.x, vx).addScaledVector(b.y, vy).addScaledVector(b.z, vz);
      const ang = a.length();
      this.q.identity();
      if (ang > 1e-6) this.q.setFromAxisAngle(a.multiplyScalar(1 / ang), ang);
      this.t.copy(b.rest).multiply(this.q);
      if (w >= 1) b.bone.quaternion.copy(this.t);
      else b.bone.quaternion.slerp(this.t, w);
    });
    return true;
  }

  /** The clip each hand is playing (for tests and the debug overlay). */
  get playing(): [string | null, string | null] { return [this.state[0].clip, this.state[1].clip]; }
}

/** Which Handcraft clip each hand plays for a reaction, a celebration clip or a keeper's move. */
const REACT_CLIPS: Record<string, [string | null, string | null]> = {
  point: [null, 'Point'], pointCrowd: [null, 'Point'], kpoint: [null, 'Point'], refPoint: [null, 'Point'], flagPoint: [null, 'Point'],
  kneelSky: ['Point', 'Point'], badgeKiss: [null, 'Point'],
  urge: [null, 'Beckon'], call: [null, 'Beckon'],
  protest: ['Halt', 'Halt'], appeal: ['Halt', 'Halt'], organise: [null, 'Halt'],
  dejected: ['Fatigue', 'Fatigue'], stretch: ['Stretch', 'Stretch'],
  catch: ['Catch', 'Catch'],
};

export function handcraftFor(kind: string | null | undefined): [string | null, string | null] | null {
  return (kind && REACT_CLIPS[kind]) || null;
}
