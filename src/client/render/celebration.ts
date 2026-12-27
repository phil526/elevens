// Goal celebrations, staged as a short cinematic before the net-cam replay (offline; the match
// waits): the scorer peels away towards the corner and then slides on his knees, kisses the club
// crest in front of the fans, pulls his teammates into a bouncing huddle, banks round like an
// aeroplane, drops to his knees pointing at the sky, cups his ear or points at the camera, leads a
// little dance in a line, has his teammates bow down to him, or plays one of the captured
// cheers, while the nearest teammates chase him and join in. Presentation only: the
// views here are copies of the live view with the players moved for the shot.

import * as THREE from 'three';
import { PITCH } from '../../shared/config';
import type { ViewPlayer, ViewState } from '../view';
import type { CineShot } from './cinematic';
import type { ReactionDirector, ReactionKind } from './reactions';

export type CelebKind = 'kneeSlide' | 'badgeKiss' | 'huddle' | 'cheer' | 'aeroplane' | 'kneelSky' | 'cupEar' | 'pointCrowd' | 'dance' | 'bow';
export const CELEB_KINDS: readonly CelebKind[] = ['kneeSlide', 'badgeKiss', 'huddle', 'cheer', 'aeroplane', 'kneelSky', 'cupEar', 'pointCrowd', 'dance', 'bow'];

export const CELEB = {
  length: 6.4, // seconds
  fade: 0.35,
  delay: 0.45, // live play after the goal before the cut
  run: 6.6, // scorer's sprint, m/s
  maxRun: 19, // metres
  slide: 3.4, // knee slide, metres
  slideTime: 1.15,
  mateSpeed: 7.2,
  mates: 4,
  pileIn: 0.25, // the first teammate reaches him this long after he stops
  pileGap: 0.22, // and the next ones this far apart
  mateFar: 24, // metres: the furthest start for a teammate
  arc: 0.3, // the aeroplane's curve, as a share of the run
  dancers: 2, // teammates either side of him in the dance line
  clear: 5, // other players are kept this far from the celebration
} as const;

interface XZ { x: number; z: number }
interface Mate { id: number; from: XZ; to: XZ; t0: number; t1: number; face: number; kind: ReactionKind }
export interface CelebPlan {
  kind: CelebKind;
  scorer: number;
  team: 0 | 1;
  from: XZ;
  to: XZ;
  runEnd: number;
  slideTo: XZ;
  face: number;
  mates: Mate[];
  /** Where the camera ends up looking. */
  centre: XZ;
}

const clamp01 = (x: number) => Math.min(1, Math.max(0, x));
/** Keep a point on the grass (a little past the lines is fine, never into the boards). */
const clampPitch = (q: XZ): XZ => ({ x: Math.max(-PITCH.halfLength - 1.5, Math.min(PITCH.halfLength + 1.5, q.x)), z: Math.max(-PITCH.halfWidth - 1.5, Math.min(PITCH.halfWidth + 1.5, q.z)) });
const smooth = (x: number) => { const t = clamp01(x); return t * t * (3 - 2 * t); };

/** Which celebration for this goal: varied by the scorer and the number of goals so far. */
export function celebKindFor(scorer: number, goals: number): CelebKind {
  return CELEB_KINDS[(scorer * 3 + goals * 7 + 1) % CELEB_KINDS.length];
}

/**
 * Plan the celebration from the live view at the cut. `scorer` celebrates (for an own goal, the
 * nearest player of the scoring side is passed in instead).
 */
export function planCelebration(live: ViewState, scorer: number, team: 0 | 1, kind: CelebKind): CelebPlan {
  const L = PITCH.halfLength, W = PITCH.halfWidth;
  const s = live.players[scorer];
  const from = { x: s.pos.x, z: s.pos.z };
  const side = Math.sign(live.ball.pos.x || from.x || 1);
  const zs = Math.sign(from.z || 1);
  // Towards the corner by the fans (a huddle stays near where he scored).
  let to: XZ = kind === 'huddle' ? { x: from.x - side * 3, z: from.z * 0.8 } : { x: side * (L - 7), z: zs * (W - 4.5) };
  let dx = to.x - from.x, dz = to.z - from.z, d = Math.hypot(dx, dz);
  const maxRun = kind === 'huddle' ? 7 : CELEB.maxRun;
  if (d > maxRun) { to = { x: from.x + (dx / d) * maxRun, z: from.z + (dz / d) * maxRun }; dx = to.x - from.x; dz = to.z - from.z; d = maxRun; }
  if (d < 2) { to = { x: from.x - side * 4, z: from.z + zs * 3 }; dx = to.x - from.x; dz = to.z - from.z; d = Math.hypot(dx, dz); }
  const runEnd = Math.min(2.8, Math.max(1, d / CELEB.run));
  const ux = dx / d, uz = dz / d;
  const slideTo = kind === 'kneeSlide' ? { x: to.x + ux * CELEB.slide, z: to.z + uz * CELEB.slide } : { ...to };
  // Facing at the end: along the slide, out to the fans for the crest, else back up the pitch.
  const runFace = Math.atan2(uz, ux);
  const out = Math.abs(slideTo.z) > W - 9 ? Math.atan2(Math.sign(slideTo.z), 0) : Math.atan2(0, side);
  const face = kind === 'kneeSlide' ? runFace : kind === 'badgeKiss' ? out : Math.atan2(-slideTo.z, -slideTo.x);
  const centre = { ...slideTo };
  // The nearest teammates chase him (not the keeper). The celebration is a cut away from the live
  // play, so they start a few strides off (behind him as the camera sees it) and pile in within a
  // second of him stopping, rather than jogging in from 40 m away.
  const near = live.players
    .filter((p) => p.team === team && p.id !== scorer && !p.off && p.role !== 'GK')
    .map((p) => ({ p, d: Math.hypot(p.pos.x - centre.x, p.pos.z - centre.z) }))
    .sort((a, b) => a.d - b.d)
    .slice(0, kind === 'huddle' ? CELEB.mates + 1 : CELEB.mates);
  const mates: Mate[] = near.map(({ p }, i) => {
    let slot: XZ;
    if (kind === 'dance' && i < CELEB.dancers) {
      // In a line with him, shoulder to shoulder, all facing the same way.
      const side = i % 2 ? -1 : 1, rank = Math.floor(i / 2) + 1;
      slot = { x: centre.x - Math.sin(face) * side * rank * 0.95, z: centre.z + Math.cos(face) * side * rank * 0.95 };
    } else if (kind === 'bow') {
      // Either side of him and a little in front (the camera still sees him), bowing down.
      const side = i % 2 ? -1 : 1, rank = Math.floor(i / 2);
      const a = face + side * (1.3 + rank * 0.4);
      slot = { x: centre.x + Math.cos(a) * (1.6 + rank * 0.3), z: centre.z + Math.sin(a) * (1.6 + rank * 0.3) };
    } else if (kind === 'huddle') {
      // A ring, shoulder to shoulder, the scorer in it too.
      const n = near.length + 1, a = face + ((i + 1) / n) * Math.PI * 2;
      slot = { x: centre.x + Math.cos(a) * 0.62, z: centre.z + Math.sin(a) * 0.62 };
    } else {
      // Beside and behind him as the camera (in front of him) sees it, so every face is in shot.
      const a = face + Math.PI + (i - (near.length - 1) / 2) * 0.78;
      const r = 1.05 + (i % 2) * 0.4;
      slot = { x: centre.x + Math.cos(a) * r, z: centre.z + Math.sin(a) * r };
    }
    // Arrive just after him, one after another, from behind and either side of him.
    const t0 = 0.05;
    const t1 = runEnd + CELEB.pileIn + i * CELEB.pileGap;
    const d0 = Math.min(CELEB.mateFar, Math.max(3, CELEB.mateSpeed * (t1 - t0)));
    const away = face + Math.PI + (i - (near.length - 1) / 2) * 0.55 + (i % 2 ? 0.2 : -0.2);
    const from = clampPitch({ x: slot.x + Math.cos(away) * d0, z: slot.z + Math.sin(away) * d0 });
    const toC = Math.atan2(centre.z - slot.z, centre.x - slot.x);
    const kinds: ReactionKind[] = ['armsUp', 'fistPump', 'highFive', 'clap'];
    const dancer = kind === 'dance' && i < CELEB.dancers;
    const mk: ReactionKind = kind === 'huddle' ? 'huddle' : kind === 'bow' ? 'bow' : dancer ? 'dance' : kinds[i % kinds.length];
    return { id: p.id, from, to: slot, t0, t1, face: dancer ? face : toC, kind: mk };
  });
  if (kind === 'huddle') {
    // The scorer stands in the ring.
    const n = near.length + 1;
    slideTo.x = centre.x + Math.cos(face) * 0.62 * (n > 1 ? 1 : 0);
    slideTo.z = centre.z + Math.sin(face) * 0.62 * (n > 1 ? 1 : 0);
  }
  return { kind, scorer, team, from, to, runEnd, slideTo, face: kind === 'huddle' ? Math.atan2(centre.z - slideTo.z, centre.x - slideTo.x) : face, mates, centre: { ...centre } };
}

/** Queue the poses (render/reactions.ts) for the plan on the renderer's reaction director. */
export function celebrationReactions(plan: CelebPlan, rr: ReactionDirector) {
  const s = plan.scorer, end = CELEB.length + 0.5;
  rr.cancel(s);
  for (const m of plan.mates) rr.cancel(m.id);
  if (plan.kind === 'kneeSlide') rr.add(s, 'kneeSlide', end - plan.runEnd + 0.1, Math.max(0, plan.runEnd - 0.12));
  else if (plan.kind === 'badgeKiss') { rr.add(s, 'badgeKiss', 2.6, plan.runEnd + 0.1); rr.add(s, 'armsUp', end, plan.runEnd + 2.6); }
  else if (plan.kind === 'huddle') {
    const first = Math.min(...plan.mates.map((m) => m.t1), plan.runEnd + 0.5);
    rr.add(s, 'huddle', end, first);
  }
  else if (plan.kind === 'aeroplane') { rr.add(s, 'aeroplane', plan.runEnd + 1.2, 0.25); rr.add(s, 'armsUp', end, plan.runEnd + 1.2); }
  else if (plan.kind === 'kneelSky') rr.add(s, 'kneelSky', end - plan.runEnd, plan.runEnd);
  else if (plan.kind === 'cupEar') { rr.add(s, 'cupEar', 2.4, plan.runEnd + 0.25); rr.add(s, 'armsWide', end, plan.runEnd + 2.6); }
  else if (plan.kind === 'pointCrowd') { rr.add(s, 'pointCrowd', 2.4, plan.runEnd + 0.15); rr.add(s, 'fistPump', end, plan.runEnd + 2.5); }
  else if (plan.kind === 'bow') rr.add(s, 'armsWide', end, plan.runEnd + 0.3);
  let danceAt = 0;
  if (plan.kind === 'dance') {
    // Everyone in the line starts on the same beat.
    // (A dancer still on his way joins in step as he arrives.)
    danceAt = Math.min(CELEB.length - 3, Math.max(plan.runEnd + 0.6, ...plan.mates.filter((m) => m.kind === 'dance').map((m) => m.t1 + 0.4)));
    rr.add(s, 'armsUp', danceAt, plan.runEnd);
    rr.add(s, 'dance', end, danceAt);
  }
  for (const m of plan.mates) rr.add(m.id, m.kind, end, m.kind === 'dance' ? danceAt : m.t1 + (m.kind === 'huddle' ? 0 : 0.1));
}

const at = (a: XZ, b: XZ, k: number): XZ => ({ x: a.x + (b.x - a.x) * k, z: a.z + (b.z - a.z) * k });

/** The scorer's position, velocity and facing t seconds in. */
function scorerAt(plan: CelebPlan, t: number): { pos: XZ; vel: XZ; face: number; sprint: boolean } {
  const dx = plan.to.x - plan.from.x, dz = plan.to.z - plan.from.z;
  const run = Math.atan2(dz, dx);
  if (t < plan.runEnd) {
    const k = t / plan.runEnd;
    const v = Math.hypot(dx, dz) / plan.runEnd;
    // Easing off over the last metres unless he slides.
    const slide = plan.kind === 'kneeSlide';
    const e = slide ? k : 0.7 * k + 0.3 * (1 - (1 - k) * (1 - k));
    const sp = slide ? v : v * (0.7 + 0.6 * (1 - k));
    const pos = at(plan.from, plan.to, e);
    if (plan.kind === 'aeroplane') {
      // Banking round in a wide curve, away from the touchline and back.
      // Bending in towards the middle of the pitch, never out over the touchline.
      const d = Math.hypot(dx, dz), nz = -dx / d, mz = (plan.from.z + plan.to.z) / 2;
      const bend = CELEB.arc * d * (nz * mz > 0 ? -1 : 1);
      const off = Math.sin(Math.PI * e) * bend, dOff = Math.cos(Math.PI * e) * Math.PI * bend / d;
      pos.x += (dz / d) * off; pos.z += (-dx / d) * off;
      const f = run - Math.atan(dOff);
      return { pos, vel: { x: Math.cos(f) * sp, z: Math.sin(f) * sp }, face: f, sprint: sp > 5 };
    }
    return { pos, vel: { x: Math.cos(run) * sp, z: Math.sin(run) * sp }, face: run, sprint: sp > 5 };
  }
  if (plan.kind === 'kneeSlide') {
    // On his knees: the body skates on, slowing (no stride: zero velocity keeps the legs folded).
    const k = clamp01((t - plan.runEnd) / CELEB.slideTime);
    const e = 1 - (1 - k) * (1 - k);
    return { pos: at(plan.to, plan.slideTo, e), vel: { x: 0, z: 0 }, face: run, sprint: false };
  }
  // Turning to the fans (or into the ring) once there.
  const k = smooth((t - plan.runEnd) / 0.6);
  const pos = plan.kind === 'huddle' ? at(plan.to, plan.slideTo, k) : plan.to;
  let f = run + Math.atan2(Math.sin(plan.face - run), Math.cos(plan.face - run)) * k;
  if (plan.kind === 'huddle' && k >= 1) f = plan.face;
  return { pos, vel: { x: 0, z: 0 }, face: f, sprint: false };
}

function blank(): ViewPlayer['action'] { return { type: 'none', t: 0, dur: 0 }; }

/** The live view with the celebration staged t seconds in. */
export function stageCelebration(live: ViewState, plan: CelebPlan, t: number): ViewState {
  const players = live.players.map((p) => {
    if (p.id === plan.scorer) {
      const s = scorerAt(plan, t);
      const cheer = plan.kind === 'cheer' && t >= plan.runEnd;
      return { ...p, pos: s.pos, vel: s.vel, facing: s.face, sprinting: s.sprint, jockeying: false, action: cheer ? { type: 'celebrate' as const, t: t - plan.runEnd, dur: CELEB.length } : blank() };
    }
    const m = plan.mates.find((q) => q.id === p.id);
    if (m) {
      const k = clamp01((t - m.t0) / Math.max(0.01, m.t1 - m.t0));
      const moving = t > m.t0 && t < m.t1;
      const dx = m.to.x - m.from.x, dz = m.to.z - m.from.z, d = Math.hypot(dx, dz) || 1;
      const v = moving ? CELEB.mateSpeed : 0;
      const runF = Math.atan2(dz, dx);
      const arrived = t >= m.t1;
      const fk = smooth((t - m.t1) / 0.4);
      const face = arrived ? runF + Math.atan2(Math.sin(m.face - runF), Math.cos(m.face - runF)) * fk : runF;
      return { ...p, pos: at(m.from, m.to, k), vel: { x: (dx / d) * v, z: (dz / d) * v }, facing: face, sprinting: moving, jockeying: false, action: blank() };
    }
    // Everyone else stands still, out of the way of the celebration.
    let pos = p.pos;
    const ox = p.pos.x - plan.centre.x, oz = p.pos.z - plan.centre.z, od = Math.hypot(ox, oz);
    if (od < CELEB.clear) pos = od > 0.01 ? { x: plan.centre.x + (ox / od) * CELEB.clear, z: plan.centre.z + (oz / od) * CELEB.clear } : { x: plan.centre.x, z: plan.centre.z - Math.sign(plan.centre.z || 1) * CELEB.clear };
    return { ...p, pos, vel: { x: 0, z: 0 }, sprinting: false, jockeying: false, action: p.action.type === 'celebrate' ? blank() : p.action };
  });
  return { ...live, phase: 'goal', players, humans: [false, false], restart: null, ball: { ...live.ball, vel: { x: 0, y: 0, z: 0 } } };
}

/**
 * The camera, as a TV director shoots it: during the run it backs away in front of the scorer at
 * chest height so he sprints at the lens, face in shot; once he stops it settles a few metres in
 * front of him (the way he faces), widening a touch as his teammates pile in behind and round him.
 * Low for a knee slide, higher for a huddle. `state` keeps the smoothing.
 */
export function celebrationShot(plan: CelebPlan, t: number, view: ViewState, state: { pos: THREE.Vector3; look: THREE.Vector3 }, dt: number): CineShot {
  const sp = view.players[plan.scorer].pos;
  // Who is in the group by now (the scorer counts twice: he stays the centre of the shot).
  let fx = sp.x * 2, fz = sp.z * 2, n = 2, arrived = 0;
  for (const m of plan.mates) if (t > m.t1 - 0.25) { const q = view.players[m.id].pos; fx += q.x; fz += q.z; n++; arrived++; }
  fx /= n; fz /= n;
  const huddle = plan.kind === 'huddle';
  const kneel = (plan.kind === 'kneeSlide' || plan.kind === 'kneelSky') && t > plan.runEnd;
  const line = plan.kind === 'dance' || plan.kind === 'bow';
  // During the run: ahead of him, a little to the pitch side, backing away as he comes.
  const run = Math.atan2(plan.to.z - plan.from.z, plan.to.x - plan.from.x);
  const toMid = Math.atan2(-sp.z, -sp.x);
  const lean = Math.sin(toMid - run) >= 0 ? 0.42 : -0.42;
  const runA = run + lean;
  const ax = sp.x + Math.cos(runA) * 5.6, az = sp.z + Math.sin(runA) * 5.6;
  // Once there: in front of him, slowly drifting round.
  const f = plan.face + 0.22 - 0.4 * smooth((t - plan.runEnd) / (CELEB.length - plan.runEnd));
  const dist = huddle ? 4.3 : kneel ? 3.7 : line ? 5.6 : 3.9 + Math.min(1.3, arrived * 0.32);
  const bx = fx + Math.cos(f) * dist, bz = fz + Math.sin(f) * dist;
  const w = smooth((t - plan.runEnd + 0.3) / 1.1);
  const h = huddle ? 2.5 : kneel ? 1.05 : 1.5;
  const want = new THREE.Vector3(ax + (bx - ax) * w, 1.5 + (h - 1.5) * w, az + (bz - az) * w);
  // Never right on top of the scorer (a captured cheer can carry him towards the lens).
  const minD = kneel ? 2.9 : 3.3;
  const ox = want.x - sp.x, oz = want.z - sp.z, od = Math.hypot(ox, oz);
  if (od < minD && od > 1e-3) { want.x = sp.x + (ox / od) * minD; want.z = sp.z + (oz / od) * minD; }
  // Never into the advertising boards or the stand.
  want.x = Math.max(-PITCH.halfLength - 3, Math.min(PITCH.halfLength + 3, want.x));
  want.z = Math.max(-PITCH.halfWidth - 3, Math.min(PITCH.halfWidth + 3, want.z));
  const lx = sp.x + (fx - sp.x) * w, lz = sp.z + (fz - sp.z) * w;
  const look = new THREE.Vector3(lx, huddle ? 1.0 : kneel ? 0.95 : 1.3, lz);
  const k = 1 - Math.exp(-dt * 4);
  if (state.pos.lengthSq() === 0) { state.pos.copy(want); state.look.copy(look); } else { state.pos.lerp(want, k); state.look.lerp(look, Math.min(1, k * 1.6)); }
  return { pos: { x: state.pos.x, y: state.pos.y, z: state.pos.z }, look: { x: state.look.x, y: state.look.y, z: state.look.z }, fov: 36, near: 0.08 };
}
