#!/usr/bin/env python3
"""La Chola · montaje de vídeo para redes.

Lee un video.json (lista de cortes, textos, tarjeta final) y hace todo el proceso:
  1. corta y une los clips (vertical 1080x1920, 30 fps) y masteriza la voz (-14 LUFS)
  2. transcribe el corte con whisper.cpp (tiempos por palabra) y arma los subtítulos
  3. escribe un proyecto HyperFrames por formato (9:16, 4:5) con subtítulos, gancho, etiquetas y tarjeta final
  4. comprueba, renderiza y pone el audio masterizado → MP4 finales + hoja de revisión

Uso (desde cualquier carpeta):
  python3 <skill>/plantillas/build.py <proyecto>/video.json              todo
  python3 <skill>/plantillas/build.py <proyecto>/video.json --no-media   solo regenera las composiciones (segundos)
  python3 <skill>/plantillas/build.py <proyecto>/video.json --no-render  sin renderizar
  python3 <skill>/plantillas/build.py <proyecto>/video.json --solo 9x16  un solo formato

Basado en un pipeline probado en anuncios reales para redes (DGZ Consulting, nov. 2026).
"""
import array, json, math, os, re, shutil, subprocess, sys, wave

# ---------------------------------------------------------------- configuración
if len(sys.argv) < 2 or not sys.argv[1].endswith(".json"):
    sys.exit(__doc__)
CFG_PATH = os.path.abspath(sys.argv[1])
SP = os.path.dirname(CFG_PATH)                       # carpeta del proyecto
SK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # carpeta de la skill
ARGS = sys.argv[2:]
CFG = json.load(open(CFG_PATH, encoding="utf-8"))
MARCA_DIR = os.path.join(SK, "marca")
MARCA = json.load(open(os.path.join(MARCA_DIR, "marca.json"), encoding="utf-8"))
LOCAL = MARCA["locales"][CFG.get("local", "ristorante")]
FPS = 30
VER = CFG.get("version", "v1")
NOMBRE = CFG.get("nombre", "lachola-video")
SALIDA = os.path.join(SP, CFG.get("salida", "entrega"))
AUDIO = CFG.get("audio_original", "voz")             # voz | ambiente | no
SUBS = CFG.get("subtitulos", AUDIO == "voz")
IDIOMA = CFG.get("idioma", "it")
WORK = os.path.join(SP, "trabajo")
SOLO = ARGS[ARGS.index("--solo") + 1] if "--solo" in ARGS else None


def p(path):  # ruta relativa al proyecto
    return path if os.path.isabs(path) else os.path.join(SP, path)


FUENTES = CFG.get("fuentes") or {"principal": CFG["fuente"]}
FUENTE_DEF = next(iter(FUENTES))


def fr(t):  # al cuadro más cercano
    return round(t * FPS) / FPS


segs, cur = [], 0.0
for s in CFG["segmentos"]:
    a, b = fr(s["in"]), fr(s["out"])
    d = round(b - a, 6)
    segs.append(dict(id=s["id"], src=s.get("fuente", FUENTE_DEF), a=a, b=b, d=d, o=round(cur, 6),
                     z9=s.get("z9", 1.0), z45=s.get("z45", 1.0), cx=s.get("cx", 0.5)))
    cur = round(cur + d, 6)
CUT = cur
SEG = {s["id"]: s for s in segs}


def t_out(x):
    """Tiempo en el vídeo final. Número = segundos del vídeo final. "E" = inicio del segmento E.
    "E+1.5" = 1,5 s después del inicio de E. "E@37.2" = el segundo 37,2 de la fuente, dentro de E."""
    if x is None:
        return None
    if isinstance(x, (int, float)):
        return float(x)
    m = re.fullmatch(r"\s*([^+@\s]+)\s*(?:([+@])\s*([\d.]+))?\s*", str(x))
    if not m or m.group(1) not in SEG:
        sys.exit(f"! tiempo no válido: {x!r} (usa un número, \"E\", \"E+1.5\" o \"E@37.2\")")
    s = SEG[m.group(1)]
    if m.group(2) == "+":
        return s["o"] + float(m.group(3))
    if m.group(2) == "@":
        return s["o"] + (float(m.group(3)) - s["a"])
    return s["o"]


TARJ = CFG.get("tarjeta") or {}
ECS = t_out(TARJ.get("desde")) if TARJ.get("desde") is not None else CUT   # entra la tarjeta final
END_HOLD = CFG.get("fin_espera", 2.5)
TOTAL = round(max(CUT, ECS) + END_HOLD, 3)
PUNCH = [(t_out(x["en"]), x.get("z9", 1.15), x.get("z45", 1.08)) for x in CFG.get("punch", [])]


def zoom_keys():
    keys = []
    for sg in segs:
        pts = [(sg["o"], sg["z9"], sg["z45"])] + [(t, z9, z45) for t, z9, z45 in PUNCH if sg["o"] < t < sg["o"] + sg["d"]]
        pts.sort()
        for i, (t, z9, z45) in enumerate(pts):
            t_end = pts[i + 1][0] if i + 1 < len(pts) else sg["o"] + sg["d"]
            keys.append(dict(o=t, d=t_end - t, z9=z9, z45=z45))
    return keys


# ---------------------------------------------------------------- herramientas
def run(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd[:7]), "…", file=sys.stderr)
    return subprocess.run(cmd, check=True, **kw)


def hf_cmd():
    launcher = os.environ.get("HF_LAUNCHER") or os.path.expanduser("~/.claude/skills/hyperframes/scripts/plugin-cli.mjs")
    return ["node", launcher] if os.path.exists(launcher) else ["npx", "--yes", "hyperframes"]


def has_audio(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                        "-of", "csv=p=0", path], capture_output=True, text=True)
    return bool(r.stdout.strip())


def loudnorm_args(path, target, pre=""):
    m = subprocess.run(["ffmpeg", "-v", "info", "-i", path, "-vn", "-af",
                        (pre + "," if pre else "") + f"loudnorm=I={target}:TP=-1.5:LRA=9:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True).stderr
    js = json.loads(m[m.rfind("{"): m.rfind("}") + 1])
    return (f"loudnorm=I={target}:TP=-1.5:LRA=9:measured_I={js['input_i']}:measured_TP={js['input_tp']}:"
            f"measured_LRA={js['input_lra']}:measured_thresh={js['input_thresh']}:offset={js['target_offset']}:linear=true")


# ---------------------------------------------------------------- 1. medios
def build_media():
    os.makedirs(WORK, exist_ok=True)
    srcs = list(dict.fromkeys(s["src"] for s in segs))
    idx = {k: i for i, k in enumerate(srcs)}
    paths = [p(FUENTES[k]) for k in srcs]
    for q in paths:
        if not os.path.exists(q):
            sys.exit(f"! no encuentro la fuente {q}")
    aud = [has_audio(q) for q in paths]
    parts, labels = [], []
    for i, s in enumerate(segs):
        k, fade = idx[s["src"]], 0.012
        parts.append(
            f"[{k}:v]trim=start={s['a']}:end={s['b']},setpts=PTS-STARTPTS,"
            f"scale=1080:1920:force_original_aspect_ratio=increase,"
            f"crop=1080:1920:x=(in_w-1080)*{s['cx']}:y=(in_h-1920)/2,setsar=1,fps={FPS}[v{i}]")
        if aud[k]:
            parts.append(f"[{k}:a]atrim=start={s['a']}:end={s['b']},asetpts=PTS-STARTPTS,aresample=48000,"
                         f"aformat=channel_layouts=stereo,afade=t=in:st=0:d={fade},"
                         f"afade=t=out:st={s['d'] - fade:.4f}:d={fade}[a{i}]")
        else:
            parts.append(f"aevalsrc=0|0:c=stereo:s=48000:d={s['d']}[a{i}]")
        labels.append(f"[v{i}][a{i}]")
    parts.append("".join(labels) + f"concat=n={len(segs)}:v=1:a=1[v][a]")
    raw = os.path.join(WORK, "cut_raw.mov")
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for q in paths:
        cmd += ["-i", q]
    run(cmd + ["-filter_complex", ";".join(parts), "-map", "[v]", "-map", "[a]",
               "-c:v", "libx264", "-preset", "slow", "-crf", "15", "-g", "15", "-pix_fmt", "yuv420p", "-r", str(FPS),
               "-c:a", "pcm_s16le", "-ar", "48000", raw])

    # Audio original: voz masterizada (-14 LUFS), ambiente bajito (-26 LUFS) o nada
    base = os.path.join(WORK, "base.wav")
    if AUDIO == "voz":
        pre = "highpass=f=75,acompressor=threshold=-22dB:ratio=2.5:attack=8:release=160:makeup=2"
        run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-vn", "-af",
             f"{pre},{loudnorm_args(raw, -14, pre)},apad=whole_dur={TOTAL}",
             "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", base])
    elif AUDIO == "ambiente":
        run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-vn", "-af", f"{loudnorm_args(raw, -26)},apad=whole_dur={TOTAL}",
             "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", base])
    else:
        run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo", "-t", str(TOTAL),
             "-c:a", "pcm_s16le", base])

    # Música: debajo de la voz (sidechain) o sola; después todo a -14 LUFS con limitador (AAC no pasa de -1 dBTP)
    music = CFG.get("musica")
    mix_pre = os.path.join(WORK, "mix_pre.wav")
    if music:
        mp = p(music)
        if not os.path.exists(mp):
            sys.exit(f"! no encuentro la música {mp}")
        off, gain = CFG.get("musica_desde", 0), CFG.get("musica_db", -8 if AUDIO == "voz" else 0)
        m = (f"[1:a]aresample=48000,aformat=channel_layouts=stereo,atrim={off}:{off + TOTAL},asetpts=PTS-STARTPTS,"
             f"volume={gain}dB,afade=t=in:st=0:d=1.2,afade=t=out:st={TOTAL - 1.6:.3f}:d=1.6[m]")
        if AUDIO == "voz":
            fc = (m + ";[0:a]asplit=2[v][vk];[m][vk]sidechaincompress=threshold=0.08:ratio=3:attack=15:release=350[md];"
                  "[v][md]amix=inputs=2:normalize=0:duration=first[mix]")
        else:
            fc = m + ";[0:a][m]amix=inputs=2:normalize=0:duration=first[mix]"
        run(["ffmpeg", "-y", "-v", "error", "-i", base, "-i", mp, "-filter_complex", fc, "-map", "[mix]",
             "-ar", "48000", "-c:a", "pcm_s16le", mix_pre])
    else:
        shutil.copy(base, mix_pre)
    if AUDIO == "no" and not music:
        shutil.copy(mix_pre, os.path.join(WORK, "mix_final.wav"))
    else:
        run(["ffmpeg", "-y", "-v", "error", "-i", mix_pre, "-af",
             f"{loudnorm_args(mix_pre, -14)},alimiter=limit=0.70:attack=2:release=60:level=false",
             "-ar", "48000", "-c:a", "pcm_s16le", os.path.join(WORK, "mix_final.wav")])

    # Copia para HyperFrames (sin sonido: el audio final se pone al final, ya masterizado)
    cut = os.path.join(WORK, "cut.mp4")
    run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-map", "0:v", "-c:v", "copy", "-an", "-movflags", "+faststart", cut])
    run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-vn", "-ac", "1", "-ar", "16000", os.path.join(WORK, "cut16k.wav")])

    # Transcripción del corte: whisper.cpp medium con tiempos DTW por token
    # (se repite solo si cambian los cortes, las fuentes o el idioma)
    dtw = os.path.join(WORK, "dtw_words.json")
    key_path = os.path.join(WORK, "dtw_clave.json")
    key = json.dumps([[s["src"], FUENTES[s["src"]], s["a"], s["b"]] for s in segs] + [IDIOMA])
    stale = not os.path.exists(key_path) or open(key_path, encoding="utf-8").read() != key
    if SUBS and (stale or not os.path.exists(dtw)):
        model = os.path.expanduser("~/.cache/hyperframes/whisper/models/ggml-medium.bin")
        if not os.path.exists(model):
            sys.exit(f"! falta el modelo de whisper ({model}): ejecuta instalar.sh")
        run(["whisper-cli", "-m", model, "-l", IDIOMA, "-dtw", "medium", "-nfa", "-mc", "0", "-ojf", "-of",
             os.path.join(WORK, "dtw"), "-f", os.path.join(WORK, "cut16k.wav"), "-np"],
            stdout=subprocess.DEVNULL)
        d = json.load(open(os.path.join(WORK, "dtw.json"), encoding="utf-8"))
        words = []
        for sg in d["transcription"]:
            for t in sg["tokens"]:
                if t["text"].startswith("[_"):
                    continue
                if t["text"].startswith(" ") or not words:
                    words.append([t["text"].strip(), t.get("t_dtw", -1) / 100])
                else:
                    words[-1][0] += t["text"]
        json.dump(words, open(dtw, "w", encoding="utf-8"), ensure_ascii=False)
        open(key_path, "w", encoding="utf-8").write(key)
    return cut


if "--no-media" not in ARGS:
    CUT_PATH = build_media()
else:
    CUT_PATH = os.path.join(WORK, "cut.mp4")


# ---------------------------------------------------------------- 2. subtítulos
def envelope(path):
    w = wave.open(path); sr = w.getframerate(); a = array.array('h', w.readframes(w.getnframes())); hop = sr // 100
    return [10 * math.log10(sum(v * v for v in a[i:i + hop]) / hop / 32768 ** 2 + 1e-12) for i in range(0, len(a) - hop, hop)]


def offsets(env):
    res, loud = [], 0
    for k, db in enumerate(env):
        if db > -42:
            loud += 1
        elif db < -52 and loud >= 5 and all(x < -50 for x in env[k:k + 9]):
            res.append(round(k / 100, 2)); loud = 0
    return res


def norm(t):
    return re.sub(r"[^\w]", "", t.lower())


cap = []
if SUBS:
    FIX = CFG.get("correcciones", {})
    QUITAR = {norm(x) for x in CFG.get("quitar_palabras", [])}
    raw_words = json.load(open(os.path.join(WORK, "dtw_words.json"), encoding="utf-8"))
    ws = [[FIX.get(t, t), d - 0.15, None] for t, d in raw_words if t and norm(t) not in QUITAR]  # DTW llega ~0,15 s tarde
    env = envelope(os.path.join(WORK, "cut16k.wav"))
    offs = offsets(env)
    # Anclas: la palabra más cercana al inicio de cada segmento empieza donde empieza la voz de verdad
    anchors, k0 = [], 0
    for sg in segs:
        cands = [i for i in range(k0, len(ws)) if abs(ws[i][1] - sg["o"]) < 1.2]
        if not cands:
            continue
        k = min(cands, key=lambda i: abs(ws[i][1] - sg["o"]))
        f0 = int(sg["o"] * 100)
        on = next((f for f in range(f0, min(len(env), f0 + 80)) if env[f] > -40), f0) / 100
        ws[k][2] = round(max(0.0, on - 0.02), 3)
        anchors.append(k); k0 = k + 1
    for i, w in enumerate(ws):
        if w[2] is not None:
            continue
        lo = max([j for j in anchors if j < i], default=None)
        hi = min([j for j in anchors if j > i], default=None)
        if lo is None:
            w[2] = max(0.0, w[1]); continue
        if hi is None:
            w[2] = ws[lo][2] + (w[1] - ws[lo][1]); continue
        r = min(max((w[1] - ws[lo][1]) / max(0.05, ws[hi][1] - ws[lo][1]), 0.0), 0.98)
        w[2] = ws[lo][2] + r * (ws[hi][2] - ws[lo][2])
    for i in range(1, len(ws)):  # orden y mínimo 60 ms por palabra
        if ws[i][2] < ws[i - 1][2] + 0.06:
            ws[i][2] = ws[i - 1][2] + 0.06
    seq = []
    for i, w in enumerate(ws):
        s0 = max(0.0, w[2])
        if s0 >= ECS - 0.05:
            continue
        nxt = ws[i + 1][2] if i + 1 < len(ws) else CUT
        pause_ends = [o for o in offs if s0 + 0.08 < o <= nxt + 0.02]
        e0 = pause_ends[0] if pause_ends else nxt
        seq.append(dict(text=w[0], s=round(s0, 3), e=round(max(e0, s0 + 0.08), 3)))
    json.dump(seq, open(os.path.join(WORK, "palabras.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)

    # Grupos: ≤3 palabras / ≤19 caracteres, corte en . ? ! y pausas ≥0,25 s, nunca terminar en "de/un/a"
    EMPH = set(CFG.get("enfasis", []))
    groups, g = [], []

    def flush():
        global g
        if g:
            groups.append(g)
        g = []

    for k, w in enumerate(seq):
        short = w["e"] - w["s"] < 0.35
        if w["text"] in EMPH and not short:
            flush(); groups.append([w]); continue
        if w["text"] in EMPH and short:
            flush(); g = [w]; continue
        g.append(w)
        nxt = seq[k + 1] if k + 1 < len(seq) else None
        chars = sum(len(x["text"]) for x in g) + len(g) - 1
        gap = (nxt["s"] - w["e"]) if nxt else 9
        if (w["text"][-1] in ".?!" or gap >= 0.25 or len(g) >= 3 or chars >= 16
                or (nxt and chars + len(nxt["text"]) + 1 > 19)):
            if len(g) > 1 and len(g[-1]["text"]) <= 3 and w["text"][-1] not in ".,?!" and gap < 0.25:
                last = g.pop(); flush(); g = [last]
            else:
                flush()
        elif w["text"][-1] == "," and len(g) >= 2:
            flush()
    flush()
    for gi, g in enumerate(groups):
        s = max(0.12, g[0]["s"] - 0.06)
        nxt = groups[gi + 1][0]["s"] - 0.06 if gi + 1 < len(groups) else None
        e = g[-1]["e"] + 0.30
        if nxt is not None and nxt - g[-1]["e"] < 0.7:
            e = nxt
        if nxt is not None:
            e = min(e, nxt)
        cap.append(dict(s=round(s, 3), e=round(min(e, ECS), 3), emph=g[0]["text"] in EMPH, words=g))

# ---------------------------------------------------------------- 3. proyectos HyperFrames
FORMATS = {
    "9x16": dict(dir="hf-9x16", W=1080, H=1920, vtop=0, origin="540px 384px", zkey="z9",
                 cap_bottom=500, cap_fs=68, chip_bottom=650, hook_top=290,
                 ec=dict(PT=250, PB=520, GAP=30, LOGOH=330, TITLE=84, ROW=40, ICON=42, CTAFS=50, PIEFS=34)),
    "4x5": dict(dir="hf-4x5", W=1080, H=1350, vtop=CFG.get("vtop_4x5", -110), origin="540px 384px", zkey="z45",
                cap_bottom=110, cap_fs=62, chip_bottom=250, hook_top=56,
                ec=dict(PT=60, PB=130, GAP=24, LOGOH=250, TITLE=74, ROW=38, ICON=40, CTAFS=48, PIEFS=32)),
}
FONT_FACE = """@font-face {
      font-family: "Baloo";
      src: url("assets/fonts/Baloo2-Variable.ttf") format("truetype");
      font-weight: 400 800;
      font-style: normal;
    }"""
C = MARCA["colores"]
L = LOCAL
CAFFE = CFG.get("local", "ristorante") == "caffe"
# Cajas de texto sobre el vídeo: siempre negras (se leen sobre cualquier imagen), con acento oro
BOX = "rgba(0, 0, 0, 0.86)"
GOLD = C["oro"]


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def rich(t):  # <b>…</b> = palabra clave sobre píldora oro; el resto se escapa
    # Cada trozo va en su <span> (el chequeo de contraste mide cada texto contra su propio fondo). La píldora es más
    # baja que la caja de texto de Baloo 2 (sus métricas son muy altas), pero las mayúsculas caben: overflow permitido.
    parts = [x for x in re.split(r"(<b>.*?</b>)", t) if x]
    return "".join(f'<span class="pill" data-layout-allow-overflow>{esc(x[3:-4])}</span>' if x.startswith("<b>")
                   else f"<span>{esc(x)}</span>" for x in parts)


def captions_html(f):
    rows = []
    for gi, c in enumerate(cap):
        ws = "".join(f'<span class="cw" data-s="{w["s"]}">{esc(w["text"])}</span>' for w in c["words"])
        cls = "cg emph" if c["emph"] else "cg"
        rows.append(f'    <div class="{cls}" data-s="{c["s"]}" data-e="{c["e"]}"><div class="cb">{ws}</div></div>')
    return f"""<template>
  <style>
    {FONT_FACE}
    #root {{ position: absolute; inset: 0; font-family: "Baloo", sans-serif; pointer-events: none; }}
    .cg {{ position: absolute; left: 0; right: 0; bottom: {f['cap_bottom']}px; display: flex; justify-content: center;
          opacity: 0; visibility: hidden; }}
    .cb {{ display: inline-block; max-width: 940px; background: {BOX}; border-radius: 26px; padding: 10px 30px 14px;
          font-size: {f['cap_fs']}px; line-height: 1.1; font-weight: 800; color: #ffffff; text-align: center;
          box-shadow: 0 12px 32px rgba(0, 0, 0, 0.25); }}
    .cw {{ display: inline-block; margin: 0 0.1em; }}
    .cg.emph .cb {{ font-size: {round(f['cap_fs'] * 1.4)}px; color: {GOLD}; padding: 8px 40px 14px; text-transform: uppercase; }}
  </style>
  <div id="root" data-composition-id="captions" data-width="{f['W']}" data-height="{f['H']}">
{chr(10).join(rows)}
  </div>
  <script>
    (function () {{
      const tl = gsap.timeline({{ paused: true }});
      document.querySelectorAll(".cg").forEach((g) => {{
        const s = parseFloat(g.dataset.s), e = parseFloat(g.dataset.e);
        const box = g.querySelector(".cb"), emph = g.classList.contains("emph");
        tl.set(g, {{ visibility: "visible" }}, s);
        tl.fromTo(g, {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: 0.12, ease: "power2.out" }}, s);
        if (emph) tl.fromTo(box, {{ scale: 0.55 }}, {{ scale: 1, duration: 0.28, ease: "back.out(2.2)" }}, s);
        tl.to(g, {{ opacity: 0, duration: 0.08, ease: "power2.in" }}, Math.max(s + 0.12, e - 0.08));
        tl.set(g, {{ opacity: 0, visibility: "hidden" }}, e);
        if (!emph) {{
          const ws = Array.from(g.querySelectorAll(".cw"));
          ws.forEach((w, i) => {{
            const t = Math.max(s, parseFloat(w.dataset.s));
            tl.set(w, {{ color: "{GOLD}" }}, t);
            if (i + 1 < ws.length) tl.set(w, {{ color: "#ffffff" }}, Math.max(t + 0.05, parseFloat(ws[i + 1].dataset.s)));
          }});
        }}
      }});
      window.__timelines["captions"] = tl;
    }})();
  </script>
</template>
"""


def labels_html(f):
    hook = CFG.get("gancho")
    chips = [(f"lb{i}", t_out(x["desde"]), t_out(x["hasta"]), x["texto"]) for i, x in enumerate(CFG.get("etiquetas", []))]
    hook_html, hook_js = "", ""
    if hook:
        h_end = t_out(hook.get("hasta", 3.0))
        eyebrow = f'<div class="lb-eyebrow">{esc(hook["antetitulo"])}</div>' if hook.get("antetitulo") else ""
        hook_html = f"""    <div id="lb-hook" class="clip" data-start="0" data-duration="{h_end:.3f}" data-track-index="0">
      <div class="lb-hook-in">{eyebrow}<div class="lb-title">{rich(hook['titulo'])}</div></div>
    </div>"""
        hook_js = (f'      tl.fromTo(".lb-hook-in", {{ scale: 1.06 }}, {{ scale: 1, duration: 0.5, ease: "power2.out" }}, 0);\n'
                   f'      tl.to(".lb-hook-in", {{ opacity: 0, y: -20, duration: 0.25, ease: "power2.in" }}, {max(0.3, h_end - 0.27):.3f});')
    chip_html = "\n".join(
        f'    <div id="{cid}" class="clip lb-chip-slot" data-start="{a:.3f}" data-duration="{b - a:.3f}" data-track-index="{i + 1}">'
        f'<div class="lb-chip">{rich(txt)}</div></div>' for i, (cid, a, b, txt) in enumerate(chips))
    chip_js = "\n".join(f'      chipIn("#{cid} .lb-chip", {a:.3f}, {b:.3f});' for cid, a, b, _ in chips)
    return f"""<template>
  <style>
    {FONT_FACE}
    #root {{ position: absolute; inset: 0; font-family: "Baloo", sans-serif; pointer-events: none; }}
    #lb-hook {{ position: absolute; left: 0; right: 0; top: {f['hook_top']}px; display: flex; justify-content: center; }}
    .lb-hook-in {{ background: {BOX}; border: 3px solid {GOLD}; border-radius: 34px; padding: 16px 44px 22px;
                  text-align: center; box-shadow: 0 16px 44px rgba(0, 0, 0, 0.3); max-width: 960px; }}
    .lb-eyebrow {{ font-size: 32px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: {GOLD}; }}
    .lb-title {{ font-size: 80px; line-height: 1.02; font-weight: 800; text-transform: uppercase; color: #ffffff; margin-top: 4px; }}
    .pill {{ display: inline-block; background: {GOLD}; color: #000000; border-radius: 999px; padding: 0 0.32em 0.04em; }}
    .lb-chip-slot {{ position: absolute; left: 0; right: 0; bottom: {f['chip_bottom']}px; display: flex; justify-content: center; }}
    .lb-chip {{ background: {GOLD}; color: #000000; border-radius: 999px; padding: 8px 30px 10px; font-size: 36px;
               font-weight: 700; box-shadow: 0 10px 26px rgba(0, 0, 0, 0.25); }}
    .lb-chip .pill {{ background: #000000; color: {GOLD}; }}
  </style>
  <div id="root" data-composition-id="labels" data-width="{f['W']}" data-height="{f['H']}">
{hook_html}
{chip_html}
  </div>
  <script>
    (function () {{
      const tl = gsap.timeline({{ paused: true }});
{hook_js}
      function chipIn(sel, a, b) {{
        tl.fromTo(sel, {{ opacity: 0, y: 14, scale: 0.9 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.3, ease: "back.out(1.8)" }}, a);
        tl.to(sel, {{ opacity: 0, duration: 0.2, ease: "power2.in" }}, b - 0.22);
      }}
{chip_js}
      window.__timelines["labels"] = tl;
    }})();
  </script>
</template>
"""


ICONS = {
    "pin": '<path d="M12 21s-7-6.3-7-11.5A7 7 0 0 1 19 9.5C19 14.7 12 21 12 21z"></path><circle cx="12" cy="9.5" r="2.6"></circle>',
    "whatsapp": '<path d="M20.5 11.6a8.5 8.5 0 0 1-12.6 7.4L3.5 20.5l1.5-4.3A8.5 8.5 0 1 1 20.5 11.6z"></path><path d="M9 8.6c.3 2.9 2.6 5.3 5.6 5.7l1.2-1.3-1.9-1-1 .9c-1-.4-1.9-1.3-2.3-2.3l.9-1-1-1.9z"></path>',
    "reloj": '<circle cx="12" cy="12" r="9"></circle><path d="M12 7v5l3.2 2"></path>',
    "calendario": '<rect x="3" y="4.5" width="18" height="16" rx="3"></rect><path d="M3 9.5h18M8 2.5v4M16 2.5v4"></path>',
    "moto": '<circle cx="6" cy="17" r="3"></circle><circle cx="18" cy="17" r="3"></circle><path d="M6 17h7l3-6h-4M13 11l-2-4H8M16 11l2 6"></path>',
    "instagram": '<rect x="3.5" y="3.5" width="17" height="17" rx="5"></rect><circle cx="12" cy="12" r="4"></circle><circle cx="17.2" cy="6.8" r="0.6"></circle>',
    "plato": '<circle cx="12" cy="13" r="7"></circle><circle cx="12" cy="13" r="3.5"></circle><path d="M3 4v6M5 4v6M3 7h2M21 4c-2 0-3 2-3 5v3h3"></path>',
}


def endcard_html(f):
    t = open(os.path.join(SK, "plantillas", "endcard.tpl.html"), encoding="utf-8").read()
    filas = TARJ.get("filas")
    if filas is None:  # por defecto: dirección y WhatsApp del local
        filas = [dict(icono="pin", texto=L["direccion"]), dict(icono="whatsapp", texto=L["whatsapp"])]
    rows = "\n".join(
        f'        <div class="ec-row ec-in"><svg viewBox="0 0 24 24">{ICONS.get(r.get("icono", "pin"), ICONS["pin"])}</svg>'
        f'<span>{esc(r["texto"])}{" <small>" + esc(r["nota"]) + "</small>" if r.get("nota") else ""}</span></div>'
        for r in filas)
    chip = f'<div id="ec-chip" class="ec-in">{rich(TARJ["chip"])}</div>' if TARJ.get("chip") else ""
    title = f'<div id="ec-title" class="ec-in">{rich(TARJ["titulo"])}</div>' if TARJ.get("titulo") else ""
    cta_txt = TARJ.get("cta", "Scrivici su WhatsApp")  # "" = sin botón
    cta = f'<div id="ec-cta" class="ec-in">{esc(cta_txt)} <span id="ec-cta-arrow">→</span></div>' if cta_txt else ""
    pie = TARJ.get("pie", L["instagram"] + " · " + L["claim"])
    vals = dict(W=f["W"], H=f["H"], **f["ec"],
                FONDO=L["fondo"], SUPERFICIE=L["superficie"], TEXTO=L["texto"],
                ACENTO=C["oro"] if not CAFFE else "#000000", SOBRE_ACENTO="#000000" if not CAFFE else C["oro"],
                FILA_BG="rgba(255,255,255,0.07)" if not CAFFE else "rgba(0,0,0,0.08)",
                FILA_BORDE="rgba(255,255,255,0.14)" if not CAFFE else "rgba(0,0,0,0.18)",
                ICONO=C["oro"] if not CAFFE else "#000000",
                CHIP=chip, TITULO=title, FILAS=rows, CTA=cta, PIE=esc(pie))
    for k, v in vals.items():
        t = t.replace(f"__{k}__", str(v))
    return t


def index_html(f):
    zk = f["zkey"]
    zoom_js = "\n".join(
        f'      tl.fromTo("#vzoom", {{ scale: {z[zk]} }}, {{ scale: {round(z[zk] * 1.025, 4)}, duration: {z["d"]:.4f}, '
        f'ease: "none", immediateRender: false }}, {z["o"]:.4f});' for z in zoom_keys())
    res = "portrait" if f["H"] == 1920 else "custom"
    over_end = ECS + 0.6
    capt = (f'      <div id="captions" data-composition-id="captions" data-composition-src="compositions/captions.html" '
            f'data-start="0" data-duration="{over_end:.3f}" data-track-index="2" data-track-kind="captions" '
            f'data-width="{f["W"]}" data-height="{f["H"]}" style="z-index: 3"></div>') if SUBS else ""
    return f"""<!doctype html>
<html lang="{IDIOMA}" data-resolution="{res}">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={f['W']}, height={f['H']}" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ margin: 0; width: {f['W']}px; height: {f['H']}px; overflow: hidden; background: #000000; }}
      #root {{ position: relative; width: 100%; height: 100%; overflow: hidden; }}
      #vframe {{ position: absolute; inset: 0; overflow: hidden; z-index: 0; }}
      #vzoom {{ position: absolute; left: 0; top: {f['vtop']}px; width: 1080px; height: 1920px; }}
      #main-video {{ position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; object-fit: cover; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="{f['W']}" data-height="{f['H']}">
      <div id="vframe" data-layout-allow-overflow>
        <div id="vzoom">
          <video id="main-video" class="clip" data-start="0" data-duration="{CUT:.4f}" data-track-index="0" src="assets/video/cut.mp4" playsinline muted></video>
        </div>
      </div>
      <div id="labels" data-composition-id="labels" data-composition-src="compositions/labels.html" data-start="0" data-duration="{over_end:.3f}" data-track-index="1" data-track-kind="graphics" data-width="{f['W']}" data-height="{f['H']}" style="z-index: 2"></div>
{capt}
      <div id="endcard" data-composition-id="endcard" data-composition-src="compositions/endcard.html" data-start="{ECS:.3f}" data-duration="{TOTAL - ECS:.3f}" data-track-index="3" data-track-kind="graphics" data-width="{f['W']}" data-height="{f['H']}" style="z-index: 5"></div>
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      gsap.set("#vzoom", {{ transformOrigin: "{f['origin']}", scale: {segs[0][zk]} }});
{zoom_js}
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
"""


def write_projects(cut_path):
    hf = hf_cmd()
    for key, f in FORMATS.items():
        if SOLO and key != SOLO:
            continue
        d = os.path.join(SP, f["dir"])
        if not os.path.exists(os.path.join(d, "meta.json")):
            run(hf + ["init", d, "--skip-skills", "--skill=hyperframes"], cwd=SP, stdout=subprocess.DEVNULL)
        for sub in ("assets/video", "assets/fonts", "assets/img", "compositions"):
            os.makedirs(os.path.join(d, sub), exist_ok=True)
        shutil.copy(cut_path, os.path.join(d, "assets/video/cut.mp4"))
        shutil.copy(os.path.join(MARCA_DIR, MARCA["fuente"]["archivo"]), os.path.join(d, "assets/fonts/Baloo2-Variable.ttf"))
        shutil.copy(os.path.join(MARCA_DIR, MARCA["logos"]["completo"]), os.path.join(d, "assets/img/logo.png"))
        shutil.copy(os.path.join(MARCA_DIR, L["motivo"]), os.path.join(d, "assets/img/motivo.svg"))
        shutil.copy(os.path.join(MARCA_DIR, MARCA["franja"]), os.path.join(d, "assets/img/franja.svg"))
        open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(index_html(f))
        open(os.path.join(d, "compositions/captions.html"), "w", encoding="utf-8").write(captions_html(f))
        open(os.path.join(d, "compositions/labels.html"), "w", encoding="utf-8").write(labels_html(f))
        open(os.path.join(d, "compositions/endcard.html"), "w", encoding="utf-8").write(endcard_html(f))


def render_all():
    hf = hf_cmd()
    os.makedirs(SALIDA, exist_ok=True)
    rev = os.path.join(SP, "revision")
    os.makedirs(rev, exist_ok=True)
    for key, f in FORMATS.items():
        if SOLO and key != SOLO:
            continue
        d = os.path.join(SP, f["dir"])
        chk = subprocess.run(hf + ["check", "--json"], cwd=d, capture_output=True, text=True)
        open(os.path.join(rev, f"check_{key}.json"), "w").write(chk.stdout)
        if chk.returncode != 0:
            print(chk.stdout[-3000:], file=sys.stderr)
            sys.exit(f"! hyperframes check encontró errores en {key}: corrígelos antes de renderizar")
        tmp = os.path.join(WORK, f"hf_{key}.mp4")
        run(hf + ["render", "-o", tmp, "--skill=hyperframes", "--quiet"], cwd=d)
        out = os.path.join(SALIDA, f"{NOMBRE}_{key}_{VER}.mp4")
        run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-i", os.path.join(WORK, "mix_final.wav"), "-map", "0:v", "-map", "1:a",
             "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", out])
        # Revisión: hoja de 16 cuadros + volumen + duración
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out],
                                   capture_output=True, text=True).stdout.strip())
        run(["ffmpeg", "-v", "error", "-y", "-i", out, "-vf", f"fps=16/{dur:.3f},scale=270:-1,tile=4x4", "-frames:v", "1",
             os.path.join(rev, f"hoja_{key}_{VER}.jpg")])
        ln = subprocess.run(["ffmpeg", "-i", out, "-af", "loudnorm=print_format=summary", "-f", "null", "-"],
                            capture_output=True, text=True).stderr
        li = re.search(r"Input Integrated:\s*(-?[\d.]+)", ln); tp = re.search(r"Input True Peak:\s*([-+]?[\d.]+)", ln)
        print(f"OK {out}  ({dur:.2f} s · {li.group(1) if li else '?'} LUFS · {tp.group(1) if tp else '?'} dBTP)")


if __name__ == "__main__":
    os.makedirs(WORK, exist_ok=True)
    json.dump(dict(segs=segs, CUT=CUT, ECS=ECS, TOTAL=TOTAL, subtitulos=cap), open(os.path.join(WORK, "plan.json"), "w",
              encoding="utf-8"), indent=1, ensure_ascii=False)
    write_projects(CUT_PATH)
    print(f"CUT={CUT:.3f} TARJETA={ECS:.3f} TOTAL={TOTAL:.3f} grupos={len(cap)}")
    for c in cap:
        print(f"{c['s']:6.2f}-{c['e']:6.2f} {'*' if c['emph'] else ' '} " + " ".join(w['text'] for w in c['words']))
    if "--no-render" not in ARGS and "--no-media" not in ARGS or "--render" in ARGS:
        render_all()
