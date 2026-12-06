#!/bin/bash
# usage: master.sh in.wav out.wav   -> about -14 LUFS, peaks limited near -1.5 dBTP
IN=$1; OUT=$2
PRE="acompressor=threshold=-20dB:ratio=3:attack=5:release=250:makeup=8dB"
I=$(ffmpeg -hide_banner -i $IN -af "$PRE,alimiter=limit=0.6:attack=2:release=60:level=false,ebur128" -f null - 2>&1 | grep -E "^\s+I:" | tail -1 | awk '{print $2}')
G=$(python3 -c "print(-14-($I))")
I2=$(ffmpeg -hide_banner -i $IN -af "$PRE,volume=${G}dB,alimiter=limit=0.6:attack=2:release=60:level=false,ebur128" -f null - 2>&1 | grep -E "^\s+I:" | tail -1 | awk '{print $2}')
G2=$(python3 -c "print($G+(-14-($I2)))")
ffmpeg -hide_banner -y -i $IN -af "$PRE,volume=${G2}dB,alimiter=limit=0.6:attack=2:release=60:level=false" -ar 48000 $OUT 2>/dev/null
ffmpeg -hide_banner -i $OUT -af ebur128=peak=true -f null - 2>&1 | grep -E "^\s+(I|LRA|Peak):" | tail -3
