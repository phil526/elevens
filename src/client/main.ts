import './ui/styles.css';
import { App } from './app';
import { setUpXbox } from './platform';

type BootWindow = Window & { __elevensStarted?: boolean; __elevensBootSay?: (text: string, isError?: boolean) => void; __elevens?: App };
const w = window as BootWindow;

setUpXbox();

/** Hides the start-up screen (public/boot.js) once the game has drawn its first screen. */
function started(): void {
  w.__elevensStarted = true;
  document.getElementById('boot')?.remove();
}

try {
  const app = new App();
  // Automated browser tests read match state through this hook; it is only exposed on request.
  if (new URLSearchParams(location.search).has('test')) w.__elevens = app;
  const ui = document.getElementById('ui');
  if (ui && ui.childElementCount) started();
  else if (ui) {
    const watch = new MutationObserver(() => {
      if (ui.childElementCount) { watch.disconnect(); started(); }
    });
    watch.observe(ui, { childList: true });
  } else started();
} catch (e) {
  console.error(e);
  const msg = e instanceof Error ? e.message : String(e);
  const say = w.__elevensBootSay;
  if (say) say(/webgl|context/i.test(msg) ? `3D graphics could not start: ${msg}` : msg, true);
  else throw e;
}
