// Device checks that change defaults (29 Nov 2026: Edge on Xbox).
//
// Edge on Xbox is Chromium, but it runs inside the console's app memory budget, shows the page on a
// TV (edges may be cut off by overscan) and, unless the page asks for it, turns the controller into a
// mouse pointer and uses B as the browser's Back button. `?xbox` on the address forces this mode so it
// can be tried on a PC.

export function isXbox(): boolean {
  if (typeof navigator === 'undefined') return false;
  if (/\bXbox\b/i.test(navigator.userAgent)) return true;
  try {
    return typeof location !== 'undefined' && new URLSearchParams(location.search).has('xbox');
  } catch {
    return false;
  }
}

/**
 * Ask Edge on Xbox to hand the controller to the page (Gamepad API) instead of moving a mouse
 * pointer, and keep B from leaving the game through the browser's Back. Safe to call anywhere.
 */
export function setUpXbox(): void {
  if (!isXbox()) return;
  document.documentElement.classList.add('xbox');
  try {
    (navigator as Navigator & { gamepadInputEmulation?: string }).gamepadInputEmulation = 'gamepad';
  } catch {
    /* not supported: the controller stays a pointer, which still works on the menus */
  }
  // B on the controller can still reach the browser as Back. Keep one extra history entry so it
  // lands back on the game; the game's own B handling (menu back, pause) runs from the Gamepad API.
  try {
    history.pushState({ elevens: 1 }, '');
    addEventListener('popstate', () => history.pushState({ elevens: 1 }, ''));
  } catch {
    /* sandboxed frame: nothing to do */
  }
}

/**
 * Played from the Trocadero Arcade website (phil526.github.io): the main menu and the pause menu
 * then offer "Back to arcade", which opens the arcade's home page. Hidden on the Claude link and
 * elsewhere (add `?arcade` to the address to show it anywhere).
 */
export function onArcade(): boolean {
  if (typeof location === 'undefined') return false;
  return /^(phil526\.github\.io|(www\.)?trocaderoarcade\.com)$/.test(location.hostname) || new URLSearchParams(location.search).has('arcade');
}
export const ARCADE_URL = (typeof location !== 'undefined' && /trocaderoarcade\.com$/.test(location.hostname) ? location.origin + '/' : 'https://www.trocaderoarcade.com/');
/** Leaves for the arcade's home page, a moment after the menu sound has started. */
export function goToArcade(): void {
  setTimeout(() => { location.href = ARCADE_URL; }, 200);
}
