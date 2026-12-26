#!/usr/bin/env bash
# Reconstruye todos los recursos. PY = python con bpy, o "blender -b -P" si usas Blender instalado.
set -e; cd "$(dirname "$0")"; PY=${PY:-python3}
mkdir -p ../assets
if [ "$1" = "mundo" ]; then      # mundo abierto: módulos, texturas y sectores (usa las texturas de 04)
  [ -f datos/tex_revoque.png ] || $PY 04_texturas.py; P="arena calle casas centro ciudad costa industria natura puentes"; mkdir -p ../assets/mundo
  $PY 09_modulos.py $P; $PY 10_texturas_mundo.py; $PY 11_mundo.py --vista
  cd ../herramientas; for f in $P; do node comprimir.mjs ../assets/mundo/mod_$f.glb /tmp/mod_$f.glb && mv /tmp/mod_$f.glb ../assets/mundo/mod_$f.glb; done; exit
fi
if [ "$1" = "fracturas" ]; then      # trozos para la destrucción, a partir de modulos_*.blend y plaza.blend
  D=../assets/mundo/fracturas; mkdir -p $D; $PY 12_fracturas.py; cd ../herramientas; for f in $D/*.glb; do node comprimir.mjs $f /tmp/fractura.glb && mv /tmp/fractura.glb $f; done; exit
fi
[ "$1" = "plaza" ] || { $PY 01_heroe.py; $PY 02_pintar.py; $PY 03_animar_exportar.py; }
[ "$1" = "heroe" ] || { $PY 04_texturas.py; $PY 05_plaza.py; $PY 06_efectos.py; }
cd ../herramientas; case "$1" in heroe) L=heroe;; plaza) L="plaza objetos";; *) L="heroe plaza objetos";; esac      # solo lo recién exportado
for f in $L; do [ -f ../assets/$f.glb ] && node comprimir.mjs ../assets/$f.glb /tmp/$f.glb && mv /tmp/$f.glb ../assets/$f.glb; done
