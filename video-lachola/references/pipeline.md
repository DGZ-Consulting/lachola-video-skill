# Pipeline · detalles probados

Estas medidas vienen de anuncios reales para redes que DGZ Consulting entregó en noviembre de 2026, y de las notas que dieron
los clientes. `plantillas/build.py` ya aplica casi todo; esto explica el porqué y lo que se decide a mano.

## Cortes

- Whisper falla entre 0,3 y 0,5 s al final de las frases. Para los bordes, fíate de la forma de onda:
  - `scripts/snap_cuts.py trabajo/fuente16k.wav 2.45 3.54 …` da el punto más silencioso a ±0,15 s de cada tiempo;
  - `scripts/envelope_zoom.py trabajo/fuente16k.wav 2.5-3.9` imprime el volumen cada 20 ms. La voz va de −15 a −30 dB y el
    silencio está por debajo de −60 dB.
- Deja 50–100 ms de aire en cada borde. El script hace fundidos de 12 ms y ajusta los tiempos a los cuadros (1/30 s).
- Entre dos frases que se quedan, deja **al menos 0,25 s** de silencio real (alarga el segmento anterior dentro de su
  propio silencio). Pegar «importantes.|No importa» con 50 ms hizo que el cliente oyera «o importa».
- Quitar un trozo a mitad de frase funciona si lo que queda tiene sentido.
- Cada transcripción nueva cambia las palabras de whisper. Después de cada cambio de cortes, vuelve a leer la lista de
  subtítulos y ajusta `correcciones`.
- La transcripción del corte se guarda en `trabajo/dtw_words.json` y se repite sola cuando cambian los cortes, las fuentes o
  el idioma. Con `--no-media` no se repite: úsalo solo para cambiar textos, etiquetas o tarjeta.

## Subtítulos

- Whisper (modelo medium, con tiempos por palabra y sin flash attention: `-dtw medium -nfa -mc 0`) se ejecuta sobre el
  audio **del corte**. Sin `-mc 0`, en cortes de unos 60 s repetía frases enteras.
- Los tiempos de whisper llegan unos 0,15 s tarde. El script sujeta la primera palabra de cada segmento al momento en que
  empieza la voz de verdad y reparte las demás entre esos puntos. Así los subtítulos quedan a menos de 0,1 s.
- Grupos de 3 palabras o menos (19 caracteres como máximo), cortados en `. ? !` y en pausas de 0,25 s o más, y sin terminar en «de», «un» o «a». Las
  palabras de `enfasis` salen solas, en oro y 1,4 veces más grandes. Si duran menos de 0,35 s, empiezan el grupo siguiente
  en vez de parpadear.
- Estilo: Baloo 2 800, blanco sobre caja negra al 86 %, palabra activa en oro. Sobre imágenes claras (paredes, camisas
  blancas) nunca pongas texto suelto sin caja.

## Audio

- Voz: paso alto a 75 Hz, compresor suave 2,5:1 y loudnorm a −14 LUFS en dos pasadas, con limitador a 0,70. El AAC sube
  ~1,5 dB los picos; sin el limitador, el MP4 llega a +0,1 dBTP.
- Música con voz: −8 dB, entrada en 1,2 s y salida en 1,6 s, y **sidechain** con la voz (umbral 0,08, ratio 3, ataque
  15 ms, release 350 ms). Después, todo se lleva a −14 LUFS. Así la música queda unos 19 dB por debajo de la voz. Con
  umbral 0,02, ratio 5 y −14 dB no se oía.
- Elige `musica_desde` para que la subida de la música caiga cerca de la tarjeta final.
- Primero pregunta por la música del cliente. Si su licencia no está clara, úsala pero escribe en las notas «confirmar
  licencia antes de patrocinar».

## Medidas por formato (1080 de ancho)

| | 9:16 | 4:5 |
|---|---|---|
| Textos importantes | y 270–1250: arriba (14 %) y abajo (35 %) está la interfaz de Reels/TikTok | todo el cuadro, con márgenes de 60 px |
| Subtítulos | caja abajo en y = 1420 (`bottom: 500px`), aprobado por un cliente; en y = 1230 «tapa la cara» | `bottom: 110px` |
| Etiquetas | justo encima de los subtítulos (`bottom: 650px`) | `bottom: 250px` |
| Gancho | arriba, encima de la cabeza (`top: 290px`), **nunca sobre la cara**: revisa el cuadro 0 | `top: 56px` |
| Tarjeta final | contenido entre `top 250` y `bottom 520`; abajo solo decoración (motivo y franja) | `top 60` / `bottom 130` |

- El 4:5 usa el mismo vídeo vertical desplazado (`vtop_4x5: -110` enseña de y 110 a y 1460). Si la cara queda cortada,
  ajusta `vtop_4x5` y los zooms `z45`.
- `hyperframes check` avisa con `outside_safe_zone` cuando algo pisa la interfaz de alguna red. Es un aviso: decide
  mirando la captura.
- Las medidas están en `FORMATS`, en `build.py`. Si un cliente pide mover algo, cambia la medida ahí.

## CapCut

Un vídeo exportado de CapCut (con la etiqueta `LvMetaInfo`/`vicut`) lleva una marca de agua: el logo grande de CapCut el primer
segundo, en y≈1800–1855, y después un icono en x≈950–1030. Con el origen del zoom en `540px 384px`, el borde de abajo
visible es 384 + 1536/zoom. Con un zoom de 1.10 o más, ese borde queda por encima de 1795 y la marca desaparece. **Nunca la
desenfoques.**

## Lo que han pedido los clientes

- «Cortaste mucho»: quieren su mensaje casi entero. Quita pausas y muletillas; las frases enteras solo si se van del tema.
- No quites frases de la persona sin decírselo: propónlo, y si quiere conservarlas, se quedan.
- Antes de cambiar la posición de los subtítulos o del gancho, enseña una comparación de capturas (la actual y dos opciones,
  con la franja de la interfaz de Reels marcada) y deja que elija la persona.
- El cuadro 0 es la miniatura: tienen que verse ya la cara y el gancho, sin fundido de entrada.

## Anuncios de Meta (si lo piden)

- `copy-anuncio.md` con 2–3 variantes: una que empieza con pregunta, una con el plato o la oferta, y una corta. Cada
  una con texto principal, título (40 caracteres como máximo), descripción (30 como máximo) y botón («Invia messaggio»,
  «Scopri di più» o «Ordina ora»).
- Solo datos confirmados: precios, días y horarios los da el cliente. No inventes escasez («ultimi posti») ni reseñas.
