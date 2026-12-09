#!/bin/bash
# IG=1 -> versione Reel Instagram (scheda ridotta al 90% e alzata, fuori dalle fasce coperte dall'interfaccia)
# uso: [SEC=3.2] mkvid.sh out.mp4 img1 img2 ...   (SEC = secondi per pagina, dissolvenza 0,4 s)
SEC=${SEC:-3.2}; STEP=$(python3 -c "print(round($SEC-0.4,2))")
out=$1; shift; n=$#; i=0; args=""; 
python3 - "$@" <<'P'
import sys, os
from PIL import Image, ImageFilter
for k,f in enumerate(sys.argv[1:]):
    s=Image.open(f).convert('RGB')
    bg=s.resize((1536,1920)).crop((228,0,1308,1920)).filter(ImageFilter.GaussianBlur(45))
    if os.environ.get('IG'):
        c=s.resize((972,1215),Image.LANCZOS);bg.paste(c,(54,190))
    else:
        bg.paste(s,(0,285))
    bg.save(f'/tmp/ref/v{k}.png')
P
for ((k=0;k<n;k++)); do args="$args -loop 1 -t $SEC -i /tmp/ref/v$k.png"; done
fc=""; prev="[0]"; off=$STEP
for ((k=1;k<n;k++)); do lab="[x$k]"; [ $k -eq $((n-1)) ] && lab=",format=yuv420p,fps=30[v]"; fc="$fc$prev[$k]xfade=transition=fade:duration=0.4:offset=$off$lab"; [ $k -lt $((n-1)) ] && fc="$fc;"; prev="[x$k]"; off=$(python3 -c "print(round($off+$STEP,2))"); done
ffmpeg -v error -y $args -filter_complex "$fc" -map "[v]" -c:v libx264 -preset veryfast -crf 20 -movflags +faststart $out
