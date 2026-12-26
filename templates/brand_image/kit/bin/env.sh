# common settings (sourced). KIT = kit root, FF/FP = ffmpeg/ffprobe, DUR = 27 (default) or 25 (Dec 13 legacy)
KIT=${KIT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}
FF=${FF:-/workspace/bin/ffmpeg}; FP=${FP:-/workspace/bin/ffprobe}
[ -x "$FF" ] || FF=$(command -v ffmpeg); [ -x "$FP" ] || FP=$(command -v ffprobe)
DUR=${DUR:-27}
MUS=${MUS:-$KIT/media/mus$DUR.wav}
AFST=$(python3 -c "print($DUR-1.4)")
