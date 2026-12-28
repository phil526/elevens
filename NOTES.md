
## 17 Nov late: crowd reactions sound like a stadium
- Philip: reactions (shots etc.) sounded like one voice. Rebuilt ooh, ooh-2 (new), gasp, boo and goal with `scripts/crowdify.py`: 8-16 pitch/time/pan-shifted layers of several Pixabay takes, a swell of real stadium noise, and a 2.3 s stereo reverb. Sources listed in docs/ASSETS.md and public/third-party-licences.txt.
- audio.ts: `anticipate()` lifts the crowd bed (surge gain) when a shot is struck; ooh/groan alternate between two takes with slight rate variation.
- Playable v30, tracker v11, 208 tests, e2e:ideas 14/14.

## 19 Nov: ten new modes and features ("Add them all")
- More modes: Career (seasons, squad, transfers, academy, league + cup, history), Be a Pro (one player, XP into attributes, offers, retire), Daily scenario (+ every scenario), Skill games (crossbar challenge, target practice), Trophy cabinet + club history, My goals (saved goal clips, watch from the stands then the net, Share video). Code in src/client/modes/; saves per slot in `elevens.modes.v1.<slot>`; clips in IndexedDB `elevens-clips` (40 max).
- Full-match commentary: shared/commentary.ts (200+ lines, pacing, context) + client/commentator.ts (browser voice and/or captions). Settings > Audio > Commentary.
- Injuries in offline matches: shared/injury.ts (down, physios run on, treat, stretcher, sub or ten men, added time); render/medics.ts draws physios, stretcher, bearers and the fourth official's LED board (+N added time, sub numbers). Career keeps injured players out.
- Ranked online: protocol 11. shared/ranked.ts (divisions 10..1 then Elite, 100 points each, Elo-based pairing window that widens), server/ranked.ts (RankStore on RANKED_FILE, RankQueue), room.ts (leaver loses). No accounts: random id + secret key in localStorage, server keeps a sha256 of the key.
- Own web address: hosting configs (.github/workflows/pages.yml, netlify.toml, fly.toml, render.yaml) and docs/DEPLOY.md "The game's own web address". Waiting for Philip to choose hosting.
- Checks: tests/modes19, career, pro, commentary, ranked; `npm run e2e:modes [section]`.

## 19 Nov: ten more visual effects ("Do them all")
- Footprints, slide tracks and divots: render/marks.ts `PitchMarks` stamps into a render target over the pitch (R = pressed snow/mud, G = torn turf; MARKS_RES px/m by quality, Low none) that the grass shader samples (vfx.ts uMarks). Slides throw up divots (InstancedMesh, MAX_DIVOTS) or snow clumps. Follows Settings > Graphics Pitch wear; nothing is stamped while a cinematic replays recorded play.
- Wet pitch: render/wet.ts `WetReflection` (High 0.4, Ultra 0.5 of screen res): a mirror camera draws REFLECT_LAYER (ball, players, managers, lamps, halos, sky) into a HalfFloat target, blended in the grass shader by wetness and puddles, smeared toward the camera. Medium/Low keep the glints. Spray off a rolling ball and from footsteps in rain/snow (Medium+).
- Fixed a crash at the start of a rain match on Medium+ (weather.ts setWind read uSnow on the splash material, which has none).
- Haze: render/haze.ts `FloodHaze` additive light cones from each floodlight bank (night most, dusk a little, more in rain/snow; Medium every other beam, Low none). renderer.hazeK.
- Lights on in the intro: `introLights(t)` (haze.ts) drives renderer.lightsOn during the fly-in; banks come on one by one in bankOrder (lamps, halos, haze, glare, sun/hemi scaled) with a clunk (audio.floodlight, MenuSfx.clunk) panned to the bank.
- Fan display: render/tifo.ts `FanDisplay` cards across the home end (x < -63) over both tiers (Arena.tiers), stripes + crest + name + slogan drawn on a canvas; up row by row from the front before the first kick-off, down at kick-off. Medium+.
- Flare smoke: render/smoke.ts `FlareSmoke` instanced billboards from Arena.flarePos; pre-warmed so the walk-out starts smoky, a trickle all match, a surge from the scorers' end for 18 s after a goal; drifts with the match wind. SMOKE_PUFFS by quality, Low none.
- Depth of field: Medium now has it too (render/dof.ts `LiteDof`: scene into a HalfFloat target with depth, one spiral-blur pass that tone maps; only while dofW > 0). Close-ups focus on what the cinematic shot looks at (within 40 m), not the ball.
- Handheld celebration camera: render/handheld.ts `Handheld.shake()` wraps the celebration shots (cine.ts celebFrame via renderer.handheldShot); online, renderer.liveHandheld cuts to `pitchsideShot` after a goal. Settings > Camera > Celebration camera Handheld/Steady (graphics.handheld, default Handheld); Reduced camera motion keeps a third of the wobble.
- Faces: realplayer.ts faceDetail adds aFace2 (brows, mouth corners, cheeks); uExpr (brow, smile, squint, grit) blended per player from MOODS: joy when celebrating/cheering, effort on kicks/tackles/headers/sprints (more when tired), frustration on protests/head in hands/dejected. Test hook renderer.faceTest = { id, mood } and renderer.faceFollow = { id, dist }.
- Checks: tests/pitchfx.test.ts; `node scripts/shots-third.mjs <out> <preset> <time> marks,wet,haze,tifo,smoke,lights,handheld,faces [query]` (needs `npm run build`; ~25 s per screenshot in software rendering).

## 19 Nov evening: bug hunt fixes (report https://claude.ai/artifact/C54JaxripSHk5ysQi2Y3kc)
- Touch layer hidden while any overlay is open (app.ts frame: body.menu-over; styles.css). Unplugging a pad mid-match pauses, so touch controls return after Resume.
- defaultSettings() now carries the migration flags; migrations test the raw saved object (settings.ts).
- Profile Delete clears that slot's modes (clearModes + modes.syncSlot(true)).
- Be a Pro position seg wraps (.seg.wrap.pro-pos).
- Medium big-screen feed hides fans + screens (renderer.ts updateFeed); 823k -> 183k tris per capture.
- Settings > Graphics > Frame rate Show/Hide: .fpsbox readout (fps, avg ms, slowest ms, quality, resolution).
- Probe scripts in football-game/bughunt/ (perf.mjs, verify-fixes.mjs, explore-*.mjs).

## 19 Nov evening: ten ball control improvements ("Add the ball improvements")
- Close control: InputFrame.close (protocol 13), bound to C / RB (sprint is RT only now; cleanBindings drops 5 from an old saved pad sprint) / touch CLOSE (small row, third button). movement.ts carrierMove: jog, BALLCTL.closeSpeed/Accel/Turn; match.ts closeDribble glues the ball at closeFoot; steal chance x closeSteal; closeIds (per tick), closeHeld(p).
- Sole stop (close held, stick released, moving) then burst within soleGo; chop/cut-back when sprinting and turning >= chopAngle / cutAngle (ballcontrol.ts humanCarrierInput, startSoleStop, startChop; chopCd per player).
- Gentle stick (< BALLCTL.gentle) = slow jog dribble with shorter touches (dribble(): gentleLead/gentleCd).
- Attribute dribbling (BC.attr): touch length and turn rate scale with Control (dribbleTurn; full 1.4-0.75c, lead 1.35-0.65c).
- Heavy touches (BC.heavy): heavyChance() from Control below heavyFrom, pressure, sprinting, first touch, wet pitch; human help reduces it. rng only when chance > 0 so BC_OFF=attr,heavy AI v AI is byte-identical to before.
- Directional first touch: steerFirstTouch(p, inVel, inY) takes the stick, `touchAway` turns a closing defender (call 'turned'); aerialTouch: chest above 1.12 m, thigh below, into the stride.
- Flick up / juggle / flick over: close + skill (event v 'flick'; right-stick flick with close too). startFlick, flickOver (m.flickOver), placeBallForSkill, stepBallSkill. Shoot while juggling = volley.
- Practice > Ball control drill: shared/controldrill.ts (60 s, gates, coach feeds, judged touches, keepy-ups, lost -30), MatchConfig.practice 'control', skill game 'control', gate drawn by render/medics.ts ensureGate, task hint from drillTask().
- Bug fixed on the way: applyInput dropped shoot v 'placed'/'power', so placed and power shots played as normal/finesse offline and online.
- Switches: BC in switches.ts, env BC_OFF=close,gentle,touch,sole,chops,attr,heavy,chest,flicks for the benches.
- Checks: tests/ballcontrol.test.ts (21), `CHROMIUM_PATH=/opt/pw-browsers/chromium node scripts/e2e-ballcontrol.mjs` (9).

## 20 Nov 2026: the animation gap pack (thread "Find animations missing from player models", Philip: "Build all the animations")
All 12 gaps from the GOALS / Football Game Maker comparison, plus the pre-match bits from Philip's walk-out video (dgH80RenIrk). No Higgsfield credits. **Protocol 14** (SKILLS +bodyfeint/berba/mcgeady, 5-bit skill index, side bit moved 16 -> 32).
- Sim (human-only, AI v AI byte-identical): match.ts `AERIAL7` overhead kick (shot queued, ball 1.6-2.25 m, facing away from goal: `volley(p, y, true)`, text 'overhead', 1.3x error) and diving header (shot queued, low cross 0.45-1.15 m, running >= 3.4 m/s, within 22 m of goal: `header(p, true)`, action dur 0.7). `SKILL7`: modifier + diagonal forward (along 0.2-0.85) Berba spin, diagonal back McGeady spin; elastico now along > 0.85, drag-back turn < -0.85; a human sprinting > 4.6 m/s flicking sideways gets the body feint. `stepSkill7` scripts the movement.
- render/moves7.ts: airKickFor (overhead / scissor flavours), divingHeaderPose (returns body shift), skill7Pose, moveDirFor + backpedalPose/sidestepPose (player.ts moveW layer, not while dribbling/jockeying), injuredPose/limpPose, punchPose (standing parry > 1.75 m), quickSaveFor/quickSavePose (star block < 8.5 m, foot save for low balls 0.3-1.25 m wide; realplayer skips the skeleton dive for these). Fingertip: applyDive `tip` block (top arm -3.05 + wrist flick). `bodyShift` = body z offset for poses pivoting far from the feet; foot IK off while airborne; `landAfter` drops into the fall pose when an overhead/scissor/diving header ends. headerStyleFor 'dive' only for the sim's 0.7 s header; header style is now picked once per header (views hand a new action object every frame).
- motion.ts: gesture 'hurdle', FallDir 'back'. renderer.ts `duelsAndHurdles`: hurdles over slides/low keeper dives in front of a runner, grabL/R and fendL/R holds between a carrier and a defender alongside, keeper `organise` before opponents' free kicks within 36 m, injured down/treat poses then a 14 s limp.
- render/officials.ts: referee (diagonal, 9-16 m from the ball, signals: point, card with a card mesh, advantage, penalty spot, arm up for offside) and 2 assistants (side-step along each touchline level with the second-last defender or the ball, flag up for offside, flag points for restarts). Kit colour: first of black, yellow, green, pink, blue, orange clear of both kits. Purely visual. `renderer.officialStage` set by cine.ts: led the teams out of the tunnel, stand between the teams in the line-up (OFFICIALS_LINE_X; team lines start 1.6 m out) and shake each away player's hand, hidden for the photos, by the centre circle for the huddle.
- prematch.ts: new stage 'huddle' (4.2 s) after the photos: each team in a ring (huddleSpot) in its own half, reaction 'teamHuddle' (lean in, arms round shoulders, clap and break at 3.3 s); line-up idles now vary (hands clasped, sway, glance down).
- Checks: tests/anims7.test.ts (19), tests 590; `scripts/shots-anims7.mjs` contact sheets (scripts/out/anims7-*), `scripts/shots-officials7.mjs` (walk-out, line-up, huddle, referee in play, card, flag). AI v AI bench-features 1000 40 and bench-human 101 60 pro byte-identical to before.
- Paid clips: Philip first kept the free versions, then changed his mind (20 Nov ~05:40 UTC). Bought Injured_Walk 111 (job 76e27fb8-dc27-497f-9454-7922c96f1393) and Walk_Backward 544 (job 57d7e788-dd85-4677-908a-741718e90e42) on body A, 8 credits each, balance 104.25 -> 88.25. Raw files in football-game/higgsfield/raw/; stripped to public/models/anim-limp.glb / anim-backwalk.glb (`build-players.mjs --anims-only`), JSON copies for the artifact via glb-to-json.
- realplayer.ts GAITS ['limp', 'backwalk']: own gait phases (gaitPhase, advanced by distance over strideAt). `backwalkShare(solver.backW, speed)` = all of a backpedal up to 2.6 m/s, none above 3.6 (procedural quick steps there; AI backpedals are ~70% under 3 m/s, scripts/diag-backpedal.ts); procW's move term is `moveW - backK`. `gaitClipWeights` = limp (strength x1.6) from walking pace to a slow jog (gone by 4 m/s), not while down/treated. Their arms get applyWalkArms (in the clips they come forward palms up); walk posture/run layers off for them. player.ts `backW` = the backpedal part of moveW. Before this, realistic players showed no limp at all (procedural limpPose only reached classic players). Contact sheets: `MOTION_ONLY=backwalk,limp,limpSlow node scripts/shots-anims7.mjs`.

## 20 Nov 2026: thick white lines across the pitch (thread "Remove huge white lines on the pitch")
- Philip: "huge white lines that render during the video intro and also are in the pitch later in the game ... huge and quite thick".
- Reproduced on High, night, rain (broadcast camera and intro fly-in): a band of 4 thick wavy white lines with blobs across the pitch. Not on Medium/Low, not in dry weather.
- Cause: render/wet.ts WetReflection mirror image included the floodlights (`userData.lamp` meshes: arena.ts roof light ring + lamp panels, and pylon halo sprites). The grass shader smears each reflection 4 taps towards the camera, so the far roof's light strip became 4 sharp white bars. Dumped reflection buffer: football-game/whitelines/reflection-buffer-before.png.
- Fix: `WetReflection.show()` skips anything with `userData.lamp` or `userData.noReflect` (halos set noReflect); renderer.ts no longer shows lamps/halos in the mirror. The shader glints (uGlint) still reflect the floodlights softly. Test in tests/pitchfx.test.ts. Tests 592.
- Isolation script: `STEPS=base,nohaze,noglint,norefl node scripts/probe/isolate.mjs <outdir>` (PRESET/MT/W env, DUMP=1 saves the reflection buffer). Build index-sL3ctXxV.js.
- Real-GPU check through Claude in Chrome on Philip's Browser 2 failed: screenshots drop or come back black while the game renders.
- Playable v79 = index-sL3ctXxV.js (published 20 Nov 06:47 UTC, Philip OKed).

## 20 Nov 2026: phones (thread "Optimize the game for mobile phones")
Philip: "Optimize the game for mobile phone. Ensure all the character models load in, and there's a white noise ... when booting up on mobile."
- White noise: the synthesised crowd murmur (brown noise) played at full level from kick-off until ALL 17 recorded sounds had downloaded and decoded (Promise.all), then stayed at 0.3 under the recorded crowd. On a phone connection that is many seconds of hiss at the start of a match. Measured in an iPhone emulation with the sounds delayed 15 s: v79 -35 dB steady noise from kick-off, now silent until the recorded crowd arrives. audio.ts: the stadium beds load first and start as soon as they decode; the murmur is only a fallback if no bed loaded at all (`loaded` flag); crowd reactions no longer fall back to noise bursts while loading; rain's breathing LFO sat on the level gain, so a faint hiss stayed after a rain match (now on its own gain, and the rain source stops); decodeAudioData callback form for older Safari; unlock also on touchend/click (pointerdown is not a gesture on iOS), retrying menu music there. The menu music itself was checked: no noise at its start.
- Realistic players on phones: phones default to Low, and Low always showed the classic players. `realisticPlayers()` now ignores the preset (Players Realistic/Classic decides). Settings notes updated.
- Cost of realistic players on Low (renderer.ts `lite`, realplayer.ts): off-screen players (frustum, 3 m sphere; not when shadows are on) skip the whole pose (`skipPose`; timers/phases still advance); foot IK only within LITE_IK_DIST 32 m of the camera; plantFeet no longer updates the whole model's matrices (each world query updates its own chain); bones skip three.js Euler sync (`quaternion._onChange(noop)`, bones are only turned by quaternion) on every quality. HUD momentum meter read the score bug's offsetWidth every frame (forced layout): now a ResizeObserver. Per-frame JS in a no-draw profile: realistic 4.3 -> ~3 ms (classic 1.3); player update share 52% -> 37%; foot IK 21% -> 5%.
- Loading: fetchRetry (3 tries, 0.7 s / 2.8 s backoff, 404 final) for models, clips and kit masks; a failed load resets `pending` so the next kick-off (renderer.wantPlayers in setupMatch, app playersReady) tries again instead of giving up for the session.
- Checks: tests/phone.test.ts (fake Web Audio graph: no noise reaches the speakers while loading / after rain; Low realistic; retries). Probe scripts in football-game/phone/ (noise.mjs, perf.mjs, phone-e2e.mjs: iPhone 13 landscape, strict CSP, models as .json only, one dropped request -> 3 bodies, 14 moves, 22 realistic players).
- e2e scripts that used Low for speed now say players: 'classic' so they behave as before.
- Not done: Low still caps the pixel ratio at 1 (637x290 on an iPhone 13 at render scale 0.85): sharp enough? Not measured on a real phone.

- Playable v80 = index-2r2x2cmd.js (published 20 Nov 08:17 UTC, Philip OKed the card).
- 20 Nov 08:20 UTC: Philip tested on a Samsung Android phone via the GitHub Pages address, which was still the 19 Nov build (main) -> still hiss in matches and classic players. v81: synthesised crowd murmur and noise-burst reaction fallbacks removed entirely (recordings or silence), sfx fetch retries, Settings > Audio "Crowd and match sounds" load status. Pushed to main so Pages rebuilds; keep Pages in step with the shared link from now on.
- 20 Nov 08:42 UTC: Philip (Samsung phone, now seeing realistic players) found the commentary captions over the middle of the pitch distracting. Commentary now defaults to Off on phones and tablets (pointer: coarse), with a one-time move to Off there (settings.commentaryOffTouch); computers keep Captions. Build index-lqlHS3Sl.js, tests 600.
- Playable v81 = index-lqlHS3Sl.js (published 20 Nov 08:46 UTC, Philip OKed); same build on GitHub Pages.

## 20 Nov: kick-off hang on PC (thread "Fix matches not loading on Windows PC")
- v80 made a failed realistic-player download return "not ready", and startOffline() then waited again at once: if the download failed, Kick off sat on "Bringing the players out…" forever (retrying). Now a failure plays that match with the simple players (App.playersFailedOnce) and the next kick-off tries the download again. `BLOCK=models/ Q=?test node scripts/check-players-fail.mjs` reaches the match.
- Philip's Browser 2 (Intel Iris Plus, DPR 2, High by default) loaded the models fine on both links; that Chrome window ran every page at 1 frame a second while we drove it (window not on screen), so real frame rate there is unmeasured.
- Playable v82 = index-JT1Z8d-b.js (published 20 Nov ~10:47 UTC, Philip: "fix both links"); same build pushed to main for GitHub Pages. Tests 600, e2e 21/21.
- GitHub Pages kept serving the old page for up to 10 minutes after a push (its 600 s browser cache, which the offline service worker's network-first fetch went through). sw.js now fetches pages with cache: no-cache (redirects passed on), checked with a local max-age=600 server: new build shows on the next reload, offline still works.
- BLACK PICTURE ON WINDOWS (the real PC fault, Philip's screenshot: HUD and radar fine, 3D black): High/Ultra set shadowMap.type = PCFSoftShadowMap, which three r186 removed. Materials were compiled for "soft" (plain sampler2D for directionalShadowMap) while the shadow depth texture has compare mode on; ANGLE on Direct3D11 rejects those draws with INVALID_OPERATION (420 of ~1000 draws a frame in Philip's Chrome, Intel Iris Plus), so the pitch, stands and players vanished. Linux/SwiftShader and Apple GPUs let it through, so tests never saw it. Fix: always PCFShadowMap (renderer.ts applyGraphics). Proved live in Philip's Chrome by switching the type and recompiling materials: 420 bad draws -> 0. tests/shadowtype.test.ts; `node scripts/check-shadow-samplers.mjs` (High/Ultra/Medium all shadow samplers; old build FAILs at High with 22 plain). Tests 601, e2e 21/21.
- Playable v83 = index-BCViEdpo.js (black-picture fix), Claude link + main/Pages.
- 20 Nov 11:25 Philip: still not working on BOTH links with v83 ("animated background doesnt work properly nor does the intro and the match still doesnt load"). He is on a different PC from DESKTOP-0HVPDEM (that one sat on its lock screen, which is also why Browser 2 ran every page at 1 fps). Asked him: Quality Low result, graphics chip.
- Graphics self-check (render/glcheck.ts, v84): getError after each frame for ~4 s of a scene then every ~2 s; 3 refused draws -> safe level 1 (shadows off), again -> level 2 (no composer/post, liteDof, wet mirror, big-screen feed); materials rebuilt; remembered per renderer string in localStorage elevens.glsafe.v1; three's debug.onShaderError counted; Settings > Graphics shows "Graphics check: ..." with the chip name. `node scripts/check-glcheck.mjs` fakes getError=1282 in matches: 6/6. Tests 601 (server latency test flaky under load, passes alone), e2e 21/21, shadow samplers 3/3.
- Slow-graphics guard (render/slowguard.ts, v85): software WebGL (SwiftShader/llvmpipe/Basic Render) -> once, Low + 50% + no menu stadium/intro (settings.softwareLow); any 3D scene under 15 fps for 5 s (after 4 s settle) -> lowerGraphics() step (High->Medium->Low->70%->50%->menu stadium+intro off), saved, toast. Off on ?test unless &slowguard. `node scripts/check-slowguard.mjs` 3/3, tests 605, e2e 21/21.
- 11:55 Philip's failing PC: Edge 157, Intel Iris Xe, ANGLE D3D11, WebGL hardware accelerated (chrome://gpu screenshot). Work laptop.

## 20 Nov: teammates run to the pass (thread "Make teammates run to passes")
- Philip: "when passing players ran away from the ball, i want them to run to the pass not away. off ball they should make runs ahead to create space to be passed to" (he had just played online).
- Cause: control moves to the receiver as the pass is played (`releaseKick` -> `receivingControl`), while the stick is still pushed the way the pass went, so the receiver ran on in that direction, away from the ball. The receive assist (`receivePoint`) only ran with the stick let go. Online it was worse: client prediction moved the receiver with the raw stick too.
- Fix: `Control.carry` (match.ts `handToReceiver`): the stick angle held at the pass. While that pass is on its way to him and the stick stays within `CARRY_ANGLE` 0.7 rad of it, the receiver ignores the stick (receive assist, or `strideAim` onto a through ball / pass into space). Letting go or pushing a new way clears it. The human's receive assist now comes further to meet the ball (`receivePoint(m, p, eager)`: 2.5 m, 4 m with a marker within 5 m; AI receivers keep 1.5 / 3). Snapshot `b[10]` = ball receiver (older servers send 10 values); online.ts stops predicting the controlled player while a pass is travelling to him and follows the server.
- Off the ball (human side only): pass and move, `humanPassAndMove` (team.ts `PASS_MOVE` chance 0.55): after a human's forward or square pass (not back > 3 m, not > 25 m, passer not GK/CB, not "stay back") the passer runs on for the next ball (`giveGoUntil` 2.2 s). Timed runs (`humanTeamRuns`) now start once the human's ball is past -30 m (was -15) and runners up to 30 m behind the line join in (was 22; AI carriers keep 22).
- Benches: AI v AI byte-identical (bench-features 1000 10). Scripted human, Pro, 12 matches seeds 1-12: new `HOLD=1` (stick kept on the pass through wind-up and flight, like a pad player): my pass completion 40.3 -> 78.9%, team 24.8 -> 68.9%, pass-to-reception 3.37 -> 1.39 s, goals 7 -> 20. Stick let go (`HOLD=0`): 72.4 -> 72.2%, open forward options while the human has the ball 0.54 -> 0.63. bench-runs `START=-25`: wingers running forward 38/43% -> 43/50%. bench-runs takes `START` and `MODE=fwd|still|side`.
- tests/runtopass.test.ts (7, four fail on the old build). Tests 612.

## 20 Nov: better automatic player switching (thread "Improve automatic player switching")
- Philip: "i want to make the auto selecting players better list some improvements" -> 10 ideas -> "add them all". Human control only; switches in shared/switches.ts `SW` (`SW_OFF=carry,guard,...`) with tuning `SWITCH`.
- 1 carry: `Control.carryKind` 'switch' (switchPlayer, switchTowards stick flick, leaveKeeper; not a mouse click): the held stick is ignored and the man runs at `engageSpot(engagePoint)` until the stick is let go / moved > CARRY_ANGLE / 1.4 s / your team has the ball. Snapshot `ca` tells online prediction to follow the server meanwhile.
- 2 guard: no auto-switch 0.8 s after pass/lob/through pressed while defending (`lastChallenge`); +0.8 s margin while jockey or contain held (not when beaten); +0.5 while sprinting at the ball.
- 3 steady: `pend` - a better man must stay better 0.25 s (0.05 when beaten or a cross; 0 for a pass just played); `bestEngager(keep)` keeps the marker unless another is 0.2 s better. A single manual press takes `c.next`.
- 4 cycle: presses within 0.8 s skip the players this run visited (`chain`).
- 5 set pieces: `defendSetPiece` when their corner / free kick (< 38 m) / throw-in (< 35 m from goal) is ready: the defender nearest the danger (not in the wall); a switch press during their set-up cycles (free kicks with a wall keep switch for wall size). Event text 'setpiece'.
- 6 read: `passWindup` (opponent `action.kind` pass/through/lob/cross, not released, receiver set) makes `engagePoint` the receiver; no auto-switch while you are within 6 m of the passer during his wind-up.
- 7 on screen: candidates > 30 m from the ball along the pitch cost +0.5 s. Client: `.edgearrow` in the HUD (renderer.edgePoint) when your man is off the screen.
- 8 cue: switch events carry text auto / manual / setpiece / pass / ball / keeper; client flashes `renderer.flashSwitch`, `audio.switchCue`, light buzz for automatic ones. Settings.switchCue.
- 9 styles: `Settings.switchStyle` off/air/assisted/full + `switchSens` calm/normal/eager (margins and cool-downs x1.45 / 1 / 0.7); MatchConfig `switchStyle`/`switchSens`; old `autoSwitch:false` migrates to 'off'. Online: lobby `sw` sent with Ready, server room `Seat.sw`.
- 10 crosses: `crossOnUs` (cross/lob/clear from them, engage point < 26 m from goal): cool-down 0.3 s, margin 0.45 s; a cross's receiver is met at head height (meetPoint maxY 2.6).
- Benches: AI v AI byte-identical (bench-features 160 matches, seeds 1000-1159). Scripted human (bench-human 1 12 pro): switches 2177 -> 1961, flick-backs 203 -> 182, computer shots against 40 -> 23 (goals 4 -> 8, small numbers); HOLD=1: shots against 67 -> 42, goals against 10 -> 8.
- tests/autoswitch.test.ts (23). `npm run e2e:switch` 12/12.

## 20 Nov: free kicks and penalties (thread "Improve free kicks and penalties")
- Philip asked for 10 ideas, then "add all the free kicks and penalties improvements": all 10 built. Switches in `src/shared/setpieces.ts` `SP_ON` (ratings, takers, pressure, techniques, duel, habits, knuckle, routines, wall, referee, shootout), tuning in `SETPIECE`.
- Ratings: `setPieceRatings(def)` pen/fk/comp (25-96, from attrs + a name hash; keepers poor; `def.setPieces` overrides). `ratingError`, `nerveError` (computer takers only), `ringShake` (human ring wobble, only from pressure 0.45). `matchPressure` / `matchPressureView` (client).
- Takers: `Tactics.takers {pen, fk, corner}` (player names, cleanTactics keeps them). pickTaker / penTaker use them, else best rating. Takers screen `showTakers` (pause menu, Match settings More options). Player stats has PEN/FK.
- Penalties: techniques by shot variant (chip = Panenka, placed = side-foot, power = blast; `penTech`, call `pen:<tech>`). Stutter = skill button (`r.stutter`, `penStutter`: computer keeper waits with chance 0.25+0.35*gk, else guesses early). Keeper duel: a human facing a penalty is given his keeper (`penKeeperBack` hands back after), stick shifts along the line (`r.gk.shift/dance`), SHOOT commits (`r.gk.commit`), centred = stand tall. Computer takers read an early keeper (`aiPenaltyRead`, `readEarlyKeeper`). Off the line > `SETPIECE.offLine` before the kick and saved = retake (`penRetake`). Habits: `penHistory`, `habitEdge` (keeper lean up to 0.2), habit toast after 3 the same way.
- Free kicks: run-up styles (skill button, `r.runStyle` 0-3, distances 3.0/4.6/1.8/3.2), knuckleball (power variant on a direct FK: spin 0, dip 3.5, `stepKnuckle` wobble; solved to clear the wall), routines 3 Two over the ball (`runup.wait/dummy`, `stepDummyRun`) and 4 Attackers in the wall (`wallAttackers`, `keeperBlind`), lie-down man (`r.wall.lie`, `wallFor().lier`, human PASS toggles), wall creep + referee push-back + booking on the 2nd (`freeKickExtras`, human taker only).
- AI free kicks: shot range now measured from the ball (`r.spot` < 26 m), not the taker standing back for his run-up (from the taker, a run-up angle could tip a 24 m kick into a pass, which also gave a human a backwards default target). Knuckleball 25% from 20-26 m.
- Client: set-piece camera (camera.ts `setPieceView`, Settings Camera `spcam`, behind the ball, free kicks look at a point 28% of the way to goal so the ball stays in shot; stick follows the view once settled; taker's pointer hidden while it is in), referee pacing + vanishing spray (officials.ts), shootout line-up arm in arm (`armsLinked`), away-penalty whistles (audio `penaltyWhistles`), HUD hints/toasts. Snapshot r[12..14] = shake, stutter, keeper commit; PROTOCOL_VERSION 15.
- Commentary: a hard shot was called "from distance" whenever its power was > 22 (the ball had no owner when the kick was heard, so progress was 0): now judged from where it was struck, and a penalty scored in play gets the penalty line.
- Checks: tests/setpieces3.test.ts (16), `npm run e2e:setpieces` 15 checks (scripts/e2e-setpieces.mjs). `npx tsx scripts/bench-pens.ts [count] [mode]` (ai, commit-right/wrong/early, tall, dance, plain, stutter, panenka, blast, placed; SP_OFF=a,b to compare).
- Bench (pens): computer v computer 80% scored (90% before). Scripted human keeper: guessing right 37.5%, wrong 92.5%, committing at the start of the run-up 66.7%. Human taker, perfect ring: plain 99%, stutter 98%, Panenka 83%, blast 100%, side-foot 71%.
- e2e-gameplay6 now turns the set-piece camera off (its keys assume the broadcast view) and holds keys until the value moves.

## Keyboard defaults: Philip's layout (20 Nov 2026)

Thread "Set default keyboard controls" (Philip sent a screenshot of his Controls > Keyboard tab: "i want these to be the default buttons for player 1").
- `defaultBindings().keys` (input/bindings.ts): W A S D + arrows move, Shift (L/R) sprint, J pass, **L shoot** (Space dropped), **K lob / slide**, **O through / contain**, E modifier / jockey, **I switch / call a run**, U skill / keeper, C close control (his screenshot showed none; kept C so no action starts unbound), R team press, T trap, G keeper, Y game plan, P pause, H help. Q is now free.
- One-time move: `migrateKeysNov20` + `OLD_DEFAULT_KEYS_NOV20`; `Settings.keysNov20` flag in loadSettings. A saved keyboard table identical to the old defaults takes the new one; any changed table is kept untouched. Controller and mouse tables unchanged. Skipped on ?test pages like the other one-time moves.
- Local split keyboard (SPLIT_KEYS in game/local.ts) is a separate fixed layout and was not changed; with one keyboard + pads the keyboard player uses these bindings.
- docs/CONTROLS.md keyboard rows rewritten; e2e scripts' hard-coded keys swapped (K<->L, I->O, Q->I). `node scripts/check-keys-migration.mjs` checks the move in the built game (4/4). Tests 637.

## 20 Nov evening: the next big improvements, ideas 1-9 (thread "Find next big game improvements")
Philip asked "what other improvements can i make to the overall game"; 10 ideas; "add of the features" = build 1-9, price 10 without spending.
- 1 Transfer saves: client/transfer.ts packs every `elevens.*` key except device-only ones; Profile > Save slots: transfer code (server/transfer.ts holds it 30 min in memory) or a save file. Settings merge keeps device graphics.
- 2 Faster loading: `node scripts/slim-models.mjs` (KHR_mesh_quantization, JPEG re-encode, animation resample; marker `elevens-slim-1`): models 6.0 -> 3.9 MB. Settings > Graphics Battery saver: 30 fps cap (app.frame skips < 28 ms), DPR <= 1.5, big screens scores only.
- 3 Street 5-a-side: `PITCH` is now switchable (config.ts FULL_PITCH / STREET_PITCH 40x24, `setPitch`, `onPitchChange`, `pitchScale`); Match sets it in its constructor and every step. Walls (ball.ts `collideWalls`, WALL_BOUNCE 0.62), no offside, STREET_ROLES GK RCB LCB RCM ST (others off), AI shape computed on the full pitch and scaled; carrier fx in full-pitch metres. render/cage.ts, camera closer in the cage, crowd x0.16. modes/street.ts screens + record. Full-size AI v AI identical.
- 4 Online team rooms: protocol 16. Rooms have 4 seats (seat i plays side i%2; 2/3 are the co-op mate slot), format 1v1 / 2v2 / coop (FORMAT_SEATS), coop `aiDiff`. Server `Match.setSeatHuman` swaps controls when a main player drops; team matches go on with the computer covering. Snapshot `mt` (mate pids) + per-seat `sl`; OnlineSession `myPid`/`slotIn`. Lobby shows both sides; markers: you P1, teammate P3, opponents P2/P4. `npm run e2e:teams` 18/18. Note: 4 software-rendered pages run ~1.5 fps here, too slow to steer, so movement of the mate is checked in tests/room-teams.test.ts.
- 5 Snappier online: kicks/tackles drawn on the press (`predAct`), interpolation 60-160 ms adapting to gap/jitter, signal bars (`signalBars`) in HUD and lobby.
- 6 Match analysis (client/analysis.ts), 7 World tournament (shared/tournament.ts, modes/tournament.ts), 8 Club levels (client/levels.ts): see their files' headers.
- 9 Friends league: protocol 17. shared/friends.ts (table, results, 6-letter codes), server/friends.ts (in memory; HMAC with the RANKED_SECRET; results only accepted with a valid signature; a forgotten league is rebuilt from what members bring back, in chunks of 10). Rooms opened from the league carry `lg {code, id}`; a 1v1 room where both seats came from the same league reports at full time (`Room.onLeagueEnd`, `lgres`). Client modes/friends.ts, storage `elevens.friends.v1`, member id = the ranked id; link `?league=CODE`. `npm run e2e:friends` 11/11 (includes a server restart).
- 10 Commentator voice: priced only (Higgsfield text-to-speech about 0.3 credits per 100 characters, 0.3 minimum per request). Nothing spent.

## 20 Nov evening: solid bodies, timed tackles, the computer learns your habits (thread "Find new gameplay improvements")
Philip picked 1, 2 and 5 of 10 on-pitch ideas. Switches `P20` in src/shared/switches.ts (`P20_OFF=bodies,timing,habits` in bench-features / bench-human). Protocol 16.
- Solid bodies (src/shared/contact.ts `separateBodies`, called from Match.moveAll): overlap shared by weight (`bodyMass` = 0.6 + 0.8 * strengthOf, x1.5 when slower than 1.5 m/s = planted), closing speed removed inelastically: opponents 90%, a dribbler 60% (a human's dribbler 45%: he leans through more), teammates 35%. Divers and sliders push but aren't pushed. Before, every pair moved half the overlap, so anyone could shove through anyone (including the keeper). Event `call` text 'bump' (power < 0 when the human's man came off worse) for rumble + `audio.bump` thud (> 4 m/s).
- Timed tackles (`tackleTiming`, `timedTackleChance`, `TIMING`): gap of the ball from the carrier's boot (0.3 m none .. 1.0 m full), halved when his next touch is due (touchCooldown < 0.05), +0.25 when the ball is nearer the tackler; carrier slower than 0.8 m/s = 0.45; close control = 0.15. Clean chance 0.2 + 0.78 * timing + 0.35 (tackling - 0.6) - 0.25 (control - 0.6) (+ set stance, - behind (timing halved), - shield). Timing >= 0.72 wins it at the tackler's feet (call 'tacklegood' for a human); < 0.28 against a running carrier: 30% trip foul within 1.4 m, else he skips past (tackler `beaten`, call 'tackleearly'). AI `maybeTackle` rate x (0.3 + 6 * timing) except from behind (old rule). AI tackle win rate 39% (40% before), attempts the same.
- Habits (src/shared/ai/habits.ts): `Match.habits[team]` HabitBook, only for a human side against a computer side (MatchConfig `habits`, Settings "Opponent learns your habits", default On; not in practice). Records (decay 0.85 per example): final-third entries by wing (frame z), winger take-ons inside / down the line (human carrier, |z| > 11, defender within 7 m), shot corners (near/far from wide, left/right from central, from the predicted goal-line crossing), final-third through balls vs other passes. Bias (a-b)/(a+b+1.5) after 3 examples x learn (= the computer's interceptAwareness, 0.4..1). Adaptations: block slides 4.5 m (formationTarget), presser/contain stands 0.9 m to the side you go (showSide), keeper shades 0.45 m to the expected corner (keeperSpot) and his read error x(1 - 0.55k) there, x(1 + 0.275k) the other side; back line drops 5 m for through balls. Announced once per direction at |bias x learn| >= 0.3: call 'habit-<key>-<a|b>' -> HUD toast (HABIT_TEXT in hud.ts). AI v AI byte-identical with habits on/off.
- Benches (160 AI v AI, seeds 1000-1159): goals 462 -> 498, shots 2603 -> 2609, fouls 289 -> 224, yellows 122 -> 104, dispossessed 550 -> 476. Scripted human (bench-human 2000.., 120 matches, pro): goals 353 -> about 285 with solid bodies, mostly because the bot can no longer barge through the keeper (keeper made soft: 305). SAME_CORNER=1 bot: habits cost it 16% of its goals; the normal (mixed) bot is unaffected.
- Checks: tests/onpitch20.test.ts (12), `node scripts/e2e-onpitch.mjs` 9/9, scripts/diag-tackles.ts, scripts/diag-fouls.ts. tests/ballcontrol close-control steals still pass (close control = 0.15 timing).

## 20 Nov evening: recorded commentator (idea 10)

- Philip OKed up to 12 credits and picked Arthur (preset voice 30fc8796-ceb6-4a66-b3a7-4a145ef7f346) from three samples. Spent 6.3 credits in all (0.9 samples + 5.4 pack); balance 81.95.
- 56 lines in `src/client/audio/commentary.ts` (20 kinds), files `public/sfx/cm/<kind>-<n>.mp3` (730 KB). Made with Higgsfield `text2speech_v2` (variant elevenlabs) in 11 requests of about five lines each (`scripts/commentary-batches.json`; under 200 characters = 0.6 credits each). The batch submit hit a 429 rate limit for 4 of 11; resubmitting two at a time worked.
- `node scripts/split-commentary.mjs <folder with c0.mp3..c10.mp3>` cuts each batch: pauses inside a line are as long as the gaps between lines, so it picks the set of pauses whose pieces best match each line's syllable count. Checked by hand against the speech islands for all 11 batches. Cut with input seeking (`-ss` before `-i`) or the fades land on the wrong timestamps and the files come out silent.
- `GameAudio.loadCommentary()` loads them at match start; `say(kind)` plays one (priority 3 cuts in, gaps after a line, never the same line twice running; quiet in Practice). Without the files it falls back to the three old Pixabay calls.
- Settings > Audio "Commentator voice" (was "Goal calls", `settings.audio.commentary`). When on, the device speech voice of "Voice and captions" stays quiet (captions still show).

## Sharper picture, weather kits and TV cutaways (20 Nov 2026)

Thread "Build sharper picture, weather kits and TV cutaways" (Philip picked ideas 1, 6 and 3 of 10 fresh visual ideas: "do 1 6 and 3"). No credits. Client only: the shared sim, AI v AI and online protocol are untouched.
- **Sharper picture** (`render/sharp.ts`, Settings > Graphics "Sharper picture", `graphics.sharpen`, default on). Low and Medium used to draw straight to the canvas (Low with no antialiasing at all). `SharpPass` draws the scene into a 4x multisampled HalfFloat target, then one full-screen pass tone maps it and applies contrast-adaptive sharpening (`CAS_GLSL`, five taps). High/Ultra: the same CAS is folded into `GradeShader` (`uSharp`, `uTexel` set in resize), no extra pass. Strength `sharpenFor(preset, autoResScale)`: low .62, medium .48, high .34, ultra .30, +0.6 x lost resolution (max .85). Medium depth of field (LiteDof) still takes over during cinematics. Skipped at graphics self-check level 2. Transparent things (dugout canopies) now blend in linear space on Low/Medium, as on High.
- **Kits react to the weather and the match** (wear.ts `KitWear` + realplayer.ts kit shader, realistic players only). `KitState` gains soak (rain soaks in towards the weather's cover over the first quarter, slides/dives +0.25; darker cloth, shirts tint towards skin, glossier, ripple less), snow (settles 0.035/s standing, shaken off by sprints, on surfaces facing up above 1.2 m: shoulders, head), untucked and socks (`lateLook`: 32% / 26% of outfielders from 55-90% of the match, sooner when tired). `gearFor(name, keeper, cold, snow)` (cold = `coldFor`: snow or night): long sleeves (12% always, +38% cold, +18% snow; keepers 60%), black gloves (22% cold +28% snow), thermal tights to the knee. All by name hash (`kitRoll`), so a player wears the same each cold match. Bind-pose landmarks: wrist y 1.02, shorts 0.64-0.97, socks 0.10-0.52. Uniforms uSoak/uSnow/uGear/uLate/kitGloves in `PlayerLookUniforms`; program key `elevens-kit4`. Follows Settings "Pitch and kit wear" (gear always shows). Test hook `renderer.kitTest = { wear: {...}, gear: {...} }`.
- **TV cutaways** (`render/cutaway.ts`, cine.ts mode 'cutaway', Settings > Camera "TV cutaways", `settings.cutaways`, default on, offline only). app.ts noteMoments feeds `cine.cutawayMoment(trigger, player)`: chance (near miss) / woodwork (last shooter), save (keeper), card, foul (offender). `CutawayDirector.due`: once the phase is 'restart' 0.7-5 s after the moment, not in the first 25 s of play, 50 s between cutaways, chance by trigger (woodwork 1, card .9, miss .7, save .55, foul .3); a goal cancels. `planCutaway`: player close-up (`renderer.cutawayShot` = faceView push-in 2.15 -> 1.8 m, fov 28) then his manager (Managers model faceView) or the fans at that side's end (home x < -60); lower-third `.cine-name`; through black in and out, hard cut between shots; match paused, reactions keep playing (`cineReactions`), handheld wobble if that setting is on; any button skips. `cine.forceCutaway(view, trigger, id, renderer)` for tests.
- Checks: tests/visuals5.test.ts; `node scripts/shots-sharp.mjs <out> [presets]` (PHONE=1), `node scripts/shots-kitweather.mjs <out> [preset] [looks]`, `node scripts/shots-cutaways.mjs <out> [preset]` (all need `npm run build`).

## Polish pass, all 10 ideas (21 Nov 2026)

Thread "Polish the game's feel, sound and menus" (Philip: "Do them all"). No credits. Client only: shared sim, AI v AI and the online protocol are untouched.
- **1 Sound mix** (audio.ts): `LEVEL_TARGET`/`LINE_TARGET` + `levelOf` (90th percentile of 50 ms RMS) trim every crowd reaction, bed and commentator line to one loudness (`levelTrim` 0.7-1.45). `MIX`: the crowd ducks to 0.62 under commentary (0.78 for big lines) and 0.8 under the whistle (`duck(depth, at, dur)`, overlaps keep the deeper/longer). `pauseMix(on)`: pause menu muffles the crowd (lowpass 650 Hz, x0.35) and stops the commentator; offline only, not on the half-time/full-time panels.
- **2 Big moments** (app.ts bigMoments, slowmo.ts `HIT_STOP`, renderer `punch`): split-second freeze on a thunderous strike (power > 27), the woodwork and your own crunching tackle (offline only); camera FOV punch on goals/woodwork/strikes; `audio.post` metallic clang; the score bug digit pops (hud `.sc .pop`, clock in its own span so the pop survives clock ticks).
- **3 Messages** (hud.ts `toast(msg, ms, prio)`): one at a time, priority queue (2 must-read, 1 match info, 0 battle calls dropped when busy), higher priority takes over and the replaced one comes back next, max 3 waiting, stale after `toastStale` x (prio+1) ms (2.5 s), no duplicates; cleared at match start/end.
- **4 Button icons** (ui/glyphs.ts `padKey`, `keyCap`): coloured Xbox/PlayStation face buttons, bumpers, triggers, sticks in the hint bar, guide, Controls menu, loading tips, coach and tip cards; key caps for keyboard; touch names the on-screen button. `app.buttonHtml(action)`.
- **5 Settings** (ui/settingsmeta.ts): one-line description under every option (`SETTING_DESC`), jump bar, Reset per section with "Sure? Press again" (`resetSection`), dot on options changed from default, long notes folded in "More", scroll position kept when an option changes.
- **6 One-time tips** (ui/tips.ts `TIPS`, `TipCards`): 14 situations (corner, free kick in range, penalty for/against, throw-in, keeper's ball, their free kick wall, through on goal, out wide, defending, tired, rain, snow, wind) shown once per device with the device's buttons; Settings > Gameplay "One-time tips" + "Show all again" (`settings.tips`, `tipsSeen`). Off on ?test unless &tips, and in the guided first match.
- **7 Screens**: `node scripts/e2e-screens.mjs` audits ~32 screens on phone/phone landscape/iPad/PC (off-screen, clipped, small tap targets, overlap). Fixed: segmented buttons wrap (pause game plan cut off), mode subtitles no longer cut with "...". Only the clubs list sits behind its sticky footer (by design, it scrolls).
- **8 Smooth cuts** (renderer `smoothCuts`, `CUT_BLEND` 0.7 s; a cut = a one-frame move over 5 m + 30 m/s x dt): camera mode changes, set-piece camera ends and the end of handheld/cutaway shots glide instead of jumping. Off with reduced motion.
- **9 Small bugs**: line-ups/cinematic prompts say "Tap the screen" on touch; commentary silent while paused; goal replay clips belong to their save slot (`clipsOfSlot`, deleted with the slot); daily challenge uses the local date (`localDay`), not UTC.
- **10 Long sessions**: `renderer.warmUp()` compiles hidden effects (celebrations, rain, confetti...) before kick-off, so their first appearance doesn't stutter; big screens film half / a quarter as often when frames take over 20 / 30 ms. The suspected listener leak was Playwright holding element handles; DOM/listener counts are flat over repeated matches.
- Checks: tests/polish21.test.ts (16), `npm run e2e:polish21` 29/29, `npm run e2e:screens`.

## 29 Nov 2026: Edge on Xbox
Philip saw only a white page in Edge on his Xbox (both links work on his Windows PC and in phone emulation; the Xbox itself can't be driven from here).
- `public/boot.js` + `#boot` in index.html: dark start-up screen from the first byte, and if the game can't start (a file fails to download, a script error, 3D graphics refused) it lists the reason on screen instead of a blank page. main.ts removes it once the menu is up. Bump `boot.js?v=N` in index.html after changing it (sw.js serves scripts cache-first).
- `src/client/platform.ts` isXbox() (user agent "Xbox", or `?xbox` to try it on a PC): `navigator.gamepadInputEmulation = 'gamepad'` so the controller drives the game instead of a pointer; an extra history entry so B can't back out of the page; never treated as a touch device; first-run graphics Medium without shadows; `html.xbox` keeps 2.5% TV-safe margins.
- Check: `npm run build:client && node scripts/check-xbox.mjs` (Xbox user agent at 1920x1080: menu loads, class xbox, emulation gamepad). Not proven on a real Xbox yet.

## 2 Dec 2026: Kimodo limp and backwards jog
Thread "Test Kimodo animations for Elevens". Philip tested NVIDIA Kimodo (text-to-motion) and asked for only the limp and backwards moves to go in. No credits.
- `public/models/anim-limpk.glb` (Kimodo limp, favours the right leg) and `anim-backjog.glb` (backwards jog), cut to clean loops with the heading drift removed, on body A's node layout like the other clips.
- realplayer.ts GAITS now `limp, backwalk, limpk, backjog`. Even-numbered players limp with the Kimodo clip, odd ones with the Higgsfield one (`limpClip`). Backpedals: the backwards walk at walking pace, the jog takes over between 1.2 and 2.2 m/s (`backjogShare`), and with the jog the captured gaits run on to about 4.4 m/s (`backwalkShare(.., jog)`) before the procedural quick steps. Walk and jog share one phase. The Kimodo gaits keep their own arms (`OWN_ARMS`, no walk-arm layer).
- Checks: tests/anims7.test.ts (Kimodo block); `MOTION_ONLY=limp,limpEven,limpSlowEven,backwalk,backjog,backpedal node scripts/shots-anims7.mjs <tag>` (Even = player 8, the Kimodo limp).
- How the clips were made (demo, BVH capture, retarget via the NPZ T-pose offsets): project files elevens/kimodo-test/ and memory elevens-kimodo-test-dec02.


## 18 Dec 2026: one-frame hit-stop
- `HIT_STOP` (src/client/slowmo.ts) strike / tackle / woodwork now hold ~16 ms with no ease (were 45-90 ms + 50-70 ms ease back), so big contacts read as impact, not input lag. `SlowMo.scale` plays a frame at the held speed when the frame *starts* inside the hold (one frame at 60 fps, two at 120 fps) and handles `ease: 0`.
- Unchanged: goal and woodwork slow motion (`SLOW_MO`).
- Tests 725/725 (new one-frame test in tests/polish21.test.ts); `node scripts/e2e-polish21.mjs` 30/30 with a new frame-count check (frames=2 incl. the rAF that starts it).

## 27 Dec 2026: ten visual gaps closed (vs Leo's "hyperrealistic" football clip)
Thread "Close visual gaps in Elevens". Philip: "Do all 10." No credits spent.
- **1 Celebration camera** (render/celebration.ts `celebrationShot`): runs ahead of the scorer, then sits in front of him (huddle 4.3 m, kneel 3.7 m, line 5.6 m), never closer than 3.3 m (2.9 kneeling), fov 36. handheld.ts springs substep so slow frames don't lag.
- **2 Teammates pile in**: mates start behind the scorer and arrive `pileIn`/`pileGap` after the run (CELEB.mateSpeed 7.2, mateFar 24); slots beside and behind him so they face the camera.
- **3 Kimodo celebration moves**: `public/models/anim-k{jump,slide,point,dance,ear,leap,plane,clap}.glb` (NVIDIA Kimodo demo, BVH captured in-page, retargeted with project files elevens/kimodo-test/tools, cut to loops). realplayer.ts `REACT_CLIPS`/`reactClipFor`/`reactClip()`: goal reactions kneeSlide, badgeKiss, cupEar, aeroplane, dance, armsUp, fistPump, clap play the clip (shot stage 'react') while the player stands (knee slide also while moving); the posed reaction takes over when he runs.
- **4 Faces**: beards (shader `uBeard`, look.ts `beardFor`: a third stubble, a quarter full) and ~8% bleached blond (`hairFor`). Kit cache key elevens-kit5.
- **5 Kits**: darker side panels and procedural cloth folds in the shirt shader.
- **6 Grass and grade**: stronger mowing stripes, broadcast tint with large-scale variation; bloom only on real highlights (lines no longer glow); blob shadows off when shadow maps are on; tvgrade contrast 1.1, saturation 1.14; flare smoke alpha 0.28.
- **7 Broadcast camera** lower and closer (camY 27, camZ W+30, 28 m in shot).
- **8 Crowd** colours dimmer (0.64-0.96).
- **9 Goal ends**: hexagon net texture, tilted sponsor mats beside each goal (stadium.ts `goalMats`), rounded capsule pitchside figures, kneeling photographers with lens.
- **10 Replay + caption**: replay cuts touchline -> reverse -> net cam (cinematic.ts `REPLAY_ANGLES`, `touchlineShot`, `reverseShot`); GOAL! only on the net cam; `.cine-l3` broadcast caption (crest, GOAL, scorer, minute, score) during the celebration.
- Checks: vitest 726/726 (whistle test timed out once under load, passes alone); check-xbox OK; celebration/replay stills via a scratch Playwright script (cine `nextCeleb`).

## 28 Dec 2026: new player bodies with real hands (MakeHuman), finger poses
- Philip: "redo the character models. The hands ... and some of the body proportions don't work." He picked free MakeHuman athletes (card, 27 Dec 23:43 UK). The old Meshy scans had 24 joints and no finger bones, so every hand was a flat spread paddle.
- public/models/body-{a,b,c}.glb are now built by `tools/players/make_bodies.py` (Blender 5 bpy, MakeHuman CC0 base mesh + macro targets + game_engine rig/weights from a sparse clone of makehumancommunity/mpfb2 at /tmp/ext/mpfb2) then `node tools/players/finish_bodies.mjs /tmp/bodies` (Armature node x0.01, joints in cm, like the old files, because realplayer compares Hips heights with the clips' rigs).
- Same bone names and the same A-pose as the clips' rigs (arm directions copied from the old bind pose), plus 30 finger bones (`LeftHandIndex1..3` etc.). Kit modelled into the surface (shirt hem 0.955 m, shorts hem 0.615, sock top 0.50, boots below 0.13, sleeves to 52% of the upper arm), hems decided per texel so edges are clean. Painted albedo (skin, hair cap, brows, lips, eyes) with baked AO; kit mask as before. ~15.7k triangles each (hands and face kept denser when decimating).
- render/hands.ts: the clips carry no finger motion, so each hand eases towards a shape every frame: relaxed cascade standing/walking, loose fist when running, fists in fist pumps and leaping celebrations, open hands for claps, the aeroplane, keepers and throw-ins, index finger for sky points, cupped hand at the ear. Bodies without finger bones skip it.
- Faces are plainer than the old scans (no photo texture). Not tested: real Xbox pad, iPad, a real GPU.

## 28 Dec 2026 (morning): clean modelled hands on the scanned players

- Philip: the fingers still looked "a bit disfigured". The scans' hands were modelled fused and curled, so `tools/players/graft_hands.py` now cuts each scanned hand off 12 mm past the wrist and grafts on the MakeHuman donor hand: fitted to the scan's hand size and angle (finger_rig's fit), its wrist reshaped to the scan's wrist ring over 5 cm and joined by an 8 mm band of faces, its own finger weights and straight-fingered bones, painted in the skin tone of the scan's forearm just above the wrist with baked AO (baked in a fresh Blender process: bake refuses objects appended into the scan's file). The atlas gives its bottom eighth to the hands (scan charts, normal map and kit mask squeezed into the top seven eighths).
- Run on the rigid-finger blends from rig_scans.py: `python graft_hands.py --key K --dir DIR`, then `node finish_bodies.mjs DIR abc`.

## 28 Dec 2026 (late night): working fingers and Handcraft hand animations

- `tools/players/finger_rig.py` gives the scanned players real finger bones: the MakeHuman donor hand is posed onto each scanned hand (a similarity transform plus a curl per joint and a spread per knuckle, fitted with Powell so both surfaces meet), the fitted joints become the finger bones, the posed donor hands its finger weights over, finger texels that caught kit white or dark gaps are repainted in the hand's skin tone, and the fingers are straightened half way (`--straight 0.5`) and applied as the bind pose. Straightening further opened up the midfielder's tightly curled scan fingers into a clump with holes, so half way is the compromise: near enough straight for Handcraft, still the scan's natural shape.
- Run after rig_scans.py: `python finger_rig.py --key K --dir /tmp/scans`, then `node finish_bodies.mjs /tmp/scans abc`.
- `src/client/render/handcraft.ts` plays Handcraft clips (Kevin Ngo, MIT, credit in third-party-licences.txt) over render/hands.ts: Rest when standing, Point for pointing reactions and celebrations, Catch for keepers, Halt for protests, Beckon for urging and calling, Fatigue when dejected, Stretch for subs warming up. Clips fade in and out and non-looping ones hold before their relax ending while the moment lasts.

## 28 Dec 2026 (night): players from ChatGPT reference sheets

Philip asked for the players to start as ChatGPT reference sheets (front, back, both sides) rendered as 3D, with the kit
on top so it doesn't look painted on, plus more hair texture, face definition and sock/shorts detail.

- Sheets made in his ChatGPT (plain white kit, A-pose): winger (dark skin, body-b), midfielder (light, body-a),
  striker (olive, body-c). Views pulled out at full size with the Chrome zoom capture (lossless PNG, no download),
  cleaned by removing the neighbouring figures. Copies and the raw scans: project files elevens/player-refs-dec28/.
- Higgsfield `generate_3d` multiview (Hunyuan 3D v3.1, 17 credits each, ~12 min): 500k triangles, 4K texture.
- `tools/players/rig_scans.py`: welds the glTF seam splits (otherwise decimation cracks the texture), drops floating
  crumbs, decimates to 22k (head and hands kept denser), bakes colour + tangent normals from the full scan (Cycles,
  keeps the scan's own UVs), fits the MakeHuman donor body onto the scan (nearest points, smoothed) to move the joints
  and copy the weights, re-aims the arms to the Elevens A-pose, and draws the kit mask per face from the white cloth.
  Fingers: the donor's finger weights sheared the scan's relaxed fingers, so they are folded into the hand for now
  (natural hands, but procedural fists no longer close). Next: proper finger skinning for Handcraft clips.
- `node tools/players/finish_bodies.mjs /tmp/scans abc` installs them as before.
- Armband radius now uses the median of the arm's own surface (the decimated torso side inflated it).


## 28 Dec late morning: backs and sleeves keep their shape

Philip: "This player's back still looks disfigured". The scans' weights were copied from the MakeHuman donor by nearest surface, which left the middle of the upper back up to a third on the upper-arm bones and the loose sleeves a third on the chest bone. With arms down and elbows bent the sleeves stuck out like wings and the back went boxy; with arms up the sleeves hung off the shoulders. `tools/players/fix_shoulders.py` computes Blender heat (automatic) weights on a copy and uses them wherever the old weights sat mostly on the chest, shoulder and arm bones above the waist (hands, head, hips, legs untouched). Pipeline order: rig_scans.py, graft_hands.py, fix_shoulders.py, finish_bodies.mjs. Also fixed: `ARCADE_URL` read `location` at import, which broke 7 test files under Node.

## 28 Dec midday: arms, shirt names and the first four visual gaps

- Philip: "The arms look a bit disfigured now" and "the name ... doesn't fit" on the new backs. The idle and other capture clips bent our straight bind wrists about 45 degrees (their own bind hands are bent), so hands hung off the forearms: retargetClip now keeps a third of the clip's wrist rotation (`WRIST`). The back number and surname are now cut into strips and laid onto the shirt's bind surface by raycasting (`backDecal`), sit lower (number 1.30 m, name 1.43 m) and ride on `Spine` (the top spine bone in this rig; `Spine02` is the lowest). The captain's armband is centred on the sleeve's own ring of vertices and sized to it.
- Gap 1, match camera: 16 m up, 30 m back from the near touchline, 24 m of pitch in shot (was 27 m up, 28 m in shot): about 14 degrees down with the far stand filling the top.
- Gap 5: LED boards run along the far side in front of the dugouts (gap only for the tunnel walkway); a second LED row on the lower tier's front wall; smoked-glass dugouts, dark seats, fuller benches.
- Gap 3: turf multiplier 0.95/0.52/0.70 (screen green was about a third stronger than the clip's).
- Gap 2: fans 0.52 m apart, fill 0.9/0.95 on High/Ultra, a third of supporters in dark jackets, darker overall.
- Gap 4: day look has a warmer, lower sun, less sky fill, warm haze from 150 m, warmer grade.

## 28 Dec afternoon: faces, kits, blur and smoke (gaps 6, 7, 2 and 4 second pass)

- Faces: `faceDetail` now finds each scanned head's real mouth line (the deepest dip of the centre
  profile 2.5-6 cm under the nose tip) instead of assuming 4.2 cm. The jaw opens wider for a shout
  (0.21 rad at full), grins pull the mouth corners further, and an open mouth shows the top teeth
  (off-white upper part of the opening, dark below). Checked in front close-ups during `cheerc`.
- Kits: the scanned players use their own sponsor box (x ±0.155, y 1.2-1.335, across the chest)
  and a bigger crest (0.086 m at y 1.382). Sponsor letters get a heavy same-colour outline because
  'Arial Black' falls back to a thin face on many systems. Classic figures keep `SPONSOR_BOX`.
- Blur: celebration depth of field is wider (bokeh aperture 0.005/focus, max blur 0.013; medium
  LiteDof 5.5/focus, 1.7%), so the crowd is a soft wash behind the scorer, as in the clip.
- Smoke: flare smoke is half as dense by day (`smoke.setLight(c, density)`); sunlit, it washed
  celebrations out white. Dusk and night unchanged.
- Not changed: club shorts colours (team identity) and the scanned shirts' loose cut.

## 28 Dec 13:30: natural mouth, athletic shirts, less blocky crowd

- Mouth (Philip 13:29 "Mouth looks a bit disfigured", marked up the wide gape): the jaw opens less
  (0.13 rad at full, celebrations 0.42-0.6), the hinge between the lips is a sharp 4 mm line instead
  of a 1 cm band (the soft band stretched the lower lip into a tongue-like blob), the dark lip band
  is narrower (about 4.8 cm wide), and the teeth show only just under the top lip.
- Shirts: tools/players/fit_shirts.py (after fix_shoulders.py, before finish_bodies.mjs) pulls the
  shirt in towards the middle of the body: full taper from 1.14 m down to the waist, nothing above
  1.30 m, a third of it at the hem; flanks 12%, belly front 17%, back 11%. The waistband of the
  shorts under the hem comes in with it. Waist went from about 33 cm to 29 cm wide. Run once per
  blend (not idempotent): working blends in /tmp/fit, copied from /tmp/fixs.
- Crowd: fans have two tapered legs under a rounded seat instead of one 0.9 m box, slimmer arms,
  and scarves that are narrower and sag between the hands. About 146 triangles a fan (178 with a
  scarf), from 130/154.

## 28 Dec 14:10: footballer running arms

- Philip 14:10: "The arms of players and some of the movement still looks off ... create 3D videos of
  how football players should run ... then rig the models accordingly", as close to the reference
  clip as possible. Before: the jog clip held the hands on the hips and the sprint flailed the
  forearms up to the chest (the old procedural pump only blended 15%).
- `applyRunArms` (realplayer.ts, `RUN_ARMS`) now sets the running arms at 90% over the clips, in
  character space like the walk arms, synced to the gait phase: upper arms 0.28 rad out, swing
  centred 0.3 rad behind vertical, ±0.58 (jog) to ±0.92 (sprint); elbow 75-81 degrees at mid swing,
  closing up to 0.45 rad more on the forward swing (hand towards the chest when sprinting) and
  opening 0.3 at the back; the arm sweeps out 0.22-0.4 rad more as it goes back (player 11 in the
  clip). `applyRunLayer` keeps only the upright chest and the hip-yaw fix.
- Kimodo was tried for real-motion reference (prompted footballer jog and sprint): the jog held its
  hands at the chest like a fitness jogger and the sprint ran on the spot, so neither was used. The
  takes are in project files elevens/running-dec28/kimodo-takes/.
- Reference videos (our players, behind/side/front, jog and sprint) and before/after videos are in
  project files elevens/running-dec28/. Filmed with scratch shots-run.mjs (one player, set speeds).

## 28 Dec 15:39: fresh Tripo player bodies

- Philip 15:39: the animations were fine but the model was disfigured; wanted fresh models from
  scratch with his workflow (ChatGPT sheets, then an HD 3D model through Higgsfield), and at 16:01
  "Tripo via the Higgsfield MCP". Three new players drawn in ChatGPT (front, back, both sides):
  a blond (body-a), a Black player (body-b), a bearded Mediterranean player (body-c). Each made in
  Tripo (18 credits each). Sheets, views and raw scans: project files elevens/player-refs-dec28b/.
- Rigging is free and local (tools/players/self_rig.py, then hd_bodies.py rig, then
  finish_bodies.mjs). Weld seams before weighting or the shirt cracks along UV seams. Tripo scans
  face +-x; rig_scans.import_scan turns them. Sleeves end at 0.62 of the upper arm (--sleeve).
- Finger bones are made from each scan's hands. The fingers were modelled touching, so curls are
  capped (hands.ts CURL_MAX 0.6, THUMB_MAX 0.4; handcraft clips at 55%).
- Base-layer sleeves: none on warm days now; 22% in the cold, 20% in snow, 60% of keepers
  (KIT_WEATHER). Philip found the sleeved arms looked wrong.
- Running arms: RUN_ARMS.close 0.3-0.6 (was 0.14-0.45) so the forearm comes up towards the chest
  on the forward swing instead of reaching out. Before/after: player-refs-dec28b/sprint-before-after.mp4.
- Pitchside people are still on the older bodies (Philip 09:53: not yet).
