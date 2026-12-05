# game2pi-rs-rearmed

Builds Rocksmith 2014 for game2pi, a Raspberry Pi 5 (8 GB, Raspberry Pi OS,
arm64, AMD GPU over PCIe) running Pegasus. The game is bbelgg/rs-rearmed (RS
Re-ARMed): the Mac game's x86-64 code statically translated to C, with a host
of its own. Upstream builds it for macOS; the fork's linux-arm64 branch adds a
Linux host (SDL window, OpenGL on Mesa, ALSA/PipeWire sound and the Real Tone
Cable, a Darwin layer for the game's libSystem calls). Nothing is emulated.

## State (2026-12-04)

- `source/` is a submodule pointing to archie2x-upstream/rs-rearmed, branch
  game2pi: linux-arm64 (on upstream main 03a5d92, v1.18.1) plus
  linux/custom-songs (the song loader accepts custom songs). Not proposed
  upstream. Upstream is at 1.21.0; merging it is in TODO.md.
- Played under the old ES-DE session from the same code. This layout's build
  is installed but not yet started.

## Build and install

- `make build` cross-builds source/ (the project must be clean) with Homebrew
  Clang against the sysroot from GAME2PI_TOOLCHAIN in ~/.config/game2pi/local.mk.
  The game's code is translated from Rocksmith2014_x64_decrypted, the Mac
  game's executable with its Steam wrapper removed (upstream's Mac install,
  decrypt.py, makes it from the Steam Mac download): --image or RS_IMAGE once;
  it is copied to build/input/. Never commit anything made from the game.
  Takes a while: the whole image is translated and compiled. Output: build/stage.
- `make install` copies the stage, the launcher (as `Rocksmith 2014.game`)
  and TODO.md to `/srv/GAMES/Rocksmith 2014.game` on PI_HOST. The previous
  executable is kept as rs-rearmed.previous. game/ and saves are untouched.
- game/ in the title folder is the Mac game's data as upstream's install
  lays it out (static.psarc linked to its rearmed copy, .rearmed/). It was
  copied once by hand from the old ES-DE-era install, and the game
  writes to it (Rocksmith.ini, Tmp/, GFxShaders.cache). Custom songs go in
  game/dlc. The offline Steam layer reads game/.rearmed/steam_shim.ini
  (mode=stub, dlc=<owned app ids>); that list is not kept here.
- Profiles: $SAVES/steam-userdata (RS_STEAM_DATA_DIR in the launcher).
- `make install` also installs the Pegasus entry (titles/rocksmith-2014/
  pegasus.txt) over ssh as the game2pi user. Pegasus's art was copied once
  from the Steam store page; art of our own in titles/rocksmith-2014/art/
  (Pegasus names: boxFront.jpg, logo.png, ...) replaces it.

## Rules

- No patches of our own. Source changes are commits on a topic branch of the
  fork, merged into game2pi.
- Upstream's AGENTS.md applies to the fork: no personal names, home paths or
  host names in its files or commit messages, and no game content.
- No sudo in scripts.
- I test a build before fixes for it are pushed.
- No private information in the repo.
- Commit messages: plain English, short, no Co-Authored-By lines.
- History goes in NOTES.md, newest last.
