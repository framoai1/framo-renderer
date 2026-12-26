DAILY BUILD KIT  (Dec 13 final design, 27 s ready)   -- MV, WL, FL (FactLoop), MB (MindBond)
=====================================================================================
Only needs: python3 (stdlib only: NO PIL, NO numpy), ffmpeg/ffprobe static, and a browser for
the HTML->PNG sheet screenshot (every MyCo job has the browser agent). Never post to social media.

TIMING (from Dec 14)  -> DUR=27 is the DEFAULT (DUR=25 reproduces the Dec 13 files exactly)
  27 s total = +1 s on the text slide right after the opening question slide (the answer slide)
             + 1 s on the last slide before Follow Us.
  "Please Follow Us" is the LAST slide and lasts only 1 s in EVERY brand. FactLoop MUST have it
  (design/mkfl.py now has it as panel 7). Exact slide lengths live in bin/timing.py:
    MV/WL (hard cuts):  question 4 | answer 5 | heading 4 | tip1 4 | tip2 4 | last line 5 | Follow Us 1
    FL  (crossfades) :  hook 2.1 | question 4.4 | answer 5.2 | head 4.2 | tip1 4.2 | tip2 4.7 | last 5.8 | Follow Us 1 (fades in at 26.0)
    MB  (crossfades) :  hook 2.1 | question 4.2 | answer 4.7 | head 4.2 | tip1 4.1 | tip2 4.1 | last 7.2 | Follow Us 1 (fades in at 26.0)
  (crossfade lengths include the overlap; music = media/mus27.wav, fades out at 25.6 s)

LAYOUT
  bin/      bgen.py (MV/WL sheet html)  flgen.py (FL)  mbgen.py (MB)  mkbw.py (FL/MB footage sheet)
            render_rv.sh (MV/WL image video)  rx.py (FL/MB image video)  stock.sh (footage variant, all brands)
            reencode.sh (final upload encode)  selftest.sh  mku2.py (html -> .u2)  timing.py  env.sh  mb_ff.txt
  design/   mkmv_fl2.py mkwl_fl2.py mkfl.py mksheet.py logos/ logo_url_*.txt
  specs/dec13/{mv,wl,fl,mb}{1,2,3}.py   = the 12 Dec 13 texts/photos (copy + edit for a new day)
  media/    mus27.wav mus25.wav badge_none.ass fonts/ logos_mv/ logos_wl/
  clips/    mv.mp4 wl.mp4 fl.mp4 mb.mp4  (Dec 13 stock clips, lightly compressed, no audio; any clip works, short clips are auto slowed to cover 27 s)
  fixtures/ ready 27 s sheets to test without a browser: mv1_all.png wl1_all.png fl1_sheet.png fl1_bw.png mb1_sheet.png mb1_bw.png
  orig_scripts/  the original Dec 12/13 scripts, reference only (not needed to build)

STEP 0  restore ffmpeg (Drive, googledrive account aftabjehan666) into /workspace/bin
  download file 1LO8MlhIfdPT_69qAalYHsljhs_tpPAFs -> /workspace/bin/ffmpeg.xz   (GET /files/<id>?alt=media)
  download file 1MhsR0sWUQLKTGK72YqcGBc8VYWW0bKRq -> /workspace/bin/ffprobe.xz
  cd /workspace/bin && xz -d -f ffmpeg.xz ffprobe.xz && chmod +x ffmpeg ffprobe && ./ffmpeg -version | head -1
  (if xz is missing: python3 -c "import lzma,sys;open(sys.argv[2],'wb').write(lzma.open(sys.argv[1]).read())" ffmpeg.xz ffmpeg)
  Scripts use /workspace/bin/ffmpeg by default (or set FF=... FP=...).

STEP 1  extract the kit  (Drive uploads are limited to 25 MB, so the tar.gz is stored in 3 parts)
  from Drive folder 1Kbw0Zq-1uDxFuZlUKB0V9x2kPLNmKGbe download (GET /files/<id>?alt=media) all files named
     "DAILY BUILD KIT (Dec 13, 27s ready).tar.gz.part1of3" .. part3of3   into /workspace
  cd /workspace && cat "DAILY BUILD KIT (Dec 13, 27s ready).tar.gz.part"?of3 > kit.tar.gz && tar xzf kit.tar.gz   # -> /workspace/dailykit
  export KIT=/workspace/dailykit DUR=27 ; W=/workspace/work ; O=/workspace/out ; mkdir -p $W $O

STEP 2  write today's specs (copy specs/dec13/<k>.py, change texts, Pexels photo id PID/id, pos)
  MV/WL spec: SRC/MARK/LOGOF lines stay; c=dict(...) ; LOOP list is ignored in 27 s mode.
  FL spec: c=dict(k,n,id,pos,q,ans,answ,ans2,head,r1,r2,hi,last)  (handle @FactLoop automatic)
  MB spec: PID='...'; c=dict(k,n,badge,q,ans,answ,ans2,head,r1,r2,hi,last)

STEP 3  sheet HTML (python, no PIL)
  for k in mv1 mv2 mv3 wl1 wl2 wl3; do python3 $KIT/bin/bgen.py  $KIT/specs/dec13/$k.py $W/$k; done   # -> all.html/all.u2
  for k in fl1 fl2 fl3;             do python3 $KIT/bin/flgen.py $KIT/specs/dec13/$k.py $W/$k; done   # -> sheet.html/.u2, bw.html/.u2
  for k in mb1 mb2 mb3;             do python3 $KIT/bin/mbgen.py $KIT/specs/dec13/$k.py $W/$k; done
STEP 4  sheet PNG (browser agent): open each html (or the .u2 file's content = a data: URL; e.g. load it on example.com
  and navigate to it) at width 1280, wait for the page
  title "SHEET READY" (needs internet: Google Fonts + Pexels photo + logo), full-page screenshot:
     MV/WL  $W/<k>/all.html   -> $W/<k>/all.png    must be 1280x27200 (17 panels)
     FL/MB  $W/<k>/sheet.html -> $W/<k>/sheet.png  must be 1280x13600 (8 panels, 8th/last panel = Please Follow Us)
     FL/MB  $W/<k>/bw.html    -> $W/<k>/bw.png     must be 1280x25600 (only for the footage variant)
  check size: $FP -v error -show_entries stream=width,height -of csv=p=0 $W/<k>/all.png

STEP 5  render (image variant)  ~2-4 min each.  Run renders ONE AT A TIME (parallel renders get killed: 4 GB RAM)
  bash $KIT/bin/render_rv.sh $W/mv1/all.png $O/mv1_raw.mp4 mv        # MV  (wl for WealthLoop)
  bash $KIT/bin/render_rv.sh $W/wl1/all.png $O/wl1_raw.mp4 wl
  python3 $KIT/bin/rx.py $W/fl1/sheet.png $O/fl1_raw.mp4 fl          # FactLoop
  python3 $KIT/bin/rx.py $W/mb1/sheet.png $O/mb1_raw.mp4 mb          # MindBond
STEP 5b render (stock-footage variant): bash stock.sh <sheet16> <clip> <start_s> <brand> <out>
  bash $KIT/bin/stock.sh $W/mv1/all.png $KIT/clips/mv.mp4 0 mv $O/mv1_ft_raw.mp4
  bash $KIT/bin/stock.sh $W/wl1/all.png $KIT/clips/wl.mp4 0 wl $O/wl1_ft_raw.mp4
  bash $KIT/bin/stock.sh $W/fl1/bw.png  $KIT/clips/fl.mp4 0 fl $O/fl1_ft_raw.mp4
  bash $KIT/bin/stock.sh $W/mb1/bw.png  $KIT/clips/mb.mp4 0 mb $O/mb1_ft_raw.mp4

STEP 6  final encode (exact upload settings) + check 27.0 s
  for f in $O/*_raw.mp4; do bash $KIT/bin/reencode.sh $f ${f%_raw.mp4}.mp4; done
  = ffmpeg -i in -c:v libx264 -preset slow -crf 18 -profile:v high -level 4.0 -pix_fmt yuv420p -colorspace bt709
    -color_primaries bt709 -color_trc bt709 -color_range tv -r 30 -g 60 -c:a aac -ar 44100 -ac 2 -b:a 128k -movflags +faststart out
  every output: 1080x1350, 30 fps, duration 27.0 s (prints via ffprobe).

QUICK SELF-TEST without browser (uses fixtures/):
  bash $KIT/bin/selftest.sh /tmp/kitout            # 1 image video per brand + re-encode, prints size/fps/duration (~10 min)
  bash $KIT/bin/selftest.sh /tmp/kitout footage    # + 1 footage video per brand (~25 min total)
  ("Fontconfig error: Cannot load default config file" is harmless: fonts load from media/fonts)
FIX Dec 14 (progress bar): MV/WL progress bar now has 7 segments = 7 real slides in the 27 s format
  (design/mkmv_fl2.py + mkwl_fl2.py line 49: range(8) -> range(7)). The old 8th segment belonged to the
  dropped "NOW YOU KNOW" loop panel, so on Follow Us the last segment stayed grey. Now all 7 are full on
  Follow Us. Check after building a sheet: grep -o 'class=seg' work/<k>/all.html | wc -l  -> must be 7.

UPDATE 23 Dec 2026 (owner): handles fixed in kit defaults -> FactLoop "@FactLoop" (F and L capital, no 80), MindBond "@MindBond". Never use @factloop80 or @themindbond.
Clear picture rule: card picture must show the WHOLE subject clearly, placed higher, never hidden behind the text box/overlay (MV, WL, FL, MB).

UPDATE 24 Dec 2026 (owner, FINAL - replaces the morning "header on the photo" note) - MV + FL LAID OUT EXACTLY LIKE WL / MB:
  The photo starts at the VERY TOP EDGE of the frame (no dark empty strip above it) and the header row
  (brand logo + name on the left, orange series badge "LOVE TIP #n" / "FACT #n" on the right) sits at 44 px
  ON the photo, the same as WealthLoop and MindBond.
     MV: photo top:0, height 880, mask 78%  (identical to WL)   header top 44   logo image overlay 60:44
     FL: full-bleed photo (inset:0, like MB)                     header top 44
  This is now the DEFAULT (spec key ptop=0). Never push the photo down / leave a dark strip above it again.
  Files (download these over the kit copies; they replace the Dec 14 tar and this morning's 24 Dec copies):
     design/mkmv_fl2.py (FINAL 24 Dec) -> ptop default 0 = WL-style photo (top:0 h880) + header 44
     design/mkfl.py     (FINAL 24 Dec) -> ptop default 0 = full-bleed photo + header 44 (keeps @FactLoop fix)
     bin/render_rv.sh   (FINAL 24 Dec) -> logo overlay 60:44 for MV and WL (HDRY default 44)
     bin/stock.sh       (FINAL 24 Dec) -> logo overlay y ${HDRY:-44} for every brand
     bin/mbgen.py       (FINAL 24 Dec) -> MB forces its own full-bleed photo (it reuses mkmv_fl2 card); keeps @MindBond
  The daily launcher must NOT replace the photo style itself; just build with bgen/flgen/mbgen.
  Check after building:  grep -c 'top:44px;left:60px;right:60px' work/mv1/all.html work/fl1/sheet.html  (>=1 each)
                          grep -o 'top:114px;left:60px\|top:134px;left:60px' work/*/*.html   -> must print NOTHING
  Old morning variant only if ever asked: spec ptop=70 (MV, render with HDRY=114) / ptop=90 (FL).
