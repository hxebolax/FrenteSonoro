"""Funciones para mezclar grabaciones CC0 ya construidas en el pack real del juego base (componer_140.py y componer_1412.py)."""
import os, sys, json, subprocess, numpy as np, soundfile as sf
sys.stdout.reconfigure(encoding="utf-8")
BASE = os.path.dirname(os.path.abspath(__file__))
G = r"D:\Antigravity\Juego_Battlefield1942"
DL = os.path.join(BASE, "descargas")
META = os.path.join(BASE, "meta")
PACK = os.path.join(G, "data", "sonidos", "packs", "real_cc0")
SR = 44100
MOD = "_base_140"


def rebuild(clave):
    subprocess.run([sys.executable, os.path.join(BASE, "build.py"), MOD, clave], check=True, capture_output=True)
    x = sf.read(os.path.join(PACK, clave + ".ogg"), dtype="float32")[0]
    return x if x.ndim == 1 else x.mean(1)


def fuente(sid, ini, largo, fi=0.005, fo=0.1):
    """Un tramo mono de una descarga, a 44,1 kHz, normalizado a pico 1, con fundidos."""
    x, sr = sf.read(os.path.join(DL, str(sid), f"{sid}.mp3"), always_2d=True, dtype="float32")
    x = x.mean(1)
    if sr != SR:
        n = int(round(len(x) * SR / sr))
        x = np.interp(np.arange(n) * sr / SR, np.arange(len(x)), x).astype(np.float32)
    a = int(ini * SR)
    x = x[a:a + int(largo * SR)].copy()
    nfi, nfo = max(1, int(fi * SR)), max(1, int(fo * SR))
    x[:nfi] *= np.linspace(0, 1, nfi)
    x[-nfo:] *= np.linspace(1, 0, nfo)
    return x / (np.abs(x).max() + 1e-9)


def poner(base, x, t, g):
    """Mezcla x en base desde el segundo t con ganancia g (relativa al pico de base); alarga base si hace falta."""
    a = int(t * SR)
    if a + len(x) > len(base):
        base = np.concatenate([base, np.zeros(a + len(x) - len(base), np.float32)])
    base[a:a + len(x)] += x * g * np.abs(base).max()
    return base


def save(clave, x, pico=-1.5):
    x = x / (np.abs(x).max() + 1e-9) * 10 ** (pico / 20)
    sf.write(os.path.join(PACK, clave + ".ogg"), x.astype(np.float32), SR, format="OGG", subtype="VORBIS")
    print(f"{clave}: {len(x) / SR:.2f} s")


def cita(sid):
    m = json.load(open(os.path.join(META, f"{sid}.json"), encoding="utf8"))
    t = m["title"]
    if t.endswith(" by " + m["user"]):
        t = t[: -len(" by " + m["user"])]
    return f"«{t}», de {m['user']}, {m['page']}, licencia {m['licence']}"


def nota(clave, texto):
    p = os.path.join(PACK, "CREDITOS.md")
    t = open(p, encoding="utf-8").read()
    marca = f"\n## {clave}.ogg\n"
    i = t.find(marca)
    j = t.find("\n## ", i + 1)
    bloque = t[i:j if j > 0 else len(t)]
    if "- Composición:" not in bloque:
        t = t.replace(bloque, bloque.rstrip("\n") + "\n- Composición: " + texto + "\n")
        open(p, "w", encoding="utf-8").write(t)


