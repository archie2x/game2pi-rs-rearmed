# game2pi-rs-rearmed: notes

History, newest last. The earlier entries moved here from gamepi docs/notes.md.

## RS Re-ARMed on the Mac first, 2026-11-23 from 14:52

Decided to build bbelgg/rs-rearmed natively on this Mac (M1 Pro,
macOS 26.5, Xcode present, no Steam) and look at a Pi port later. Cloned to
~/src/personal/rs-rearmed (v1.18.1-3-g03a5d92) and followed
docs/mac/INSTALL.md "Build by hand": venv, cmake/ninja shims (FFmpeg 7.1.2
for Bink, Cg, OpenGL), shims/steam and the netguard all built (SHIMS-DONE).
The Mac game is x86-64 ("Rocksmith2014_x64_decrypted"). Game files: instead
of installing Steam on the Mac, started the Pi's signed-in Steam with
"-silent +download_depot 221680 221682 2035751420671775739" (the line from
gamefiles.py mac-game-command); it began downloading depot 221682, 115
files, 6253 MB. Next: copy the depot to the Mac, decrypt.py, build-m4.sh,
install.sh.

Result, 15:15–15:3x: I installed Steam on the Mac and downloaded the Mac
game there (build 16576867, 6.96 GB); I stopped the Pi's depot download,
which left partial files in the Pi's Steam download area. decrypt.py
accepted the image; build-m4.sh built build/m4/app/Rocksmith2014.app in
about seven minutes (init-only check: image loaded, 3487 initialisers run,
12 unresolved slots / 3 symbols reported); install.sh then installed
~/Applications/RS Re-ARMed.app and ~/Library/Application Support/RS Re-ARMed.
Not yet launched or played.

## Rocksmith on the Pi by recompilation: first look, 2026-11-23 from 15:40

RS Re-ARMed runs on my Mac (starts, loads my 2017–18 profiles from
Steam Cloud, hears a guitar through the Real Tone Cable; one guitar has a
loose connection). I then asked for a Pi version. Work is in
~/src/personal/rs-rearmed, branch linux-arm64 (no changes committed yet).
Everything under its build/ is derived from the game and must stay local;
upstream's AGENTS.md also forbids game content, personal names and paths in
that repository.

Import surface of the Mac game (build/imports-mac.txt, 681 imports):
libSystem 263, OpenGL 107, libstdc++ 93, libobjc 37, CoreFoundation 37,
Cg 29, Bink 16, AppKit 14, ApplicationServices 13, steam_api 12,
AudioToolbox 11, CoreAudio 10, IOKit 9, CoreVideo 7, Foundation 6,
Accelerate 5, AudioUnit 4, Carbon 2, CoreServices 1. Objective-C classes
imported: NSObject, NSLocale, NSRunLoop, NSTimer, NSUserDefaults, NSAlert,
NSOpenGLContext, NSOpenGLPixelFormat, NSPasteboard, NSResponder, NSScreen,
NSTrackingArea, NSView, NSAutoreleasePool, NSBundle, NSFileManager,
NSNotificationCenter, NSString. Audio is an AUGraph plus AudioDevice IOProcs.

Spike with the gamepi Clang toolchain and sysroot (aarch64-linux-gnu):
- The generated game code is plain C against rc_gen.h; three sample parts
  compiled unchanged with upstream's flags. A full compile of all 244 parts
  was started at low priority.
- Core runtime (tools/ws7/recomp/runtime, 64-bit path): rc_hook, rc_mid,
  rc_mods, rc_native, rc_tramp, rc_va compile; rc_image (mach-o/loader.h,
  dlsym binding), rc_thread (pthread_threadid_np, stack queries), rc_setjmp
  (glibc's jmp_buf is larger than its 256-byte slot), rc_file (Darwin stat
  and dirent fields, funopen) and rc_objc do not. The rc32_* files belong to
  the Windows edition.
- The runtime already maps the image as one read-write block at any address
  with a slide, because Apple's pages are 16 KB too.

Design point found while reading: on the Mac, guest and host share
Darwin's structure layouts and constants, so thunks pass pointers straight
through. On Linux the libSystem thunks need a Darwin-ABI layer (struct stat,
dirent, errno values, open/mmap flags, FILE and rune-table data imports).
That, not windowing, is the bulk of the port.

Order I intend to follow: (1) runtime core and a Darwin-ABI libc layer,
enough to run upstream's "--init-only" check on the Pi; (2) SDL shell and
OpenGL pass-through to Mesa, Cg shim on GL; (3) audio out and Real Tone
input on ALSA/PipeWire; (4) Objective-C stand-ins, Bink (FFmpeg) and the
offline Steam layer.

Result, same afternoon:
- All 243 generated parts compiled for aarch64-linux-gnu with upstream's
  flags and no source change (372 s at four low-priority jobs; objects in
  ~/src/personal/rs-rearmed/build/linux-spike/gen, 129 MB).
- Runtime port begun on branch linux-arm64 (uncommitted): new
  runtime/rc_macho.h with the Mach-O definitions rc_image.c uses, since Linux
  has no <mach-o/loader.h>; checked on the Mac by printing all 105 constants,
  structure sizes and field offsets from Apple's header and from mine and
  diffing: identical. rc_image.c includes it when not on Apple; rc_thread.c
  uses gettid and pthread_getattr_np on Linux; RC_JMP_HOST_WORDS is 48 off
  Apple (glibc's aarch64 jmp_buf is 312 bytes). With those, nine of the
  eleven 64-bit runtime files compile for Linux without warnings, and the
  three edited files still pass a syntax check for macOS. Not yet built into
  the Mac app again, so "Mac build unchanged" is unproven.
- Still to port in the runtime: rc_file (Darwin stat/dirent/funopen) and
  rc_objc. The build also touched shims/libstdcxx/libstdc++.6.tbd in the
  clone; that is a side effect of the Mac build, not part of the port.
- Next: the Darwin-ABI layer for the libSystem thunks, a Linux mode for
  gen_thunks.py (signatures come from macOS SDK headers via clang's AST),
  symbol binding in rc_image.c that prefers that layer over dlsym, then link
  and run "--init-only" on the Pi.

Committed the runtime step as ea9fbde on linux-arm64 and, at my
prompting, forked bbelgg/rs-rearmed to archie2x-upstream/rs-rearmed (public,
like my other forks) and pushed the branch. In the clone, origin is the
fork and upstream is bbelgg's repository. Nothing has been posted on the
upstream project.

## RS Re-ARMed on the Pi: first code running, 2026-11-23 about 17:00–17:20

Milestone: translated Rocksmith code executes correctly on the Pi. Commit
35290f8 on archie2x-upstream/rs-rearmed linux-arm64 (pushed).

- Ported the rest of the 64-bit runtime behind __APPLE__/__ELF__ guards: the
  two assembly files (symbol prefix, :lo12: relocations), rc_file.c
  (st_atim, fopencookie, no d_namlen), rc_objc.c (reports the call), and
  rc_image.c continues without sel_registerName. All eleven files plus the
  assembly compile for aarch64-linux-gnu without warnings.
- Linked upstream's smoke test with lld (scripts kept in the clone's
  build/linux-spike, which is untracked). On the Pi, 16 KB pages: the image
  maps, rebases and binds; rc_image reports 2376 binds, 591 lazy, 3372 weak;
  3360 self, 247 found by dlsym in glibc, 458 symbols unresolved, 3487
  initialisers listed.
- The full build's objects cannot run the smoke check itself, because
  adler32 and crc32 are among the 718 functions the Mac build replaces with
  native overrides. Translated those alone (gen_image.py --only
  100e071d0-100e07c00, no skip list), built for the Pi and ran upstream's
  test against Debian's zlib: "smoke: 212 checks, 0 bad".
- Files on the Pi: ~/.cache/gamepi/rs-rearmed-spike (smoke, smoke-zlib and
  the decrypted image, which is game content and stays on my machines).

Differences from Apple's arm64 ABI that the port must handle, found so far:
- va_list: on Apple it is a pointer to stack slots, which rc_va.c builds;
  on Linux it is a five-field structure, so the printf/scanf thunks need a
  va_list whose __stack points at the slots with both offsets at zero.
- long double is 128-bit on Linux and a double on Apple (x87 values passed
  to printf).
- char is unsigned by default on Linux; building with -fsigned-char. The
  generated code itself uses no plain char.
- thunks.c names natives with Mach-O underscores (18 such symbols were
  undefined at link, e.g. _vsnprintf, _rc_file_open): gen_thunks.py needs
  an ELF mode.
- The game expects a case-insensitive volume (noted in rc_file.c); ext4 is
  not, so path lookups will need case folding.
- The Mac build's native overrides (718 functions: crypto, zlib, Lua, PNG,
  JPEG, online, game fixes) have to be built for Linux too, or left
  translated.

Not verified: the Mac app was not rebuilt with these runtime changes.

## RS Re-ARMed on the Pi: the game's initialisers run, 2026-11-23 evening

Commit fcce8ae on archie2x-upstream/rs-rearmed linux-arm64 (pushed).

- Translated the whole image again with no override skip list (63364
  functions, 249 units; gen_image.py reports all ok) and compiled it for the
  Pi with upstream's flags plus -fsigned-char, this time with the per-unit
  -DRC_MO_TSO that the generated build.ninja asks for (my first full compile
  had dropped it). Scripts: build/linux/build-game.sh and link.sh in the
  clone (untracked).
- New shims/linux/darwin: dw_consts.h generated from the macOS SDK on this
  Mac (errno, open/fcntl flags, locale categories, pthread constants and
  static-initialiser signatures, struct stat 144 bytes and dirent 1048 bytes
  with field offsets), and the layer itself: errno via __error,
  case-insensitive paths, file calls in front of rc_file.c, v* functions
  with an AArch64 va_list over the slot array, rune tables for ctype,
  setlocale, Mach time, OSAtomic, sysctl, pthread mutex/cond with Darwin
  static initialisers converted on first use, thread attributes and keys,
  Mach and POSIX semaphores, and every socket call refused.
- Imports off macOS bind through rc_host_symbol: the layer's own, a list of
  ABI-identical host functions, libstdc++ by mangled name, otherwise
  unresolved. gen_thunks.py got --host linux; its macOS output is
  byte-identical to before.
- Result on the Pi: "bind-only: ... unresolved 421 slots / 351 symbols"
  (OpenGL 107, libobjc 42, CoreFoundation 37, Cg 29, Bink 16, AppKit 14,
  ApplicationServices 13, Steam 12, the audio frameworks 25, IOKit 9,
  CoreVideo 7, Foundation 6, Accelerate 5, Carbon 2, CoreServices 1, and a
  few libSystem leftovers: _Block_copy, __invert_f4,
  matrix_identity_float4x4, hash_create, hash_search, __sprintf_chk), and
  "init-only: image loaded in 0.085 s, 3487 initializers run in 0.259 s",
  exit 0, on the first run.
- Not established: that the initialisers leave the same state as on macOS;
  only that they ran to the end without calling anything unresolved. The Mac
  app has still not been rebuilt with the shared-file edits.

Next: the shell. An SDL window with an OpenGL context, the seam hooks
(GameBootstrap, GameFrame), OpenGL bound straight to Mesa, the Cg shim on
GL, and stand-ins for the Objective-C and CoreFoundation calls the engine
makes before its first frame.

## Rocksmith 2014: measured pluck-to-TV delay (LG OLED, game mode on)

- Inside the Pi build (`RS_AUDIO_PROBE=1`, cable input to the output buffer):
  about 30 ms (steady readings 28.7–32.1 ms). PipeWire runs the game at
  quantum 128 at 48 kHz.
- End to end, recorded live with the Mac's microphone while muted single
  plucks were played at the tuner: the three cleanest events gave 114, 122 and
  123 ms from the string to the TV's sound. Nine usable plucks had a median of
  203 ms (114–360 ms); the long ones are notes that rang on or were blurred by
  the tuner's reverb, so the clean events are the better figure.
- The rest of the Pi path is small: the HDMI output buffer held 126–195
  frames (3–4 ms) while the game ran (`/proc/asound/card*/pcm*p/sub0/status`),
  and the cable capture runs with 128-frame periods in a 512-frame buffer
  (up to about 10 ms).
- So roughly 75–85 ms is inside the TV even in game mode. Next: check the
  TV's AV-sync and sound-processing settings, compare with the sound going
  somewhere other than the TV's speakers, and try `LatencyBuffer=2`.


## Moved to game2pi-rs-rearmed, 2026-12-04

The build had lived in ignored spike scripts in my rs-rearmed checkout
(build/linux/build-game.sh and link.sh), and the custom-song hook,
shims/linux/rs_cdlc.c, was never committed. Now:

- rs_cdlc.c is commit f57e6b2 on the fork's topic branch linux/custom-songs.
  game2pi is linux-arm64 (20d5ffd) with that branch merged: exactly the code
  of the binary I played under ES-DE (sha256 859d442e…), which was
  linux-arm64 plus the then-uncommitted file.
- tools/build.py does what the spike scripts did. The target tables and the
  thunks it generates were byte-identical to the spike's, and its first build
  matched the played binary in everything but debug information (build
  paths): .text, .rodata and .data identical. Installed as f0f00d8c.
- Title folder: /srv/GAMES/Rocksmith 2014.game. Decided with me: the game's
  data (6.5 GB) lives in game/ inside it, written to by the game, and custom
  songs are dropped into game/dlc. Profiles in $SAVES/steam-userdata
  (RS_STEAM_DATA_DIR). The DLC list and stub mode moved from the old
  launcher's environment into game/.rearmed/steam_shim.ini, so the list is
  not in this repository.
- The old launcher's debugging settings (DW_AUDIO_LOG, MESA_DEBUG, core
  dumps) were dropped; game2pi-launcher supplies the controller mapping
  (the same one) and the one-game lock.
- ES-DE had no art for it; Pegasus's art came from the Steam store page
  (app 221680).
