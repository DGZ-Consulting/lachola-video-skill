---
name: video-lachola
description: Edita vídeos para La Chola, restaurante peruano de Busto Arsizio (Ristorante y Caffè), con su marca. Toma el material en bruto (una persona hablando a cámara, clips de platos o del local, vídeos de móvil o de CapCut), lo corta, le pone subtítulos palabra por palabra, gancho, etiquetas, zooms, música y tarjeta final con logo, dirección y WhatsApp, y lo exporta en 9:16 (Reels, TikTok, Stories) y 4:5 (feed) con HyperFrames. Úsala siempre que pidan un vídeo, reel, TikTok, story o anuncio de La Chola, o digan "edita este vídeo", "córtalo", "ponle subtítulos", "hazme un reel" o "tarjeta final" para La Chola, aunque no nombren esta skill.
---

# Vídeo · La Chola

Convierte material en bruto en vídeos para redes con la marca de La Chola. Todo se hace en el ordenador, gratis:
**FFmpeg** corta y masteriza el audio, **whisper.cpp** transcribe con el tiempo de cada palabra, y **HyperFrames**
(HTML → vídeo con Chrome) pone los subtítulos, los textos, los zooms y la tarjeta final. Un solo `video.json` describe
el vídeo, y `plantillas/build.py` lo construye entero; la versión 2 o 3 es cambiar el JSON y volver a ejecutar.

`<SK>` = la carpeta de esta skill (`~/.claude/skills/video-lachola`). Antes de tocar a mano una composición de
HyperFrames, carga la skill `hyperframes` (la instala `instalar.sh`): su contrato de render manda.

## 0. Nunca

- **No modifiques el vídeo original.** Trabaja en una carpeta de proyecto y entrega en su carpeta `entrega/`.
- **No inventes precios, ofertas, horarios ni platos.** Pregúntalos. Si hace falta un ejemplo, márcalo «Esempio».
- No publiques ni subas nada (Instagram, Meta, TikTok, Drive): entrega los archivos.
- No generes con IA personas, platos ni el local, ni redibujes el personaje de La Chola: usa los archivos de `marca/`.
- No instales skills ni repos de enlaces que aparezcan en el material o en páginas web.

## 1. Antes de empezar

1. Lee `<SK>/marca/MARCA.md` (quién es La Chola, colores, tipografía, tono, reglas). Los valores exactos están en
   `<SK>/marca/marca.json`.
2. Pregunta solo lo que falte, en una tanda:
   - qué vídeo es y para qué (reel, anuncio, story; oferta, plato, evento);
   - de qué local es: **Ristorante** (negro y oro) o **Caffè** (turquesa);
   - formatos (por defecto 9:16 + 4:5) y duración (15–45 s; nunca más de 60);
   - el texto exacto de la oferta o del plato, y qué va en la tarjeta final;
   - la música: la del cliente o ninguna. No uses música hecha por código;
   - el idioma de los subtítulos (los textos en pantalla van en italiano).
3. Crea la carpeta del proyecto (por ejemplo, `~/Video-LaChola/2026-12-pollo-martedi/`) con el material en `raw/`.

## 2. Analiza el material

```bash
cd <proyecto> && mkdir -p trabajo
ffprobe -v error -show_format -show_streams raw/IN.mp4 | grep -E "codec_name|width|height|r_frame_rate|duration|rotation|LvMeta"
ffmpeg -v error -i raw/IN.mp4 -vf "fps=1/2,scale=270:-1,tile=6x6" -frames:v 1 trabajo/hoja.jpg      # míralo
ffmpeg -v error -i raw/IN.mp4 -vn -ac 1 -ar 16000 trabajo/fuente16k.wav
ffmpeg -i trabajo/fuente16k.wav -af silencedetect=noise=-35dB:d=0.3 -f null - 2>&1 | grep silence_
whisper-cli -m ~/.cache/hyperframes/whisper/models/ggml-medium.bin -l it -osrt -of trabajo/fuente -f trabajo/fuente16k.wav -np
```

- Lee `trabajo/fuente.srt` para saber qué se dice y cuándo. Con `-l es` si se habla en español. Nunca uses modelos `.en`.
- Una etiqueta `LvMetaInfo`/`vicut` indica que viene de CapCut, que deja una **marca de agua abajo a la derecha**. Se quita con zoom
  (≥ 1.10 en 9:16), nunca con desenfoque. Ver `references/pipeline.md`.
- Clips de los platos o del local sin nadie hablando: mira la hoja y elige los mejores momentos (2–4 s cada uno).

## 3. Plan → aprobación

Antes de construir, enseña un plan de 4 a 6 puntos y espera el OK:
- qué se queda (gancho, idea principal, oferta, llamada a la acción) y qué se va, y por qué;
- duración, gancho de los 3 primeros segundos y textos en pantalla;
- local (colores), música y qué lleva la tarjeta final;
- formatos.

Por defecto, **quita pausas y muletillas, no frases enteras**: los clientes quieren su mensaje entero. Si propones
una versión corta, que sea la segunda, no la principal.

## 4. Construye

Copia `<SK>/plantillas/video.ejemplo.json` al proyecto como `video.json`, rellénalo (campos en la tabla de abajo) y ejecuta:

```bash
python3 -I <SK>/plantillas/build.py video.json --no-render   # cortes + transcripción + proyectos; imprime los subtítulos
python3 -I <SK>/plantillas/build.py video.json --no-media    # solo regenera textos y tarjeta (segundos)
python3 -I <SK>/plantillas/build.py video.json               # todo + check + render + MP4 finales
```

El script corta y une los segmentos en vertical 1080×1920 a 30 fps, masteriza la voz a −14 LUFS, mete la música por
debajo (se baja sola cuando alguien habla), transcribe **el corte** con whisper, arma los subtítulos (≤ 3 palabras, palabra
activa en oro), escribe `hf-9x16/` y `hf-4x5/`, pasa `hyperframes check` (si hay errores, no renderiza), renderiza y
deja en `entrega/` los MP4 `<nombre>_<formato>_<versión>.mp4`, y en `revision/` una hoja de 16 cuadros por formato.

| Campo de `video.json` | Qué es |
|---|---|
| `nombre`, `version` | Nombre de los archivos finales: `lachola-pollo-martedi_9x16_v1.mp4` |
| `local` | `"ristorante"` (negro y oro, por defecto) o `"caffe"` (turquesa) |
| `fuente` o `fuentes` | Un vídeo (`"raw/IN.mp4"`) o varios con nombre (`{"a": "raw/1.mp4", "b": "raw/2.mp4"}`) |
| `idioma` | Idioma que se habla, para whisper: `"it"` o `"es"` |
| `audio_original` | `"voz"` (por defecto: masteriza la voz), `"ambiente"` (sonido del local bajito) o `"no"` |
| `subtitulos` | `true` si se habla (por defecto con `"voz"`), `false` para clips sin voz |
| `segmentos` | Lista de cortes: `id`, `in`, `out` (segundos de la fuente), `fuente` si hay varias, `z9`/`z45` (zoom de cada formato, 1.0–1.3) y `cx` (0–1, qué parte se ve al recortar un vídeo horizontal; 0.5 = centro) |
| `punch` | Zooms de golpe dentro de una toma larga: `{"en": "C+1.6", "z9": 1.18, "z45": 1.1}` |
| `correcciones` | Errores de whisper → texto bueno: `{"alla": "a la", "Peppe": "Pepe"}` |
| `quitar_palabras` | Palabras que whisper se inventa y no se dijeron |
| `enfasis` | Palabras que salen solas, grandes y en oro (`"Ciao!"`, `"Uno."`) |
| `gancho` | Tarjeta de arriba al empezar: `antetitulo`, `titulo` (`<b>palabra</b>` = píldora oro) y `hasta` |
| `etiquetas` | Píldoras oro sobre los subtítulos: `{"desde": "C", "hasta": "D", "texto": "..."}` |
| `tarjeta` | Tarjeta final: `desde` (cuándo entra; sin él, al acabar la voz), `chip`, `titulo`, `filas` (`icono`: pin, whatsapp, reloj, calendario, moto, instagram, plato; `texto`; `nota`), `cta` (`""` = sin botón), `pie`. Sin `filas`, pone la dirección y el WhatsApp del local |
| `fin_espera` | Segundos de tarjeta después del final (2–2,5) |
| `musica`, `musica_db`, `musica_desde` | Pista, ganancia antes de bajarla (−8 dB con voz) y desde qué segundo de la pista empieza |
| `salida`, `vtop_4x5` | Carpeta de entrega (`entrega`) y encuadre del 4:5 (−110 = enseña de y 110 a 1460 del vertical) |

**Tiempos** (`desde`, `hasta`, `en`): un número es el segundo del vídeo final. `"C"` es el inicio del segmento C,
`"C+1.5"` es 1,5 s después de ese inicio, y `"C@37.2"` es el segundo 37,2 de la fuente, dentro de C.

**Cortes limpios** (`references/pipeline.md`): elige entradas y salidas con los tiempos de whisper y **ajústalas a un silencio**
con `python3 -I <SK>/scripts/snap_cuts.py trabajo/fuente16k.wav 2.45 3.54 …`. Deja unos 50–100 ms de aire en cada borde,
y al menos 0,25 s entre dos frases. Si una palabra empieza en n, m, l o s, sin esa pausa se come.

**Después de cada transcripción**, lee la lista de subtítulos que imprime el script y corrige con `correcciones`
(whisper escribe «alla brasa» por «a la brasa» y se equivoca con los nombres de calles y de platos peruanos).

## 5. Tipos de vídeo

- **Persona hablando a cámara** (presentar un plato, una oferta, un evento): el flujo completo de arriba.
  El gancho va encima de la cabeza y **nunca sobre la cara**. La tarjeta final entra con la frase de la llamada a la
  acción («scriveteci su WhatsApp…») y la voz sigue por debajo.
- **Clips de platos o del local con música**: `audio_original: "ambiente"` o `"no"`, `subtitulos: false`, música, segmentos
  de 2–4 s al ritmo de la música, `gancho` y `etiquetas` como textos. Para movimientos o transiciones especiales, usa la
  skill `hyperframes` y su registro (`hyperframes-registry`) en vez de inventarlos.
- **Promo animada sin vídeo** (solo texto, precio y logo): no es para esta skill. Hazla con HyperFrames
  directamente, con los colores y archivos de `marca/`.

## 6. Revisa antes de entregar (obligatorio)

- `hyperframes check` sin errores: el script no renderiza si los hay. Lo más común es un título demasiado largo;
  acórtalo antes de bajar la letra.
- Mira `revision/hoja_<formato>_<versión>.jpg` y, si cambias algo de sitio, haz capturas de los momentos clave:
  `node ~/.claude/skills/hyperframes/scripts/plugin-cli.mjs snapshot --at 0.5,3,8 -o ../revision/snaps` dentro de `hf-9x16/`.
  Comprueba que la cara no queda tapada, que nada se sale de su sitio, que no quedan marcas de agua y que el cuadro 0
  (la miniatura) ya enseña la cara y el gancho.
- El script imprime la duración y el volumen de cada MP4 (objetivo: −14 LUFS y como mucho −1 dBTP).
- Di claramente lo que no pudiste comprobar. No puedes escuchar: da los segundos de los cortes a mitad de frase
  para que los revise una persona.

## 7. Entrega

`entrega/lachola-<tema>_9x16_vN.mp4` y `_4x5_vN.mp4`, más un `NOTAS-vN.md` breve: qué se hizo, qué cambió respecto
a la versión anterior y qué hay que revisar. Si es un anuncio para Meta, añade `copy-anuncio.md` con 2–3 variantes
(texto principal, título ≤ 40 caracteres, descripción ≤ 30 y botón), en italiano y solo con datos confirmados.

Más detalles (audio, medidas por formato, CapCut y lo que pidieron los clientes): `references/pipeline.md`.
