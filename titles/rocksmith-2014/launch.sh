# Rocksmith 2014: RS Re-ARMed, the Mac game's code translated to native arm64
# (archie2x/game2pi-rs-rearmed). Not emulated.
# game/ is the Mac game's data, and the game writes there too: Rocksmith.ini,
# Tmp/, GFxShaders.cache. Custom songs go in game/dlc. The offline Steam
# layer's settings (mode, the DLC list) are in game/.rearmed/steam_shim.ini.
# Profiles go to $SAVES/steam-userdata.
# RS_PAD_SWAP: the pad's accept button is on the right (Switch layout).
# The game has no quit prompt of its own, so Star is pressed twice.
export RS_STEAM_DATA_DIR="$SAVES/steam-userdata"
export RS_PAD_SWAP=1
exec game2pi-quit-on-star 2 ./rs-rearmed --window "$PWD/game" "$PWD/Rocksmith2014_x64_decrypted"
