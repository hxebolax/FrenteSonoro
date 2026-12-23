"""1.4.12: dos movimientos a pie que pidieron en el foro: ir a cubierto con una tecla y bucear.

A cubierto: busca a menos de diez metros un sitio al que se llegue andando y donde el peligro no te vea agachado (con un
muro, un tronco, una casa o el terreno en medio), te lleva corriendo, te agacha y te deja mirando al peligro. Cualquier
tecla de movimiento lo cancela. No dice nada que tu soldado no sepa: el peligro es quien te acaba de disparar o el
enemigo más cercano que ve tu equipo; sin ninguno de los dos, se supone delante.

Bucear: nadando, la tecla de agacharse te hunde y la de saltar (o la de agacharse otra vez) te saca. Bajo el agua no te
ven ni te alcanzan las balas, vas despacio y aguantas veinte segundos; al acabarse el aire sales solo.
"""
from __future__ import annotations

import math

from ..mundo import geometria as geo
from ..mundo.mapa import NIVEL_MAR

RADIO_COBERTURA = 10.0
AIRE = 20.0
AVISO_AIRE = 5.0
RECUPERA_AIRE = 2.5          # segundos de aire por segundo en la superficie
FONDO_MINIMO = 2.2           # con menos agua no hay donde hundirse


# ------------------------------------------------------------------ a cubierto
def peligro(sim, s):
	"""(posición, "ataque" | "visto" | "delante", ¿es exacta?) de lo que hay que taparse."""
	vistos = [o for o in sim.soldados.values() if o.vivo and o.equipo != s.equipo and sim.detectado(s.equipo, o.id)]
	if s.dir_daño is not None and sim.t - s.ultimo_daño < 12:
		o = sim.soldados.get(s.ultimo_atacante) if s.ultimo_atacante is not None else None
		if o is not None and o in vistos:
			return list(o.pos), "ataque", True
		dx, dy, _ = geo.direccion(s.dir_daño)
		x, y = s.pos[0] + dx * 80, s.pos[1] + dy * 80
		return [x, y, max(sim.mapa.altura(x, y), s.pos[2] - 5)], "ataque", False
	cerca = min(vistos, key=lambda o: math.dist(o.pos, s.pos), default=None)
	if cerca is not None and math.dist(cerca.pos, s.pos) < 350:
		return list(cerca.pos), "visto", True
	dx, dy, _ = geo.direccion(s.rumbo)
	x, y = s.pos[0] + dx * 80, s.pos[1] + dy * 80
	return [x, y, max(sim.mapa.altura(x, y), s.pos[2] - 5)], "delante", False


def _tapa(sim, ojo, x, y, z, exacta: bool):
	"""Lo que tapa a alguien agachado en (x, y, z) de quien mira desde «ojo»: (tipo, nombre) o None si se le ve. Si no se
	sabe dónde está el enemigo, solo la dirección, vale únicamente lo que está pegado a ti (a menos de seis metros)."""
	r = sim.mapa.rayo(ojo, (x, y, z + 1.0), 2.0)
	if r is None or r[0] > 0.999:
		return None
	if not exacta:
		r = sim.mapa.rayo((x, y, z + 1.0), ojo, 0.5)
		if r is None or r[0] * math.dist((x, y), ojo[:2]) > 6.0:
			return None
	return r[1], (getattr(r[2], "tipo", "") if r[1] == "obstaculo" else "")


def _llega(sim, a, b) -> bool:
	"""¿Se anda de a a b en línea recta, sin paredes, obstáculos, vehículos ni desniveles?"""
	m = sim.mapa
	if m.cruza_pared(a[0], a[1], b[0], b[1], a[2] + 0.5) is not None or not sim.nav._sin_tropiezo(a, b):
		return False
	d = math.dist(a[:2], b[:2])
	z = a[2]
	for k in range(1, int(d) + 2):
		t = min(1.0, k / max(d, 0.01))
		x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
		h = m.suelo(x, y, z + 0.6)[0]
		if abs(h - z) > 0.8 or m.profundidad(x, y) > 1.0 or sim._choque_vehiculo(x, y, h) is not None:
			return False
		z = h
	return True


def ir_a_cubierto(sim, s) -> None:
	if s.vehiculo is not None or s.cayendo or s.nadando or s.incapacitado or not s.vivo:
		return
	if s.__dict__.get("a_cubierto"):
		s.a_cubierto = None                          # la misma tecla otra vez: déjalo
		sim.evento("cobertura", para=s.id, quien=s.id, estado="cancelada")
		return
	m = sim.mapa
	pos_p, motivo, exacta = peligro(sim, s)
	ojo = (pos_p[0], pos_p[1], pos_p[2] + 1.6)
	z0 = s.pos[2]
	aqui = _tapa(sim, ojo, s.pos[0], s.pos[1], z0, exacta)
	if aqui is not None:
		_llegada(sim, s, {"peligro": pos_p, "motivo": motivo, "tapa": aqui}, "ya")
		return
	mejor = None
	pasos = [(s.pos[0], s.pos[1], z0)]
	for salto in (False, True):
		for r in (1.5, 3.0, 4.5, 6.0, 7.5, 9.0):
			for k in range(16):
				a = math.tau * k / 16 + r
				x, y = s.pos[0] + math.cos(a) * r, s.pos[1] + math.sin(a) * r
				if not m.dentro_mapa(x, y, 5) or m.es_agua(x, y) or m.choque_obstaculo(x, y, z0) is not None:
					continue
				z = m.suelo(x, y, z0 + 0.6)[0]
				if abs(z - z0) > 2.0:
					continue
				tapa = _tapa(sim, ojo, x, y, z, exacta)
				if tapa is None:
					continue
				via = next((p for p in pasos if _llega(sim, p, (x, y, z)) and (p is pasos[0] or _llega(sim, pasos[0], p))), None)
				if via is None:
					continue
				camino = [(x, y)] if via is pasos[0] else [via[:2], (x, y)]
				largo = math.dist(s.pos[:2], camino[0]) + (math.dist(camino[0], camino[1]) if len(camino) > 1 else 0.0)
				if largo <= RADIO_COBERTURA + 4 and (mejor is None or largo < mejor[0]):
					mejor = (largo, camino, tapa)
			if mejor is not None:
				break
		if mejor is not None:
			break
		# No se llega en línea recta a ninguno: rodeando por un punto intermedio.
		for k in range(8):
			a = math.tau * k / 8
			x, y = s.pos[0] + math.cos(a) * 4.0, s.pos[1] + math.sin(a) * 4.0
			if m.dentro_mapa(x, y, 5):
				pasos.append((x, y, m.suelo(x, y, z0 + 0.6)[0]))
	if mejor is None:
		sim.evento("cobertura", para=s.id, quien=s.id, estado="nada", motivo=motivo)
		return
	largo, camino, tapa = mejor
	if s.postura != "pie":
		s.postura = "pie"
	s.a_cubierto = {"camino": camino, "peligro": pos_p, "motivo": motivo, "tapa": tapa, "hasta": sim.t + 3.0 + largo, "quieto": 0.0}
	sim.evento("cobertura", para=s.id, quien=s.id, estado="vas", distancia=round(largo), tapa=list(tapa), pos=[camino[-1][0], camino[-1][1], z0],
			   motivo=motivo)


def _llegada(sim, s, c: dict, estado: str) -> None:
	s.a_cubierto = None
	if s.postura == "pie":
		s.postura = "agachado"
		sim.evento("postura", quien=s.id, postura=s.postura, pos=list(s.pos))
	p = c["peligro"]
	sim.evento("cobertura", para=s.id, quien=s.id, estado=estado, tapa=list(c["tapa"]), motivo=c["motivo"],
			   rumbo=round(geo.rumbo_hacia(s.pos[0], s.pos[1], p[0], p[1]), 1), distancia=round(math.dist(p[:2], s.pos[:2])))


def paso_cobertura(sim, s, e, dt: float):
	"""(adelante, lateral) para seguir hacia la cobertura, o None si no va a ninguna. Moverse a mano la cancela."""
	c = s.__dict__.get("a_cubierto")
	if not c:
		return None
	if e.adelante or e.lateral or s.nadando:
		s.a_cubierto = None
		sim.evento("cobertura", para=s.id, quien=s.id, estado="cancelada")
		return None
	x, y = c["camino"][0]
	d = math.dist(s.pos[:2], (x, y))
	if d < 0.4:
		c["camino"].pop(0)
		if not c["camino"]:
			_llegada(sim, s, c, "llegas")
			return None
		return paso_cobertura(sim, s, e, dt)
	c["quieto"] = c["quieto"] + dt if s.velocidad < 0.3 else 0.0
	if sim.t > c["hasta"] or c["quieto"] > 1.0:
		s.a_cubierto = None
		sim.evento("cobertura", para=s.id, quien=s.id, estado="atascado")
		return None
	rel = math.radians(geo.dif_angulo(s.rumbo, geo.rumbo_hacia(s.pos[0], s.pos[1], x, y)))
	k = min(1.0, d / 0.8)
	return math.cos(rel) * k, math.sin(rel) * k


# ------------------------------------------------------------------ bucear
def bucear(sim, s) -> None:
	"""Hundirse o salir. Con poca agua no se puede."""
	if s.sumergido:
		salir(sim, s, "")
		return
	if sim.mapa.profundidad(s.pos[0], s.pos[1]) < FONDO_MINIMO:
		sim.evento("buceo", para=s.id, quien=s.id, estado="poca_agua")
		return
	if s.aire < 3.0:
		sim.evento("buceo", para=s.id, quien=s.id, estado="sin_aliento")
		return
	s.sumergido = True
	s.__dict__["_aire_avisado"] = False
	s.marcado_hasta = s.revelado_hasta = 0.0
	perder_pista(sim, s)
	sim.evento("buceo", quien=s.id, estado="dentro", pos=list(s.pos), aire=round(s.aire))


def salir(sim, s, motivo: str) -> None:
	if s.sumergido:
		s.sumergido = False
		sim.evento("buceo", quien=s.id, estado="fuera", motivo=motivo, pos=[s.pos[0], s.pos[1], NIVEL_MAR])


def perder_pista(sim, s) -> None:
	"""Los enemigos dejan de tenerte a la vista y los bots que te seguían dejan de saber dónde estás."""
	for eq, det in sim.detectados.items():
		if eq != s.equipo:
			det.pop(s.id, None)
	for c in getattr(sim.ia, "cerebros", {}).values():
		if getattr(c, "enemigo", None) == s.id:
			c.enemigo = None
			c.t_visto = -99.0


def paso_buceo(sim, s, dt: float) -> None:
	if not s.sumergido:
		if s.aire < AIRE:
			s.aire = min(AIRE, s.aire + RECUPERA_AIRE * dt)
		return
	if not s.nadando or sim.mapa.profundidad(s.pos[0], s.pos[1]) < FONDO_MINIMO - 0.4:
		salir(sim, s, "orilla")
		return
	s.aire -= dt
	if s.aire <= AVISO_AIRE and not s.__dict__.get("_aire_avisado"):
		s.__dict__["_aire_avisado"] = True
		sim.evento("buceo", para=s.id, quien=s.id, estado="aire", segundos=round(AVISO_AIRE))
	if s.aire <= 0:
		s.aire = 0.0
		salir(sim, s, "sin_aire")


def altura_buceo(sim, s, dt: float) -> float:
	"""La z de quien bucea: baja deprisa hasta unos tres metros, sin clavarse en el fondo."""
	fondo = NIVEL_MAR - sim.mapa.profundidad(s.pos[0], s.pos[1])
	meta = max(fondo + 0.1, NIVEL_MAR - 3.2)
	return max(meta, s.pos[2] - 1.6 * dt) if s.pos[2] > meta else meta
