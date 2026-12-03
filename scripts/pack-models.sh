#!/usr/bin/env bash
# Shrinks the game's 3D models with gltfpack (meshoptimizer, https://github.com/zeux/meshoptimizer).
#   scripts/pack-models.sh <source folder> <packed folder> [keep-pictures] [extra gltfpack options, e.g. -vnf]
#   (the packed folder may be the source folder itself: each file is then packed in place)
# Every <source>/*.glb is written again to <packed>/ with the same name:
#   - geometry squeezed with EXT_meshopt_compression (three.js reads it with MeshoptDecoder),
#   - pictures (textures) turned into WebP, unless keep-pictures is given,
#   - names, materials, extras, every vertex attribute and animations kept exactly (-kn -km -ke -kv -ac -af 0),
#   - positions and texture coordinates kept as plain numbers (-vpf -vtf), so code that reads them sees the same values.
# Run it again after Blender writes a model. The native gltfpack (needed for WebP) is downloaded once into
# .cache/gltfpack/ (Linux, macOS or Windows Git Bash); set GLTFPACK=/path/to/gltfpack to use your own.
set -euo pipefail
SRC=${1:?source folder}; OUT=${2:?packed folder}; shift 2
TEX=(-tw); EXTRA=()
for a in "$@"; do if [ "$a" = keep-pictures ]; then TEX=(); else EXTRA+=("$a"); fi; done
VER=v1.3
root=$(cd "$(dirname "$0")/.." && pwd)
GP=${GLTFPACK:-}
if [ -z "$GP" ]; then
  case "$(uname -s)" in Linux) os=ubuntu exe=gltfpack ;; Darwin) os=macos exe=gltfpack ;; *) os=windows exe=gltfpack.exe ;; esac
  GP="$root/.cache/gltfpack/$VER/$exe"
  if [ ! -x "$GP" ]; then
    mkdir -p "$(dirname "$GP")"
    curl -sSL -o "$GP.zip" "https://github.com/zeux/meshoptimizer/releases/download/$VER/gltfpack-$os.zip"
    unzip -o -q "$GP.zip" -d "$(dirname "$GP")" && rm "$GP.zip" && chmod +x "$GP"
  fi
fi
mkdir -p "$OUT"
before=0; after=0
for f in "$SRC"/*.glb; do
  n=$(basename "$f"); a=$(wc -c < "$f"); tmp="$OUT/.packing-$n"
  "$GP" -i "$f" -o "$tmp" -cc -kn -km -ke -kv -ac -af 0 -vpf -vtf ${TEX[@]+"${TEX[@]}"} ${EXTRA[@]+"${EXTRA[@]}"} 2>&1 | grep -v "^Warning: file uses quantized geometry" || true
  mv "$tmp" "$OUT/$n"
  b=$(wc -c < "$OUT/$n"); before=$((before + a)); after=$((after + b))
  printf '%-40s %9d -> %9d bytes\n' "$n" "$a" "$b"
done
printf 'total %d -> %d bytes (%d%% smaller)\n' "$before" "$after" $(( before > 0 ? 100 - after * 100 / before : 0 ))
