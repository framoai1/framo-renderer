# MV / WL image variant.  usage: bash render_rv.sh <all.png 1280x27200> <out.mp4> <mv|wl>
# all.png panels: 0-7 text over black picture area, 8-15 same over white, 16 = photo only (from bgen.py sheet)
set -e
source "$(dirname "$0")/env.sh"
SRC=$(readlink -f "$1"); OUT=$(readlink -f "$2"); BR=${3:-mv}
LG=$KIT/media/logos_$BR
# Dec 24 (final): logo overlay at y 44 for BOTH MV and WL (MV photo is full-bleed like WL). Old MV variant: HDRY=114
HDRY=${HDRY:-44}
T=$(mktemp -d /tmp/rv_XXXX)
read -a PAN <<< "$(python3 $KIT/bin/timing.py rv $DUR panels)"; read -a DU <<< "$(python3 $KIT/bin/timing.py rv $DUR durs)"
N=${#PAN[@]}
for i in $(seq 0 $((N-1))); do k=${PAN[$i]}
  $FF -v error -y -i $SRC -vf "crop=1280:1600:0:$((k*1600)),format=gbrp" $T/b$i.png
  $FF -v error -y -i $SRC -vf "crop=1280:1600:0:$(((k+8)*1600)),format=gbrp" $T/w$i.png
  $FF -v error -y -i $T/w$i.png -i $T/b$i.png -filter_complex "[0][1]blend=all_mode=subtract,format=gbrp" $T/d$i.png
done
$FF -v error -y -i $SRC -vf "crop=1280:1600:0:$((16*1600)),scale=2560:3200:flags=lanczos,format=gbrp" $T/photo2x.png
IN=""; for i in $(seq 0 $((N-1))); do IN="$IN -loop 1 -framerate 30 -t ${DU[$i]} -i $T/b$i.png"; done
for i in $(seq 0 $((N-1))); do IN="$IN -loop 1 -framerate 30 -t ${DU[$i]} -i $T/d$i.png"; done
IN="$IN -loop 1 -framerate 30 -t $DUR -i $T/photo2x.png -i $MUS -i $LG/logo100.png -i $LG/logo76.png"
A="";B="";for i in $(seq 0 $((N-1))); do A="$A[$i]"; B="$B[$((i+N))]"; done
P=$((2*N))
FC="${A}concat=n=$N:v=1:a=0,format=gbrp,setsar=1[B];${B}concat=n=$N:v=1:a=0,format=gbrp,setsar=1[Dd];"
FC="$FC[$P]scale=w='2*trunc(640*(1+0.08*t/$DUR))':h='2*trunc(800*(1+0.08*t/$DUR))':eval=frame:flags=bicubic,crop=1280:1600:'(iw-1280)/2':'(ih-1600)*0.25',format=gbrp,setsar=1[P];"
FC="$FC[Dd][P]blend=all_mode=multiply[M];[B][M]blend=all_mode=addition,format=rgba[C0];[C0][$((P+2))]overlay=60:$HDRY[C1];[C1][$((P+3))]overlay=70:1490,ass=$KIT/media/badge_none.ass:fontsdir=$KIT/media/fonts,scale=1080:1350:flags=lanczos,format=yuv420p[v];[$((P+1))]afade=t=out:st=$AFST:d=1.4[a]"
$FF -v error -filter_complex_threads 1 -y $IN -filter_complex "$FC" -map "[v]" -map "[a]" -t $DUR -r 30 -threads 2 -c:v libx264 -preset medium -crf 18 -pix_fmt yuv420p -c:a aac -b:a 192k -movflags +faststart "$OUT"
rm -rf $T; echo "done $OUT"
