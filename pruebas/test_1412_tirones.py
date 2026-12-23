"""1.4.12 (foro: tyrion-lannister): el juego se paraba un instante cuando los bots calculaban rutas. Ahora va a trozos."""
import math
import random

import pytest

from juego.mundo import catalogo
from juego.mundo.navegacion import Navegacion


@pytest.fixture(scope="module")
def mapa():
	return catalogo.construir(catalogo.ficha("h_stalingrado"))


def test_a_trozos_sale_lo_mismo_que_de_golpe(mapa):
	a, b = Navegacion(mapa), Navegacion(mapa)
	destino = mapa.banderas[0]["pos"]
	entero = a.campo(destino, "oruga")
	assert not b.pedir_campo(destino, "oruga")
	pasos = 0
	while not b.pedir_campo(destino, "oruga"):
		b.avanzar(500)
		pasos += 1
		assert pasos < 500
	assert pasos > 5
	assert b.campo(destino, "oruga") == entero


def test_al_cambiar_el_mapa_se_sigue_usando_el_campo_viejo(mapa):
	nav = Navegacion(mapa)
	destino = mapa.banderas[0]["pos"]
	viejo = nav.campo(destino, "pie")
	nav.mapa_cambiado()
	assert nav.pedir_campo(destino, "pie") and nav.campo(destino, "pie") is viejo
	nav.avanzar()                                # los costes, primero
	assert nav.pedir_campo(destino, "pie")       # y se apunta el campo nuevo
	for _ in range(200):
		nav.avanzar()
	nuevo = nav.campo(destino, "pie")
	assert nuevo is not viejo and nuevo == viejo
	assert not nav._caducados and not nav._en_marcha


def test_la_vista_rapida_dice_lo_mismo_que_el_rayo(mapa):
	r = random.Random(4)
	vistos = 0
	for _ in range(1500):
		if r.random() < 0.5:
			e = r.choice(mapa.edificios)
			x, y = r.uniform(e.x0 - 5, e.x1 + 5), r.uniform(e.y0 - 5, e.y1 + 5)
		else:
			x, y = r.uniform(0, mapa.tamano), r.uniform(0, mapa.tamano)
		ang, d = r.uniform(0, math.tau), r.uniform(0, 250)
		x2, y2 = x + math.cos(ang) * d, y + math.sin(ang) * d
		p, q = (x, y, mapa.suelo(x, y)[0] + r.choice((0.4, 1.6, 4.6))), (x2, y2, mapa.suelo(x2, y2)[0] + r.choice((0.4, 1.1, 4.6)))
		libre = mapa.rayo(p, q, paso=3.0) is None
		assert mapa.vision(p, q, humo=False) == libre
		vistos += libre
	assert 100 < vistos < 1400


def test_repartida_la_vista_mira_a_todos_cada_diez_pasos():
	from juego.simulacion.simulacion import PARTES_VISTA, Simulacion
	sim = Simulacion(catalogo.construir(catalogo.ficha("campo_instruccion")), None, {})
	a = sim.añadir_soldado("A", "A", False, "asalto")
	otros = [sim.añadir_soldado(f"B{i}", "B", False, "asalto") for i in range(7)]
	sim.detectados = {"A": {}, "B": {}}
	a.vivo, a.pos = True, [400.0, 400.0, sim.mapa.suelo(400, 400)[0]]
	for i, s in enumerate(otros):
		s.vivo, s.pos = True, [400.0 + i * 0.5, 406.0, sim.mapa.suelo(400 + i * 0.5, 406)[0]]
	for parte in range(PARTES_VISTA):
		sim._percepcion(parte)
	assert set(sim.detectados["A"]) == {s.id for s in otros}
