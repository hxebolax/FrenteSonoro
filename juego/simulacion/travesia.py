"""Convoyes, escoltas y submarinos que navegan solos (1.4.12, las campañas del Atlántico).

Una misión con «travesia» en su ficha es una batalla en el mar. No hay infantería: quien juega manda un barco y los demás
navegan solos, sin soldados bots a bordo (no gastan inteligencia de infantería y no se bajan en alta mar).

	"travesia": {
	  "barco": {"tipo": "u_boot_vii", "pos": [x, y], "rumbo": 90},          el barco de quien juega
	  "convoy": {"equipo": "B", "pos": [x, y], "rumbo": 0, "columnas": 2, "nudos": 8, "ruta": [[x, y], ...],
	             "barcos": [{"tipo": "carguero_vapor", "nombre": "Empire Miniver"}, ...]},
	  "sueltos": [{"tipo": "petrolero", "nombre": "Malay", "equipo": "B", "ruta": [[x, y], ...]}],
	  "escoltas": [{"tipo": "corbeta_flower", "nombre": "Bluebell", "equipo": "B"}, ...],
	  "submarinos": {"tipo": "u_boot_vii", "equipo": "B", "cuantos": 3, "a_la_vez": 2, "primero": 20, "cada": 45},
	  "radar": true,        el barco de quien juega lleva radar centimétrico: ve los submarinos en superficie
	  "asdic": 0.8          lo bueno que es el sonar de los escoltas enemigos (0..1)
	}

Reglas, para que se pueda jugar de oído:
- Los mercantes mantienen su puesto en la columna. Cuando torpedean a uno, los demás zigzaguean medio minuto.
- El escolta vigila alrededor del convoy. De noche ve un submarino en superficie a 170 metros (500 con proyectiles
  iluminantes, que dispara cuando estalla un torpedo; 700 de día; 90 con niebla). Sumergido solo lo encuentra el sonar,
  hasta 600 metros: es más fácil que te oiga si vas deprisa, y a menos de 70 metros pierde el eco, como en la realidad.
- El que tiene contacto va hacia él y suelta cargas de tres en tres, graduadas a la profundidad que cree. Cuanto más hondo
  y más despacio vayas, más se equivoca.
- El submarino enemigo se acerca a cota periscópica, lanza a menos de 330 metros de un mercante y se va hondo. Muy dañado,
  sale a la superficie: entonces le alcanzan los cañones y se le puede embestir.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

from ..mundo import geometria as geo
from ..mundo.mapa import NIVEL_MAR
from . import datos, submarinos
from .entidades import Entrada, Proyectil

NUDO = 0.5144
SEP_FILA, SEP_COLUMNA = 130.0, 190.0
ZIGZAG_S = 30.0
ILUMINA_S = 35.0
VISION = {"dia": 700.0, "atardecer": 400.0, "noche": 170.0}
VISION_LUZ = 500.0
VISION_NIEBLA = 90.0
ASDIC_CIEGO = 70.0
CARGAS_CADA = 9.0
CAÑON_CADA = 7.0
RADAR_ALCANCE = 1500.0
SUB_LANZA = 330.0


def activa(sim) -> bool:
	return sim.__dict__.get("travesia") is not None


def es_auto(v) -> bool:
	return bool(v.__dict__.get("auto"))


def iniciar(sim, ficha: dict, equipo: str) -> None:
	"""Pone los barcos de la ficha en el agua."""
	t = ficha.get("travesia")
	if not isinstance(t, dict):
		return
	e = {"ficha": t, "equipo": equipo, "mio": None, "ruta": [], "punto": None, "rumbo": 0.0, "i": 0, "vel": 4.0, "zigzag": -99.0, "ilumina": -99.0,
		 "luz": None, "contacto": {}, "subs_salidos": 0, "t_sub": float((t.get("submarinos") or {}).get("primero", 20)), "hundidos": 0, "total": 0,
		 "t_radar": 0.0, "t_paso": 0.0}
	sim.__dict__["travesia"] = e
	b = t.get("barco")
	if b:
		v = _poner(sim, b, equipo)
		if v is not None:
			v.__dict__["auto"] = False
			v.__dict__["mi_barco"] = True
			e["mio"] = v.id
	c = t.get("convoy")
	if c:
		eq = c.get("equipo", "B")
		e["punto"], e["rumbo"] = [float(c["pos"][0]), float(c["pos"][1])], float(c.get("rumbo", 0))
		e["vel"] = float(c.get("nudos", 8)) * NUDO
		e["ruta"] = [list(p) for p in c.get("ruta", [])]
		cols = max(1, int(c.get("columnas", 2)))
		for i, f in enumerate(c.get("barcos", [])):
			puesto = ((i % cols - (cols - 1) / 2) * SEP_COLUMNA, -(i // cols) * SEP_FILA)
			x, y = _sitio(e["punto"], e["rumbo"], puesto)
			v = _poner(sim, dict(f, pos=[x, y], rumbo=e["rumbo"]), eq)
			if v is not None:
				v.velocidad = e["vel"]
				v.__dict__["auto"] = {"papel": "mercante", "puesto": puesto}
				e["total"] += 1
	for f in t.get("sueltos", []):
		ruta = [list(p) for p in f["ruta"]]
		v = _poner(sim, dict(f, pos=ruta[0], rumbo=geo.rumbo_hacia(*ruta[0], *ruta[1 % len(ruta)])), f.get("equipo", "B"))
		if v is not None:
			v.velocidad = float(f.get("nudos", 8)) * NUDO
			v.__dict__["auto"] = {"papel": f.get("papel", "suelto"), "ruta": ruta, "i": 1 % len(ruta), "vel": float(f.get("nudos", 8)) * NUDO}
			e["total"] += 1
	esc = t.get("escoltas", [])
	for i, f in enumerate(esc):
		ang = 360.0 * i / max(1, len(esc)) + float(f.get("angulo", 45))
		centro = e["punto"] or [sim.mapa.tamano / 2, sim.mapa.tamano / 2]
		dx, dy, _ = geo.direccion(ang)
		r = _radio_pantalla(e)
		pos = f.get("pos") or [centro[0] + dx * r, centro[1] + dy * r]
		v = _poner(sim, dict(f, pos=pos, rumbo=e["rumbo"]), f.get("equipo", "B"))
		if v is not None:
			v.__dict__["auto"] = {"papel": "escolta", "angulo": ang, "t_carga": 0.0, "t_canon": 0.0, "t_ping": 0.0}


def _radio_pantalla(e) -> float:
	return 260.0 + 25.0 * e["total"] / 2


def _sitio(punto, rumbo: float, puesto) -> tuple[float, float]:
	dx, dy, _ = geo.direccion(rumbo)
	ax, ay = puesto
	return punto[0] + dy * ax + dx * ay, punto[1] - dx * ax + dy * ay


def _poner(sim, f: dict, equipo: str):
	v = sim.crear_vehiculo({"tipo": f["tipo"], "equipo": equipo, "pos": [f["pos"][0], f["pos"][1], NIVEL_MAR], "rumbo": f.get("rumbo", 0.0), "travesia": True})
	if v is not None and f.get("nombre"):
		v.__dict__["nombre_barco"] = str(f["nombre"])
	return v


def nombre(v) -> str:
	return v.__dict__.get("nombre_barco") or v.datos.get("nombre", v.tipo)


# ------------------------------------------------------------------ quien juega y su barco
def mi_barco(sim):
	e = sim.__dict__.get("travesia")
	return sim.vehiculos.get(e["mio"]) if e and e["mio"] is not None else None


def asiento_para(v, s) -> int | None:
	"""El puesto de mando es para las personas; los compañeros bots van a los otros."""
	libres = [i for i, a in enumerate(v.asientos) if a.ocupante is None]
	if s.es_bot:
		libres = [i for i in libres if i > 0]
	return libres[0] if libres else None


def puntos_aparicion(sim, equipo: str) -> list[dict]:
	v = mi_barco(sim)
	if v is None or v.destruido or v.equipo != equipo:
		return []
	return [{"id": f"vehiculo{v.id}", "nombre": nombre(v), "pos": list(v.pos), "tipo": datos.tipo_base(v.tipo)}]


# ------------------------------------------------------------------ objetivos
def punto_convoy(sim) -> list | None:
	e = sim.__dict__.get("travesia")
	if not e or e["punto"] is None:
		return None
	vivos = _mercantes(sim)
	if not vivos:
		return [e["punto"][0], e["punto"][1], 1.0]
	yo = mi_barco(sim)
	if yo is None:
		return [sum(v.pos[0] for v in vivos) / len(vivos), sum(v.pos[1] for v in vivos) / len(vivos), 1.0]
	v = min(vivos, key=lambda v: math.dist(v.pos[:2], yo.pos[:2]))
	return [v.pos[0], v.pos[1], 1.0]


def _mercantes(sim) -> list:
	return [v for v in sim.vehiculos.values() if es_auto(v) and not v.destruido and v.__dict__["auto"]["papel"] in ("mercante", "suelto")]


def _escoltas(sim, equipo: str) -> list:
	return [v for v in sim.vehiculos.values() if es_auto(v) and not v.destruido and v.equipo == equipo and v.__dict__["auto"]["papel"] == "escolta"]


# ------------------------------------------------------------------ gobierno de cada barco
def entrada(sim, v) -> Entrada:
	"""Lo que hace el timonel de un barco que navega solo (lo llama vehiculos_fisica.paso en cada paso)."""
	a = v.__dict__["auto"]
	if sim.t < a.get("_hasta", 0.0):
		return a["_e"]
	e = sim.travesia
	papel = a["papel"]
	if papel == "mercante":
		r = _mercante(sim, e, v, a)
	elif papel == "escolta":
		r = _escolta(sim, e, v, a)
	elif papel == "submarino":
		r = _submarino(sim, e, v, a)
	elif papel == "embiste":
		r = _embiste(sim, e, v, a)
	else:
		r = _suelto(sim, e, v, a)
	a["_e"], a["_hasta"] = r, sim.t + 0.2
	return r


def _hacia(sim, v, x: float, y: float, vel: float, cerca: float = 15.0) -> Entrada:
	"""Timón y máquinas hacia un punto, apartándose de los barcos que haya delante, de los bajos y del borde."""
	quiero = geo.rumbo_hacia(v.pos[0], v.pos[1], x, y)
	r = float(v.datos.get("radio", 8))
	dx, dy, _ = geo.direccion(v.rumbo)
	for o in sim.vehiculos.values():
		if o is v or o.destruido or o.categoria != "agua" or submarinos.sumergido(o) != submarinos.sumergido(v):
			continue
		ox, oy = o.pos[0] - v.pos[0], o.pos[1] - v.pos[1]
		frente = ox * dx + oy * dy
		lado = ox * dy - oy * dx                         # > 0: a estribor
		if 0 < frente < r * 3 + 45 and abs(lado) < r + float(o.datos.get("radio", 8)) + 8:
			quiero = v.rumbo + (-50 if lado > 0 else 50)
			vel *= 0.7
			break
	calado = float(v.datos.get("calado", 4)) + (submarinos.profundidad(v) if submarinos.es_submarino(v) else 0.0) + 2.0
	for giro in (0, 35, -35, 70, -70, 120, -120, 180):
		px, py, _ = geo.direccion(quiero + giro)
		if all(sim.mapa.dentro_mapa(v.pos[0] + px * d, v.pos[1] + py * d, 25) and sim.mapa.profundidad(v.pos[0] + px * d, v.pos[1] + py * d) > calado
			   for d in (40, 80)):
			quiero += giro
			break
	dif = geo.dif_angulo(v.rumbo, geo.norm_rumbo(quiero))
	vmax = float(v.datos.get("velocidad_max", 10))
	if submarinos.sumergido(v):
		vmax = float(v.datos.get("velocidad_sumergido", 4))
	return Entrada(adelante=geo.limitar(vel / vmax, 0.0, 1.0), lateral=geo.limitar(dif / 12.0, -1.0, 1.0))


def _mercante(sim, e, v, a) -> Entrada:
	x, y = _sitio(e["punto"], e["rumbo"], a["puesto"])
	dx, dy, _ = geo.direccion(e["rumbo"])
	atraso = (x - v.pos[0]) * dx + (y - v.pos[1]) * dy              # > 0: va retrasado
	vel = e["vel"] * geo.limitar(1.0 + atraso / 60.0, 0.45, 1.25)
	desvio = 28.0 * (1 if int((sim.t + v.id * 3.1) / 8.0) % 2 else -1) if sim.t - e["zigzag"] < ZIGZAG_S else 0.0
	zx, zy, _ = geo.direccion(e["rumbo"] + desvio)
	return _hacia(sim, v, x + zx * 110, y + zy * 110, vel)


def _suelto(sim, e, v, a) -> Entrada:
	p = a["ruta"][a["i"]]
	if math.dist(v.pos[:2], p) < 45:
		a["i"] = (a["i"] + 1) % len(a["ruta"])
		p = a["ruta"][a["i"]]
	return _hacia(sim, v, p[0], p[1], a["vel"])


def _embiste(sim, e, v, a) -> Entrada:
	"""El Kosmos II: un ballenero enorme y vacío que se echa encima del submarino que no puede sumergirse."""
	yo = mi_barco(sim)
	if yo is None or yo.destruido:
		return _suelto(sim, e, v, a)
	if not a.get("suelto"):                              # hasta que le toque, ronda a medio kilómetro
		if math.dist(yo.pos[:2], v.pos[:2]) > 560:
			return _hacia(sim, v, yo.pos[0], yo.pos[1], 6.5)
		return _hacia(sim, v, v.pos[0] * 2 - yo.pos[0], v.pos[1] * 2 - yo.pos[1], 5.0)
	return _hacia(sim, v, yo.pos[0], yo.pos[1], float(v.datos.get("velocidad_max", 8)))


# ------------------------------------------------------------------ escoltas
def vision(sim, pos=None) -> float:
	d = VISION.get(sim.opciones.get("hora", "dia"), 700.0)
	e = sim.__dict__.get("travesia") or {}
	if pos is not None and e.get("luz") and sim.t < e.get("ilumina", -99) and math.dist(pos[:2], e["luz"]) < 380:
		d = max(d, VISION_LUZ)
	if sim.opciones.get("clima") == "niebla":
		d = min(d, VISION_NIEBLA)
	elif sim.opciones.get("clima") in ("lluvia", "tormenta"):
		d *= 0.7
	return d


def _busca(sim, e, v, a) -> None:
	"""El vigía y el sonar de un escolta: apunta en a["contacto"] dónde cree que está el submarino."""
	mejor = None
	for sub in sim.vehiculos.values():
		if not submarinos.es_submarino(sub) or sub.destruido or sub.equipo == v.equipo:
			continue
		d = math.dist(sub.pos[:2], v.pos[:2])
		prof = submarinos.profundidad(sub)
		if prof <= submarinos.SUMERGIDO:
			if d < vision(sim, sub.pos):
				mejor = (0.0, sub, d, True)
		elif sim.t >= a["t_ping"] and ASDIC_CIEGO < d < submarinos.SONAR_ALCANCE and sim.opciones.get("clima") != "tormenta":
			vsub = float(sub.datos.get("velocidad_sumergido", 4.0))
			facil = float(e["ficha"].get("asdic", 0.7)) if sub.equipo == e["equipo"] else 0.6
			p = facil * (0.35 + 0.65 * min(1.0, abs(sub.velocidad) / vsub)) * (1.15 - d / submarinos.SONAR_ALCANCE * 0.6) * (1.0 if prof < 35 else 0.75)
			if sim.rng.random() < p and mejor is None:
				mejor = (12.0 + prof * 0.25, sub, d, False)
	if sim.t >= a["t_ping"]:
		a["t_ping"] = sim.t + 6.0
	if mejor is None:
		return
	error, sub, d, visto = mejor
	a["contacto"] = {"id": sub.id, "t": sim.t, "visto": visto, "prof": max(5.0, submarinos.profundidad(sub) + sim.rng.gauss(0, 6 + submarinos.profundidad(sub) * 0.2)),
					 "pos": [sub.pos[0] + sim.rng.gauss(0, error), sub.pos[1] + sim.rng.gauss(0, error)], "rumbo": sub.rumbo, "vel": sub.velocidad}
	e["contacto"][v.equipo] = a["contacto"]
	if not visto:
		sim.__dict__.setdefault("sonar", {}).setdefault(v.equipo, {})[sub.id] = sim.t + submarinos.SONAR_DURA
		for o in sub.ocupantes():
			sim.evento("sonar_enemigo", para=o, pos=[round(c, 1) for c in v.pos], distancia=int(d))
	elif sub.ocupantes() and sim.t - a.get("t_visto", -99) > 20:
		a["t_visto"] = sim.t
		for o in sub.ocupantes():
			sim.evento("convoy", para=o, estado="te_ven", nombre=nombre(v), pos=[round(c, 1) for c in v.pos], distancia=int(d))


def _escolta(sim, e, v, a) -> Entrada:
	if e.get("alto_fuego"):                              # el submarino se rinde: se quedan alrededor, sin disparar ni embestir
		yo = mi_barco(sim)
		ang = a["angulo"] + sim.t * 1.5
		dx, dy, _ = geo.direccion(ang)
		return _hacia(sim, v, yo.pos[0] + dx * 190, yo.pos[1] + dy * 190, 4.0)
	_busca(sim, e, v, a)
	c = a.get("contacto")
	if c is None or sim.t - c["t"] > 25.0:
		comun = e["contacto"].get(v.equipo)
		cerca = sorted(_escoltas(sim, v.equipo), key=lambda o: math.dist(o.pos[:2], comun["pos"]))[:2] if comun else []
		c = comun if comun and sim.t - comun["t"] < 25.0 and v in cerca else None
	if c is not None:
		dt = min(10.0, sim.t - c["t"])
		dx, dy, _ = geo.direccion(c["rumbo"])
		x, y = c["pos"][0] + dx * c["vel"] * dt, c["pos"][1] + dy * c["vel"] * dt
		d = math.hypot(x - v.pos[0], y - v.pos[1])
		sub = sim.vehiculos.get(c["id"])
		if c["visto"] and sub is not None and not submarinos.sumergido(sub):
			if sim.t >= a["t_canon"] and d < 450 and sim.t - c["t"] < 2.0:
				a["t_canon"] = sim.t + CAÑON_CADA * sim.rng.uniform(0.8, 1.3)
				_cañonazo(sim, v, sub)
			return _hacia(sim, v, x, y, float(v.datos.get("velocidad_max", 8)))
		if d < 28 and sim.t >= a["t_carga"] and submarinos.lleva_cargas(v):
			a["t_carga"] = sim.t + CARGAS_CADA
			for k in range(3):
				sim.__dict__.setdefault("cargas_prof", []).append({
					"pos": [v.pos[0] + sim.rng.gauss(0, 9), v.pos[1] + sim.rng.gauss(0, 9)], "t": sim.t + 2.5 + c["prof"] / 14.0 + k * 0.7, "quien": None, "equipo": v.equipo,
					"arma": "carga_profundidad", "prof": max(8.0, c["prof"] + sim.rng.gauss(0, 7)), "suave": v.equipo == e["equipo"]})
			sim.evento("carga_lanzada", quien=None, equipo=v.equipo, pos=[round(v.pos[0], 1), round(v.pos[1], 1), NIVEL_MAR])
		if d < 60 and sim.t - a["t_carga"] < -CARGAS_CADA + 6:      # acaba de soltarlas: seguir de largo
			px, py, _ = geo.direccion(v.rumbo)
			return _hacia(sim, v, v.pos[0] + px * 150, v.pos[1] + py * 150, float(v.datos.get("velocidad_max", 8)))
		return _hacia(sim, v, x, y, float(v.datos.get("velocidad_max", 8)) * 0.85)
	# Sin contacto: su puesto en la pantalla, que gira despacio alrededor del convoy.
	centro = punto_medio(sim, e)
	ang = a["angulo"] + sim.t * 1.1
	dx, dy, _ = geo.direccion(ang)
	r = _radio_pantalla(e)
	m = sim.mapa.tamano - 60
	x, y = geo.limitar(centro[0] + dx * r, 60, m), geo.limitar(centro[1] + dy * r, 60, m)
	return _hacia(sim, v, x, y, float(v.datos.get("velocidad_max", 8)) * 0.8)


def punto_medio(sim, e) -> list:
	vivos = _mercantes(sim)
	if vivos and e["punto"] is not None:
		return [sum(v.pos[0] for v in vivos) / len(vivos), sum(v.pos[1] for v in vivos) / len(vivos)]
	return e["punto"] or [sim.mapa.tamano / 2, sim.mapa.tamano / 2]


def _cañonazo(sim, v, blanco, arma: str = "", quien: int | None = None) -> None:
	"""Un disparo de verdad: sale el proyectil, vuela y cae cerca o acierta."""
	arma = arma or v.datos.get("canon_auto", "canon_naval")
	d = datos.arma(arma)
	vel = float(d.get("velocidad", 260))
	origen = [v.pos[0], v.pos[1], v.pos[2] + float(v.datos.get("alto", 8)) * 0.6]
	dist = math.dist(v.pos[:2], blanco.pos[:2])
	t = dist / vel
	bx, by, _ = geo.direccion(blanco.rumbo)
	error = 5.0 + dist * 0.045
	x = blanco.pos[0] + bx * blanco.velocidad * t + sim.rng.gauss(0, error)
	y = blanco.pos[1] + by * blanco.velocidad * t + sim.rng.gauss(0, error)
	rumbo = geo.rumbo_hacia(origen[0], origen[1], x, y)
	origen[0] += geo.direccion(rumbo)[0] * (float(v.datos.get("radio", 10)) + 2)
	origen[1] += geo.direccion(rumbo)[1] * (float(v.datos.get("radio", 10)) + 2)
	vz = (NIVEL_MAR + 1.0 - origen[2]) / t + 0.5 * 9.81 * float(d.get("gravedad", 1.0)) * t
	dx, dy, _ = geo.direccion(rumbo)
	p = Proyectil(sim.nuevo_id(), arma, origen, [dx * vel, dy * vel, vz], quien if quien is not None else -1, v.equipo, vehiculo=v.id)
	sim.proyectiles[p.id] = p
	sim.evento("disparo", quien=quien, arma=arma, pos=[round(c, 1) for c in origen], rumbo=round(rumbo, 1), equipo=v.equipo)


# ------------------------------------------------------------------ submarinos enemigos
def _sale_submarino(sim, e, f: dict) -> None:
	centro = punto_medio(sim, e)
	for _ in range(30):
		ang = e["rumbo"] + sim.rng.choice((-1, 1)) * sim.rng.uniform(40, 130)
		dx, dy, _ = geo.direccion(ang)
		r = sim.rng.uniform(620, 760)
		x, y = centro[0] + dx * r, centro[1] + dy * r
		if sim.mapa.dentro_mapa(x, y, 60) and sim.mapa.profundidad(x, y) > 40:
			break
	else:
		return
	v = _poner(sim, {"tipo": f.get("tipo", "u_boot_vii"), "pos": [x, y], "rumbo": geo.rumbo_hacia(x, y, *centro)}, f.get("equipo", "B"))
	if v is None:
		return
	e["subs_salidos"] += 1
	superficie = bool(f.get("superficie"))
	v.__dict__["prof"] = 0.0 if superficie else 9.0
	v.__dict__["auto"] = {"papel": "submarino", "fase": "acercarse", "torpedos": int(f.get("torpedos", 6)), "superficie": superficie, "t": sim.t}


def _submarino(sim, e, v, a) -> Entrada:
	prof = submarinos.profundidad(v)
	enemigos = [o for o in sim.vehiculos.values() if o.categoria == "agua" and not o.destruido and o.equipo != v.equipo and submarinos.lleva_cargas(o)]
	cazador = min(enemigos, key=lambda o: math.dist(o.pos[:2], v.pos[:2]), default=None)
	dc = math.dist(cazador.pos[:2], v.pos[:2]) if cazador is not None else 9999.0
	if v.vida < v.vida_max * 0.4 and a["fase"] != "arriba":
		a["fase"], a["t"] = "arriba", sim.t                      # tocado: tiene que salir a la superficie
		sim.evento("convoy", estado="sale", equipo=v.equipo, nombre=nombre(v), pos=[round(c, 1) for c in v.pos])
	if a["fase"] == "arriba":
		r = _huir(sim, v, cazador, float(v.datos.get("velocidad_max", 8)) * 0.55)
		r.cabeceo = 1.0
		return r
	merc = _mercantes(sim)
	blanco = min(merc, key=lambda o: math.dist(o.pos[:2], v.pos[:2]), default=None)
	if a["fase"] == "hondo":
		r = _huir(sim, v, cazador, 2.5)
		r.cabeceo = -1.0 if prof < a["hondo"] else 0.0
		if sim.t > a["t"] and dc > 260:
			a["fase"] = "acercarse"
		return r
	if blanco is None or a["torpedos"] <= 0:
		r = _huir(sim, v, cazador, 3.0)
		r.cabeceo = -1.0 if prof < 40 else 0.0
		return r
	oido = submarinos.detectado_por_sonar(sim, cazador.equipo, v) if cazador is not None else False
	if dc < 190 and (oido or prof <= submarinos.SUMERGIDO):
		_a_lo_hondo(sim, a, 25.0)
	d = math.dist(blanco.pos[:2], v.pos[:2])
	vt = float(datos.arma("torpedo").get("velocidad", 18))
	bx, by, _ = geo.direccion(blanco.rumbo)
	tv = d / vt
	x, y = blanco.pos[0] + bx * blanco.velocidad * tv, blanco.pos[1] + by * blanco.velocidad * tv
	rumbo = geo.rumbo_hacia(v.pos[0], v.pos[1], x, y)
	if d < SUB_LANZA and prof <= submarinos.PERISCOPIO and abs(geo.dif_angulo(v.rumbo, rumbo)) < 14:
		a["torpedos"] -= 1
		submarinos.lanzar_torpedo(sim, SimpleNamespace(id=-1, equipo=v.equipo), v, rumbo + sim.rng.gauss(0, float(e["ficha"].get("fallo_torpedos", 3.5))),
								  datos.arma("torpedo"), "torpedo")
		_a_lo_hondo(sim, a, 30.0)
	r = _hacia(sim, v, x, y, 8.0)
	quiere = 0.0 if a["superficie"] and d > SUB_LANZA else 9.0
	r.cabeceo = 1.0 if prof > quiere + 0.6 else -1.0 if prof < quiere - 0.6 else 0.0
	return r


def _a_lo_hondo(sim, a, segundos: float) -> None:
	a["fase"], a["t"], a["hondo"] = "hondo", sim.t + segundos, sim.rng.uniform(28, 55)


def _huir(sim, v, de, vel: float) -> Entrada:
	if de is None:
		dx, dy, _ = geo.direccion(v.rumbo)
		return _hacia(sim, v, v.pos[0] + dx * 200, v.pos[1] + dy * 200, vel)
	rumbo = geo.rumbo_hacia(de.pos[0], de.pos[1], v.pos[0], v.pos[1]) + 55 * (1 if v.id % 2 else -1)       # en curva, por dentro
	dx, dy, _ = geo.direccion(rumbo)
	return _hacia(sim, v, v.pos[0] + dx * 200, v.pos[1] + dy * 200, vel)


# ------------------------------------------------------------------ lo que pasa
def al_destruir(sim, v) -> None:
	"""Un barco de la travesía se hunde (lo llama Simulacion.destruir_vehiculo)."""
	e = sim.__dict__.get("travesia")
	if e is None or v.categoria != "agua":
		return
	a = v.__dict__.get("auto")
	if a and a["papel"] in ("mercante", "suelto", "embiste"):
		e["hundidos"] += 1
	sim.evento("convoy", estado="hundido", equipo=v.equipo, nombre=nombre(v), papel=a["papel"] if a else "mio", quedan=len(_mercantes(sim)), pos=[round(c, 1) for c in v.pos])
	if a and a["papel"] == "submarino":
		return
	alarma(sim, v.pos)


def alarma(sim, pos) -> None:
	"""Estalla un torpedo: el convoy zigzaguea y los escoltas iluminan el mar."""
	e = sim.travesia
	nueva = sim.t - e["zigzag"] > ZIGZAG_S
	e["zigzag"] = sim.t
	eq = next((v.equipo for v in _mercantes(sim)), None)
	if eq is None or not _escoltas(sim, eq):
		return
	if sim.opciones.get("hora") == "noche" and sim.opciones.get("clima") != "niebla":
		e["luz"], e["ilumina"] = [pos[0], pos[1]], sim.t + ILUMINA_S
		if nueva:
			sim.evento("convoy", estado="iluminan", equipo=eq, pos=[round(pos[0], 1), round(pos[1], 1), 60.0])


def _radar(sim, e) -> None:
	yo = mi_barco(sim)
	if yo is None or not e["ficha"].get("radar") or sim.t < e["t_radar"]:
		return
	e["t_radar"] = sim.t + 8.0
	subs = [v for v in sim.vehiculos.values() if submarinos.es_submarino(v) and not v.destruido and v.equipo != yo.equipo and not submarinos.sumergido(v)
			and math.dist(v.pos[:2], yo.pos[:2]) < RADAR_ALCANCE]
	if not subs:
		return
	v = min(subs, key=lambda v: math.dist(v.pos[:2], yo.pos[:2]))
	for o in yo.ocupantes():
		sim.evento("radar_barco", para=o, vehiculo=v.id, pos=[round(c, 1) for c in v.pos], distancia=int(math.dist(v.pos[:2], yo.pos[:2])))


def paso(sim, dt: float) -> None:
	"""Cada paso: avanza el punto guía del convoy, salen los submarinos y mira el radar."""
	e = sim.__dict__.get("travesia")
	if e is None:
		return
	if e["punto"] is not None:
		if e["ruta"]:
			p = e["ruta"][e["i"] % len(e["ruta"])]
			if math.dist(e["punto"], p) < 30:
				e["i"] += 1
				p = e["ruta"][e["i"] % len(e["ruta"])]
			dif = geo.dif_angulo(e["rumbo"], geo.rumbo_hacia(e["punto"][0], e["punto"][1], p[0], p[1]))
			e["rumbo"] = geo.norm_rumbo(e["rumbo"] + geo.limitar(dif, -1.2 * dt, 1.2 * dt))
		dx, dy, _ = geo.direccion(e["rumbo"])
		e["punto"][0] += dx * e["vel"] * dt
		e["punto"][1] += dy * e["vel"] * dt
	if sim.t < e["t_paso"]:
		return
	e["t_paso"] = sim.t + 0.5
	f = e["ficha"].get("submarinos")
	if f and e["subs_salidos"] < int(f.get("cuantos", 2)) and sim.t >= e["t_sub"]:
		fuera = sum(1 for v in sim.vehiculos.values() if es_auto(v) and not v.destruido and v.__dict__["auto"]["papel"] == "submarino")
		if fuera < int(f.get("a_la_vez", 2)):
			e["t_sub"] = sim.t + float(f.get("cada", 45))
			_sale_submarino(sim, e, f)
	_radar(sim, e)
	o = sim.modo.objetivo_actual() if hasattr(sim.modo, "objetivo_actual") else None
	yo = mi_barco(sim)
	if yo is not None and o is not None and o["tipo"] == "emerger" and submarinos.profundidad(yo) <= submarinos.SUMERGIDO:
		if not e.get("alto_fuego"):
			sim.evento("convoy", para=next(iter(yo.ocupantes()), None), estado="alto_fuego", equipo=yo.equipo, nombre=nombre(yo), pos=[round(c, 1) for c in yo.pos])
		e["alto_fuego"] = True
	if yo is not None and e["ficha"].get("artillero"):
		_artillero(sim, e, yo)


def _artillero(sim, e, yo) -> None:
	"""El compañero que lleva el cañón o la ametralladora pesada de tu barco dispara a lo que se ve en la superficie."""
	if submarinos.sumergido(yo) or sim.t < e.get("t_artillero", 0.0):
		return
	bot = next((s for a in yo.asientos[1:] if (s := sim.soldados.get(a.ocupante)) is not None and s.es_bot and s.vivo), None)
	if bot is None:
		return
	arma = next((r.arma for a in yo.asientos[1:] for r in a.ranuras if datos.arma(r.arma).get("modo") == "proyectil"), None)
	blancos = [v for v in sim.vehiculos.values() if v.categoria == "agua" and v.equipo and v.equipo != yo.equipo and not v.destruido
			   and not submarinos.sumergido(v) and math.dist(v.pos[:2], yo.pos[:2]) < min(380.0, vision(sim, v.pos) * 1.6)]
	if arma is None or not blancos:
		return
	e["t_artillero"] = sim.t + (9.0 if submarinos.es_submarino(yo) else 5.0)
	_cañonazo(sim, yo, min(blancos, key=lambda v: math.dist(v.pos[:2], yo.pos[:2])), arma, bot.id)
