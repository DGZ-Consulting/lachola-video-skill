# lachola-video-skill

Skill de Claude Code para editar vídeos de **La Chola** con su marca (ver `README.md`). Lo mantiene DGZ Consulting con
colaboradores. Responde en español; los textos de los vídeos van en italiano.

Este archivo es para quien **mejora la skill**. Para editar un vídeo, la guía es `video-lachola/SKILL.md`.

## Reglas

- **El repo es público.** Nunca subas datos privados: claves o `.env`, datos fiscales o legales del cliente, nombres o
  teléfonos de personas, fotos o vídeos de personas, vídeos en bruto ni renders. El `.gitignore` ya deja fuera `raw/`,
  `trabajo/`, `entrega/`, `revision/` y `hf-*/`.
- **La marca viene del proyecto privado de La Chola** (carpeta `brand/`, la tiene Mirko). No cambies a mano los logos,
  la fuente ni los motivos de `video-lachola/marca/`. Si falta o cambia algo, pídeselo a Mirko, que lo actualiza con
  `herramientas/sincronizar-marca.sh`. Los textos de `MARCA.md` y `marca.json` sí se pueden mejorar, con su OK.
- **Las mejoras entran por Pull Request desde tu copia (fork).** El repo es público y solo DGZ Consulting puede subir
  cambios a él directamente. Tú trabajas en tu copia, con tu cuenta de GitHub, y Mirko revisa y fusiona tus cambios.
  - Una vez, en la carpeta donde lo instalaste (`~/lachola-video-skill`), con la [CLI de GitHub](https://cli.github.com)
    (`brew install gh` y `gh auth login`):
    ```bash
    gh repo fork --remote
    ```
    Eso crea tu copia en GitHub. `origin` pasa a ser tu copia, y `upstream` el repo de DGZ.
  - Para cada mejora, una rama nueva que parte de lo último publicado:
    ```bash
    git fetch upstream && git switch -c mejora/<tema> upstream/main
    ```
  - Para proponerla (después de probarla):
    ```bash
    git push -u origin mejora/<tema> && gh pr create --repo DGZ-Consulting/lachola-video-skill --fill
    ```
  - Para ponerte al día cuando Mirko fusione algo: `git switch main && git pull upstream main`.
  - Nunca trabajes directamente en `main`.
- **Commits:** una frase en español que diga qué cambia, sin prefijos tipo `feat:`.
- `plantillas/build.py` usa solo la biblioteca estándar de Python (nada de `pip install`) y tiene que funcionar con el
  `python3` del Mac. Ejecútalo siempre con `python3 -I`.
- HyperFrames manda: antes de tocar el HTML de una composición, carga la skill `hyperframes` y respeta su contrato.

## Probar un cambio (siempre, antes de subirlo)

Tus cambios se aplican al momento en tu Claude, porque `~/.claude/skills/video-lachola` apunta a este repo. Para probar sin
material real, crea un vídeo con voz italiana fuera del repo:

```bash
mkdir -p ~/prueba-lachola/raw && cd ~/prueba-lachola
say -v Alice "Ciao a tutti! [[slnc 700]] Oggi vi presento il nostro pollo a la brasa. [[slnc 900]] Vi aspettiamo in via Guglielmo Pepe." -o voz.aiff
ffmpeg -v error -y -f lavfi -i "testsrc2=s=1080x1920:r=30:d=9" -i voz.aiff -shortest -c:v libx264 -pix_fmt yuv420p -c:a aac raw/prueba.mp4
```

Después copia `video-lachola/plantillas/video.ejemplo.json` como `video.json`, ajusta los segmentos a ese audio y ejecuta
`python3 -I <repo>/video-lachola/plantillas/build.py video.json`. Antes de abrir el Pull Request, comprueba:
- que `hyperframes check` no da errores (el script no renderiza si los hay);
- que las capturas (`snapshot`) y la hoja de `revision/` se ven bien en 9:16 y 4:5, en `"local": "ristorante"` y en `"caffe"`;
- que el MP4 final da unos −14 LUFS.

En el Pull Request, di qué probaste y qué no.

## Aprender de cada vídeo

Cuando un vídeo real deja una lección (un fallo de whisper, una medida que el cliente pidió cambiar, un corte que sonó
mal), escríbela como una regla corta, con la fecha, en `video-lachola/SKILL.md` o `video-lachola/references/pipeline.md`.
Así el siguiente vídeo ya empieza con ella.

## Ideas pendientes

- Formato 1:1 además de 9:16 y 4:5.
- Más estilos de gancho y de etiquetas, en la línea de la guía de marca (píldora oro, Baloo 2 800 en mayúsculas).
- Modo de clips con música: cortes al ritmo de la pista (detectar los golpes) en vez de a mano.
- Lista de correcciones habituales de whisper para nombres de platos peruanos y calles de Busto Arsizio.
