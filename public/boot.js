// ELEVENS start-up screen (29 Nov 2026). A plain script, run before the game's module, so that a
// browser that cannot start the game (Edge on Xbox showed only a white page) shows what went wrong
// instead of nothing. index.html loads it as boot.js?v=N: bump N after a change (the offline cache keeps old copies). main.ts sets window.__elevensStarted and removes #boot once the menu is up.
(function () {
  var started = function () { return !!window.__elevensStarted; };
  var box = function () { return document.getElementById('boot'); };
  var say = function (text, isError) {
    var b = box();
    if (!b) return;
    var m = document.getElementById('boot-msg');
    if (isError) {
      b.classList.add('boot-err');
      var list = document.getElementById('boot-errs');
      if (list && list.childNodes.length < 6) {
        var li = document.createElement('li');
        li.textContent = text;
        list.appendChild(li);
      }
      if (m) m.textContent = 'ELEVENS could not start on this browser. Press refresh to try again; if it keeps happening, send a photo of this screen.';
    } else if (m) m.textContent = text;
  };
  window.__elevensBootSay = say;

  // Edge on Xbox: give the controller to the page instead of a mouse pointer (as early as possible).
  if (/\bXbox\b/i.test(navigator.userAgent) || /[?&]xbox\b/.test(location.search)) {
    document.documentElement.className += ' xbox';
    try { navigator.gamepadInputEmulation = 'gamepad'; } catch (e) { /* older browser */ }
  }

  addEventListener('error', function (e) {
    if (started()) return;
    var t = e.target;
    if (t && t !== window && (t.src || t.href)) { say('Could not download ' + String(t.src || t.href).split('/').pop(), true); return; }
    var where = e.filename ? ' (' + String(e.filename).split('/').pop() + ':' + e.lineno + ')' : '';
    say((e.message || 'Script error') + where, true);
  }, true);
  addEventListener('unhandledrejection', function (e) {
    if (started()) return;
    var r = e.reason;
    say('Start-up failed: ' + (r && r.message ? r.message : String(r)), true);
  });
  setTimeout(function () {
    if (!started() && box() && !box().classList.contains('boot-err')) say('Still loading… this can take a while on a slow connection. If nothing changes, press refresh.');
  }, 20000);
})();
