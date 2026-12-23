"""Apoyo aéreo del comandante (1.4.12): la pasada de los cazabombarderos y el avión cañonero.

- «pasada»: uno o dos aviones cruzan sobre el punto desde el lado de tu base y descargan a lo largo de la pasada: cohetes,
  bombas o napalm, y ametrallan. Cada ejército con sus aviones y sus fechas (comandante.json, «aviones»).
- «canonero» (Vietnam): el AC-47, el AC-119 o el AC-130 da vueltas a la izquierda alrededor del punto durante unos cuarenta
  segundos y dispara a los enemigos que encuentra al descubierto. De noche echa bengalas: tu bando ve a los que alumbran.

Bajo techo se está a salvo de las ametralladoras, no de las bombas. Datos y fuentes: adjuntos/investigacion_armas_1412.md.
"""
from __future__ import annotations

import math

from ..mundo import geometria as geo
from . import armas_sim, datos

TIPOS = ("pasada", "canonero")
LEJOS = 1400.0                       # metros antes y después del punto en los que se oye venir y marcharse


def variante(h: dict, nacion: str, fecha: str = "") -> dict | None:
	"""El avión de un ejército en esa fecha («AAAA-MM-DD»). Sin fecha, el último de su lista. None: no tiene."""
	lista = (h.get("aviones") or {}).get(nacion) or []
	if isinstance(lista, dict):
		lista = [lista]
	if fecha:
		lista = [a for a in lista if str(a.get("desde", "")) <= fecha and (not a.get("hasta") or fecha <= str(a["hasta"]))]
	return dict(lista[-1]) if lista else None


def _rumbo(sim, equipo: str, x: float, y: float) -> float:
	"""De la base propia hacia el punto: así las bombas caen a lo largo y se alejan de los tuyos."""
	base = sim.mapa.bases.get(equipo, {}).get("pos")
	if not base or math.hypot(base[0] - x, base[1] - y) < 60:
		return 0.0 if equipo == "A" else 180.0
	return geo.rumbo_hacia(base[0], base[1], x, y)


def programar(mando, base: dict, h: dict, retraso: float) -> None:
	"""Lo que va a pasar, con su segundo, en la lista de efectos del comandante."""
	sim = mando.sim
	av = h.get("_avion") or {}
	x, y = base["pos"][0], base["pos"][1]
	t = sim.t + retraso
	if base["tipo_apoyo"] == "canonero":
		mando.efectos.append(dict(base, t=t, tipo="canonero"))
		return
	rumbo = geo.norm_rumbo(_rumbo(sim, base["equipo"], x, y) + sim.rng.uniform(-18, 18))
	dx, dy, _ = geo.direccion(rumbo)
	vel = float(av.get("velocidad", 130))
	for k in range(int(av.get("cuantos", 2))):
		t0 = t + k * 3.5
		lado = (k * 2 - 1) * 9.0 if int(av.get("cuantos", 2)) > 1 else 0.0
		cx, cy = x + dy * lado, y - dx * lado
		mando.efectos.append(dict(base, t=t0 - LEJOS / vel, tipo="pasada", rumbo=rumbo, centro=[cx, cy], vel=vel, n=k))
		for i in range(int(av.get("rafaga", 14))):          # ametrallan antes de soltar la carga
			s = -75 + i * 5.0
			mando.efectos.append(dict(base, t=t0 + s / vel * 1.6 - 0.4, tipo="ametrallar", punto=[cx + dx * s, cy + dy * s], n=i))
		n = int(av.get("proyectiles", 2))
		largo = float(av.get("largo", 40))
		disp = float(av.get("dispersion", 10))
		for i in range(n):
			s = (i / max(1, n - 1) - 0.5) * largo if n > 1 else 0.0
			px = cx + dx * s + sim.rng.gauss(0, disp * 0.5)
			py = cy + dy * s + sim.rng.gauss(0, disp * 0.5)
			mando.efectos.append(dict(base, t=t0 + 0.6 + (s + largo / 2) / vel, tipo="carga_aerea", punto=[px, py], n=i))


def efecto(mando, e: dict, h: dict) -> bool:
	"""Hace un efecto de los de arriba. False si no es de aquí."""
	sim, tipo = mando.sim, e["tipo"]
	av = h.get("_avion") or {}
	if tipo == "pasada":
		dx, dy, _ = geo.direccion(e["rumbo"])
		cx, cy = e["centro"]
		alto = sim.mapa.altura(cx, cy) + float(av.get("altura", 60))
		sim.evento("cmd_pasada", equipo=e["equipo"], habilidad=e["hab"], avion=av.get("nombre", ""), motor=av.get("motor", "motor_caza"), pos=e["pos"],
				   desde=[round(cx - dx * LEJOS, 1), round(cy - dy * LEJOS, 1), round(alto + 160, 1)], centro=[round(cx, 1), round(cy, 1), round(alto, 1)],
				   vel=e["vel"], n=e["n"], carga=av.get("carga", ""))
	elif tipo == "ametrallar":
		x, y = e["punto"]
		if not sim.mapa.dentro_mapa(x, y, 2):
			return True
		if e["n"] % 5 == 0:
			sim.evento("cmd_ametralla", equipo=e["equipo"], pos=[round(x, 1), round(y, 1), round(sim.mapa.suelo(x, y)[0], 1)], sonido=av.get("cañon", "disparo_avion"))
		_barrer(sim, mando._atacante(e), e["equipo"], x, y, 4.0, 0.3, 55, av.get("arma_barrido", "calibre50_caza"))
	elif tipo == "carga_aerea":
		x, y = e["punto"]
		if sim.mapa.dentro_mapa(x, y, 2):
			arma = str(av.get("arma", "bomba_caza"))
			d = datos.arma(arma)
			z = sim.mapa.suelo(x, y)[0]
			armas_sim.explosion(sim, [x, y, z], float(d.get("radio", 12)), float(d.get("daño", 180)), float(d.get("daño_vehiculo", 300)), mando._atacante(e), arma, d)
	elif tipo == "canonero":
		dur = float(h.get("duracion", 40))
		mando.canoneros.append({"equipo": e["equipo"], "sid": e["sid"], "hab": e["hab"], "pos": e["pos"], "fin": sim.t + dur, "prox": sim.t + 3.0,
								"grande": sim.t + 6.0, "avion": av})
		sim.evento("cmd_canonero", equipo=e["equipo"], habilidad=e["hab"], avion=av.get("nombre", ""), motor=av.get("motor", "motor_bombardero"), pos=e["pos"],
				   radio=float(av.get("orbita", 330)), altura=float(av.get("altura", 420)), vuelta=float(av.get("vuelta", 40)), duracion=dur)
	else:
		return False
	return True


def _barrer(sim, atacante, equipo: str, x: float, y: float, radio: float, prob: float, daño: float, arma: str) -> int:
	"""Una lluvia de balas en un círculo: alcanza a los que están al descubierto. Devuelve a cuántos."""
	n = 0
	for o in list(sim.soldados.values()):
		if not o.vivo or o.equipo == equipo or math.hypot(o.pos[0] - x, o.pos[1] - y) > radio * 3:
			continue
		if math.hypot(o.pos[0] - x, o.pos[1] - y) <= radio and sim.mapa.edificio_en(o.pos[0], o.pos[1]) is None:
			if sim.rng.random() < prob * {"tumbado": 0.6, "agachado": 0.8}.get(o.postura, 1.0):
				sim.dañar_soldado(o, daño * sim.rng.uniform(0.7, 1.4), atacante, arma, [x, y, 200.0])
				n += 1
		o.supresion = min(1.0, o.supresion + 0.35)
	for v in list(sim.vehiculos.values()):
		if not v.destruido and v.equipo != equipo and v.ocupantes() and math.hypot(v.pos[0] - x, v.pos[1] - y) <= radio + 2 \
				and int(v.datos.get("blindaje", 0) or 0) == 0:
			sim.dañar_vehiculo(v, daño * 0.8, atacante, arma, [x, y, 200.0])
	return n


def paso_canoneros(mando) -> None:
	sim = mando.sim
	for c in list(mando.canoneros):
		if sim.t >= c["fin"]:
			mando.canoneros.remove(c)
			sim.evento("cmd_canonero_fin", equipo=c["equipo"], pos=c["pos"])
			continue
		av, (x, y) = c["avion"], c["pos"][:2]
		oscuro = sim.opciones.get("hora", "dia") != "dia"
		radio = float(av.get("radio", 70))
		cerca = [o for o in sim.soldados.values() if o.vivo and o.equipo != c["equipo"] and math.hypot(o.pos[0] - x, o.pos[1] - y) < radio * 1.6
				 and sim.mapa.edificio_en(o.pos[0], o.pos[1]) is None and not o.sumergido]
		if sim.ticks % 30 == 0 and (oscuro or av.get("sensores")):
			for o in cerca:
				sim.detectados[c["equipo"]][o.id] = max(sim.detectados[c["equipo"]].get(o.id, 0), sim.t + 2.5)
		if sim.t < c["prox"]:
			continue
		dentro = [o for o in cerca if math.hypot(o.pos[0] - x, o.pos[1] - y) < radio]
		propios = [o for o in sim.soldados.values() if o.vivo and o.equipo == c["equipo"]]
		dentro = [o for o in dentro if all(math.dist(o.pos[:2], p.pos[:2]) > 14 for p in propios)]   # no tira encima de los suyos
		if dentro:
			b = sim.rng.choice(dentro)
			px, py = b.pos[0] + sim.rng.gauss(0, 3.5), b.pos[1] + sim.rng.gauss(0, 3.5)
		else:
			a, r = sim.rng.uniform(0, math.tau), radio * math.sqrt(sim.rng.random())
			px, py = x + math.cos(a) * r, y + math.sin(a) * r
			if any(math.hypot(px - p.pos[0], py - p.pos[1]) < 16 for p in propios):
				c["prox"] = sim.t + 1.0
				continue
		if not sim.mapa.dentro_mapa(px, py, 2):
			c["prox"] = sim.t + 0.5
			continue
		pos = [round(px, 1), round(py, 1), round(sim.mapa.suelo(px, py)[0], 1)]
		atac = mando._atacante(c)
		grande = av.get("grande")
		if grande and sim.t >= c["grande"]:
			c["grande"] = sim.t + float(av.get("cada_grande", 9))
			sim.evento("cmd_canonero_fuego", equipo=c["equipo"], pos=pos, arma=grande)
			d = datos.arma(grande)
			armas_sim.explosion(sim, pos, float(d.get("radio", 6)), float(d.get("daño", 120)), float(d.get("daño_vehiculo", 150)), atac, grande, d)
		else:
			sim.evento("cmd_canonero_fuego", equipo=c["equipo"], pos=pos, arma="minigun")
			_barrer(sim, atac, c["equipo"], px, py, 6.5, 0.5, 60, "minigun")
		c["prox"] = sim.t + sim.rng.uniform(2.2, 3.6)
