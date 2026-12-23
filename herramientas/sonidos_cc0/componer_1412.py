"""Composiciones de Frente Sonoro 1.4.12 en el pack real del juego base (después de build.py _base_1412 y docs.py _base_1412)."""
import random, sys, numpy as np
import comun_componer as c

SR = c.SR
c.MOD = "_base_1412"
rebuild, fuente, poner, save, nota, cita = c.rebuild, c.fuente, c.poner, c.save, c.nota, c.cita


def hueco(seg):
    return np.zeros(int(seg * SR), np.float32)


def lento(x, f):
    """El mismo sonido f veces más lento y más grave."""
    n = int(len(x) * f)
    return np.interp(np.arange(n) / f, np.arange(len(x)), x).astype(np.float32)


# 1) El erizo: veinticuatro disparos de mortero en 2,3 segundos, cada uno un poco distinto.
r = random.Random(1412)
tiro = rebuild("erizo_salva")
corto = tiro[: int(0.55 * SR)].copy()
corto[-int(0.3 * SR):] *= np.linspace(1, 0, int(0.3 * SR))
out = hueco(0.1 * 23 + 1.8)
for i in range(24):
    x = lento(corto, r.uniform(0.70, 0.86)) if i < 23 else lento(tiro, 0.8)
    a = int(0.1 * i * SR)
    x = x[: len(out) - a]
    out[a:a + len(x)] += x * r.uniform(0.6, 1.0)
save("erizo_salva", np.tanh(out / np.abs(out).max() * 1.6))
nota("erizo_salva", "el mismo disparo de mortero, algo más agudo, veinticuatro veces seguidas en 2,3 segundos con volumen y tono un poco "
     "distintos cada vez.")

# 2) Las bombas del erizo al caer: veinticuatro chapuzones de la misma grabación, sacados de cinco piedras distintas.
rebuild("erizo_caen")
gotas = [fuente(50623, t, 0.45, fo=0.2) for t in (1.70, 5.38, 7.20, 10.0, 12.05)]
out = hueco(2.5)
for i in range(24):
    x = lento(gotas[i % 5], r.uniform(1.2, 1.7))
    a = int((0.07 * i + r.uniform(0, 0.05)) * SR)
    x = x[: len(out) - a]
    out[a:a + len(x)] += x * r.uniform(0.5, 1.0)
save("erizo_caen", out)
nota("erizo_caen", "veinticuatro chapuzones de cinco piedras de la misma grabación, más lentos y graves, repartidos en 1,8 segundos.")

# 3) Sin aire: las burbujas y un latido rápido.
burb = rebuild("bucear_sin_aire")
import soundfile as sf, os
lat = sf.read(os.path.join(c.PACK, "latido.ogg"), dtype="float32")[0]
lat = lat if lat.ndim == 1 else lat.mean(1)
lat = lat[: int(0.45 * SR)] / (np.abs(lat).max() + 1e-9)
lat[-int(0.1 * SR):] *= np.linspace(1, 0, int(0.1 * SR))
out = burb.copy()
for t in (0.1, 0.56, 1.02):
    out = poner(out, lat, t, 0.8)
save("bucear_sin_aire", out)
nota("bucear_sin_aire", "encima de las burbujas suena tres veces el latido de este mismo pack (ver latido.ogg).")

# 4) El Bofors del avión cañonero: cuatro tiros, dos por segundo.
tiro = rebuild("canonero_40")
out = hueco(1.5 + len(tiro) / SR)
for i in range(4):
    out = poner(out, tiro / (np.abs(tiro).max() + 1e-9), 0.5 * i, 1.0) if i else np.concatenate([tiro, out[len(tiro):]])
save("canonero_40", out)
nota("canonero_40", "el mismo tiro cuatro veces, uno cada medio segundo.")

# 5) La embestida: el golpe, más grave; el quejido del acero y el agua.
golpe = lento(rebuild("embestida"), 1.6)
out = np.concatenate([golpe, hueco(1.4)])
out = poner(out, fuente(496836, 4.4, 2.4, fi=0.05, fo=0.8), 0.25, 0.6)
out = poner(out, fuente(434978, 1.33, 1.8, fo=0.6), 0.5, 0.45)
save("embestida", out)
nota("embestida", f"el golpe suena más lento y grave; detrás van el quejido de una puerta de acero, {cita(496836)} (desde el segundo 4,40), y el "
     f"agua que salta, {cita(434978)} (desde el segundo 1,33).")

# 6) El barco que se hunde: metal que se dobla, el quejido del acero, el agua que entra y las burbujas.
metal = lento(rebuild("barco_hunde"), 1.25)
out = poner(metal.copy(), lento(fuente(496836, 1.0, 3.4, fi=0.2, fo=0.8), 1.3), 0.6, 0.8)
out = poner(out, lento(fuente(434978, 1.33, 2.0, fo=0.8), 1.8), 1.6, 0.5)
b = fuente(539823, 0.2, 3.0, fi=0.4, fo=1.0)
out = poner(out, b, len(out) / SR - 3.1, 0.7)
save("barco_hunde", out)
nota("barco_hunde", f"el metal suena más lento y grave; se suman el quejido de una puerta de acero, {cita(496836)}, el agua, {cita(434978)}, y, al "
     f"final, burbujas, {cita(539823)}.")
print("ok")
