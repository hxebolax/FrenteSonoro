"""1.4.12: las batallas en el mar (juego/simulacion/travesia.py) y cómo se cuentan."""
import math

import pytest

from juego.comunidad import guardado
from juego.ia.bots import Comandante
from juego.mundo import catalogo
from juego.simulacion import campanas, modos, submarinos, travesia
from juego.simulacion.simulacion import PASO, Simulacion


def _naval(cid, n):
	m = next(c for c in campanas.listar() if c["id"] == cid)["misiones"][n]
	eq = m["equipo_jugador"]
	sim = Simulacion(catalogo.construir(m["ficha_mapa"]), None, {"tickets": 100}, semilla=4)
	Comandante(sim, "normal")
	j = sim.añadir_soldado("J", eq, False)
	j.escuadra = 1
	sim.poner_modo(modos.crear("mision", m))
	sim.modo.jugador_id = j.id
	return sim, j, m


def _corre(sim, segundos):
	ev = []
	for _ in range(int(segundos / PASO)):
		sim.paso(PASO)
		ev += sim.sacar_eventos()
	return ev


NAVALES = [(c["id"], i) for c in campanas.listar() for i, m in enumerate(c["misiones"]) if m.get("travesia")]


def test_hay_cinco_misiones_en_el_mar():
	assert len(NAVALES) == 5


@pytest.mark.parametrize("cid,n", NAVALES)
def test_se_monta_navega_y_no_hay_papeles_en_el_agua(cid, n):
	sim, j, m = _naval(cid, n)
	assert not [s for s in sim.mapa.secretos if s.get("tipo") == "documento"]
	sim.aparecer(j)
	v = travesia.mi_barco(sim)
	assert v is not None and j.vehiculo == v.id
	antes = {x.id: list(x.pos) for x in sim.vehiculos.values() if travesia.es_auto(x)}
	_corre(sim, 12)
	assert sum(math.dist(sim.vehiculos[i].pos[:2], p[:2]) > 15 for i, p in antes.items() if i in sim.vehiculos) >= len(antes) * 0.6
	assert all(sim.mapa.es_agua(x.pos[0], x.pos[1]) for x in sim.vehiculos.values() if x.categoria == "agua")


def test_perder_el_convoy_o_tu_barco_acaba_la_mision():
	sim, j, m = _naval("ww2_atlantico_aliados", 0)
	sim.aparecer(j)
	_corre(sim, 1)
	assert sim.modo.objetivo_actual()["tipo"] == "escoltar"
	for v in [x for x in sim.vehiculos.values() if travesia.nombre(x) in ("Spero", "Ruckinge", "Finland", "Shuna")]:
		sim.dañar_vehiculo(v, 99999, None, "torpedo", None)
	ev = _corre(sim, 1)
	assert sum(e["tipo"] == "convoy" and e.get("estado") == "hundido" for e in ev) >= 4 and sim.terminada
	sim, j, m = _naval("ww2_atlantico_aliados", 0)
	sim.aparecer(j)
	_corre(sim, 1)
	sim.dañar_vehiculo(travesia.mi_barco(sim), 99999, None, "torpedo", None)
	_corre(sim, 1)
	assert sim.terminada


def test_una_batalla_naval_se_guarda_y_se_sigue(tmp_path, monkeypatch):
	monkeypatch.setattr(guardado.rutas, "partidas", lambda: tmp_path)
	monkeypatch.setattr(guardado.rutas, "config", lambda: tmp_path)
	sim, j, m = _naval("ww2_atlantico_alemania", 0)
	sim.aparecer(j)
	_corre(sim, 10)
	otra = guardado.cargar(guardado.guardar("mar", {"sim": sim}))["sim"]
	assert travesia.activa(otra) and travesia.nombre(travesia.mi_barco(otra)) == "U-99"
	p = travesia.punto_convoy(otra)
	_corre(otra, 10)
	assert math.dist(p[:2], travesia.punto_convoy(otra)[:2]) > 10


def test_lo_que_se_dice(app_robot):
	"""Los avisos navales y la corrección del observador se dicen: un decorador en mal sitio los dejó mudos."""
	from juego.interfaz import partida
	m = next(c for c in campanas.listar() if c["id"] == "ww2_atlantico_aliados")["misiones"][0]
	j = partida.iniciar_local(app_robot, m["ficha_mapa"], "mision", bots=0, mision=m)
	for _ in range(30):
		app_robot.paso(1 / 30, [])
	dichos = []
	j.decir_aviso = lambda clave, t, *a, **k: dichos.append(t)
	mi = m["equipo_jugador"]
	j._decir_convoy({"estado": "hundido", "papel": "mercante", "equipo": mi, "nombre": "Spero", "quedan": 6, "pos": [0, 0, 0]}, mi)
	j._decir_convoy({"estado": "sale", "equipo": "otro", "nombre": "U-574", "pos": [0, 0, 0]}, mi)
	assert "Hemos perdido el Spero." in dichos[0] and "6" in dichos[0] and "superficie" in dichos[1]
	assert "largo, 20 metros" in j._correccion_observador({"largo": 20, "lado": 0})
	j.salir_partida()


def test_el_submarino_hondo_no_es_un_barco_cualquiera():
	sim, j, m = _naval("ww2_atlantico_alemania", 1)
	sim.aparecer(j)
	v = travesia.mi_barco(sim)
	assert submarinos.es_submarino(v) and submarinos.profundidad(v) < 3
