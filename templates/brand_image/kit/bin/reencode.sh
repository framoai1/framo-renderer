# final upload encode. usage: bash reencode.sh <in.mp4> <out.mp4>
set -e
source "$(dirname "$0")/env.sh"
$FF -v error -y -i "$1" -c:v libx264 -preset slow -crf 18 -profile:v high -level 4.0 -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv -r 30 -g 60 -c:a aac -ar 44100 -ac 2 -b:a 128k -movflags +faststart "$2"
$FP -v error -show_entries format=duration:stream=codec_name,width,height,r_frame_rate -of compact "$2"
