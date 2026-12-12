#!/bin/bash
# Copia la marca de La Chola desde su proyecto privado (carpeta brand/) a la skill de vídeo.
# Solo lo usa DGZ Consulting: el proyecto privado no está en este repo.
# Uso:  herramientas/sincronizar-marca.sh [ruta/a/brand]
#       Por defecto, ../brand (este repo vive en LaChola-Project/video/).
# Copia logos, fuente y motivos. Los colores y textos de marca.json y MARCA.md se cambian a mano:
# el script avisa si la paleta de brand/ tiene colores que marca.json no tiene.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
BRAND="$(cd "${1:-$REPO/../brand}" 2>/dev/null && pwd)" || { echo "No encuentro la carpeta brand/ (${1:-$REPO/../brand})."; exit 1; }
DEST="$REPO/video-lachola/marca"
cambios=0

copia() {  # copia <origen relativo a brand/> <destino relativo a marca/>
  local src="$BRAND/$1" dst="$DEST/$2"
  if [[ ! -f "$src" ]]; then echo "  falta en brand/: $1"; return; fi
  if [[ -f "$dst" ]] && cmp -s "$src" "$dst"; then return; fi
  mkdir -p "$(dirname "$dst")"; cp "$src" "$dst"; echo "  actualizado: $2"; cambios=1
}

echo "== Marca: $BRAND → video-lachola/marca"
for f in la-chola-logo-2048 la-chola-nombre-2048 la-chola-emblema-1024 la-chola-avatar-1080; do
  copia "logo/png/$f.png" "logos/$f.png"
done
for f in la-chola-logo la-chola-nombre la-chola-emblema; do
  copia "logo/svg/$f.svg" "logos/$f.svg"
done
copia "fuentes/Baloo2-Variable.ttf" "fuentes/Baloo2-Variable.ttf"
copia "fuentes/OFL.txt" "fuentes/OFL.txt"
for f in tocapu-negro tocapu-turquesa tocapu-crema franja-aguayo; do
  copia "branding/motivos/$f.svg" "motivos/$f.svg"
done
[[ $cambios == 0 ]] && echo "  sin cambios en logos, fuente ni motivos"

echo "== Paleta"
python3 -I - "$BRAND/branding/paleta-noche-de-brasa.json" "$DEST/marca.json" <<'EOF'
import json, re, sys
try:
    pal = open(sys.argv[1], encoding="utf-8").read()
except FileNotFoundError:
    sys.exit("  no encuentro branding/paleta-noche-de-brasa.json: revisa los colores a mano")
hexes = lambda s: {h.upper() for h in re.findall(r"#[0-9A-Fa-f]{6}", s)}
falta = sorted(hexes(pal) - hexes(open(sys.argv[2], encoding="utf-8").read()))
print("  marca.json tiene todos los colores de la paleta" if not falta else
      "  colores de la paleta que no están en marca.json (revisa si cambiaron): " + ", ".join(falta))
EOF

echo "== Estado del repo"
git -C "$REPO" status --short -- video-lachola/marca || true
echo "Si hay cambios: revisa MARCA.md y marca.json, prueba un vídeo y súbelos (este repo es público: nada privado)."
