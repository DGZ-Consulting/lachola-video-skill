# La Chola · skill de vídeo para Claude

Una skill para que **Claude Code** edite vídeos de **La Chola**, el restaurante peruano de Busto Arsizio, con su marca.
Le das el vídeo en bruto y Claude:
- lo corta y le pone subtítulos palabra por palabra;
- añade el gancho, las etiquetas, los zooms y la música;
- cierra con una tarjeta final con el logo, la dirección y el WhatsApp;
- lo entrega en 9:16 (Reels, TikTok, Stories) y 4:5 (feed).

Todo se hace en tu Mac, sin coste por vídeo: FFmpeg, whisper.cpp y [HyperFrames](https://hyperframes.heygen.com).

<p align="center"><img src="docs/ejemplo.jpg" width="560" alt="Tarjeta final del Ristorante y del Caffè"></p>

## Qué necesitas

- Un Mac (con chip Apple o Intel) y unos 3 GB libres.
- Claude Code: la app de Claude (pestaña **Code**) o `claude` en la Terminal, con una cuenta Pro o Max.
- [Homebrew](https://brew.sh).

## Instalar (una vez)

En la Terminal:

```bash
git clone https://github.com/DGZ-Consulting/lachola-video-skill.git ~/lachola-video-skill
```

```bash
~/lachola-video-skill/instalar.sh
```

El instalador:
- pone FFmpeg, whisper.cpp, Node y Python si faltan;
- instala las skills de HyperFrames;
- descarga el modelo de transcripción (unos 1,5 GB);
- enlaza esta skill en `~/.claude/skills/video-lachola`.

Después, **reinicia la app de Claude** para que vea la skill nueva.

## Usar

1. Crea una carpeta para el vídeo y mete el material en `raw/`. Por ejemplo, `~/Video-LaChola/2026-12-pollo-martedi/raw/IN.mp4`.
2. Abre Claude Code en esa carpeta y pide lo que quieres, por ejemplo:
   > Edita raw/IN.mp4 para La Chola: reel de 30 segundos para el Ristorante, con subtítulos en italiano y tarjeta final con WhatsApp.
3. Claude te hace unas preguntas y te propone un plan. Cuando lo apruebas, construye el vídeo y lo revisa. Al final deja los MP4 en `entrega/`.
4. Para cambiar algo, díselo («el gancho más largo», «quita la frase del principio», «versión del Caffè»):
   rehace la versión siguiente en segundos.

## Actualizar

```bash
cd ~/lachola-video-skill && git pull
```

## Qué hay dentro

```
instalar.sh                        instalador para Mac
video-lachola/SKILL.md             instrucciones para Claude (flujo, reglas, revisión)
video-lachola/marca/               kit de marca: MARCA.md, marca.json, logos, fuente Baloo 2, motivos
video-lachola/plantillas/build.py  corta, transcribe, compone y renderiza a partir de un video.json
video-lachola/plantillas/          tarjeta final y video.json de ejemplo
video-lachola/references/          detalles probados: cortes, audio, medidas por formato
video-lachola/scripts/             ayudas para ajustar los cortes a los silencios
herramientas/sincronizar-marca.sh  (DGZ) copia logos, fuente y motivos desde el proyecto privado de La Chola
CLAUDE.md                          reglas para quien mejora la skill
```

## Mejorar la skill

Cualquiera puede proponer mejoras con su cuenta de GitHub. Haz una copia (fork) del repo, crea una rama, prueba el cambio
con un vídeo de prueba y abre un Pull Request: DGZ Consulting lo revisa y lo fusiona. Los pasos y las reglas están en
`CLAUDE.md` (Claude los lee solo si abres Claude Code en esta carpeta).

## Uso y derechos

- **Marca de La Chola** (logos, personaje, motivos, colores y textos de `video-lachola/marca/`): son de La Chola. Solo se
  usan para piezas de La Chola encargadas por DGZ Consulting, y no se pueden reutilizar para nada más.
- **Fuente Baloo 2**: licencia SIL Open Font License (`video-lachola/marca/fuentes/OFL.txt`).
- **HyperFrames** y sus skills son de HeyGen (Apache-2.0). No vienen en este repositorio: las instala `instalar.sh`.
- Skill, plantillas y scripts: © DGZ Consulting.

Hecho por [DGZ Consulting](https://dgzconsulting.com).
