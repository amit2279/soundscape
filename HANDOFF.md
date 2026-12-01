# Soundscape: handoff for the next agent

Written 2026-11-13 by the agent that built it. Read this before touching `index.html`.

## 1. What it is and where it lives

Soundscape turns a song into 3D worlds you ride through. Live at https://soundscape.zone.

- **One file**: `index.html` (about 252 KB, about 3,050 lines). Vanilla JS, no build step, no modules.
- **three.js 0.147.0 UMD** from jsDelivr (`build/three.min.js` plus `examples/js` CopyShader, LuminosityHighPassShader, Pass, EffectComposer, RenderPass, ShaderPass, UnrealBloomPass). Stay on 0.147: later versions drop `examples/js`.
- **Repo**: `amit2279/soundscape`, branch `main`. Branch `runner-backup-2026-11-11` holds a removed "Runner" world with rigged characters; do not merge it.
- **Hosting**: Vercel static project `soundscape`. The project is NOT linked to Git. Pushing does not deploy. The owner redeploys with `npx vercel --prod`, or links the repo in Vercel Settings → Git.
- **Claude artifact** (the owner's working preview): slug `6b45be5e-2779-4e3a-8fe4-4d4f1b2991d7`, title "Soundscape", capability `downloads`. Publish `index.html` to it after every change; pass the last version as `base_version`.
- `assets/` holds CC0 character and animation GLBs from the Runner experiment. Unused by the main build.

## 2. The owner's standing preferences

- Maximum psychedelic impact; everything reacts to sound.
- **Motion is always eased, never snapped.** Do not wire raw amplitude straight to geometry. Set a target and ease toward it (see 5.3).
- Cameras always ease. Beat zoom and shake are off (`CAM_PULSE=false`); keep it off.
- Original visuals only. References are inspiration; never reproduce a named artist's work.
- Glass UI, toolbars slide (never fade). He reviews by using it and sends artifact comments or screenshots.
- He wants honest status: say what was checked and what was not.

## 3. How to work on it

- Edit with small Python scripts that do exact string replacement with `assert s.count(old)==1`. The file is too big to rewrite; never regenerate it.
- **Trap that has bitten twice**: several statements often share one long line. If you append a `// comment` mid-line you comment out the rest of the line. Put comments at the true end of a line, or use `/* */`.
- GLSL lives inside JS template literals. `${GLSL_COMMON}`, `${BEND}`, `${GEO}` are JS interpolations. `#define` must start its own line.
- GLSL ES 1.0 (WebGL1 style): no dynamic loop bounds, `uSpec[int]` needs a constant or loop index in some drivers; the code uses `int(floor(x))` indices and it works on the targets tested.
- **Headless test**: `/home/claude/mc/test/run.py` (Playwright, SwiftShader). Recreate if the workspace is gone: serve the folder, load a copy of `index.html` with the CDN URL rewritten to a local `node_modules/three`, evaluate JS strings in order, `shot:name` saves a screenshot. Inject debug hooks by `sed`-replacing the line `app.dataset.world=world; app.dataset.mode=mode;` near the end of the script.
  - Start the demo with `document.querySelector('#btnDemo').click()`.
  - Headless runs at about 3 fps and `dt` is clamped to 0.05, so timed things take far longer than real time. Set uniforms directly to test an end state.
  - Ignore console lines about "GPU stall" and font fetch failures.
  - If a hook is "not defined", the script threw at load: run with no actions and read the `PAGEERROR`.
- You can only see still frames. The owner judges motion and audio sync. Say so.
- Commit messages end with the two attribution lines the session provides.

## 4. File map (search for these headers)

`layout constants` → `themes` → `renderer` → `sky` → `ground` → `buildings` → parks → `traffic` → `particle terrain` → `abyss` → `Loom` → `Temple`/`Mandala` (hidden, code kept) → `wormhole` → Tunnel (`const tun`) → Illusions (`const ill`, then particles `const part`) → `post` → `kaleidoscope planet` → `demo track` → `analysis` → `city` (build) → `audio transport` → `UI` → `loading` → `frame loop`.

## 5. Architecture

### 5.1 Audio analysis (done once per song, before playback)

`analyse()` decodes the file, runs its own FFT per frame (`A.fps` frames per second) and stores:
- `A.spec`: 12 log bands, 30 Hz to 16 kHz, per frame. `A.bass`, `A.mid`, `A.high`, `A.inten` per frame.
- `A.beats` (`{t,s}` from spectral flux), `A.bpm` (autocorrelation), `A.drops` (times), `A.segs` (districts).
The whole song is known in advance, so worlds can show the future (city blocks, terrain) and schedule events exactly.
Two demo tracks are synthesised in a Web Worker (`synthDemo`, `synthHouse`).

### 5.2 The shared uniform object `U`

Every material uses `uniforms:U` (one object, so one update feeds everything). Key entries:
`uTime`, `uCam`, `uBands` (bass, mid, high), `uSpec[12]`, `uSpecTex` (12×1 texture for fragment shaders: `lvl(band)`), `uPulse` (beat envelope 0..1), `uPlay`, `uNitro`, `uNeon`, `uDay`, `uPlanet`, theme colours `uA uB uWarm uCool uSkyTop uSkyMid uHorizon uFog`, `uFogD`, `uAsp`, `uPtr` (eased pointer), plus per-world ones (`uWormZ`, `uTunZ uTunW uTunD uTunA uTunB uTunF`, `uIllA uIllB uIllMix uIllT uIllFade`, `uPA uPB uPMix uPShow uSpecS[12] uBassS`, `uLoom*`).
In the frame loop `sb` and `sI` are smoothed bass and intensity, `pulse` the beat envelope.

### 5.3 Eased response (the pattern to reuse)

`uSpecS[12]` and `uBassS` are eased copies of the spectrum: each frame `s += (target - s) * min(1, dt*k)` with k about 1.1 to 1.6. Surfaces read the eased copy; colour and glow read the instant `uSpec`. This is currently updated only inside the Illusions block. **Planned**: move that update out so every world can use it, then drive the skyscraper heights (`aBld`/Nitro stretch in the building vertex shader) from it.

### 5.4 Worlds

`WORLDS=['city','terrain','abyss','worm','tun','ill','loom']`, switched by `setWorld(w)`; tabs are `#worldSeg button[data-world]`. Camera modes `cruise`, `surf` (labelled Fly), `skyline`, `planet` via `setMode(m)`. In the frame loop each world has a `xxxOn` boolean; full-screen worlds hide the city meshes.

- **City**: instanced boxes (`BoxGeometry(1,1,1,6,1,6)`, corners rounded in the vertex shader), one `InstancedMesh` per chunk, all window/sign/neon detail drawn in the fragment shader from per-instance attributes (`aDim`, `aBld`, `aInfo`, `aShape`). `blocks` texture marks lot types; `blockH` holds roof heights for collision (`blockTop(x,z)`). Layout: `AV` avenue width, `PX`/`PZ` block pitch, `BW` block width, `SZ` side street, `COLS` per side, `ROWS` along the song. `SPEED` = world units per second of song.
- **Daylight** is a theme with `day:1` → `uDay`. Sky gets a sun, buildings get per-building paint, ground goes grey, bloom is reduced.
- **Parks** (`buildParks`): lots of type 1 get a hill mesh, instanced low-poly trees and a turning sculpture; `parkH(x,z)` gives ground height.
- **Planet**: `BEND` chunk wraps world space round a sphere of radius `PR`=640 by `uPlanet`.
- **Terrain**: particles, generated as the song progresses.
- **Abyss**: generative sea creatures.
- **Loom**: 12 pipes woven round a torus, `loomSt`/`loomStep` choreography. Symmetry comes from animating only shared parameters. Shine must stay under about 10%.
- **Wormhole** (`worm`): full-screen quad, polar mapping `z=.9/r`, sections of 7 depth units each pick a texture type `ty` 0..8. Type 1 is switched off (remapped to 4). Bends: the centre offset `tn*(1-exp(-z*.2))` solved by 3 fixed-point iterations; `tn` is thresholded value noise of `uWormZ`.
- **Tunnel** (`tun`): full-screen quad, 64-step ray march of a tube round `path(z)` with a flat floor. `wall(style, th, z, aa, t)` has 6 styles (0 dots, 1 glowing motes, 2 spiral bands, 3 nested diamonds, 4 liquid contours, 5 rings × rays; style 5 is switched off, the cycle is 0 to 4). `uTunA` is the current style, `uTunB` the incoming one, and `uTunF` is a front distance: pixels further than `uTunF` show B. `tunNext()` starts a change (auto every 48 beats, click, or G). `tunV` is eased speed. `uTunD` is the slow sideways dot drift (18 s still, about 20 s drifting, direction alternates).
- **Illusions**: scenes 0..4 are drawn in the `ill` quad shader (`sLines sDots sDash sTube sRoad`; `sFlow`, id 5, is switched off). Scenes 6..11 are one `THREE.Points` cloud (`part`, about 44,000 points, 14,000 with reduced motion). `shape(id)` returns a position on a surface plus visibility in `w`. Particle→particle: `uPA`→`uPB` with `uPMix`, each point leaves at its own time. Any other change: `illPend` + `illK` fade to black, `illApply` swaps in the dark. Never automatic: click or G only. `PART_CAM` holds one camera per structure; tunnels ignore the mouse.

### 5.5 Cameras

`tOff`/`tLk` are targets; `off`/`lk` ease toward them. Free roam (`fr`) starts on the first arrow/WASD press in City or Terrain: velocity-based car with inertia and lateral grip, wall sliding via `blockTop`, Q/E height, Shift boost, completely independent of song time. Arrow keys must never seek (`[` and `]` do). A NaN guard resets the camera if a bad number appears. Scroll zoom (`zoomT`/`zoomK`) changes field of view for City, Terrain, Abyss, Loom; `fovBase` is the eased un-zoomed value.

### 5.6 Post

RenderPass → kaleidoscope pass → light rays (kaleidoscope planet only) → UnrealBloomPass. Bloom only at quality ≥ 3. `QDPR=[0,.4,.55,.75,1,1.75]` is the render scale per quality level.

## 6. Performance rules that matter

- Geometry is instanced; per-object variety comes from attributes plus shader maths, not from more meshes.
- Detail is procedural in fragment shaders; there are no image textures except tiny data textures (`uSpecTex`, block maps).
- Full-screen shader worlds cost per pixel: keep ray-march steps low (Tunnel 64, funnel 80), avoid loops over many layers, fade fine patterns to their average colour far away instead of anti-aliasing them.
- Never allocate in the frame loop; reuse vectors.
- Bloom makes dense bright points blow out: keep point brightness and size modest (see `vH` and `gl_PointSize` in `part`).
- Rounded buildings raised triangles per plain tower from 12 to about 190. If frame rate drops, lower the segment count in that `BoxGeometry`.

## 7. Open work, in the owner's priority order

0. **Coaster world: first version built 2026-11-14** (`world==='coast'`, section header "Coaster"). `coastPlan()` integrates the ride at 60 samples per second of song into `COAST.px/py/pz/yaw/pit/rol/vel`: lift hill for 6 s before each drop, pitch -1.22 on the drop, a loop 3.4 s after every second drop (pitch turns 2π), barrel rolls on hard accents, wandering yaw and hills from value noise scaled by eased intensity, speed `v += (-46*sin(pitch) + (vt-v)*.55)*dt`. `coastFrame(t)` gives position and the frame. Rails are five ribbons in one mesh; ties, gates (ring geometry with 3, 4, 6, 56 segments), shards and solids are `InstancedMesh`es using `coastObjMat` with per-instance `aI=(time, hue, seed, mode)`; instances further than about 26 s of song from now are culled in the vertex shader. `coastStep` sets the look direction (eased mouse), `coastCam` overrides the camera after the normal camera code. Checked only in still frames. Next: motion blur, supports under the track, more object types, tune drop steepness and loop size with the owner.
0b. **`coaster-lab.html` (2026-11-14): the physics rebuild, as a separate test page.** The owner found the in-app Coaster unnatural, so the next version is being tuned here before it is ported into `index.html` to replace `coastPlan`. Standalone file, own small analysis and demo synth. `buildRide(A)` lays the track out in space in 0.4 m steps: speed from energy with drag; curvature from target g at the current speed (`kFor`), smoothed over a few metres; elements `hill`, `turn`, `loop` (teardrop), `corkscrew`, `boost`, `liftAndDrop`. `liftAndDrop(td)` solves the chain speed by fixed-point iteration so the crest (pitch passing -30 degrees) lands on the song's drop. Report on the demo: 1,444 m, 121 km/h, +4.4 g / -0.6 g, drops within 0.11 s. Track is two tube rails, a spine, three-piece ties every 1.2 m, support columns. Objects only on big moments: six torus gates per drop, one gate per top accent, a few solids kept clear of the track. Rider camera: looks ahead, head lag, g-force seat offset, speed rattle, no mouse look. Published as its own artifact "Coaster lab" (slug `c68270d2-057b-4b14-83d6-67b9296d41d3`). Second pass after owner feedback: gravity constant raised to 14 (he wants drops to bite), lifts up to 92 m, pillars removed, rails are dark tubes with thin neon line tubes along both rails and the spine (colour flows along the track), connectors are an open yoke frame of six boxes every 2.4 m, gates are tori stretched 4x along the track and placed in series (10 per drop, 5 per top accent) with rotation and scale delayed per gate (`aI.z` is the phase), camera lowered to 0.6 m with a wider lens and a slight downward look so the track fills the frame. Owner called the first pass "genius"; second pass awaiting his feedback. Third pass: gate rotation is inertia-driven (`spinV` gets an impulse per beat and friction back to a slow turn; `uSpA` is the angle, `uSpB`/`uSpC` are trailing copies used for the delay down a series), gate and neon-line glow follow `uBeat`, connectors are an open five-segment cradle with no bar above the rails. Fourth pass: two spines instead of one (each with two neon lines), connector is one smooth curve of 14 short segments, field of view reduced to 70 to 86 degrees because the owner felt the track ahead looked too far away (perspective distortion from a wide lens). Fifth pass: stretches of track between drops alternate between a tunnel (a tube mesh of radius 6.5 m swept round the track, `tunMat(style)` with motes, spiral bands or liquid contours, additive, double-sided) and a particle field (2,600 points round the track, `fieldMat`). Chrysanthemum fireworks (`fireMat`): one `Points` object, each burst is 190 rays of 4 trailing points, centred where the train will be 0.85 s after a strong beat and exploding on that beat, three on each drop; age comes from song time so seeking works. `R.fx` lists tunnel and burst times for testing. **Fireworks are switched off** (`FIREWORKS=false` in `buildWorld`): the owner found them too close and too frequent; when re-enabled they must sit outside the track and fire rarely. Still to do: motion blur, sound, then port into `index.html`.
1. **(Original brief for the coaster, kept for reference.)** Reference is an 18 s stock clip (iStock, watermarked, so it is licensed footage: use it as a benchmark for feel, do not copy its designs). What it shows: a first-person roller-coaster ride on a twisting rail made of 5 to 6 parallel white-cyan glowing lines with magenta cross-ties and supports; the track banks, climbs, dives and loops; other track sections cross in the distance; flat neon shards (triangles, quads) in red, green, cyan, orange float and tumble; you fly through gates of nested concentric outlines (triangles, squares, rings) in one colour each; heavy bloom and motion blur on black. Suggested build: a real 3D world (not a quad shader), track as a Catmull-Rom spline with banking from curvature, rails as instanced tube strips, ties instanced along the spline, camera locked to the spline frame with eased roll, speed from slope plus eased energy, gates placed on beats and drops (the analysis knows them in advance), shards as instanced quads with additive blending, colours from the theme. "Physics-based" to the owner means weight: speed builds downhill, bleeds uphill, the camera leans.
2. Verify in motion (not yet seen by anyone but the owner): Tunnel motes wall after the last tweak, pattern front arriving, Wormhole bends, Illusions fades.
3. Illusions extras he liked: wireframe lines on the sphere, motion blur on near points, more surfaces. Reuse the point cloud for Wormhole patterns.
4. Apply the eased spectrum to skyscrapers (5.3).
5. Daylight is tuned for City only.
6. Never built: black hole world (12-ring disc = bands, beats fall in, jets on drops), ferrofluid.

## 8. Things not to do

- Do not list the owner's GitHub repositories; use only `amit2279/soundscape`.
- Do not re-enable Temple, Mandala, Runner, the twisted-lines illusion or Wormhole type 1 unless asked.
- Do not make illusions change by themselves.
- Do not tie free-roam speed to the music.

## 8b. The lab coaster is now in the main app (2026-11-14)

`index.html` section "Coaster" was replaced by a port of `coaster-lab.html`, generated by a script that copies three text ranges of the lab file (ride generator, materials and world builder, streaks/swarm/sea) into one closure `COASTER=((MU,scene,camera)=>{...})(U,scene,camera)` and adds `step(dt,t,on,playing,pxH)` and `cam()`. Wrappers `coastStep` and `coastCam` keep the old call sites. Differences from the lab:
- uses the main analysis: `{fps,F,dur,inten,B:A.bass,beats,drops}`; drops within 7 s of the start or 8 s of the end are ignored; if a song has none, one is placed at a third of its length;
- its own uniform object inside the closure (named `U` there, shadowing the main one); only `uA` and `uB` are shared, and the connectors use them, so they follow the theme;
- no readout, no lab stars (the main void sky is used), no mouse look;
- camera near plane is switched to 0.1 while the Coaster is on and back to 1 after (the rider is 0.6 m above the rails);
- field of view goes through the main `fovOver`;
- the ride is rebuilt when the song changes (`curA!==A`).
Demo track in the main app: 2,078 m, 152 km/h, +4.9 g, three drops within 0.06 s, eight loop/corkscrew angle wraps handled, 135 gates, three tunnels.
**Workflow from here:** keep experimenting in `coaster-lab.html`; to bring changes over, re-run the port (the script is in section history of the session; it is simple enough to rewrite: slice from `let RIDE=null;` to the rendering marker, from `const U={uVel:` to `const stars=`, from `/* speed streaks:` to `const composer=`).

## 8c. Coaster track v2 (lab only, 2026-11-14)

`coaster-lab.html` now has two track layouts. Button "Track v1/v2" in the bar, or key V, rebuilds the ride in place (`setVer`). `buildRide(A,ver)`; v1 is untouched and is what the main app has. v2 adds:
1. **Lower thresholds.** Loops and dive loops no longer wait for a fast stretch; they are given the entry speed they need (`boost` to 27 / 26 m/s). Loops may repeat after 8 s (was 14).
2. **Chains.** After every main drop `chain(tn)` runs 2 or 3 inversions back to back while at least 19 s remain before the next event.
3. **New elements:** `loop2` (double loop), `zeroG` (zero-g roll: a weightless hill with one full roll), `overbank` (climbing turn leaned about 100 degrees), `dive` (half roll up, half loop down, leaves the way it came), `topHat` (launch to 36 m/s, 60 degree climb, weightless crest).
4. **Launches.** `launchOnBeat` coasts to the next strong beat (s>0.45 within 3.2 s) and accelerates at 17 m/s² ('launch' mode in `step`), then a top hat or double loop. At most one per 12 s, only with 18 s clear before the next drop.
5. **Music character.** `choose()` compares intensity and bass with their medians over the song: heavy and loud gives loops/double loops/dive loops; loud but light gives corkscrews/zero-g rolls; quiet gives overbanked turns and hills. No element twice in a row.
6. **Small drops.** Up to 8 secondary peaks (largest 3 s rises in intensity, at least 16 s from a main drop and 18 s apart) get `liftAndDrop(td,0.45)`: a lift under half height and a shallower drop. Marked `mini:true` in `R.marks`.
Other v2 details: the lift solver brackets the chain speed (the old update oscillated when braking came first) and lowers the lift by 22% at a time if the chain flat out is still late; `R.els` lists `[sampleIndex,name]` and the readout shows the current element; `R.CUT` marks the one sample after a dive loop where yaw/pitch/roll are rewritten by half a turn, and `frameAt` does not blend angles across it (the angle unwrap skips it too). **If v2 is ported to the main app, `frameAt` and `CUT` must come with it.**
Checked headless on the demo only: four drops within 0.01 s, no crawling outside the lifts, +4.9/−0.9 g, still frames through a dive loop look continuous. Launch and top hat were exercised only in a forced test build. Not checked: any real song, motion at full frame rate, whether new elements cross other track (nothing prevents that in v1 either).

## 8d. v2 second pass after owner feedback (2026-11-14)

Owner loved the v2 path and the track winding through itself (keep that). Changes, all v2 only unless noted:
- **Lift and drop feel:** braking into the lift is gentle when there is time (`bd`, 3.4 to 11 m/s²), the chain takes the car over about 9 m instead of 3, lifts start up to 19 s before a main drop, the crest radius is at least 17 m (was 9), main drops are 81 to 87 degrees, and the fall uses 1.4 times gravity (`'fall'` mode, `GF`) so it is heavier than physics. Peak about 183 km/h on the demo.
- **Bigger inversions:** loops enter at 34 m/s with softer g (`loop(2.5,1.6,1/11)`), new `giant loop` (launch to 43 m/s), turns and helices no tighter than 21 m radius (`TK`), corkscrews 60 to 115 m long.
- **Lulls:** `cruise` (wide, level, speed easing down to 17 m/s) when intensity is under 85% of the song's median. After a main drop the chain is inversion, `helix` (3.8 g), inversion.
- **Balance:** small drops get 8 gates (was 18); beat gate runs at least 5 s apart (2.6 in v1). v2 tunnels are 6 s long (8 in v1), at least 10 s apart, blocked from 6.5 s before a lift starts until 3.4 s after the drop, and need only 9 m from bare track (14 m from another tunnel or their own tube). On the 95 s demo this gives 2 tunnels and about 90 gates against v1's 5 and 90: the demo has four drops in 95 s and loops cannot be inside a tunnel (the tube would cut itself), so there is little room. **Open:** check the balance on real songs; if tunnels are still rare, let the generator plan a `cruise` stretch on purpose and put the tunnel there.
- **Both versions:** gates and solids that would reach into any tunnel's tube are left out (`inTube`), and a tunnel may not fold back into its own tube (`tubeClear` now checks its own samples more than 36 m away along the track). This was the owner's "other track's shapes visible inside the tunnel" and probably his "black texture" patches; the second is not confirmed.

## 8e. v2 third pass (2026-11-14)

- **Drop timing (v2):** the lift solver now times the moment the train reaches 80% of the drop's steepness in `'fall'` mode, not the tip-over at 30 degrees. On the demo the train is at about 67 degrees down and 85 km/h on a main drop's beat. `m.at` in `R.marks` is that moment.
- **No riding through track (v2):** `safe(fn)` lays a piece, and if any new sample is within 4 m of track more than 44 m back (`hits`), takes it back (`snap`/`back`), adds a small sideways turn and lays it again, up to three times. Used for every element, chain and lift. Loops swing their upper half sideways (yaw 0.016/m while cos(pitch)<0.5) and the dive loop yaws while rolling, because their own exit used to pass through their own entry. `R.report.rerouted`, `.crossings`, `.crossAt` say what happened; demo: 1 rerouted, 0 left.
- **Fireworks (both versions):** at least six bars apart (was eight).

## 8f. Evening of 2026-11-14

**Coaster lab**
- **Ride it yourself.** With the song stopped (or over), the up arrow or W is the motor: `free` object, thrust eases to 16 m/s² while held and cuts when released, gravity along the track (`G*sin(pitch)`) and drag always act, down arrow or S brakes, the car can roll back. Position is `free.f` (sample index); the "song time" every effect uses is read back from the track at that position (`R.T`), so gates, tunnels and fireworks still happen where they belong. Off the far end returns to the start. No sound in this mode. Play, seek or V leaves it. Owner asked for a closed circuit later (not built).
- **Fireworks:** events at least six bars apart; `nRun = max(3, events/4)` of them, spread evenly, are runs of two or three on consecutive beats (`R.fxRuns`).
- **Tunnel outside:** the outer face is a skin of glowing particles that flare on the beat (in `tunMat`, `shell`), instead of near-black.
- **Beat-in (v2):** `beatIn` = first place with four strong beats (s>0.45) inside 2.6 s. Drops earlier than 1 s before it are discarded; if the song has no drop within 8 s of it and it is later than 9 s, it becomes a main drop. In `R.report.beatIn`.
- **Depth of field:** `renderDepth()` draws the scene again at half size with `depthMat` (distance/260 m; points, lines, streaks, sea and swarm hidden), and the last pass `dof` blurs up to 1.8 px with distance. Key B switches it off. Not measured on a real GPU; if it costs frames, remove `renderDepth()` and the pass.

**Main app**
- **Playlist:** the file input is `multiple`; `PL={q,i}`, `plAdd(files)` (ten at most, also from drag and drop), `plGo(i)`, `finish()` goes on to the next song, `,` and `.` or the arrows under the song name step through. Loading the demo clears it. Files never leave the browser.
- Still on coaster v1. Porting v2 needs: `buildRide(A,2)`, `frameAt` with `CUT`, the `buildWorld` changes, and the bass array as `B`.

**SoundCloud: not built.** It needs the owner to register an app at SoundCloud (client id and secret) and a small server function (Vercel) that keeps the secret, gets the token, resolves a pasted track or playlist link and proxies the audio stream so the browser may decode it (cross-origin). Check SoundCloud's API terms first.

## 8g. Song length limit (2026-11-14)

A one-hour mix took for ever because the whole song is decoded and analysed before the ride. Main app: `MAX_MIN=12`; `probeDur(file)` reads the length from the file header through an `<audio>` element before decoding (falls back to refusing files over 150 MB when the header gives nothing, and to a check after decoding); too long gives a toast, and in a playlist the song is skipped. Lab: refused after decoding if over 12 minutes. **Open, if long mixes matter:** analyse in chunks in a worker and build the coaster a section at a time (drops are found over the whole song today, so the coaster needs the most work; the reactive worlds only need the analysis to stay ahead of the playhead).

## 8h. Lab: sounds, instruments, reverse, particle tunnels (2026-11-14 night)

- **Reverse:** in self-drive the down arrow or S is the same motor backwards (brakes, then reverses to 45 m/s). Either key starts self-drive.
- **Ride sounds** (`SFX`, `sfxInit`, `sfxStep`, `blip`, `tone`; all synthesised, key M mutes): wind (band-passed noise, level with speed squared), wheel rumble (low-passed noise), a double click at a rail joint every 7 m, a chain tick every 0.55 m on a lift (song mode only), a panned swoosh for every gate passed (`R.pass`, the gates' times, crossed in either direction), a falling boom at each drop (`m.at`), an air thump at tunnel mouths. Plays in song mode and self-drive. **Not heard by the builder: levels are guesses and need the owner's ear.**
- **Instruments** (self-drive only): `#gauge` speed dial with motor bar and g, `#map` heading-up map of the track within about 210 m, brighter near the rider's height, drops marked. Original design; the owner's references were a racing game and a car cluster, for the idea only.
- **Tunnels:** walls are fully opaque (`transparent:false`, mouths cut clean at 2.5% of the length). Styles 0 and 3 are now layers of randomly placed glowing particles (`sparkR`) that turn around the rider at different speeds; the glow fades before its patch edge so no square shows.

## 8i. Lab: glow, bioluminescent tunnel, map always on (2026-11-14 late)

- **Glow:** bloom is now 0.8 strength, 0.82 radius, 0.34 threshold (was 0.62/0.5/0.3): a wider, softer halo on everything lit. 1.15/0.9/0.16 was tried and floods the screen.
- **Bioluminescent tunnel:** `tunMat` style 4: long blue streaks drifting along the wall, finer ones between, a faint blue haze. Every third tunnel starting with the second (`k%3===1`); the others cycle styles 0 to 3. While the rider is inside one, `U.uBio` eases to 1 and `trackMat` turns rails and connectors blue; it eases back outside. **The owner was clear: this is an occasional accent. The coaster stays colourful and psychedelic. Do not spread the blue.**
- **Map** is shown for the whole ride; the speed dial only in self-drive.
- **Not built:** closing the track into a circuit (owner said it is fine to leave).
- Seen while testing, not new: paused inside a run of round gates, the nearest ones fill the screen with their colour.

## 8j. Blue moments (2026-11-14 late)

The owner saw a test frame where the whole ride was blue with heavy glow and asked for that look a few times per ride. `R.bio` is a list of windows `[td-0.6, td+9.5]` at every second big drop starting with the first (a second one at 62% of the song if there would be only one). In a window, or inside a bioluminescent tunnel, `U.uBio` eases to 1: rails and connectors (`trackMat`) and gates and solids (`objMat`) turn blue and cyan, and bloom opens from 0.8/0.82/0.34 to 1.15/0.9/0.16; all ease back after. Ordinary tunnel walls keep their own colours. Still an accent: the rest of the ride stays colourful.

## 8k. Lab coaster v2 merged into the main app (2026-11-14, 23:30)

`index.html` now has track v2 and everything from sections 8c to 8j except depth of field, the lab's stars, its text readout and the v1/v2 switch.
- **How:** `tools/port_coaster.py coaster-lab.html index.html` regenerates the whole Coaster section from the lab (four text ranges plus a `step` written for the main app). **Change the lab, run the script; do not hand-edit the copied parts in `index.html`.**
- **Wiring:** play bar, seek and song loading are the main app's. `coastStep` passes `drive` from the app's `keys` (up/W = +1, down/S = -1) and whether the song has ended. Self-drive starts when a drive key is held while the song is paused or over, and stops when the song plays. The on-screen keypad is shown in the Coaster too.
- **Glow:** while the Coaster is on, `coastStep` sets the app's bloom to 0.8/0.82/0.34 (times the theme's glow), opening to 1.15/0.9/0.16 in a blue moment; leaving the Coaster restores radius 0.55 and threshold 0.86.
- **Instruments:** `#cMap` (top left, whole ride) and `#cGauge` (bottom right, self-drive only), class `cinst`, hidden with the rest of the interface (`nohud`).
- **Sounds** use the app's audio context and go straight to its output (not through the volume slider). No mute key in the main app yet.
- **Generator fix made during the merge:** the lead before a lift grows with speed (`+0.15 s per m/s above 28`), which fixed a drop that was 2.2 s late on the main demo.
- Checked headless on the main demo: four drops within 0.01 s, no crossings, blue moment, bioluminescent tunnel, self-drive with dial, switching back to City restores it. Not checked: real songs, motion, sound.

## 8l. Toolbar rework, step 1 (2026-11-14, 23:45)

The owner is reworking the top bar one step at a time. Done: every mode tab has its own thin line icon beside its name (`WI` map, inserted at startup next to where Planet is created; icons only under 1040 px width). Planet is out of the tab bar, in its own group `#planetSeg` beside Go Nitro; **where Planet and Go Nitro finally live is undecided, the owner will say.** His references for the icons were outlined category chips (icon plus label, thin strokes); ours are original glyphs. Next from him: which mode and option combinations do not work together.

## 8m. Toolbar rework, step 2 (2026-11-15)

- **Abyss and Illusions are hidden** (CSS on their tabs, removed from `WORLDS`, so T and shuffle skip them). The code is intact; restore by removing the CSS rule and adding them back to `WORLDS`.
- **Planet** shows only where it exists (`PLANET_OK`: city, terrain); **Go Nitro** only where it does something (`NITRO_OK`: city, terrain, worm, tun). `setWorld` toggles class `gone` (drops in, lifts away), leaves Planet view when switching to a mode without it, and `togglePlanet` refuses there.
- **What works where** (from a 30-frame contact sheet, `test/matrix.png` in the build folder, plus the code):

| | City | Terrain | Wormhole | Tunnel | Coaster | Loom |
|---|---|---|---|---|---|---|
| Cruise / Fly / Skyline | 3 views | 3 views | no effect | no effect | no effect | 3 distances |
| Planet | yes | yes | no | no | no | camera only, hidden |
| Go Nitro | yes | yes | faster | faster | no | no |
| Kaleidoscope | yes | yes | yes | yes | yes | yes |
| Drive yourself | yes | yes | no | no | yes (on rails) | no |
| Scroll zoom | yes | yes | no | no | no | yes |

- **Step 3 (done):** Go Nitro is now called **Amplify** (same bolt icon; the code still says `nitro`). Planet's icon is a turning wireframe globe (CSS, class `globe`). The camera switch `#camSeg` hides in Wormhole, Tunnel and Coaster (`CAM_OK`). The mode bar is frosted white (0.86).
- **Open, owner deciding:** the final place for Planet and Amplify. Suggested to him: Planet beside the camera views in the bottom bar (it is a fourth view), Amplify at the top of the right-hand effects column (it is an effect). Daylight was not tested outside the City.

## 8n. Small things, 2026-11-15 early

- **Landing flight** fades through black where it restarts (every 360/7 s): `attK`, a black div right after the canvas, under the interface.
- **Planet icon** is a still wireframe globe (the owner did not want it animated).
- **Black out theme** (`THEMES.lights`, flag `lights:1`): black sky, fog and walls, plus `dkPass`, a pass straight after the scene render that multiplies each pixel by `smoothstep(.2,.5,brightest channel)`, eased in by `darkT`. Only lit things survive, and bloom comes after it so they keep their halos. Needs the composer (Quality 3 or higher); below that it is just the black colours. The older "Blackout neon" theme is unchanged.

## 8o. Per-mode visibility, part 2 (2026-11-15)

- **The Coaster is always in open space. Never a horizon, whatever the colours** (owner, firmly). Three causes fixed: its sea was an opaque plane with a far edge (now additive, light only, faded out by 420 m; lab and main); the void sky took the theme's sky colour (`uTintV` is 0 in the Coaster); the Mono light theme's invert filter (cancelled for the Coaster in CSS).
- **Colours are hidden in the Coaster** (`.swwrap`). The connectors still take whatever theme was last chosen elsewhere.
- **Effect toggles fold away where they do nothing** (`fxVis()`, called from `setWorld`, `setMode`, `setKal`): fireworks only in City and Terrain; solar system only in Planet view; crystal facets and light rays only on the kaleidoscope planet; the two kaleidoscope switches everywhere.
- **Keys in the Coaster:** only up and down are shown.

## 8p. Black hole lab (2026-11-15), a new mode in the making

`blackhole-lab.html`, its own test page like the coaster lab; not in the main app yet. The owner wants it as **its own mode**, not a Planet variant.
- **Look (owner's rules):** a black ball in empty space with **no rim, no ring, no glow of its own**; it is revealed only by the lasers. 2,600 beams (`NBEAM`), one instanced strip each, turned to face the camera, starting on the surface and pointing straight out, each with a bright point at its tip. The ball hides the far-side beams; beams aimed at the camera are dimmed 93% so the middle stays a black disc. A beam passing within 12 units of the camera fades. Additive, bloom 0.85/0.8/0.18.
- **Sound, finer than the main app:** `analyse` makes **48 log-spaced bands** (40 Hz to 16 kHz, FFT 2048, hop 1024, about 43 readings a second), and for each band a level track and an **onset track** (positive change), each normalised by that band's own loud moments so quiet sounds count. Each beam belongs to one band (`aInf.x`) and has a firing threshold (`aInf.y`): the harder the onset, the more of that band's beams fire. `uLev` (level, eased at 10/s) gives a breathing stub; `uShot` (onset, eased out at 26/s and home at 2.6/s) gives the long shot. Low bands throw fat beams with the bass. `A.hits` (whole-spectrum jumps) fire everything a little (`uAll`) and lean the camera in.
- **Controls:** drag to orbit, scroll to zoom, C or the button cycles six colour pairs (ember, blood, ice, acid, violet, white).
- **The owner asked whether effects can follow the small sounds in psytrance and similar.** This per-band onset analysis is the answer and is meant to go into the main app's analysis later (it has 12 bands and whole-song beats only). Further steps discussed: pitch sweeps (a band's energy moving up or down the spectrum), and repeating-pattern detection.
- Checked headless on the demo, stills only. Not checked: real songs, motion, frame rate with 2,600 beams on a real GPU.

## 8q. Black hole lab, second pass (2026-11-15 morning)

Owner's corrections, all firm:
- **One colour only, and never white.** "Bright" means a strong, saturated laser of the active colour with a glow of the same colour. Nothing is mixed towards white in any shader; palettes are a hue and its near neighbour (default `red` = pure 1,0,0); a last pass divides any over-bright pixel by its brightest channel, so piled-up light keeps its hue. A whited-out test frame was rejected outright.
- **A bright origin point on the surface** where each beam leaves (a `THREE.Points` pass sharing the beams' attributes), not a point at the tip.
- **Front lasers hit your face:** an origin point whose beam is firing and aimed within a narrow cone of the camera (`pow(face,26)`) grows and throws a four-way flare.
- **Sparse enough to follow each beam:** the firing threshold is `0.6 + 3*aInf.y`, so a soft sound fires a few beams and a hard one a few hundred of the 2,600, never all. Beams aimed at the camera are no longer dimmed.
- Bloom 0.95/0.9/0.12.

## 8r. Black hole lab, third pass: measured from the owner's reference (2026-11-15)

The owner withdrew "red only" after looking closer at his reference; seven beams were sampled from it:
- **Source point:** pale warm pink, about rgb(255,180,175), saturation 0.25 to 0.33, full brightness, **no wider than the beam**.
- **8% along:** salmon, saturation about 0.5 to 0.6, hue 0 to 7 degrees.
- **Half way to the end:** deep crimson, about rgb(240,35,70), hue about 350, saturation 0.8 to 0.9.
- So hue moves about 15 degrees (warm red to crimson) and saturation climbs from 0.3 to 0.9, most of it in the first quarter; brightness stays within 0.9 to 1.0.
In the lab: palette entry A is the colour at the surface, B the colour further out (`smoothstep(0,.55,along)`). The core is paled towards white by `0.6*exp(-4.2*along)`, so the source is pale and hot as in the reference. **This measured version is the one the owner settled on** (he tried a saturated, no-white source that tapers with distance, commit fa1011f, and asked for this one back). Source points are 0.15 to 0.22 units (the beam's width), paler and brighter, and only a face-on hit grows them. A **Glow slider** (0 to 3, default 1.35) sets bloom strength so the owner can find his value. The hue-keeping pass stays. Smoke that the beams light up is the next thing he wants, after "some cool changes" he has not described yet.

## 8s. Black hole lab: rest state (2026-11-15)

With no music playing (`uRest` eases to 1), source points light up at random and fade again with **no beams**: each point has its own slow clock (`uTime*0.3`), and on about one tick in seven it rises and falls as `sin²`. The beams and points now sit in a group `hole` that always turns (0.11 rad/s about Y with a slow nod), so the shaders work in the group's frame: they use `modelViewMatrix`, and `uCam` is the camera position in the group's space.

## 8t. Black hole lab: smoke, beat pulse, random colours (2026-11-15)

- **Smoke:** 3,200 soft noisy puffs (`THREE.Points`), each tied to one beam, drifting slowly out along it, spreading and thinning. `uSmoke[band]` follows `uShot` up at 2.4/s and down at 0.3/s, so the amount follows how hard the lasers fired and then hangs and decays. A puff shows only if its beam has been firing (`had`) and is about six times brighter while that beam is firing now (`lit`): the laser lights its own smoke. Same colour as the beam. Additive, so it is glowing haze; dark smoke cannot show on black.
- **Beat pulse:** a kick (strongest onset in the six lowest bands above 0.62, at most one per 0.18 s) sets `pulseT`; the hole's scale eases up to 1.1 and straight back. No scaling between beats.
- **Random colours:** last entry of the colour button; `uRand` eases to 1 and every beam, source point and puff takes its own hue (`h2rgb(aInf.w)`). Many hues piled up add to white, so this mode first ran at half strength; the owner found it light, and it now runs at 85% (smoke at 65%) with coloured sources.
- **Smoke stays at the surface** (owner: the surface is hot where the lasers leave it): puffs rise only to 1.44 radii, are smaller, and are dimmed 75% on the face turned to the camera so the centre of the hole stays dark. A stronger first try turned the whole disc red and was rejected by the builder before publishing.
- **Drag feels heavy:** half the turn per pixel (0.0025 and 0.002 rad/px), and the camera follows at 2.67/s instead of 4/s, so it takes half as long again to settle.
- Checked on stills. Not checked in motion: the smoke's drift, the pulse's feel, the drag.

## 8u. Black hole lab: stars (2026-11-15), a trial

3,500 faint stars 900 to 1,600 units out, tinted 30% towards the laser colour, turning very slowly; button "Stars" or key S switches them off. The owner likes the depth and is keeping them. The hole's own turn is now -0.05 rad/s so that, with the camera's 0.07 orbit, hole and stars drift the same way on screen (they looked opposed before). On by default so the owner can judge it; he has not decided whether to keep them. He decided against satellites; particles falling into the hole were suggested as the one worthwhile addition, not built.

## 8v. Black hole lab: inverse mode (2026-11-15)

Colour button entry `inverse` (after white, before random): the scene is drawn in pure white on black and the final pass turns it over (`uInv`, eased; output is `1 - brightest channel`), giving white space with black lasers, black glow, black stars and a hole that reads as a paler disc. The owner calls black and white possibly the best look. Colour order: red, ember, ice, acid, violet, white, inverse, random.

## 8w. Black hole lab: rest state is now needles (2026-11-15)

The owner noticed the faint idle stubs of the beams when paused and asked for those as the rest look. With `uRest` at 1 every beam is a very faint, thin needle (length `R*(0.15+1.25*z²)`, glow `0.05*(0.35+0.65*z)`, both breathing slowly), so the hole is fully black inside a soft corona of needles. The twinkling points of 8s are switched off by a `0.*` factor in the points shader (`tw`); change it to `1.` to have both. The owner then asked for the needles at 30% of that length: `uNl` (0.675 short, after he twice asked for half as much again; 1 long), switched by the "Needles" button or key N so he can compare; short is the default. He was tempted to keep the long ones, so the choice is still open. Randomising them like the old points was mentioned and set aside.

## 8x. Black hole merged into the main app and deployed (2026-11-15)

- New mode `hole` ("Black hole" tab, between Coaster and Loom). `tools/port_blackhole.py blackhole-lab.html index.html` regenerates the module (`BHOLE` closure, `holeStep`, `holeCam`) from the lab; **change the lab and re-run, do not hand-edit the copy.**
- **Sound:** the 48-band analysis is separate from the app's own; it is computed from the decoded `buffer` about 80 ms after the mode is first opened for a song (a second or two; the resting hole shows meanwhile).
- **Wiring:** `holeOn` joins `aby` (hides the city) and `uVoid`; the app's sky dome is hidden while the hole is on (its space is plain black with its own stars); `hfPass` (hue-keeping and inverse) is added to the composer on first use and enabled only in this mode; bloom is 1.35 x theme glow, radius 1, threshold 0.05 while on; the Black out pass is forced off. Needs Quality 3 or higher for glow and inverse.
- **Controls:** drag and scroll on the canvas (only while the mode is on); a "Lasers: <colour>" pill `#holeSeg` in the top bar and key L cycle the eight palettes (C was taken by the Controls panel); the app's colour swatches, Planet, Amplify, camera switch and driving keys are hidden in this mode. Stars are always on and needles are 0.675 (the lab's two buttons were not ported, nor its glow slider).
- Checked headless on the demo: playing, paused, inverse, and switching to City and Coaster afterwards. In the main app the inverse look comes out heavier (more black) than in the lab.
- Deployed to Vercel from `main` the same morning.

## 8y. Top bar simplified (2026-11-15)

Owner's rules: **mode tabs always top centre, alone; shuffle stays visible.** A block just before the Coaster section rearranges the bar at startup: top right is Upload (icon only), Colours (or the "Lasers" pill in Black hole mode), Shuffle, Full screen, and `#btnMore` with a menu `.moremenu` holding Snapshot, Controls, Keyboard shortcuts and Hide. `#btnPlanet` is moved into `#camSeg` in the bottom bar as a fourth view (shown only where `PLANET_OK`); `#nitroWrap` (Amplify) is moved to the top of `.fxstack` as a round button. The logo no longer has a gradient behind it. `tools/port_coaster.py` now stops before the Black hole module instead of at the frame loop (it would have deleted that module). Known: the end-of-song card still talks about the city in every mode. **Later the same morning:** the views left the music bar: `#camSeg` is now a floating glass pill centred above the dock (bottom 106 px), each view with an icon (Cruise arrow, Fly paper plane, Skyline viewfinder, Planet globe); the driving keys moved up to 186 px to clear it. The landing page's three-line explainer (`.legend`) and the district signs (`#sign`) are hidden by CSS. The effects column centres all its circles on one line (`.fxstack{align-items:center}`).

## 8z. Landing text, guided tour, demo playlist (2026-11-15)

- **Landing text** is generic for all modes ("...ride the worlds it builds: a neon city, a roller coaster, a black hole firing lasers, and more").
- **Guided tour:** a block before the Coaster section. The first time a ride starts (flag `ss_tour` in localStorage) five steps ring the tabs, views pill, effects column, top-right tools and music bar with a card (Skip / Next / Esc); steps whose target is hidden are skipped. "Show me around" in the More menu (`window.__tour`) replays it. The shortcuts hint appears on its own only after the tour has been seen.
- **One landing button, "Play demo tracks":** it queues the built-in tracks as a playlist (`DEMOS=['late','house']`; playlist entries may now be a file or one of these names; `loadDemo(thenRide,keep)` and `loadHouse(keep)` keep the playlist when `keep===true`). The separate house-track button is hidden. Uploading your own songs replaces the demo playlist. **The owner wants one demo track per genre, as many as it takes:** each new one is a composition for `renderDemo(kind)` plus an entry in `DEMOS` and `plGo` (or bundled royalty-free audio files, which the static site could serve). Not done.

## 8z2. Later on 2026-11-15

- Views pill no longer clips Planet (`max-width:none`).
- The tour highlights with a pulsing glow (white plus the theme colour), no border.
- **Playlist box** `#plBox` (built in `plShow`): a glass list bottom right above the music bar, shown when the playlist has two or more songs; current song marked, click to jump. `#app.haspl` moves the coaster's speed dial left of it.
- End card: title and two buttons only ("Ride again", "Upload another song"); the driving keys hide while it is open.

## 8z3. Coaster: blue only in its tunnels; sounds only in self-drive (2026-11-15)

The owner reversed section 8j: **the bioluminescent blue is reserved for the inside of the bioluminescent tunnels**; the open-air "blue moments" at drops are gone (`R.bio` is still computed but no longer read), and the colours return quickly on leaving the tunnel (5/s). **Ride sounds play only while you drive it yourself**; silent while the song plays (so no chain tick either). Changed in the lab and in `tools/port_coaster.py`'s step, then re-ported.

## 8z4. Shortcuts overlay and pop-up motion (2026-11-15)

- `#hint` is rebuilt at startup as a centred "Keyboard shortcuts" card in six groups (Music, Worlds, Views, Driving, Effects, Screen). It never opens by itself; More menu or `?` opens it, Esc, the cross or a click outside closes it.
- Every pop-up fades and slides in about 0.2 to 0.3 s: shortcuts, More menu, tour card, end card, toast, snapshot view, playlist box. They are now always laid out and hidden with opacity/visibility/transform instead of `display:none` (rules under "every pop-up fades and slides"); the old `#app.endclosed .endcard{display:none!important}` was removed for this.

## 8z5. Reset, shuffle colours, small fixes (2026-11-15 noon)

- **Reset** `#btnResetAll` (top bar, after Shuffle; key R; `resetAll()`): stops shuffle, default colours (`auto`), Amplify and both kaleidoscopes off, other effect toggles and sliders to defaults, view to Cruise, zoom to 1. World and song unchanged.
- **Shuffle** now picks one of the named colour swatches at random (not a generated palette), so the active swatch is marked.
- Coaster map and dial are forced off outside the Coaster by CSS. Icons on active toggles are white for blue themes too (hue 205 and up).

## 8z6. Wallpaper studio (2026-11-15 evening)

"Wallpaper studio" in the More menu (`#btnSnap` → `openStudio()`; key P and the Controls panel still take the old quick snapshot). Block before the guided tour.
- Opening it pauses the song (`window.__studio=true`), hides the interface (`#app.studio`), and shows a centred frame with a live type overlay plus a panel: Size (phone 2160x3840, desktop 3840x2160), Layout (Poster, Collector, None), World chips, Look (Kaleidoscope, Diamond, Planet, Next colour), Moment (a quarter second earlier or later), Download.
- `renderTo(W,H)` re-renders one frame at the output size with the camera's field of view narrowed to the frame's height, so the frame is what you get; `stDraw(g,W,H,tpl,info)` draws the type (same function for preview and file). Fonts are the app's: Big Shoulders Display, Manrope, DM Mono. `stInfo()` gathers title, world, colour, BPM, length, moment, drops or coaster figures (top speed, peak g) or black hole figures, an edition number (`ss_ed` in localStorage, bumped per download) and the date.
- **Poster (second design, after the owner said the huge centred word covered the artwork):** one column at the bottom left over a black gradient: the SOUND/SCAPE mark, the world name, song · colour · edition, a row of five figures. No diagonal band, nothing over the middle of the picture. **Collector:** thin inset border, edition number and wordmark in the corners, title bottom left, figures, the song's waveform as a strip with the captured moment marked.
- In the studio the Black hole stays lit (`hold`: each band fires with its strongest hit within a quarter second).
- The main script is not global scope: tests reach it through `window.__st` (`renderTo`, `seek`, `ST`, `draw`, `info`).
- Not checked: the real fonts (blocked in the test browser, so it fell back to Arial), a full-size 3840 render, the download itself, Collector on desktop in worlds other than the Black hole. Owner has not reviewed the layouts yet; expect typography rounds.

## 8z7. Bloom lab (2026-11-15 night): the diamond kaleidoscope as a 3D object

`bloom-lab.html`, its own test page (artifact "Bloom lab"); not in the main app. Owner's rules: **petals in all directions, big and small, always moving, and symmetrical from whichever side you look.**
- Petals sit on the symmetry axes of an icosahedron: rings of 5 big petals at its 12 corners, 3 middling at its 20 faces, pairs of small at its 30 edges (180 instanced petals; `AX`, `shell(axes,fold,len,wid,tier)`). Each ring starts towards a neighbouring corner (`aRef`) so the frames agree across the symmetry.
- Every petal of one kind moves identically (ring twist `tw`, opening angle `open`, length, cup, curl, pane pattern), which keeps the symmetry while the outline changes; the three kinds use different speeds and bands. The whole object turns as one piece. A first version with randomly placed, individually swaying petals was rejected as asymmetrical.
- **Petal shape (owner): fully round, closed bodies like a pointed gherkin, not flat leaves.** Each is a surface of revolution (profile `v^0.45 (1-v)^0.75`), front faces only, so crossing petals meet along clean depth-tested lines. The first flat-leaf version was rejected.
- Petals are opaque and mirror left to right; lit "panes" are switched on by the 48-band analysis (same `analyse` as the Black hole lab). Heart ball, stars, heavy drag, scroll zoom, six colour sets (button or C).
- Not done: showing the live world on the petals (the flat diamond kaleidoscope does; here the panes are procedural), the faceted-crystal variant from the owner's second reference, the rest state (currently dim). Stills only.

## 8z8. Laser field lab (2026-11-15 night): phase 2, idea 1

The owner parked the Bloom lab ("I wasn't able to explain what I want; skip it") and chose to try the phase 2 ideas one at a time, starting here. `laser-lab.html`, artifact "Laser field lab"; not in the main app.
- You face one projector at `E`. **Fans:** 16 instanced flat sheets from `E`, each a row of 5 to 14 separate beams, sweeping (sums of slow sines), each tied to one of the 48 bands: it lights only when its sound is present, and spreads wider with level. **Cone:** one open cone towards the viewer (a tunnel of light), half-angle breathing with the bass.
- **Smoke is drawn on the light:** `smoke(worldPos,t)` (domain-warped 5-octave value noise in room coordinates) multiplies the sheets, so wisps stay put while beams sweep through them. Additive, no depth test; light within about 30 units of the camera fades; a last pass keeps hue when light piles up.
- Scenes (button or S): mix (both at about half), fans, tunnel. Colours (button or C): club (blue, pink, green), violet, red, green, rainbow, white. At rest only a faint cone of haze. Drag to look (limited), scroll to walk in and out.
- After the owner turned the camera and found one side of the room empty: 34 fans aimed all the way round the projector, the cone's axis eases towards the camera (`uAx`), and the sideways drag is no longer limited.
- First tries were blown out to white; the levels above are after three reductions. Stills only; `half` is a reserved word in GLSL ES (it broke the cone shader once).

## 8zz. Phase 2 ideas, analysed only, nothing built (2026-11-15)

The owner sent references and asked for analysis to keep for later. Suggested order: 1, 2, 3, 4.
1. **Laser fields in smoke** (club lasers: flat fans and cones from one emitter, smoke curling inside the light). Build fans as thin triangles/planes from an emitter and cones as open cones, additive; the smoke is domain-warped fbm noise sampled on the sheet, so wisps show only where the light slices them (which is what a real laser in haze does). No true volumetrics needed. Reuses the black hole's 48-band onsets: each fan to a band, sweep angle and spread eased. Easiest of the four.
2. **Plate cymatics (Chladni figures)**: fully mathematical. Sand gathers on the nodal lines of a plate's standing waves; square plate approximately `cos(n*pi*x)cos(m*pi*y) - cos(m*pi*x)cos(n*pi*y) = 0`, round plate uses Bessel functions times `cos(k*theta)`. One fragment shader, or particles that drift to the nodes. Map pitch to (n, m): higher notes give finer figures (his 8x8 grid of tiles by note is this idea); morph between figures, eased.
3. **Water cymatics** (the glowing mandalas): real ones are Faraday waves on a dish of water photographed under a ring light. A true fluid simulation is heavy; a convincing version is a height field made of a few standing-wave modes (Bessel radial part times k-fold angular part, k and radial count from the dominant frequencies), shaded by its surface normal reflecting a ring light, which produces the bright filigree lines. Shader only; matching the photos will take tuning rounds.
4. **Light through glass** (prisms, cubes, crystals). Physically exact refraction with caustics is not realistic in real time here. Good approximations: draw the scene to a texture and let glass objects sample it bent by their surface normal, with red, green and blue bent by different amounts for the rainbow edge; three.js 0.147 `MeshPhysicalMaterial` has transmission/ior/thickness but no dispersion (added in later versions), so the rainbow split needs a custom shader. Patterns thrown onto walls (his cube-in-a-room reference, which looks computer-generated) would be drawn as projected line geometry, not computed from the glass. Hardest; most rounds.

## 9. Coaster lab: full specification (state on 2026-11-14)

File `coaster-lab.html`, about 300 lines, standalone. Artifact "Coaster lab", slug `c68270d2-057b-4b14-83d6-67b9296d41d3`. The owner rides it and loves it ("vertigo-inducing"); it is the benchmark. When he says so, port it into `index.html` in place of `coastPlan`/`coastStep`/`coastCam`.

### 9.1 Principles the owner has set
- It must feel like a real coaster: speed changes come from the track, never from the music directly.
- Drops must bite. Gravity is deliberately stronger than real (`G=14`).
- Objects only on big musical moments, and all solid 3D. No flat shapes. Nothing cluttered.
- The view must feel close: camera low on the rails, moderate lens.
- No mouse look in the lab.
- Effects live inside closed tunnels and are hidden until you are in them.
- Fireworks are off for now (too close, too frequent). If they return: beside the track, rare.

### 9.2 Audio
`synthDemo()` makes a 95 s demo (quiet, build, full, twice). `analyse()` gives per-frame (60 fps) energy `E`, bass `B`, smoothed intensity `inten`, `beats` (`{t,s}` from bass onsets) and `drops` (largest rise of 4 s mean energy, at least 20 s apart, snapped to the nearest strong beat). When porting, use the main app's `A.beats`, `A.drops`, `A.inten`, `A.bass` instead.

### 9.3 Track generation: `buildRide(A)`
State: position, yaw, pitch, bank, speed `v`, time `t`. One `step(kp, ky, mode)` advances `DS=0.4` m:
- pitch and yaw curvature requests are low-pass filtered over about 4.5 m and 7 m (this is what removes jerk);
- bank eases toward `atan(v²·ky/G)·0.95`, so lateral force goes down through the seat;
- speed: `free` mode uses energy, `v² += 2·(−G·sin(pitch) − (0.012·G + 0.00016·v²))·DS`, floor 2.5 m/s; `chain` eases to the chain speed; `brake` decelerates at 7 m/s² to the chain speed; `boost` accelerates at 9 m/s²;
- `t += DS/v`; normal force `GN` is stored for the readout and camera.
Samples are stored per step: `X Y Z YAW PIT ROL V T GN`.

Elements (all sized from the speed the train has at that point):
- `toPitch(target, Gt)`: curve until the pitch is reached, curvature from `kFor` = `(Gt − cos(pitch))·G/v²`, minimum radius 9 m, maximum 70 m.
- `hill(th)`: pull up at 3.5 g, float over at 0.02 g, pull out at 3.6 g.
- `turn(angle, gLat, side)`: yaw curvature `gLat·G/v²`, radius at least 13 m; a 450-degree version with a slight descent is the helix.
- `loop()`: full circle of pitch with target g `2.9 + 1.8·cos(pitch)`, radius between 7 and 45 m: tight at the slow top, wide at the fast bottom (a teardrop).
- `corkscrew()`: roll through 360 degrees over `clamp(2.3·v, 38, 85)` m, smoothstep eased.
- `boost(vt)`: only if speed falls under 11 m/s.
- `liftAndDrop(td)`: level out, brake to chain speed, climb at 35 degrees (`0.61` rad) for height `H = clamp((time available − 4)·6.5, 26, 92)` m, round the crest at 0.12 g, fall at 73 to 82 degrees, pull out at 4 g where the pull-out arc reaches the base height. **Sync**: the whole lift is rebuilt up to five times, each time correcting chain speed by `Tc/(Tc − error)`, until the moment pitch passes −30 degrees is within 0.03 s of the song's drop.
- `pick()` chooses the filler between lifts from intensity and speed: loop (fast, loud, at most one per 14 s), corkscrew (loud), hill (never two in a row), otherwise a turn or helix, alternating sides.
Order: 8 m of straight, then for each drop fill until 15 s before it and call `liftAndDrop`, then fill to the end.
Demo numbers: 1,426 m, 138 km/h, +4.4 g, −0.6 g, both drops within 0.02 s.

**Angle continuity (bug fixed 2026-11-14):** `loop()` and `corkscrew()` reset pitch and roll by 2π when they finish. Stored raw, that is a jump between two neighbouring samples, and `frameAt` interpolating across it swung the camera through a full turn for one sample (the owner saw the rails flash across the screen). `buildRide` now unwraps `PIT`, `ROL` and `YAW` before storing. Keep this when porting.

`idxAt(R,t)` is a binary search from song time to sample index; `frameAt(R,f,pos,d,u,r)` interpolates the frame (roll applied).

### 9.4 Track model: `buildWorld(R)`
- `sweep(R, offsets, every, radial)` sweeps tubes along the track; each offset is `[right, up, radius]`.
- Two rails at ±0.62 m, radius 0.085, dark.
- Two spines at ±0.2 m, 0.52 m below, radius 0.125, dark.
- Eight neon line tubes: two on each rail, two on each spine. Material `trackMat(colour, emissive, run, neon)`; with `neon` the colour flows along the track by distance and time, brightness follows the beat and bass, and a pulse runs away along the lines with the bass.
- Connector every 2.4 m: one smooth half-ellipse-like curve from under one rail, beneath both spines, up to the other rail, built from 14 short instanced boxes, magenta. No bar above the rails, no straight struts, no pillars.

### 9.5 What you pass
All use `objMat` with per-instance `aI = (song time, hue, seed/phase, mode)`; instances more than 30 s of song away are culled in the vertex shader.
- **Gates** (mode 0): `TorusGeometry` with 3, 4, 6 or 40 segments (triangle, square, hexagon, ring), stretched 4x along the track so they are deep frames. Placed in **series**: 10 down each drop from 0.2 s after it at 0.26 s spacing, and 5 at 0.11 s spacing on each of the strongest accents (the top `dur/7` beats, at least 4 s apart, not near a lift). Size grows slightly down a series.
- **Rotation with inertia**: `spinV` rests at 0.4 rad/s; every beat adds `2.6·strength`; friction returns it at rate 0.8; capped at 7. `uSpA` is the integrated angle; `uSpB` and `uSpC` each trail the one before (rate 3.5). A gate's angle blends A→B→C by its place in the series, so the surge travels down the line. Direction alternates by series.
- **Glow**: gates brighten with beat and bass, flare as you approach, and dim inside 7 m so they never flood the screen.
- **Solids** (mode 1): icosahedron, octahedron, dodecahedron, torus knot, 8 to 25 m from the track, kept clear of every part of the track (`clear`) and never beside a tunnel; they tumble and swell with the bass.

### 9.6 Closed tunnels
- Stretches: every 12 s or more of song, 8 s long (`TUNLEN`), never from 13 s before a drop to 5 s after it. Demo: five.
- **Clearance rule (fix for black patches the owner saw):** a stretch is used only if every point of it is at least 14 m from all non-adjacent track (`tubeClear`). Without this an opaque tunnel wall cut across the rails elsewhere on the ride, or two tunnels intersected. The motes style also turns slowly round the tube (`u + 0.012·time`, cell ids wrapped mod 26 to keep the seam invisible).
- Geometry: a tube of radius 6.5 m centred 0.6 m above the rails, one ring every 1.2 m, 28 segments. **The ring is built from the track frame with the roll removed**, so the wall does not bank with the train: when the train banks or corkscrews, the pattern turns round the rider. `aUV` = (angle 0..1, metres along), `aE` = 0..1 along the tunnel.
- Material `tunMat(style)`: **opaque**, double-sided. Uniform `uIn` eases to 1 while song time is inside the tunnel (from 0.12 s before the mouth) and back to 0 after. Output is `mix(shell, pattern, uIn)`: from outside or before entry it is a near-black tube with faint hoops every 5 m; inside it shows the pattern. Because it is opaque it hides the stars, the far track and the gates beyond it.
- Styles cycle 0 to 3: glowing motes, spiral bands, liquid contours, fine particle dust. All use whole-number repeats round the tube so there is no seam. Brightness follows beat and bass.
- **Update:** the wall is now smoked acrylic, not opaque: `transparent`, `depthWrite:false`, alpha 0.7 where dark rising to 1 where the projected pattern is bright. And **no gates are placed inside a tunnel** (accent series skip tunnel stretches): the owner's rule is either a tunnel or shapes, never both.
- **Update 3: the acrylic transparency was reverted.** Walls are fully opaque again (the owner disliked seeing other tunnels and track through them). Do not make them translucent.
- **Update 2:** the pattern now runs all the time on the inner face of the wall (inner face = `dot(aN, uCam − position) < 0`, with `aN` the outward ring normal), at 60% brightness, easing to 100% via `uIn` as the rider enters. The outer face stays the dark shell. So you see the tunnel already animated through its mouth, and faintly through the acrylic, instead of it switching on.
- The old open particle field (`fieldMat`) is no longer placed; its material is still defined.

**Tunnel glow (owner's last tuning, he called the result perfect):** the music-driven part of the wall brightness was doubled: `lit = pattern·(0.35 + 1.8·uBeat + 0.9·uBass)`, mote halo `0.3 + 3.2·uBeat`, dust flash `3·uBeat`. `uBeat` is the strength of the latest beat times `exp(−7·age)`, so each flash starts decaying at once. He declined rebuilding the textures from particles.

### 9.6b Fireworks (re-enabled 2026-11-14, new rules)
`FIREWORKS=true`. Chrysanthemum bursts beside the track, never on it: centre is (after the owner asked for them closer) 4 to 9 m to one side and 7 to 11 m above where the train will be 1.3 s after the beat, exploding on the beat, so the rider passes it and leaves it behind while it decays (life 4.6 s). At least eight bars between events (beat period = median beat interval; gap = 32 beats). Sides alternate. Every third event is three bursts on three consecutive beats on alternating sides. None while in a tunnel. Demo: about five events in 95 s.

**Connector colour:** connectors use `trackMat(..., hue=1)` and drift together slowly through the palette. In the main app, tie this to the theme colours (`uA`/`uB`) instead.

### 9.6c Added 2026-11-14 (unreviewed by the owner at the time of writing)
- **Speed streaks** (`streaks`): 420 line segments fixed in a 40 m repeating lattice round the camera; the second vertex of each is pushed along the velocity by up to 5.5 m; they fade in between 16 and 38 m/s.
- **Swarm is switched off** (`m.visible=false` where it is created): the owner said it was not working. The streaks, sea and soft tunnel mouths he approved ("madness").
- **Swarm** (`swarm`): 2,600 points in a flock whose centre (`uSwC`, eased) sits 1 s ahead on the track and weaves ±9 m sideways and 0 to 7.5 m up; each point follows its own sine paths in the track frame; the flock contracts 45% on each beat; it fades out in tunnels and for part of the time (`uSwOn`).
- **Sea** (`sea`): a 5 km plane 8 m below the lowest track point (so no tunnel dips into it), following the camera in x and z. Shader: dark swell, glittering plankton cells, a wake glow that grows as the camera gets lower, and up to six rings (`uRip`: x, z, song time) dropped under the train on strong beats and spreading at 26 m/s.
- **Tunnel mouths**: wall material is `transparent` again only so alpha can fade over the first and last 11% of the length; the body stays alpha 1 (opaque). Do not lower the body alpha.

### 9.6d Changes of 2026-11-14 (afternoon)
- **Sea rings removed** (owner disliked the blurred green circles). The sea keeps its glitter and a faint wake; the `uRip` loop is still computed but no longer adds light.
- **More gates, closer together, five shapes**: triangle, square, pentagon, hexagon, ring (torus segments 3, 4, 5, 6, 40). 18 per drop at 0.17 s spacing; a series of 9 at 0.1 s spacing on any beat stronger than 0.3, at least 2.6 s apart, outside 6.5 s before to 3.6 s after a drop, still never in or near a tunnel or a lift.
- **Lens**: field of view is now `56 + 10·min(1, v/50)`. **Bug found**: since the "longer lens" change, a `//` comment had cut off the statement that applies the field of view, so the camera had been stuck at its initial 72 degrees. Fixed (comment is now `/* */`). This is the same trap as in section 3.

### 9.7 Rider camera (in `frame`)
- Position: 0.6 m above the track centre, moved down by `0.04·(g − 1)` (clamped), plus a rattle of amplitude `0.022·(v/40)²`.
- Direction: 62% the current track direction, 38% the direction `clamp(0.35·v, 3, 14)` m ahead, tilted slightly down; up vector is the track's up. The quaternion is slerped toward this at rate 9, which is the head lag.
- Field of view `70 + 16·min(1, v/50)` degrees, eased. Do not go wider: the owner sees wide lenses as "far".
- Bloom strength 0.62, radius 0.5, threshold 0.3.

### 9.8 Readout and controls
Top left: speed, force, height, "chain lift", countdown to the next drop. Bottom: play/pause, seek, time, upload. Space toggles play. Test hooks: `window.__lab = {report, objects, ride, seek, play, pause}`; `ride.fx.tunnels` lists tunnel start times.

### 9.9 Ideas the owner has raised but not approved or built
Motion blur and speed streaks; chain and wind sound; fireworks placed beside the track; tunnels with more wall styles (the Wormhole patterns); deliberately putting corkscrews inside tunnels to show off the turning walls.


### 8z9. Laser field lab: straight edges removed
User saw straight lines cutting across the lasers. Cause: each fan sheet and the cone ended abruptly at their far end (uv.y=1) and sides. Fix in `laser-lab.html`: fan `edge=smoothstep(1.,.5,abs(vU))`, and both fan and cone `fade` multiplied by `smoothstep(1.,.45,vV)`. Checked in one headless still (front view, mix scene); not checked while dragging the camera.


### 8z10. Laser field lab: smoke no longer pulses
User rule: smoke must flow freely and organically; music may drive only colour and brightness. The cone's opening angle was driven by bass and beat, which dragged its wall through the noise field and made the smoke itself jump. Now the angle only drifts slowly on time (`ha=.26+.1*sin(uTime*.21)+.04*sin(uTime*.13+1.7)`); `vI` still follows bass/beat. Smoke clock `uTime` was already steady. Not tested headlessly (motion cannot be judged from stills).


### 8z11. Laser field lab: sphere source toggle
User asked for a black-hole-like version inside the laser lab, behind a toggle. Button `#srcB` (key B) switches `sphT`; `U.uSph` eases 0→1. In sphere mode a black ball (`ball`, radius 15, writes depth) grows in place of the projector, each fan starts at its own spot on the surface (`p=uE+c*(RS*uSph)+d*uv.y*190.`), fans get a hot spot where they leave the surface, the cone starts at the surface, the lamp point shrinks away. Fans, cone and lamp now use `depthTest:true` so the ball hides what is behind it. Checked in headless stills (mix and fans scenes, front view); motion and other angles not checked.


### 8z12. Laser lab sphere: beam origins fixed
First sphere version started a whole fan from one surface point (`uE+c*RS`), so its outer beams ran sideways through and across the ball: wedge-shaped cut-outs, ball no longer looked round. Now each beam starts on the surface along its own direction (`p=uE+d*(RS*uSph+uv.y*190.)`), i.e. strictly radial. Checked in headless stills from front and side.


### 8z13. Laser lab sphere: slow auto-rotation
`U.uSpin` accumulates `dt*.09*uSph` (about 70 s a turn) and is added to every fan's yaw, so the whole set of beams turns with the ball. The ball is plain black, so the turn is only visible through the beams. Not tested (motion).


### 8z14. Plasma globe lab (new, phase 2 extra idea from the user)
File `plasma-lab.html` (built from the laser lab's audio scaffold; same 48-band `analyse`, same transport and `window.__lab`). A glass ball (`R=30`) with a core point; `NT=22` main filaments, each with 2 forks and 5 hairs (176 instanced ribbons, `SEG=72`, billboarded in the vertex shader, function `at(u)` gives the path). Mains: `dir*R*s` plus two-axis value-noise wriggle with an envelope that is zero at core and glass. Forks/hairs share the parent's path from `s0` and bend away, forced onto the glass at their end. `tipDir()` in JS mirrors the shader so `uTip[22]` puts a glow on the glass under each main. Music drives brightness, thickness, colour only (`uLive` eases between idle glow and music); wriggle and `uSpin` run on a steady clock (user rule: organic motion never pulses). Palettes aurora/green/neon/violet/ice/white (key C). Checked: one headless still at 0:48. Known: an occasional fork shows as a straight line; hairs look dotted at small size. Not checked: motion, idle state, other palettes.


### 8z15. Labs parked; snapshot simplified (user decision)
- Laser field lab and Plasma globe lab are parked (not merged). Bloom lab was parked earlier.
- Wallpaper studio is parked: `#btnSnap` (in the More menu, now labelled "Take snapshot") and key P call `snapshot()` again. The studio code (`ST`, `stDraw`, `openStudio`, `window.__st`) is still in `index.html` but nothing opens it.
- `snapshot()` saves the screen exactly as it is and signs it bottom left: SOUND (solid) / SCAPE (outline) and four figures (no song name, by user request): TEMPO, LENGTH, MOMENT, DROPS. No mode, no colour name. A soft dark gradient sits behind it (light on the paper theme). Uses `stText` from the studio code, so do not delete that helper.
- Checked: one headless snapshot in City (fallback fonts). Not checked: phone-shaped screens, paper theme, real fonts. Not deployed.


### 8z16. Deployed
Commit 0fb119f deployed to production (soundscape.zone, www) on 15 Nov 2026, deployment dpl_BjxKDZ7zqA94eTPipUxbY7M8xphU. Live site now includes everything up to the simplified snapshot. The live page itself was not opened to verify (the workspace cannot reach it).

### 8z17. Build pipeline (minify + light obfuscation) and deploy change
The live site is now served from `dist/`, not the repo root. **Readable source is unchanged: keep editing `index.html` (and labs) at the repo root exactly as before.** Before each deploy, rebuild `dist/index.html`.

- Source of truth: `index.html` (readable) at repo root. The headless test harness still builds `test.html` from `index.html`. Labs stay readable at root and are **no longer deployed** (so coaster-lab.html etc. are not reachable on soundscape.zone anymore).
- Build: `cd build && node build.mjs`. It isolates the single inline app IIFE (lines ~707–3960, `(() => { 'use strict'; … })();`), runs javascript-obfuscator (LIGHT: stringArray off, no controlFlowFlattening/deadCode/selfDefending — those would kill the 60fps loop), then terser last (compress+mangle) so the result is smaller than source, then html-minifier-terser on the whole doc (minifyJS:false). Output: `dist/index.html` (~306 KB vs 373 KB source). CDN three.js tags, HTML and CSS are left intact aside from whitespace/CSS minify.
- Obfuscator/terser only touch names inside the IIFE. DOM ids, localStorage keys, uniform names and GLSL (all strings) are untouched, and `window.*` hooks stay (renameProperties/renameGlobals off), so behaviour is identical. Verified: obfuscated dist rendered headlessly (City scene full UI, no JS errors).
- Tools live in `build/` (package.json + node_modules; node_modules gitignored). Restore with `cd build && npm install`.
- Routing: `vercel.json` sets `{"outputDirectory":"dist"}`. Revert by deleting vercel.json (serves root again).
- **Deploy checklist:** 1) edit `index.html`; 2) `cd build && node build.mjs`; 3) copy readable `index.html` into the repo (it already is the repo file); 4) `git add -A && commit && push`; 5) Vercel deploy from main. If you forget the rebuild, dist is stale and the site won't show your change.

### 8z18. URL mode slugs + "arrive at a mode" popup
`vercel.json` now has a catch-all rewrite (`/(.*) -> /index.html`) on top of `outputDirectory:dist`, so any path serves the app (labs no longer 404 — they serve the app too; acceptable). In `index.html` (end of IIFE):
- `SLUG2W`/`W2SLUG`/`SLUGLABEL` map friendly slugs <-> world keys: city, terrain, wormhole(worm), tunnel(tun), coaster(coast), blackhole(hole), loom.
- `readMode()` reads the world from, in order: last path segment, `#hash`, `?m=`. `syncURL(w)` writes it back with `history.replaceState` — PATH form on soundscape.zone / *.vercel.app (`urlIsPath`), HASH form elsewhere (so it's safe inside the claude.ai artifact iframe).
- `setWorld` calls `syncURL(w)` at the end, and `startRide` calls it too, so the address bar always holds a shareable link to the current mode.
- On load, if a slug is present: `setWorld(slug)` pre-selects it; if no song yet (`!buffer`), a modal `#modePrompt` ("You arrived at <Mode>") appears with Upload a song / Play a demo track / close. Built entirely in JS at the end of the IIFE (element + injected <style>). Upload -> `pick()`; demo -> `loadDemo(true)`; both ride into the pre-selected world.
- Verified headless (`test/slug.py`, `?m=coaster`): world=coast on load, popup shows "Coaster", demo rides into coaster, hash becomes #coaster, no console errors.
Live links to try: soundscape.zone/coaster, /blackhole, /city, /terrain, /wormhole, /tunnel, /loom.

### 8z19. PENDING (user, for next session) — coaster drop feel
Two items the user raised 16 Nov, to do next time (NOT yet started):
1. **Drop fires too early.** The train's big fall now lands noticeably BEFORE the song's actual drop. The user says the earlier version was perfect "except for a few of them". Suspect the "crest earlier so the fall syncs with the drop" tuning (this session) over-corrected, or drop-detection/lead-time drifted. Action: find where the coaster schedules the drop/crest relative to `A.drops` (COASTER closure, `coastStep`, `liftAndDrop`), compare the lead offset against the earlier-good version in git history, and pull the crest back so the fall bottoms out ON the drop, not before. Keep the per-drop ones that were already good.
2. **Stronger drop.** Increase gravity and speed specifically at the drop (the fall should accelerate harder and reach higher speed at each detected drop), without making the whole ride faster.
Both live in the coaster module of index.html (and coaster-lab.html for testing). Test in coaster-lab first.

### 8z20. State on 20 Nov 2026, for a fresh session
- **Uncommitted work is now committed, but NOT deployed and NOT yet approved by the user.** `index.html` (readable source) contains two changes the user has not confirmed: (a) coaster v2 times the LIP of the lift on the drop (`liftAndDrop`: the extra `toPitch(-steep*.8,'fall')` was removed from the solve loop, so `err=t-td` is measured at the tip-over, like v1). The user's complaint was "the train drop is way before the actual song drop". (b) mode popup button labels centred. `dist/index.html` was NOT rebuilt, so the live site is unchanged. Ask the user whether the drop sync is right before running `cd build && node build.mjs` and deploying.
- Still pending from 8z19: stronger gravity and speed at the drop (raise `GF`, currently `G*1.4`, in `buildRide`). Do it only after the timing is confirmed.
- **Next feature: Liquid burst lab.** Full spec in `specs/liquid-burst/SPEC.md`. Reference frames are with the user, not in the repo (public repo, third-party footage; `specs/**/ref/` is git-ignored).
- The headless test scripts now live in the repo at `tools/test/` (`run.py` main app, `lab.py` labs, `slug.py` mode links). They were written for a workspace laid out as `/home/claude/mc` (working copy + `node_modules/three@0.147.0` + `test/`); adjust the paths at the top if the layout differs.
- Soundscape artifact (test build) last version: 1794908981-cc50, which matches this commit's `index.html`.

### 8z21. Liquid lab, milestone 1: liquid only (2026-11-20)
New file `liquid-lab.html` (spec: `specs/liquid-burst/SPEC.md`). Not in the main app, not deployed. Only `three.min.js` is loaded so far (no composer yet).
- **Sim:** our own stable-fluids passes on half-float targets, fixed step `DT=1/90`, at most 4 steps a frame. Order per step: curl, forces (vorticity, fingering, edge curl noise, ambient drift, drag), divergence minus source, 26 Jacobi sweeps (pressure is warm-started, zero outside the picture so liquid can leave), subtract gradient, measure the real divergence, advect dye, advect velocity.
- **Why a burst spreads:** the dye's alpha is pigment thickness. Anything thicker than `HREF` (0.7) is a divergence source `KAP*(thickness-HREF)` times a low-frequency "mobility" noise (the lean). A bead is just a small tall pile (`burst()`: radius 0.045, thickness 18), so it floods fast and slows as it thins, with no time envelope anywhere. The dye is thinned by the measured divergence, so pigment is conserved (checked with `__lab.probe()`).
- **Paint, not light:** dye rgb is absorption times amount (`-log(colour)`), shown as `exp(-rgb/a)` over the base colour by coverage `1-exp(-2.6a)`. Mixed pigments give a weighted geometric mean (magenta and yellow make red), never white.
- **Ragged edge:** three things, all proportional to local speed so they stop when the liquid stops: angular lanes round each of the last 6 bursts that speed up or hold back the outward flow at an edge (`FING`), fine uneven carry distance in the dye advection (`TEAR`), and speed-dependent mixing with what is underneath (`MIX`, the stain).
- **Controls:** click bursts a bead (pigments cycle), drag pans, scroll zooms (1 to 7, eased at 2.67/s), Colours button or C (orchid, eclipse, ember, lagoon, citrus), Clear or X, Quality 1 to 5 (keeps the picture). `?q=1..5` and `?hold` in the address are for tests. One bead bursts by itself 0.9 s after load.
- **Test:** `tools/test/liquid.py`. `window.__lab` = `{burst(x,y,strength,pigment), steps(n), run(), probe(), reset, setPal, view, info, M}`.
- Checked in headless stills only (quality 2 and 3): flood with a fingered edge, a second burst pushing and staining the first, quality change, palette change, zoom, clear, no console errors. **Not checked:** motion, frame rate on a real GPU, phones, portrait screens, resizing the window after load (the domain keeps its first shape).
- Known: the emboss on a fresh edge is strong and can read as a sticker; the tail of a burst creeps for about 3 s (raise `KAP` to shorten); background pools are plain soft blobs.
- Artifact "Liquid lab", slug `d355e88f-13fb-4d4f-9a7a-875e83ebc825`, first version 1795184569-df14. **Not committed:** the session that built this had no push access; `liquid-lab.html`, `tools/test/liquid.py` and this section exist only as files handed to the owner until someone commits them.
- **Owner, firm (20 Nov): no bevel and no paper texture, "looks too cheap".** The relief shading and highlight in the display pass are removed (flat colour only), the fine tear noise now acts only above a speed of 0.02 to 0.1 so slow drift cannot print it into the pools, and the noise in the splat's thickness is gone. Do not bring back emboss or any static grain on the liquid; body has to come from colour, grains and lens.
- **Second correction the same evening:** he zoomed in and the tear noise was still printing diagonal scratches into moving colour. `TEAR` and its noise are removed from the dye advection altogether; the list above of what makes the edge ragged is now two things (`FING` lanes and `MIX`). **Rule: no noise of any kind sampled in the dye or display passes.** Texture may only come from the velocity field.
- **Auto drops** (button or A, on by default): `autoDrop()` on the simulation clock every 1.3 to 2.6 s, alternating centre (gaussian scatter, so they pile up and blend) and the two sides (7 to 22% in from an edge). Strength 0.6 to 1.1. Fade is `FADE_AUTO` (0.028/s) while on. Replaces the single bead on load.
- **Lit from underneath** (owner: "kickass illumination behind the colours, not spots but bright under the colour"): the display pass is now a light table. `lit(uv)`: light = the palette's base colour normalised to full brightness, 22% towards white, times 1.2; pigment filters it as `exp(-absorption*1.75*(1-exp(-1.3*amount)))`, so thin pigment glows and thick is deep. A 12-tap halo of the same function (radius 3% of the view height, `uGlow`) spreads the light. Even light, no hot spots; the hue-keeping divide stays, so it cannot go white. The old opaque `mix(base,pigment,coverage)` is gone.
- **Colour sets change by themselves** by default every 16 s of simulation time (`PAL_EVERY`, button "Change: auto" or V; picking a set by hand restarts the wait). The light colour eases over about 3 s. This is my reading of "by default change the colours"; confirm with the owner.
- **Stirring:** dragging moves the liquid like a finger (`M.stir`: along the stroke the velocity is pulled 85% of the way to the finger's speed, capped at 1.6 units/s, over a 0.032 radius; every touch pointer stirs). Panning moved to Shift-drag or right/middle drag; there is no pan or pinch on touch screens now. `__lab.stroke(x0,y0,x1,y1,n)` for tests.
- **Owner approved the liquid, light and stirring in motion on 21 Nov ("mad shit, kickass").**
- **Shapes (21 Nov, owner's request, outside the original spec):** a *mask* the colour lives inside, and *objects* it collides with. Both are drawn on one 2D canvas (`buildMask()`, 720 px high, red = solid) used as `uSolid` by every pass through the `SOL` chunk (`sol(uv)`).
  - Walls in the sim: divergence mirrors the velocity at a wall, pressure takes a wall's pressure as the cell's own (`PR`), velocity and dye are zeroed inside walls, splats are cut by the wall.
  - **Closed shapes:** with a mask on, `uClosed=1`, the picture edges are walls and nothing can leave. A bead's push then has no solution unless the sources sum to zero, so the new `M.src` pass writes the source into a mipmapped target and `M.div` subtracts its mean (smallest mip, `texture2D(uSrc,vec2(.5),99.)`, divided by the liquid fraction in g). Each Jacobi sweep is scaled by 0.9995 so the mean pressure cannot drift. For masks made of separate pieces (letters) the mean is over all pieces, which is not exact per piece; it showed no fault in stills.
  - Closed shapes also get a little viscosity and wall grip (7% lean towards the neighbours in `M.force`). Without it the narrow strokes of a letter picked up a cell-sized ripple that printed a grid into the colour, which breaks the no-texture rule.
  - Display: walls are one flat dark tone (`uBase*.12`), applied after the halo so the edge is clean. Fade while auto drops are on is `FADE_AUTO/fluidFrac`, capped at 0.12/s, because a small shape fills up sooner.
  - UI: Mask (none, circle, heart, star, hexagon, blob, text, image) and Object (none, circle, star, heart, triangle, circle + star, text, image). Text comes from one shared box (14 characters, upper case). An image uses its transparency if it has any, else its dark parts (light parts if its corners are dark). Changing a shape restarts the liquid. Beads (auto or click) only drop where `roomAt()` finds liquid. Objects are fixed in place, centre only (the pair sits left and right of centre).
  - Checked in stills at quality 1: star in open liquid, heart with a circle inside (8 s, stable), text mask "FLOW", circle + star. **Not checked:** image upload (code path never run), motion, default quality on a real GPU.
- **Black screen on the owner's machine after the shapes change (21 Nov), never reproduced in software GL.** Two things in that change could behave differently on a real GPU, and both are gone: (1) the source mean came from a mipmapped half-float render target sampled with a large LOD bias, and it was sampled even with no shapes (a bad value times zero is still bad); it is now two plain passes (`M.red1` to 64x64, `M.red2` to 1x1) run only for closed shapes. (2) every pass read the wall canvas texture even with no shapes; `uWalls=0` now skips it entirely, so the no-shape page does the same maths as the approved version. Also added: guards that zero a not-a-number velocity or dye value, and a self-check every 120 frames (`probe()` readback) that prints `FAULT: ...` in the top-left text if there is no pigment on the GPU or the walls the GPU sees differ from the walls drawn. **The cause is unconfirmed until the owner reports back.** The earlier bullet about the mipmap mean is superseded by this one.
- **Black screen, continued:** the owner still saw black after the hardening. Opened the artifact in his own Chrome (real GPU, 120 fps): colour on load and with the heart mask, no fault line. So the page is not broken on his GPU in Chrome; where and after which step he sees black is still unknown (another viewer or device, or an uploaded image that left no room for liquid). Added on that guess: an image that is a thin outline (under 10% of its box) is flood-filled from the border so its interior becomes the shape, and a mask leaving under 3% liquid puts a plain notice in the bottom-right text. Image shapes are now tested (`__lab.setImg(url,'mask'|'obj')`): outline triangle as mask, filled disc as object.
- **Owner, 21 Nov 11:26: works in a Chrome tab, black "as an in-page artifact"** (the artifact shown inside the chat). Not reproduced, not fixed; no way to test that viewer from a session. Ask him what the bottom-right text says there (the float-texture notice would point at the cause).
- **Ghost shapes under a wall** (his screenshot of the star): each of the 12 halo samples that landed on a wall printed a faint copy of the wall's edge. Halo samples on a wall now count as the centre colour. The wall is drawn a hair larger than the simulated wall (`smoothstep(.3,.5)`), and wall pixels next to liquid copy the liquid's dye (8 taps at 2 dye texels in `M.advD`), which removed a pale seam where dye was blended with the empty wall. Dye inside walls is no longer forced to zero; splats still skip walls.
- **"The collision of colours adds motion that is not fluid":** my reading, unconfirmed: the fingering lanes reached too far and lasted too long, so they tugged at other colours near an old burst. Now `exp(-r*r/.07)` (was .3) and a 0.9 s life (was 2.5 s); `CNOISE` .25 to .08. Also new in `M.grad`: next to a wall the velocity component pointing into the wall is removed (normal from the wall picture's gradient), so liquid slides along a wall.
- **Jagged wall edges (owner's zoomed screenshot, 21 Nov):** two causes. (1) The wall picture had a hard edge, which the GPU samples as steps. `buildMask()` now draws hard on `binCv` (1440 px high, 960 on phones) and softens into `maskCv` with 36 faint copies over about 12 px; the display cuts the slope at 0.42 with `fwidth` (`wall()`), so the edge is one antialiased line at any zoom. Corners come out slightly rounded. Sim threshold is 0.49. (2) Flow is on a coarser grid than dye, and the strip between the two grids kept stale colour. In `M.advD`, any dye pixel where the wall picture is over 0.3 now takes the dye 1.6 to 3.3 flow cells out along the wall normal. This replaced the 8-tap skin from the previous bullet.
- **SVG masks:** the "image / SVG…" choice takes an SVG file; filled areas are where the liquid flows (transparency rule), separate pieces allowed. Shapes from images are rasterised at 1024 px; an SVG that reports no size is treated as 512 square. Tested with a viewBox-only SVG of two pieces.
- Next for the liquid lab: owner's verdict on the latest fixes, then milestone 2 (grains).

### 8z22. Ink lab: thick ink in water, real 3D (2026-11-21)
New file `ink-lab.html`, its own artifact. Owner showed a photo of thick ink billowing in water and asked for that depth ("forget colour gradients, focus on the depth"). A 2D attempt inside the liquid lab (gravity plus height-field lighting) read as glossy ribbons, not volume; the owner said the same before seeing it ("this needs real 3D treatment"), so it was dropped and never published. The reference photo is inspiration only, not committed.
- **Storage:** a 3D grid is a 2D half-float texture of z-slices side by side (an atlas), so plain three 0.147 works. `GRID` chunk: `cellOf` (fragment to cell), `cell` (exact fetch, clamped), `tri` (smooth lookup, two taps), `atl`. Flow grid `uVN`, ink grid `uDN` = twice as many cells each way. `QUAL` = flow cells [x,y,z]: 24x36x24 (tests only, `?q=0`), 40x60x40, 48x72x48, 64x96x64 (default), 80x120x80. Box is 1 x 1.5 x 1 units.
- **Sim per step (`DT=1/60`, at most 2 a frame):** curl; then one pass that advects velocity, adds buoyancy (`GRAV` times ink amount, downward), vorticity confinement (`VORT`), the pours' pushes, and drag; divergence; 18 Jacobi sweeps (pressure zero outside, so ink leaves through any side); gradient; ink advection with the pours' dollops and a slow fade. No noise anywhere.
- **Pours:** up to 4 at once; each step one dollop per pour with random size, thickness and sideways velocity. The uneven thickness is the raw material the flow folds into structure. Auto pours every 4.5 to 7.5 s from near the top; a click pours where the ray meets the upright plane through the box centre facing the camera.
- **Light:** `M.shade` (flow-grid size) stores per cell how much key light survives 14 steps towards the light and how much top light survives 7 steps up. `M.view` walks each pixel's ray: big steps in clear water, back up and small steps in ink; ink under 0.045 is skipped and opacity uses `a*smoothstep(.045,.2,a)` so ink is a body with an edge, not a haze. Surface direction from 3 extra lookups. Shade goes deeper and richer, never grey.
- **Controls:** drag turns the view (eased 2.67/s), scroll zooms, click pours, Auto pours (A), Next ink (C), Clear (X), Quality 1 to 4 (restarts). `?hold` pauses and draws only on `__lab.draw()`.
- **Test:** scratch harness `ti.py` (same idea as `tools/test/liquid.py`; copy saved as `tools/test/ink.py`). Software GL is very slow here: a still at 48x72x48 takes 2 to 4 minutes.
- Checked in stills at 24x36x24 and 48x72x48 only: it runs, ink sinks and forms lit lumps with shadowed folds. **Not checked:** the default 64x96x64 grid, frame rate on a real GPU, motion, phones. Tuning (`GRAV`, `DRAG`, `VORT`, dollop sizes) was set from three stills and is a first guess.
- Artifact "Ink lab", slug `e13a1777-4ef6-4c25-ad57-c2fc66d5aba9`, first version 1795255317-7ebb. Not committed (no push access in the session that built it).
- Known: at the grids tested the forms are lumpy but coarse next to the reference; trailing ink stretches into thin vertical strands; no stirring, no shapes, no sound.

### 8z23. Paint lab: thick paints that stay separate, layered inside (2026-11-24)
New file `paint-lab.html`, its own artifact ("Paint lab", slug `d0bdb60b-09b7-4099-a91d-37ad2858b4de`, first version 1795516266-1bae). A variant of `liquid-lab.html` (made by patching a copy, so walls, masks, stirring, auto drops, quality and the test hook are the same). Owner's brief, with two reference images of acrylic pours (inspiration only, not committed): "thick distinct paint colours", colours must not merge, and inside each colour "their own layers of shades taking the shape of whatever fluid block they occupy, appearing as lines". Depth and shine explicitly deferred. He asked for a density slider.
- **What the flow carries (three dye-size textures, all moved by the same `M.advD`, `uThin` picks which channels thin and fade):**
  - `wa`, `wb`: which paint, one channel per paint (0-3, 4-7), values 0 or 1. Never thinned or faded. A pour *replaces* them inside its footprint.
  - `dye` (name kept so the flow passes still read thickness from `.a`): `.r` = layer number, `.a` = thickness. Full 32-bit float where the GPU allows (`F32`); with half floats the layer edges came out as stair-steps.
- **Never blending:** `M.paint` picks the strongest paint per pixel (`TOP` macro); the runner-up only antialiases the one-pixel border. `MIX`, `FING` and `CNOISE` are 0 here: no staining, no spiky edges, thick rounded lobes only.
- **Lines:** every pour sets the layer number to rings counted out from its centre, continuing from the number already under its centre (otherwise the rim packed dozens of layers into a moire fringe). Display: `t = layer * uLines`, slightly warped so widths vary, `floor(t)` is the band; `band(i,b)` hashes paint and band to a shade (38% plain, 32% tint to white, 24% deeper, 6% streak of a neighbouring paint). Band edges are antialiased with `fwidth`. Lines are therefore boundaries between layers that the flow moved, not a texture; they bunch where paint was sheared and open into flat colour where it rested.
- **Controls added:** Density (thicker paint: lower `uKap`, higher drag), Lines (`uLines` 0.3 to 3), Flow (slow wide currents from the ambient curl force, scaled by drag so it sets a speed; this is what draws layers into long lines). Colour sets (pour, candy, tropic, ink; 6 paints each) recolour what is already on the surface because paints are numbered, not coloured. "Change" is off by default.
- Start state: one paint everywhere, then 18 broad pools.
- Checked in two stills at quality 2 (2.7 s and 8 s): separate paints with smooth hard borders, layer bands following the shapes, no console errors. **Not checked:** motion, real GPU, the half-float fallback, masks and objects in this variant, how fine lines hold up over minutes (the layer number slowly smooths as it is carried).
- Next: owner's verdict; then depth, thickness, shine and reflection on top, which he wants once the flat look is right.
- **Wet finish (28 Nov), first pass.** Owner approved the flat look emphatically (24 Nov) and asked for realism: "real paint which has real density and shine". Agreed order: realism in the Paint lab first, then a new artifact with a levitating glowing globe carrying this paint (not started).
  - Button "Finish: wet / flat" (F), wet by default; the flat look is unchanged underneath (`uWet`).
  - Height, rebuilt every frame from simulation state only: `M.blur` (9 taps, 2 texels apart, both directions, half dye size) blurs each which-paint channel; a paint's own blurred value is 1 deep inside and 0.5 on a border, which `M.hgt` turns into a rounded pool with a crease at every border (`dome`). Thickness raises piles; each layer band gets a small height offset, faded where lines are finer than about 2 texels.
  - Shading in `M.paint`: normal from the height (`uBump` .011); body light plus darker creases; gloss = a procedural studio seen in the surface (two soft-edged boxes and a faint top sheen, `box()`), with a view vector that varies across the screen so flat areas pick up a broad soft patch. `uGloss` .5.
  - This is the third depth attempt in the project (the bevel on the liquid lab was rejected as cheap, the 2D ink relief read as ribbons). The differences here: the height is smooth and wide, and highlights are large soft shapes, not points.
  - Checked in two stills (full view and 2.6x zoom): rounded pools, crescent highlights on edges, dark creases; reads as wet enamel. A fresh bead shows two dark wedge marks beside it. **Not checked:** motion, cost of the extra five passes on a real GPU, flat/wet toggle by hand, masks in wet mode.
  - Owner reported the wet version "blank". Opened in his Chrome tab: it runs, full colour, wet finish, 120 fps, no console errors. So blank is again the in-chat artifact panel (same unresolved report as the liquid lab, 21 Nov). Untested guess at the cause: the panel's frame starts at 0 x 0, so the domain aspect becomes not-a-number and every texture gets a bad size. `paint-lab.html` now wraps the whole script in `main()` and a `boot()` loop calls it only once `innerWidth` and `innerHeight` exceed 8. **Unconfirmed**; if it fixes the panel, do the same in `liquid-lab.html` and `ink-lab.html`.
  - Owner on the wet finish in the Chrome tab (28 Nov): "ok nice looks good", and asked for controls. Added four sliders, shown only while Finish is wet (`WETSET`): Thickness (`uBump` .001 to .024, default .011), Shine (`uGloss` 0 to 1, default .5), Roundness (blur tap spacing `roundV` 1 to 4 half-size texels, default 2), Creases (`uCrease` 0 to .8, default .38). Checked in stills at default, near maximum, and flat.
  - Auto drops are off by default in the paint lab (owner, 28 Nov). The start state is the 18 pools drifting under Flow; clicks pour.
  - Owner on the sliders and wet look (28 Nov): "brilliant". **Queued by him for after the globe:** (1) a mode that starts from a blank canvas of water, where he picks a colour, drops it, sets its density and drags through it; (2) spot illumination from underneath the colour, to go with the globe; (3) golden particles that belong to certain colours (he will send references).

### 8z24. Paint globe: the paint on a levitating, glowing globe (2026-11-28)
New file `paint-globe.html`, its own artifact ("Paint globe", slug `563790b7-e12c-4dd7-b8bb-9960aae5a908`, first version 1795857976-8d42). Made by patching a copy of `paint-lab.html`. Owner: "a levitating illuminating globe on which this texture is appearing", in a dark room, that he can rotate around.
- **Paint wraps sideways.** `DA=2` fixed (2:1, once round and pole to pole). All sim targets use `RepeatWrapping` in x; `sol()` is only the top and bottom edges (the poles); pressure has no outside in x; `uClosed=1` always, so the source mean is subtracted (nothing can leave). Splat and stir measure the short way round the join and stretch their footprint by `uXs = cos(latitude)` (floor 0.3) so it stays round on the globe. The ambient flow (`psi`) and the mobility noise are read off a circle so they join up. No masks or objects (selects hidden).
- **Each frame:** blur and height passes as in the paint lab, then `M.paint` into `paintRT` (dye size, RGBA8, mipmaps, repeat in x) with gloss and vignette off, then the 3D scene.
- **Scene (`scene3`, `cam3`, 34 degrees):** `globe` (unit sphere, 160x110) emits the paint; its shader tilts the sphere normal by the paint height (east and north slopes, east divided by `sin(v*pi)`) and mirrors two soft room lights (`uL1`, `uL2`), so the shine is real 3D and slides as the camera moves; slight dimming at the limb and a glowing rim. `halo`: camera-facing additive quad in the paint's average colour (smallest mip). It is NOT in three's transparent group, on purpose: transparent objects draw last, which put it over the globe and washed everything to white. `floor` at y=-1.75: each point takes the colour of the paint facing it (mip bias 6) times cosine over distance squared; it reads the texture with two u coordinates and keeps the smooth one, to hide the join. Draw order: floor (-2), halo (-1), globe.
- **Motion:** slow spin (0.05 rad/s, eased, button or S) and a small rise and fall (5% of the radius).
- **Controls:** drag turns the view (yaw free, pitch -0.28 to 1.15, eased 2.67/s), scroll zooms (2.4 to 9), click on the globe pours there (raycast to uv), Shift-drag or right-drag on the globe stirs. No stirring on touch screens. Wet sliders carry over: Shine sets the globe's gloss (`glossV`), Thickness its bump. Auto drops off by default.
- Checked in stills at quality 2: front view, a high view, halo over floor. **Not checked:** motion, real GPU frame rate (2:1 dye is twice the pixels of the flat lab), pouring and stirring by hand, the wrap-round join under stirring.
- Known: near the poles the paint is squeezed into converging streaks (worst seen from above); a faint horizon line where the floor fades.
- Queued with this artifact: spot illumination from underneath the colour (owner's idea 2).
- Owner on the first globe (28 Nov): "very good start; the room needs to be even more darker and illumination needs to be sharper". Now: page and clear colour pure black; the floor has no light of its own and its pool uses cosine cubed, mip bias 4.3, a saturation lift and a 7-unit cut-off (no horizon line any more); halo falls off as `exp(-5.5 d)` so it is a tight edge of light; globe dims less at the limb and has a thinner, brighter rim. Checked in one still.
- Owner asked how to interact with the colours "like paint lab". The globe now follows the paint lab wherever the pointer is on the globe: click pours, plain drag stirs (works for one finger on touch screens too). A drag that starts off the globe turns the view; Shift-drag, middle-drag or right-drag turns it from anywhere. Spin pauses (fast ease) while a finger is in the paint, otherwise a still finger would stir as the globe turned under it. Cursor is a crosshair over the globe and a hand beside it. `__lab.stirTest(u0,v0,u1,v1,n)` for tests.
- **Speed slider** (owner: "it will maintain flow value but speed will change"), in both `paint-globe.html` and `paint-lab.html`: scales simulation time (`acc+=dt*speedV`), 0 = stopped, middle = 1x, top = 3x; up to 6 steps a frame. Flow, Density and the rest are untouched, so the pattern is the same and only its pace changes. The globe's spin and float are not affected.
- **See-through and inside view (28 Nov, owner asked whether both were possible).** The globe is now two meshes on one geometry and one shader (`globeMat`): `globeBack` (BackSide, opaque, the paint seen from within) and `globe` (FrontSide, in the transparent group, drawn last). The shader flips the normal with `gl_FrontFacing`.
  - "See-through" slider (`GU.uTrans`, 0 by default): the outside face's alpha drops to 0.2 at full, with highlights and the rim kept solid, so the far side's paint shows through like glass. `globeBack` is only drawn when this is above 0 or the camera is inside.
  - "View: outside / inside" (I): the same camera is brought in to 0.03 from the centre (eased, so it flies in through the paint) and the lens widens from 34 to 82 degrees. Inside: plain drag looks around (pitch to plus or minus 1.35), Shift-drag or right-drag stirs, click pours, scroll changes the lens (35 to 105). Halo and floor are hidden inside. The globe still spins round the viewer.
  - Inside, the room lights mirrored as a patch a third of the view wide and washed the paint to white; on the inside face they are now small weak glints.
  - Checked in stills: see-through at 75% from outside, and two directions from inside. **Not checked:** the fly-in motion, pouring and stirring from inside, see-through and inside combined with every slider.

### 8z25. Soap bubble: a flowing soap film on the globe (2026-11-28)
New file `soap-bubble.html`, its own artifact ("Soap bubble", slug `1d54ce01-1e38-4ddb-83b9-16c2554e82c8`, first version 1795860394-9466). Made by patching a copy of `paint-globe.html`; the room, camera, inside view, see-through, spin, stirring and Speed are the same code. Owner sent a 6 s macro clip of a soap bubble (`soap_bubbles.mov`, inspiration only, not committed): saturated gold, orange, magenta, blue and cyan bands swirling, on black. He asked for that, flowing, with a bubble's transparency.
- **Idea:** a soap film's colour is its thickness. So the flow carries one number, thickness, in `dye.r` (the paint channels `wa`, `wb` still exist but are no longer advected or shown), and colour is computed: `filmCol(d, ct)` = `sin^2(2 pi n d ct / lambda)` for 650, 532 and 455 nm with n = 1.33, paler as d grows. `d = uD0 + thickness * uDk` nanometres (70 + t * 36 by default, t from about 1 at the top to 12 at the bottom, so about 105 to 500 nm: gold, orange, magenta, blue, cyan going down, which is the reference's order). `ct` is the angle inside the film from the view angle, so colours shift as the camera moves.
- **Motion:** `M.force` adds `uBuoy * (level(y) - thickness)` upward, where `level(y) = (1-y)*STRAT + 1`: film thinner than its level rises, thicker sinks. That restores the top-thin, bottom-thick layering and makes the plumes. A click or auto drop adds a soft patch of thicker or thinner film in turn (`burst`, splat mode 3); the start state is splat mode 2 (layered, slightly uneven, joined round the globe). Thickness is not thinned or faded (`uThin` all zero). Density defaults to 0.3 (livelier than paint).
- **Look:** the globe shader reads the float thickness texture directly (`uAux`), brighter at glancing angles, alpha from how much light the film gives back (so thin dark film is clear), See-through 20% by default. No bump (the blur and height passes are skipped). `M.film` draws a straight-on colour picture into `paintRT` only for the halo and the floor light.
- **Controls:** Bands (`uDk` 22 to 100 nm per unit: how many colour bands from top to bottom), Density, Flow, Speed, See-through, Shine, View inside/outside, Spin, Auto drops (on by default here), Clear, Quality. Paint-only controls are hidden.
- Checked in stills at quality 2 after about 5 s: the colour order matches the reference, swirls and plumes form, the far side shows through. **Not checked:** motion, real GPU, inside view in this variant, the half-float fallback.
- Known gap to the reference: bands are soft gradients, not the reference's crisp fine lines; no tiny drifting specks; no large window reflection.
- **Soap bubble, second pass (28 Nov).** Owner's own screenshot showed it working ("killer"), and he asked for sharper borders with a slider, the small circles seen on real bubbles, and far more bands, with a third reference (a still of a bubble covered in fine distinct bands; inspiration only).
  - **Sharpness** (`uSharp`, default 0.75): `bandT()` gathers thickness into 24 nm steps (`uStep`) with a smoothstep whose width shrinks with the slider and is floored by `fwidth`, so each band is one flat colour with an antialiased hard edge. 0 is the smooth film.
  - **No more blur in the carry:** `M.advD` now reads the film with a 9-tap Catmull-Rom lookup (`catrom`) clamped to the range of the 4 surrounding texels. The plain bilinear lookup blurred a little every step and erased fine bands within seconds; this is what lets many thin bands survive. Applies to everything `M.advD` carries.
  - **Circles:** 256 points (`NSP` 16x16) held in a small float texture (`spotA`/`spotB`), moved by the flow each step (`M.spotStep`), drawn as soft discs with `THREE.Points` and additive blending into `spotRT` (RGBA8, dye size; red = thicker, green = thinner; drawn three times with an x offset so discs on the join are whole). The film adds `(r-g)*uSpotAmt` to its thickness, so each shows as a small circle with its own rings. About a fifth are larger. They are tracers only: they do not affect the flow.
  - Defaults now: Bands 48 nm per unit, See-through 8% (at 20% the far side's bands crossed the near side's and muddied them).
  - Checked in stills at quality 2 (5 s): distinct flat bands with hard edges, many more thin bands and swirls, small ringed circles. **Not checked:** motion, real GPU (the Points pass and the 13-tap carry are new kinds of work there), the inside view.
  - **Drops spread by themselves (owner: "not as a blob; a small drop that then actually spreads organically").** A touch or auto drop is now a tight pile: radius 0.017, film thickness change of 4.5 to 7.5 units in `dye.r` plus a pile of 17 in `dye.a`. `dye.a` is thinned and faded again (`uThin` 0,0,0,1), so the paint lab's source term spreads it: fast, then slowing, leaning with the mobility noise. `dye.r` is carried, not thinned, so the dot grows into a patch of the same thickness. The "no pigment" self-check is removed here because `dye.a` legitimately fades to zero between drops.

### 8z26. Saved to git (2026-11-28)
Everything from sections 8z21 to 8z25 was built in a session without push access and lived only as published artifacts until the owner asked to save it. It is committed on branch `liquid-labs` (not `main`), for him to merge: `liquid-lab.html`, `ink-lab.html`, `paint-lab.html`, `paint-globe.html`, `soap-bubble.html`, the five scripts in `tools/test/`, and this file. Earlier notes above that say "not committed" are superseded by this. The reference images and the soap bubble clip are not in the repo (other people's footage). Labs are not deployed.
The test scripts are scratch harnesses with this session's absolute paths in them (`/home/claude/...`); change the paths at the top before use.

### 8z27. Globe and bubble: poles fixed with a shape-preserving wrap (2026-11-28)
The owner said "do what you think needs to be done"; this was the flaw flagged in every report on the globe. Applies to `paint-globe.html` and `soap-bubble.html` (patch script kept only in the session; the diff is in git).
- **Before:** the picture was 2:1 and laid on like a plain world map (latitude linear in v). Near a pole that squeezes sideways only, so round pools became streaks converging on a point.
- **Now:** the picture is square (`DA=1`) and wrapped like a Mercator chart: `merc(v)` in GLSL (globe and floor shaders) and `mercJS` (pointer hits) turn globe latitude into picture height. Equal stretch both ways at every latitude, so shapes stay round everywhere and only get smaller towards the poles. Covers 85 degrees north and south; the last 5 degrees are a small cap (paint: blended to the average of six blurred samples; bubble: the clamped top row).
- **Consequences, all applied:** every length in picture units halved, because the picture's width now goes once round (bead radius, pool sizes and count 18 to 40, stir radius, flow noise scale and force, mobility noise, bubble drop radius, circle sizes, bubble buoyancy). Footprints are enlarged by `1/sech` so a drop is the same size on the globe wherever it lands (`sech(y)`, floor 0.1). Bump slope is scaled by `0.5/cos(latitude)`. `QUAL` is now [[224,768],[320,1088],[416,1472],[512,1792],[608,2048]] (square), about the same pixel count as before per level; the equator has about 72% of the old texels across it. The bubble's level follows true height (`tanh`), not picture height. Auto drops are spread evenly over the globe.
- Checked in stills at quality 2, front and from above, for both: no converging streaks; pools near the poles are small and round. **Not checked:** motion, pouring and stirring near a pole by hand, the inside view after this change.
- Known: the cap shows as a small flat smudge on the paint globe, and as a few angular facets on the bubble, right at the pole. The pre-change versions are the previous artifact versions and commit `bda2a30`.
- Owner's screenshot after the rewrap: a pinwheel of coloured wedges in the floor light directly under the globe. The floor there looks up at the south pole, where `merc()` clamps, so every direction round the pole read a different edge texel. The floor shader now blends to the average of 8 blurred samples round the pole once the direction is within about 18 degrees of it (fully by 9 degrees). Both files.
- **Bubble pole cap (29 Nov, owner's screenshot):** a disc cut into wedges at the top of the bubble. Same cause as the floor pinwheel: past 85 degrees `merc()` clamps, so each direction round the pole read a different texel of the picture's edge row, and Sharpness turned those into hard wedges. In the globe shader the thickness now eases (from about 80 degrees, fully by 87) into the average of 16 samples along that edge row, and the small circles fade out there. Checked from above and from inside looking at the pole: no disc, no wedges. The paint globe's cap was already an average and was not changed.
- **Soap bubble controls rebuilt (29 Nov, owner's request):** the bottom bar is replaced by a vertical panel on the right (`#panel`, 232 px, scrolls if the window is short) in four groups: View (inside/outside, Spin, See-through, Shine), Film (Bands, Sharpness, Circles), Motion (Density, Flow, Speed, Auto drops, Clear), Display (Quality, Reset, Hide). Each slider shows its value. The paint lab's unused controls (`fin`, `col`, `cyc`, `msk`, `obj`, `txt`, `img`, `lin`, `thk`, `rnd`, `crs`) stay in the page inside a hidden div, because the shared code looks them up by id.
  - **Defaults are the owner's own settings, read off his screenshot:** Density 30, Bands 48, Sharpness 75, Circles 100, Flow 50, Speed 50, See-through 8, Shine 20 (`DEF`). Bands, Circles and Shine changed from before (33, 50, 50).
  - **Remembered:** slider values plus Spin and Auto drops are saved to `localStorage` under `soap-bubble.settings.1` on every change and applied on load (`applySettings`), wrapped in try/catch; "Reset" returns to `DEF` and clears the saved copy. Quality is not saved.
  - **Hide** (button or H): `body.bare` hides the panel and the top-left text; a faint "Controls" button in the top-right corner brings them back.
  - Checked in two stills (panel shown, and hidden) and by reading back the saved settings after moving a slider. Only this lab has the new panel so far.

### 8z28. Paint blobs: thick marbled blobs dropped on white paper (2026-12-02)
New file `blob-canvas.html`, its own artifact ("Paint blobs", slug `edd1958b-65b6-42a0-b722-52c77f5affa4`, first version 1796157412-2bc0). Made by patching a copy of `paint-lab.html`. Owner sent a scan of his own paint blobs on white paper and four crops (inspiration only, not in the repo) and asked whether to build a white canvas he can drop blobs on, or stay on the globe. Recommended and built the canvas: his picture is about islands of paint on empty paper, which a fully covered globe cannot show, and it is also the "blank canvas, pick a colour, drop it, drag through it" idea he queued on 28 Nov.
- **Paper:** the page starts empty. Where the eight paint channels sum to under 0.5, `M.paint` shows paper (antialiased with `fwidth`). `M.force` brakes the liquid by `uPaper` (0.72 a step) wherever there is no paint, so a blob creeps outward as it settles (about 1.25x in stills) and then holds.
- **A drop is a mix,** not one paint: `MIXES` (fire, forest, berry, ocean, night, sun; 2 to 4 of the 8 studio paints with shares). `drop()` writes the three textures with one footprint and one marbling number `m` (twisted stripes, or a fan from a point near the rim, both bent by broad noise). `fract(m/2)` through the shares picks the paint, with edges softened over a texel (hard 0/1 edges were stair-stepped); `m` also offsets the layer number so the fine lines run with the marbling. A new drop covers what is under it. Each click also throws 1 to 5 tiny single-paint droplets round the blob.
- **Thickness is per blob, not per paint:** `M.cov` sums the channels, that is blurred (`M.blur`, two directions), and `M.hgt` makes one rounded body with a raised rim (g = how far inside the edge, b = the blurred coverage). Paints inside a blob meet flat. The blurred coverage outside the edge, offset down and right, is the blob's shadow on the paper (wet finish only).
- **Other changes from the paint lab:** the 9-tap Catmull-Rom carry from the soap bubble (keeps edges and lines sharp); no streaks of other paints and milder tints in `band()`; Flow 0 and Density 70 by default; Size slider; Mix button (M) cycling the mixes and "random"; one fixed set of paints (the Colours and Change buttons are hidden). Auto drops off.
- Checked in stills at quality 2 and 3: seven blobs with satellites on white; four large blobs, two of them merging; rim highlight and shadow. **Not checked:** motion, stirring through blobs by hand, masks in this variant.
- Not built yet, all visible in his scan: flung strings of twisted paint, the tiny rings ("cells") inside blobs, very fine line bundles.
- **Blobs broke up when moved, and "too much shadow" (owner's screenshot, 2 Dec):** paint torn into blocky shreds, grey holes inside blobs, grey clouds across the paper. Three causes, all fixed:
  1. The paper brake (`uPaper`) acted per flow cell at a blob's edge, so moving a blob left its edge behind in blocks. Removed (`uPaper` = 1; the uniform is still there). The first bullet above about braking is superseded: a blob now holds because thick paint has high drag and nothing pushes it once levelled.
  2. Stretching paint thinned the which-paint values below the 0.5 that counts as "paint here", so streaks faded and blobs opened into holes. `M.advD` now pulls those channels 14% towards `smoothstep(.22,.78)` each step (`uCrisp`, weights only), which keeps paint whole and edges crisp.
  3. The shadow and the rounded body were made from the raw channel sum, so invisible leftovers cast grey clouds. `M.cov` now outputs `smoothstep(.4,.6,sum)`: only paint you can see counts. Shadow strength is `uShadow` (0.12 by default, was 0.34), with a new Shadow slider (0 to 0.4), a smaller offset and a tighter falloff.
  Checked in one still: three blobs each stirred through with a stroke come out as whole, smooth, stretched shapes with clean edges and fine stripes.
- **CORRECTION, same day: point 2 above (`uCrisp`) was wrong and is switched off.** The owner reported blobs still breaking up. Reproduced with six stir strokes through two blobs: with `uCrisp` .14 the paint shrank to thin ribbons, speckles and dashes; with 0 the same test gives full, whole, marbled ribbons. Cause: where paints share a pixel each which-paint value is below a half, so pulling values towards 0 or 1 deleted paint. `uCrisp` is now 0 in `step()` (the uniform and the line in `M.advD` remain, unused). Do not sharpen the which-paint channels. The brake removal and the thresholded shadow stand. Checked in one still (`tools/test/blobs.py`, six strokes); motion by hand is the owner's call.
- **Paint dissolved when left alone (owner, 2 Dec: "kept it for a while and it broke apart", vertical bars and blocks).** Reproduced and measured (`tools/test/blobs-idle.py`, which dumps the fields through the new `__lab.rd(name)` hook): with the flow at practically zero, the sum of the which-paint values fell 27% in 1500 idle steps. Cause: `wa`/`wb` were half precision, and every carry step with any tiny non-zero velocity rounded the values down a notch; where the velocity was exactly zero nothing was lost, hence blocks and bars. This was the real cause of the "disintegrating" reports all along. Fix: `wa`/`wb` are full precision where available (`pair(dw,dh,true)`, same `F32` test as the thickness), and `M.advD` leaves a pixel exactly as it is when it would move under 1/250 of a texel in a step. After the fix the sum is constant over the same 1500 steps (59871 to 59874) and the still looks the same. Not covered: a GPU without `F32` still uses half precision and will still erode while paint creeps. Paint lab, Paint globe and Soap bubble have the same half-precision carry; it does not show there because the whole surface is covered, but it is the first thing to check if they ever fade.
- **Brush (2 Dec, owner: "click and drag a line of colour like a brush dipped in thick paint").** "Drag: stir / brush" button (key B). In brush mode a drag lays a line of the current mix and does not push the liquid; a tap is a single dab. `M.brush` writes one short piece of a stroke (uA to uB, half-width uR) into `wa`, `wb` and `dye`, like `M.splat`. The paints lie in streaks along the stroke: which paint depends on the place across the brush, wandering slowly along it (`uLen` = distance already run, so streaks carry on between pieces). Thickness is set, not added (1.25), so overlaps do not pile up. A stroke keeps one mix, seed and streak count (`newStroke()`); width follows the Size slider. Pieces after the first paint forward only: their round back end, turned by the bend, broke the streaks into steps. Test hook `__lab.brushLine(points)`. Checked in stills: four strokes of different widths and a tight curl, smooth streaks, and a stir through a brushed line. Not checked: the feel with a real mouse (piece length depends on mouse speed), touch, very sharp corners.
