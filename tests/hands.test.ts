import { describe, expect, it } from 'vitest';
import { HAND_SHAPES, reactHands } from '../src/client/render/hands';

describe('hand shapes (28 Dec 2026 finger bones)', () => {
  it('keeps every curl between straight and closed', () => {
    for (const s of Object.values(HAND_SHAPES)) for (const c of s) { expect(c).toBeGreaterThanOrEqual(0); expect(c).toBeLessThanOrEqual(1); }
  });
  it('relaxed hands curl more towards the little finger, like real hands at rest', () => {
    const r = HAND_SHAPES.relaxed;
    for (let f = 1; f < 4; f++) expect(r[f + 1]).toBeGreaterThan(r[f]);
  });
  it('maps celebrations to fists, claps and saves to open hands, pointing to one finger', () => {
    expect(reactHands('fistPump')).toEqual(['fist', 'fist']);
    expect(reactHands('kjump')).toEqual(['fist', 'fist']);
    expect(reactHands('clap')).toEqual(['open', 'open']);
    expect(reactHands('kpoint')?.[1]).toBe('point');
    expect(HAND_SHAPES.point[1]).toBe(0);
    expect(reactHands('nothing')).toBeNull();
    expect(reactHands(null)).toBeNull();
  });
});
