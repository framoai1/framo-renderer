# Self-test without browser: builds 1 image video per brand (+ optional footage variant) from fixtures/, re-encodes, prints durations.
# usage: bash selftest.sh <outdir> [footage]     (run renders one at a time: 4 GB RAM is not enough for parallel renders)
set -e
source "$(dirname "$0")/env.sh"
O=$(mkdir -p "$1" && readlink -f "$1"); F=$KIT/fixtures
bash   $KIT/bin/render_rv.sh $F/mv1_all.png   $O/mv1_raw.mp4 mv
bash   $KIT/bin/render_rv.sh $F/wl1_all.png   $O/wl1_raw.mp4 wl
python3 $KIT/bin/rx.py       $F/fl1_sheet.png $O/fl1_raw.mp4 fl
python3 $KIT/bin/rx.py       $F/mb1_sheet.png $O/mb1_raw.mp4 mb
if [ "$2" = footage ]; then
  bash $KIT/bin/stock.sh $F/mv1_all.png  $KIT/clips/mv.mp4 0 mv $O/mv1ft_raw.mp4
  bash $KIT/bin/stock.sh $F/wl1_all.png  $KIT/clips/wl.mp4 0 wl $O/wl1ft_raw.mp4
  bash $KIT/bin/stock.sh $F/fl1_bw.png   $KIT/clips/fl.mp4 0 fl $O/fl1ft_raw.mp4
  bash $KIT/bin/stock.sh $F/mb1_bw.png   $KIT/clips/mb.mp4 0 mb $O/mb1ft_raw.mp4
fi
for f in $O/*_raw.mp4; do bash $KIT/bin/reencode.sh $f ${f%_raw.mp4}.mp4 >/dev/null; done
echo "== results (expect 1080x1350, 30/1, 27.000000) =="
for f in $O/*.mp4; do case $f in *_raw.mp4) continue;; esac
  echo "$(basename $f)  $($FP -v error -select_streams v -show_entries stream=width,height,r_frame_rate -of csv=p=0 $f)  $($FP -v error -show_entries format=duration -of csv=p=0 $f) s"; done
