#!/usr/bin/env python3
"""Cross-build RS Re-ARMed (Rocksmith 2014) for the Pi on the Mac, and stage it.

Builds whatever source/ has checked out (normally the fork's game2pi branch:
upstream plus the Linux host). The game's code is translated from your own
copy of the Mac game's executable with its Steam wrapper removed
(Rocksmith2014_x64_decrypted, as upstream's Mac install makes it): pass --image
once, or set RS_IMAGE; it is copied to build/input/. Everything made from it
stays under build/ and is never committed.

Steps: upstream's Python tools in build/venv; the target's tables
(targets.py gen) and the import thunks for a Linux host (gen_thunks.py --host
linux); FFmpeg with Bink 2 for aarch64-linux-gnu; the whole image translated
to C (gen_image.py, no skip list) and compiled; then the Linux host compiled
and linked, with the custom-song hook (rs_cdlc.c) in front of sng_verify.
All C is compiled by Homebrew Clang against the Pi's sysroot (GAME2PI_TOOLCHAIN).

Output: build/stage/{rs-rearmed, Rocksmith2014_x64_decrypted, LICENSE,
THIRD_PARTY_NOTICES.md, SOURCE.txt}.
Settings (environment or ~/.config/game2pi/local.mk): GAME2PI_TOOLCHAIN, RS_IMAGE.
"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source"
BUILD = ROOT / "build"
VENV = BUILD / "venv"
STAGE = BUILD / "stage"
IMAGE = BUILD / "input/Rocksmith2014_x64_decrypted"
IMAGE_SHA256 = "3716171942ad3b920853a6e7c330d839d2cacd876058989ece5dfa9f466a3c9d"
TARGET = "mac-x64"
LLVM = Path("/opt/homebrew/opt/llvm/bin")
LLD = Path("/opt/homebrew/bin/ld.lld")


def setting(name):
    if os.environ.get(name):
        return os.environ[name]
    config = Path(os.environ.get("GAME2PI_CONFIG", Path.home() / ".config/game2pi/local.mk"))
    for line in config.read_text().splitlines() if config.exists() else ():
        key, sep, value = line.partition("=")
        if sep and key.strip() == name:
            return value.strip()
    return None


parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("--image", type=Path, default=setting("RS_IMAGE"),
                    help="Rocksmith2014_x64_decrypted from the Mac game; needed once")
parser.add_argument("--jobs", type=int, default=4)
args = parser.parse_args()
toolchain = setting("GAME2PI_TOOLCHAIN")
if not toolchain:
    parser.error("set GAME2PI_TOOLCHAIN (see --help)")
SYSROOT = Path(toolchain).resolve().parents[1] / "sysroot"
CC = [LLVM / "clang", "--no-default-config", "--target=aarch64-linux-gnu", f"--sysroot={SYSROOT}",
      f"--gcc-toolchain={SYSROOT}/usr"]
CXX = [LLVM / "clang++", *CC[1:]]
os.environ["PATH"] = f"{LLVM}:{os.environ['PATH']}"


def run(*command, **kwargs):
    print("Running:", " ".join(map(str, command)), flush=True)
    return subprocess.run([str(part) for part in command], check=True, **kwargs)


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


if not (SYSROOT / "usr/include/SDL2/SDL.h").exists():
    parser.error("the toolchain's sysroot is missing; extract it first (gamepi toolchain/README.md)")
if subprocess.check_output(["git", "-C", SOURCE, "status", "--porcelain", "--untracked-files=no"],
                           text=True).strip():
    parser.error("source/ has uncommitted changes; commit them on a branch first")
if not IMAGE.exists():
    if not args.image:
        parser.error("pass --image on the first build")
    if sha256(args.image) != IMAGE_SHA256:
        parser.error("the image is not the one this build knows (SHA-256 mismatch)")
    IMAGE.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(args.image, IMAGE)

# Upstream's Python tools (capstone for the translator, Ninja).
python = VENV / "bin/python"
if not python.exists():
    run(sys.executable, "-m", "venv", VENV)
    run(python, "-m", "pip", "install", "-q", "-r", SOURCE / "requirements.txt")

# The target's tables and the import thunks, for a Linux host.
run(python, "-I", SOURCE / "tools/targets/targets.py", "gen", "--target", TARGET, BUILD / "target")
run(python, "-I", SOURCE / "tools/ws7/recomp/thunks/gen_thunks.py", IMAGE, BUILD / "thunks.c",
    "--host", "linux")
sng_verify = subprocess.check_output([python, "-I", SOURCE / "tools/targets/targets.py", "addr",
                                      "--target", TARGET, "sng_verify"], text=True).split()[0]

# FFmpeg with the Bink 2 decoder (upstream's script; skipped when up to date).
run(SOURCE / "shims/bink/build-ffmpeg.sh", BUILD / "ffmpeg", "aarch64-linux-gnu",
    env={**os.environ, "RS_LINUX_CC": " ".join(map(str, CC))})
FFMPEG = BUILD / "ffmpeg/aarch64-linux-gnu"

# The game's code: the whole image to C, then compiled into libgame_rc.a.
gen, obj = BUILD / "gen", BUILD / "obj"
gen.mkdir(parents=True, exist_ok=True)
tso = BUILD / "tso-all.txt"
tso.write_text("100000000-110000000\n")
run(python, "-I", SOURCE / "tools/ws7/recomp/build/gen_image.py", IMAGE, gen, "--jobs", args.jobs,
    "--tso-ranges", tso, "--obj-dir", obj, "--cflags=-w -DRC_ABI_TRUST", "--opt=-O2", "--lto=",
    "--prof=", cwd=SOURCE)
# The generated build.ninja is for Apple's clang and libtool: point it at the cross toolchain.
ninja_file = gen / "build.ninja"
text = ninja_file.read_text()
text, n1 = re.subn(r"^cc = .*$", lambda _: "cc = " + " ".join(map(str, CC)), text, count=1, flags=re.M)
text, n2 = re.subn(r"^base = -arch arm64 ", "base = -fsigned-char ", text, count=1, flags=re.M)
text, n3 = re.subn(r"command = rm -f \$out && libtool -static -o \$out \$in",
                   lambda _: f"command = rm -f $out && {LLVM}/llvm-ar rcs $out $in", text, count=1)
if (n1, n2, n3) != (1, 1, 1):
    raise SystemExit(f"gen_image.py's build.ninja changed shape ({n1}, {n2}, {n3}); update build.py")
ninja_file.write_text(text)
run(VENV / "bin/ninja", "-C", gen, "-j", args.jobs)

# The Linux host, linked with the game's code.
R = SOURCE / "tools/ws7/recomp/runtime"
D = SOURCE / "shims/linux/darwin"
P = SOURCE / "shims/platform"
APP = SOURCE / "tools/ws7/recomp/app"
host = BUILD / "host"
shutil.rmtree(host, ignore_errors=True)
host.mkdir()
cflags = ["-fsigned-char", "-fno-strict-aliasing", f"-I{R}", f"-I{D}", f"-I{P}/include", f"-I{APP}",
          f"-I{BUILD / 'target'}", "-O2"]
c_files = [f for f in sorted(R.glob("rc_*.c")) + sorted(R.glob("rc_*.S")) if not f.name.startswith("rc32_")]
c_files += sorted(D.glob("dw_*.c"))
c_files += [APP / "rc_main_linux.c", APP / "seam_platform.c", P / "src/rsp_engine.c", P / "src/rsp_config.c",
            P / "src/rsp_paths.c", P / "src/rsp_logic.c", P / "src/rsp_host_linux.c",
            BUILD / "target/rc_target.c", APP / "host_gl_linux.c", APP / "host_window_linux.c",
            APP / "host_audio_linux.c"]
for f in c_files:
    run(*CC, *cflags, "-Wall", "-Wno-unused", "-c", f, "-o", host / (f.stem + ".o"))
run(*CC, *cflags, "-w", "-c", BUILD / "thunks.c", "-o", host / "thunks.o")
run(*CC, *cflags, f"-I{SOURCE / 'tools/ws7/recomp/overrides'}", "-Wall", "-c",
    SOURCE / "shims/linux/rs_cdlc.c", "-o", host / "rs_cdlc.o")
CG = SOURCE / "shims/cg"
for f in ("cg_shim", "arb_parse", "arb_glsl"):
    run(*CXX, "-std=c++17", "-O2", "-fsigned-char", f"-I{CG}/src", f"-I{CG}", f"-I{SOURCE / 'shims/include'}",
        "-w", "-c", CG / f"src/{f}.cpp", "-o", host / f"cg_{f}.o")
run(*CC, "-O2", "-fsigned-char", f"-I{FFMPEG}/include", f"-I{SOURCE / 'shims/bink'}", "-Wall",
    "-Wno-unused", "-c", SOURCE / "shims/bink/bink_shim.c", "-o", host / "bink_shim.o")
for f in ("shim", "interfaces"):
    run(*CXX, "-std=c++17", "-O2", "-fsigned-char", "-fno-exceptions", "-fvisibility=hidden", "-Wall",
        "-Wno-unused-parameter", "-c", SOURCE / f"shims/steam/src/{f}.cpp", "-o", host / f"steam_{f}.o")
run(*CC, f"--ld-path={LLD}", "-Wl,-z,max-page-size=65536", "-rdynamic", *sorted(host.glob("*.o")),
    obj / "libgame_rc.a", FFMPEG / "lib/libavformat.a", FFMPEG / "lib/libavcodec.a",
    FFMPEG / "lib/libavutil.a", f"-Wl,--wrap=F_{sng_verify}", "-Wl,--no-as-needed", "-lstdc++", "-lz",
    "-lm", "-ldl", "-lpthread", "-lGL", "-lEGL", "-lSDL2", "-lasound", "-o", BUILD / "rs-rearmed")

shutil.rmtree(STAGE, ignore_errors=True)
STAGE.mkdir(parents=True)
shutil.copy2(BUILD / "rs-rearmed", STAGE / "rs-rearmed")
shutil.copy2(IMAGE, STAGE / IMAGE.name)
for name in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
    shutil.copyfile(SOURCE / name, STAGE / name)
head = subprocess.check_output(["git", "-C", SOURCE, "rev-parse", "HEAD"], text=True).strip()
(STAGE / "SOURCE.txt").write_text(f"https://github.com/archie2x-upstream/rs-rearmed\ngame2pi {head}\n")
print("Staged:", STAGE)
