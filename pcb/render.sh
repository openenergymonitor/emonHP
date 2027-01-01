#!/usr/bin/env bash
# Render 3D views of the emonHP PCB with kicad-cli (KiCad 8+).
#
# Usage: ./render.sh [output_dir] [width] [height]
#   output_dir  defaults to ../renders
#   width       defaults to 1600
#   height      defaults to 1200
#
# Set QUALITY=basic for a quick preview (default: high).

set -euo pipefail

cd "$(dirname "$0")"

PCB=emonHP.kicad_pcb
OUT=${1:-../renders}
W=${2:-1600}
H=${3:-1200}
QUALITY=${QUALITY:-high}

if [[ "$(uname)" == "Darwin" ]]; then
    CLI=${KICAD_CLI:-/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli}
else
    CLI=${KICAD_CLI:-kicad-cli}
fi

if ! command -v "$CLI" >/dev/null 2>&1; then
    echo "> Did not find kicad-cli ($CLI). Set KICAD_CLI to its path." >&2
    exit 1
fi

mkdir -p "$OUT"

render() {
    local name=$1; shift
    echo "> Rendering $OUT/$name.png"
    "$CLI" pcb render "$PCB" -o "$OUT/$name.png" \
        --width "$W" --height "$H" --quality "$QUALITY" "$@" >/dev/null
}

# Plan views (orthographic, transparent background)
render top    --side top    --background transparent
render bottom --side bottom --background transparent

# Angled views
render iso-top    --floor --perspective --rotate '-45,0,30'  --zoom 0.9
render iso-bottom --side bottom --perspective --rotate '-45,0,-30' --zoom 0.9

# Connection callouts on the top plan view, then shrink the plain renders to
# 256-colour PNGs (about a third of the size, transparency kept). Annotation
# runs first so it works from the full-colour top view; annotate.py
# compresses its own output the same way. Both steps need Python 3 with Pillow.
if python3 -c "import PIL" 2>/dev/null; then
    echo "> Annotating $OUT/top-annotated.png"
    python3 annotate.py "$OUT/top.png" "$OUT/top-annotated.png"

    echo "> Compressing renders"
    python3 - "$OUT"/{top,bottom,iso-top,iso-bottom}.png <<'EOF'
import sys
from PIL import Image, features

method = (Image.Quantize.LIBIMAGEQUANT if features.check("libimagequant")
          else Image.Quantize.FASTOCTREE)
for path in sys.argv[1:]:
    Image.open(path).quantize(256, method=method).save(path, optimize=True)
EOF
else
    echo "> Skipping annotation and compression: Python 3 with Pillow not found (pip install pillow)"
fi

echo "> Done"
