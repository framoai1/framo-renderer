# Dec 24 (final): logo overlay y = ${HDRY:-44} for MV and WL alike (MV full-bleed like WL).
# Stock-FOOTAGE variant: one clip under the design overlay for the whole video.
# usage: bash stock.sh <sheet16.png> <clip.mp4> <ss> <mv|wl|fl|mb> <out.mp4>
#   sheet16.png: >=1280x25600, panels 0-7 = picture area black, 8-15 = picture area white
#     MV/WL: the same all.png used for the image variant.  FL/MB: bw_<k>.png made from mkbw.py.
#   If the clip is shorter than DUR after ss, it is slowed down just enough (setpts) to cover DUR.
set -e
source "$(dirname "$0")/env.sh"
S=$(readlink -f "$1"); CLIP=$(readlink -f "$2"); SS=$3; BR=$4; OUT=$(readlink -f "$5")
case $BR in
  mv) MODE=rv; FFL="scale=1280:1600:force_original_aspect_ratio=increase,crop=1280:1600:(iw-1280)/2:(ih-1600)*0.3";;
  wl) MODE=rv; FFL="scale=1280:-2,crop=1280:880:0:(ih-880)*0.3,pad=1280:1600:0:0:black";;
  fl) MODE=fl; FFL="scale=-2:1600,crop=1280:1600:(iw-1280)*0.45:0,eq=gamma=1.5:contrast=1.15:saturation=1.25";;
  mb) MODE=mb; FFL=$(sed "s/:d=25/:d=$DUR/" $KIT/bin/mb_ff.txt);;
  *) echo "brand?"; exit 1;;
esac
CD=$($FP -v error -show_entries format=duration -of csv=p=0 "$CLIP")
SP=$(python3 -c "r=($DUR+0.2)/($CD-$SS); print('setpts=PTS*%.4f,'%r if r>1 else '')")
T=$(mktemp -d /tmp/stk_XXXX)
read -a PAN <<< "$(python3 $KIT/bin/timing.py $MODE $DUR panels)"; read -a DU <<< "$(python3 $KIT/bin/timing.py $MODE $DUR durs)"
N=${#PAN[@]}
for i in $(seq 0 $((N-1))); do k=${PAN[$i]}
  $FF -v error -y -i $S -vf "crop=1280:1600:0:$((k*1600)),format=gbrp" $T/b$i.png
  $FF -v error -y -i $S -vf "crop=1280:1600:0:$(((k+8)*1600)),format=gbrp" $T/w$i.png
  $FF -v error -y -i $T/w$i.png -i $T/b$i.png -filter_complex "[0][1]blend=all_mode=subtract,format=gbrp" $T/d$i.png
done
IN=""; FC=""
for i in $(seq 0 $((N-1))); do IN="$IN -loop 1 -framerate 30 -t ${DU[$i]} -i $T/b$i.png"; done
for i in $(seq 0 $((N-1))); do IN="$IN -loop 1 -framerate 30 -t ${DU[$i]} -i $T/d$i.png"; done
if [ $MODE = rv ]; then
  A="";B="";for i in $(seq 0 $((N-1))); do A="$A[$i]"; B="$B[$((i+N))]"; done
  FC="${A}concat=n=$N:v=1:a=0,format=gbrp,setsar=1[B];${B}concat=n=$N:v=1:a=0,format=gbrp,setsar=1[Dd];"
else
  TIM=$(python3 $KIT/bin/timing.py $MODE $DUR tim)
  for g in B D; do
    off=0; [ $g = D ] && off=$N
    for i in $(seq 0 $((N-1))); do FC="$FC[$((i+off))]setsar=1,format=gbrp,fps=30[$g$i];"; done
    prev=${g}0; i=1
    for p in ${TIM//,/ }; do t=${p%%:*}; d=${p##*:}; FC="$FC[$prev][$g$i]xfade=transition=fade:duration=$d:offset=$t[${g}x$i];"; prev=${g}x$i; i=$((i+1)); done
    if [ $g = B ]; then FC="$FC[$prev]format=gbrp[B];"; else FC="$FC[$prev]format=gbrp[Dd];"; fi
  done
fi
C=$((2*N))
IN="$IN -ss $SS -i $CLIP -i $MUS"
if [ $MODE = rv ]; then
  LG=$KIT/media/logos_$BR
  IN="$IN -i $LG/logo100.png -i $LG/logo76.png"
  FC="$FC[$C:v]${SP}fps=30,$FFL,format=gbrp,setsar=1[P];[Dd][P]blend=all_mode=multiply:shortest=1[M];[B][M]blend=all_mode=addition,format=rgba[C0];[C0][$((C+2))]overlay=60:${HDRY:-44}[C1];[C1][$((C+3))]overlay=70:1490,scale=1080:1350:flags=lanczos,format=yuv420p[v];[$((C+1))]afade=t=out:st=$AFST:d=1.4[a]"
else
  FC="$FC[$C:v]${SP}fps=30,$FFL,format=gbrp,setsar=1[P];[Dd][P]blend=all_mode=multiply:shortest=1[M];[B][M]blend=all_mode=addition,scale=1080:1350:flags=lanczos,format=yuv420p[v];[$((C+1))]anull[a]"
fi
$FF -v error -filter_complex_threads 1 -y $IN -filter_complex "$FC" -map "[v]" -map "[a]" -t $DUR -r 30 -threads 2 -c:v libx264 -preset medium -crf 20 -pix_fmt yuv420p -c:a aac -b:a 192k -movflags +faststart "$OUT"
rm -rf $T; echo "done $OUT"
