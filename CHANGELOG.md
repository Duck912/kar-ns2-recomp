# Changelog

Dated milestones for the Kirby Air Riders port. The entries from 2026-11-09 to 2026-11-18 below the Kirby section
belong to the base project (Xenoblade); the §-numbered evidence sections named in them are part of that
project's internal notes, which are not published with this repository.

## 2026-11-28 · 0.1.1 (hotfix)

- **Render scale Balanced gave a black 3D scene** (menus and captions still drew). Its share was 0.58, which is not
  one of the steps of the game's DLSS layer (the nearest is 7/12 = 0.583); at a share that is not a step the game runs
  no upscale at all. Balanced is now 7/12 (`xc2/src/xc2_boot.cpp`). The fix is in `xc2_rt.dll`: an existing install
  takes it at the next Play, with no rebuild of the game.
- **At 1440p output a fixed render scale left the scene small in the top-left corner.** The input limit was rounded
  down to an even width (1492 for Balanced) while the game rounds its steps up (1494x840, 1707x960, 854x480); the
  limit is now rounded up the same way. 4K output was not affected: its sizes are whole numbers.
- **The launcher reported the DLSS files as missing after a build that had downloaded them.** Setup unpacks NVIDIA
  Streamline into `user\streamline` (where NVN-HLE loads it); the launcher's check only looked in
  `upscalers\streamline`. It now looks in `user\streamline` first.

## 2026-11-28 · 0.1.0 (first release)

The first release: **Kirby Air Riders** plays on PC from a player package that recompiles the player's own dump.

- **Player package** (`tools/build/make-package-kar.ps1`, checked by `verify-package-kar.ps1`): the launcher, the
  runtime as `xc2_rt.dll` with NVN-HLE linked in, a bundled Python with the lifter, and the setup engine. The setup
  engine's package mode lifts the dump with the `karns2` profile and links `kar.exe` with Zig on the player's PC
  (downloaded once, SHA-256 checked); the default number of compile jobs follows the RAM. The launcher's build page
  shows a percentage, a clock and the time left.
- **Play**: the title, menus and races at 60 fps with music and effects; the game's own DLSS on real NVIDIA DLSS and
  AMD FSR 3.1 as an option; 4K output and a render scale in F1; one Switch player per gamepad with rumble per player.
- **First start**: the opening movie plays. NVIDIA's hardware VP9 path gave no picture for the film's repeat frames
  (Kirby decodes its films on the CPU now, `NXRT_MEDIA_HWDEC=0`), and a player that makes one image pool per buffer
  read a picture that was never placed (every other frame black). A splash counts the graphics pipelines NVN-HLE
  builds before the game can show its first frame (NVN-HLE 0.2.0: `GetPipelineBuilds`).
- **Fixes**: the game window no longer captures the mouse (Kirby has no mouse controls); new installs start at 1440p,
  60 fps, the game's DLSS and FIFO VSync.
- **Known**: frame rates above 60 are experimental and can make the graphics driver reset. Tested on NVIDIA graphics
  cards only.

## Bring-up (2026-11-27)

Early bring-up of **Kirby Air Riders** (Nintendo Switch 2, update 1.3.3).

- **The CPU code translates completely.** All five modules (main, sdk, subsdk0, subsdk1, rtld) lift with no
  untranslated instruction word; main alone is 220,778 functions and 9,799 jump tables
  ([docs/KAR-LIFT-CHECK.md](docs/KAR-LIFT-CHECK.md)).
- **A `karns2` lifter profile and the `kar` game folder.** Hook site lists, the supported build (1.3.3), the icon,
  and a lifter change that cuts functions without symbol sizes at the next entry point, which halves the lifted
  size of main (50.6 M to 23.8 M instructions) and keeps every compile shard small.
- **`--game kar` in the boot program**: Kirby's module table, program id, title name and version, Switch 2 GOB
  order, 60 Hz present pacing, and the loader fix-ups at Kirby's addresses.
- **Setup from the `.nup`** (`tools/setup/kar_setup.py`): the update package alone holds the whole 1.3.3 data set.
  The run profile `config/profiles/kar.ini` and `tools/run/play-kar.cmd` start the game; the launcher has a
  Kirby palette and star icon and builds as `kar-launcher.exe`.
- **Runtime fixes from the first boots**: fibers run on their own context with the running thread's TLS, the crash
  report survives concurrent faults, and the shared system fonts are served (the game polled for them forever).
- **Known**: the game loads its first archives and its job workers start, then stops in the job queue before the
  first frame ([docs/KAR-BOOT.md](docs/KAR-BOOT.md)).

## 2026-11-18 · 0.1.2 (small update)

- **The 4K openings play.** The Golden Country CG (`stream/movie/mv11010100.webm`: AV1 3840x2160 30 fps + Vorbis 48 kHz)
  used to freeze at 1.3 s with the sound continuing; it now runs at 30 fps with lip sync. Four causes: the movie library
  submits the whole film from the player's own thread and a synchronous 4K AV1 decode per packet left it no time to hand
  frames over, so the player dropped every frame as late (`VideoFrame::GetBuffer` was called once); the fence it arms
  after `AcquireOutputBuffer` has to be complete by the time the call returns, or it waits out its own timeout for
  seconds; the image pool is read before the first picture is placed in it, and an all-zero NV12 image is bright green;
  and the audio output runs ~100 ms behind, so the picture has to wait as well.
- **The film's sound is decoded on the host** (`movie::AudioDecoder` on libvorbis). Before this the library waited for
  audio frames its MediaCodec path never produced, which is what stopped the picture the moment the audio track opened.
- **Host audio for the retail build**: SDK 21's `nn::audio::OutputStream` writes straight into the runtime's XAudio2
  sink, and hwopus is answered by the SDK's own software Opus decoder.
- **Defaults that make the film work out of the box**: `[media] video_decoder = library`, `movie_timer_poke = 1` (the
  SDK's periodic timer never comes due inside the player's MultiWait, so the host marks it), `movie_pts_shift_ms = 100`
  (video delay for the audio output latency; the launcher's audio-latency setting can override it).
- **Fixes reported as issues**: on NVIDIA the stencil plane is no longer offered to a float sampler, the black screen
  and lost device of [#4](https://github.com/weile10000/xc2-ns2-recomp/issues/4) (@TheSeeOHZee) and
  [#2](https://github.com/weile10000/xc2-ns2-recomp/issues/2) (@ffhome); a failing shader step now prints the lines that
  failed ([#5](https://github.com/weile10000/xc2-ns2-recomp/issues/5), @bobbymalaysia); DLC is found in the package the
  player extracted, not in a list from a dev machine ([#7](https://github.com/weile10000/xc2-ns2-recomp/issues/7),
  @Lhw-Arthas); the freeze dump ends with the last draws the replay submitted; the log says which config file was read.
  [#9](https://github.com/weile10000/xc2-ns2-recomp/issues/9) (@UrsineBear, the picture reading softer than the first
  game's recomp) is under investigation.
- **Credits**: the four launch switches and the host-side movie/audio replacement follow **@capibawa**'s
  [nxnative, branch `xc2-ns2-profile`](https://github.com/capibawa/nxnative/tree/xc2-ns2-profile) (`dm/host/hle_movie.c`,
  `dm/host/hle_audio.c`); the runtime is built on **@Goldoire**'s
  [fefw-recomp](https://github.com/Goldoire/fefw-recomp), and the recompiler is **@drakolordx7**'s
  [nxrecomp](https://github.com/drakolordx7/nxrecomp). Video decodes with [dav1d](https://code.videolan.org/videolan/dav1d),
  sound with [libvorbis](https://github.com/xiph/vorbis). The reporters whose issues shaped this release:
  @TheSeeOHZee ([#4](https://github.com/weile10000/xc2-ns2-recomp/issues/4)), @ffhome
  ([#2](https://github.com/weile10000/xc2-ns2-recomp/issues/2)), @bobbymalaysia
  ([#5](https://github.com/weile10000/xc2-ns2-recomp/issues/5)), @Lhw-Arthas
  ([#7](https://github.com/weile10000/xc2-ns2-recomp/issues/7)) and @UrsineBear
  ([#9](https://github.com/weile10000/xc2-ns2-recomp/issues/9)).
- **Known**: while the game is still loading, the film waits for it (1-20 s of stalls and an occasional audio drop at the
  start); the first frame can flash green for a moment on some runs.

## 2026-11-18

- **A release can be installed from your own dump**: point the launcher at it — a `.nup` package or a folder of
  `exefs/ + romfs/` — and it is unpacked into `base/{exefs,romfs}`, `updates/` and `dlc/<title id>/romfs`; setup
  reads the game's own files from there and nothing is shipped with them. Packages are still built from the
  player's dump.
- **The package carries `spirv-val.exe`** (SPIRV-Tools, Apache-2.0): the shader harness spawns it once per
  translated block, and without it Set up failed on any machine that had no Vulkan SDK installed.
- **Play starts the game from the install itself.** No more `tools\run\play-301.cmd` looked up above the exe:
  the launcher spawns `xc2_boot.exe` with the switches from `<install>\launch.env` (one list, written by the
  setup engine), and a package always uses its own Python.
- **DLC loads, and its openings play.** `ingest` links the dump's `dlc/` to `game\dlc-301` (all seven add-ons
  served), and `game::Info::movie_video_decoder` is on, so the 4K AV1 `.webm` openings decode through dav1d
  (53 packets / 14 ms each, 59.9 fps).
- **Three picture fixes**: the deferred lighting pass now gets the front-face convention it is drawn with
  (without it the whole frame stays at the G-buffer's albedo, which reads as black textures); the light-list
  registration mask is derived for every shader, not the built-in eleven (the black rectangle at the stairs);
  and `present_ahead = 0`, so the guest no longer runs a frame ahead of the replay.
- **The shader cache is complete for the dump and grows while playing**: the archive scan installs 12,132
  programs, the container pass adds 12 compute ones, the first headless run names the 5 that exist in no file
  (12,149), and after every session the launcher translates whatever the game asked for and the cache lacked.
- **Game language is a setting** (zh-Hans default, zh-Hant / en-US / ja), written to `[system] language`.
- **Logs no longer carry the account name**: the home folder is `%USERPROFILE%` and commands are logged by
  program name.
## 2026-11-16

- **60 fps at 1080p, 1440p and 4K** on the port and most areas (59–60); the open plain runs 43–52 with a
  frame time of 18–23 ms. 4K costs no more than 1440p — the internal chain is fixed at 720p → 1440p and the
  last step is a blit. (§97)
- **VRR is opt-in** (`[gfx] present_mode = fifo_relaxed`): a late frame is presented at once instead of being
  quantised to the next vblank. The default stays `fifo` because most players have no VRR. (§97.15)
- **FSR 4.1.2 is safe under dynamic resolution**: one FidelityFX context per input size, 6 contexts and 0
  crashes over a session that stepped the resolution repeatedly. FSR 4.1.2 is no slower than TAAU. (§95.19, §97.4)
- **Replay cost cut from 9.7–15.4 ms to 5.3–6.8 ms** (later 8.4–11 ms at higher draw counts): four `getenv`
  calls per draw inside `build_key`, a per-binding config lookup in `feedback_prepare`, and a handful of
  per-draw clocks and hooks. (§96)
- **Two upstream 0.2.0 wins ported**: `push_uniforms` + `ubo_only_rebind` (their defaults) cut the open plain's
  replay by 32% (`sets` 0.67 → 0.40 µs/draw), and the sampled-view format memo plus `gfx_ssbo_readonly`
  (SPIR-V reflection: `DescriptorBinding::written`) cut it a further 14% at matched draw counts. (§97.11, §98.9)
- **The GPU measured at 7.28 ms**, not the 14 ms the frame-minus-replay estimate suggested: render passes
  4.4 ms, feedback copy 1.54 ms, gaps 0.79 ms. (`[prof] gpu_passes`, §97.13)
- **Closed as dead ends**: `split_draws` (rendering errors), off-screen draw culling (the census is 0 — the game
  already culls), the feedback copy (its cost is the pass break, not bandwidth). (§97.10, §97.14, §97.15)

## 2026-11-15

- **The retail 3.0.1 route boots**: 128 GiB alias region, Opus and `nn::audio` on the host, the tensor-core
  upscaler translated from Ampere SASS, in-game at 30.0 fps with a full cache of 21,171 shaders. (§89–§90)

## 2026-11-14

- Frame-rate census (164 frame-locked counters), the pkg7 (Switch 2 add-on) analysis and the DLC chain. (§58–§88)

## 2026-11-13

- Early-Z mask fix, 1080p output, the replay phase split, 60/120 Hz pacing. (§44–§56)

## 2026-11-12

- The volumetric-fog pipeline identified; the first 60 Hz experiments. (§42–§51)

## 2026-11-11

- Lighting: light lists, probe volumes, and the integer render-target logic op. (§31–§41)

## 2026-11-10

- Models and materials: block-linear layouts, tile modes, texture formats, the deferred pass. (§21–§30)

## 2026-11-09

- First static lift of a Switch title (4 modules, 90,691 functions) and the NVN → Vulkan replay rendering a
  frame. (§1–§20)
