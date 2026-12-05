#!/bin/sh
# install.sh: copy build/stage and the title files into the title folder on the
# Pi. game/ (the Mac game's data, custom songs included) and saves are not
# touched; the game's data is put there once by hand (see AGENTS.md). The
# previous executable is kept as rs-rearmed.previous.
# Also installs the Pegasus entry (titles/rocksmith-2014/pegasus.txt) and any
# art of our own (titles/rocksmith-2014/art/).
# Settings from ~/.config/game2pi/local.mk (or $GAME2PI_CONFIG): PI_HOST.
set -eu
cd "$(dirname "$0")/.."
cfg=${GAME2PI_CONFIG:-$HOME/.config/game2pi/local.mk}
[ -f "$cfg" ] && . "$cfg"
host=${PI_HOST:-game2pi}
name="Rocksmith 2014"
dest="/srv/GAMES/$name.game"
title=titles/rocksmith-2014
[ -f build/stage/rs-rearmed ] || { echo "install.sh: nothing staged; run make build" >&2; exit 1; }
if ssh "$host" pgrep -x rs-rearmed >/dev/null; then
    echo "install.sh: the game is running on $host; quit it first" >&2; exit 1
fi
# The folder name has a space, so the remote command line quotes it.
ssh "$host" "sh -s -- '$dest'" <<'REMOTE'
set -e
mkdir -p "$1"
cd "$1"
[ ! -f rs-rearmed ] || cp -p rs-rearmed rs-rearmed.previous
REMOTE
rsync -s -lt --chmod=ug+rwx,o+rx build/stage/rs-rearmed "$host:$dest/"
rsync -s -lt --chmod=ug+rw,o+r build/stage/Rocksmith2014_x64_decrypted build/stage/LICENSE \
    build/stage/THIRD_PARTY_NOTICES.md build/stage/SOURCE.txt "$title/TODO.md" "$host:$dest/"
rsync -s -lt --chmod=ug+rw,o+r "$title/launch.sh" "$host:$dest/$name.game"
ssh "$host" "sh -s -- '$dest'" <<'REMOTE'
cd "$1" && sha256sum rs-rearmed | cut -c1-8 && tail -1 SOURCE.txt
[ -d game ] || echo "install.sh: $1/game is missing: copy the Mac game's data there (AGENTS.md)" >&2
REMOTE

# Pegasus (the game2pi account's Flatpak, written over ssh as game2pi). Its art
# was copied once from the Steam store page, when the title moved to game2pi;
# art of our own in $title/art/ (named as Pegasus names it: boxFront.jpg,
# logo.png, ...) replaces it.
meta=.var/app/org.pegasus_frontend.Pegasus/config/pegasus-frontend/metafiles
rsync -s -t --chmod=u=rw,go=r "$title/pegasus.txt" "game2pi@$host:$meta/$name.metadata.pegasus.txt"
if [ -d "$title/art" ]; then
    rsync -s -rt --chmod=Du=rwx,go=rx,Fu=rw,go=r "$title/art/" "game2pi@$host:$meta/media/$name/"
fi
echo "Pegasus: restart it to pick up changes"
