#!/bin/bash
# La Chola · instala la skill de vídeo en un Mac.
# Uso:  ./instalar.sh        (se puede volver a ejecutar: solo instala lo que falte)
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
SKILLS="$HOME/.claude/skills"
MODEL_DIR="$HOME/.cache/hyperframes/whisper/models"
MODEL="$MODEL_DIR/ggml-medium.bin"
MODEL_URL="https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-medium.bin"

paso() { printf '\n== %s\n' "$1"; }

if [[ "$(uname)" != "Darwin" ]]; then
  echo "Este instalador es para Mac."; exit 1
fi

paso "1/5 Homebrew"
if ! command -v brew >/dev/null 2>&1; then
  for b in /opt/homebrew/bin/brew /usr/local/bin/brew; do [[ -x $b ]] && eval "$($b shellenv)"; done
fi
if ! command -v brew >/dev/null 2>&1; then
  echo "Falta Homebrew. Instálalo desde https://brew.sh (pega en la Terminal el comando de su página),"
  echo "y después vuelve a ejecutar ./instalar.sh"
  exit 1
fi
echo "ok: $(brew --version | head -1)"

paso "2/5 FFmpeg, whisper.cpp, Node y Python"
command -v ffmpeg      >/dev/null 2>&1 || brew install ffmpeg
command -v whisper-cli >/dev/null 2>&1 || brew install whisper-cpp
command -v python3     >/dev/null 2>&1 || brew install python
if ! command -v node >/dev/null 2>&1 || [[ "$(node -p 'process.versions.node.split(".")[0]')" -lt 22 ]]; then
  brew install node
fi
echo "ok: ffmpeg $(ffmpeg -version | head -1 | awk '{print $3}') · node $(node -v) · $(python3 --version)"

paso "3/5 Skills de HyperFrames (HeyGen, motor de vídeo)"
npx --yes hyperframes@latest skills update
if [[ ! -f "$SKILLS/hyperframes/scripts/plugin-cli.mjs" ]]; then
  echo "Aviso: no encuentro $SKILLS/hyperframes. Ejecuta 'npx hyperframes skills' y revisa dónde las instala."
fi

paso "4/5 Modelo de transcripción (whisper medium, unos 1,5 GB, solo la primera vez)"
if [[ -s "$MODEL" ]]; then
  echo "ok: ya está en $MODEL"
else
  mkdir -p "$MODEL_DIR"
  curl -L --fail --progress-bar -o "$MODEL.part" "$MODEL_URL"
  mv "$MODEL.part" "$MODEL"
  echo "ok: $MODEL"
fi

paso "5/5 Skill video-lachola"
mkdir -p "$SKILLS"
DEST="$SKILLS/video-lachola"
if [[ -e "$DEST" && ! -L "$DEST" ]]; then
  echo "Ya existe una carpeta $DEST que no es de este repo. Muévela o bórrala y vuelve a ejecutar."; exit 1
fi
ln -sfn "$DIR/video-lachola" "$DEST"
echo "ok: $DEST → $DIR/video-lachola"

printf '\nListo. Abre Claude Code (o la app de Claude, pestaña Code) en una carpeta con el vídeo y pide, por ejemplo:\n'
printf '  «Edita raw/video.mp4 para La Chola: un reel de 30 s con subtítulos y tarjeta final del Ristorante.»\n'
printf 'Para actualizar la skill más adelante:  cd "%s" && git pull\n' "$DIR"
