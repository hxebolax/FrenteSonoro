"""1.4.12: guardar y cargar partidas sin conexión, y los trucos."""
import json
import math

import pytest

from juego.comunidad import guardado
from juego.ia.bots import Comandante
from juego.mundo import catalogo
from juego.simulacion import campanas, modos
from juego.simulacion.simulacion import PASO, Simulacion


@pytest.fixture
def carpeta(tmp_path, monkeypatch):
	monkeypatch.setattr(guardado.rutas, "partidas", lambda: tmp_path)
	monkeypatch.setattr(guardado.rutas, "config", lambda: tmp_path)
	return tmp_path


def _mision(cid="ww2_eeuu", n=0, bots=6):
	m = next(c for c in campanas.listar() if c["id"] == cid)["misiones"][n]
	eq = m.get("equipo_jugador", "A")
	sim = Simulacion(catalogo.construir(m["ficha_mapa"]), None, {"tickets": 100}, semilla=5)
	ia = Comandante(sim, "normal")
	j = sim.añadir_soldado("J", eq, False)
	ia.crear_bots("A", bots, escuadra_jugador=1, con_jugador=j.id)
	ia.crear_bots("B", bots)
	sim.poner_modo(modos.crear("mision", m))
	sim.modo.jugador_id = j.id
	return sim, j


def _huella(sim):
	return (round(sim.t, 3), sorted((s.id, s.vivo, round(s.vida, 2), [round(x, 2) for x in s.pos]) for s in sim.soldados.values()),
			sorted((v.id, round(v.vida, 1), [round(x, 2) for x in v.pos]) for v in sim.vehiculos.values()), sim.modo.actual)


def test_cargar_sigue_igual(carpeta):
	sim, j = _mision()
	for _ in range(int(12 / PASO)):
		sim.paso(PASO)
	r = guardado.guardar("Prueba", {"sim": sim, "jugador": j.id}, "resumen")
	lista = guardado.listar()
	assert [c["titulo"] for c in lista] == ["Prueba"] and lista[0]["abre"] == ""
	otra = guardado.cargar(r)["sim"]
	assert _huella(otra) == _huella(sim)
	for x in (sim, otra):
		x.sacar_eventos()
		for _ in range(int(10 / PASO)):
			x.paso(PASO)
	assert otra.t == sim.t and len(otra.sacar_eventos()) > 0
	assert otra.modo.actual == sim.modo.actual and len(otra.soldados) == len(sim.soldados)


def test_no_se_abre_lo_ajeno(carpeta, monkeypatch):
	r = guardado.guardar("x", {"a": 1})
	assert guardado.cargar(r) == {"a": 1}
	b = bytearray(r.read_bytes())
	b[-1] ^= 1
	r.write_bytes(bytes(b))
	with pytest.raises(guardado.ErrorPartida):
		guardado.cargar(r)
	r2 = guardado.guardar("y", {"a": 2})
	(carpeta / "clave_partidas.bin").write_bytes(b"k" * 32)       # otro equipo
	with pytest.raises(guardado.ErrorPartida):
		guardado.cargar(r2)


def test_no_ejecuta_nada(carpeta):
	class Malo:
		def __reduce__(self):
			return print, ("no",)
	with pytest.raises(guardado.ErrorPartida):
		guardado.cargar(guardado.guardar("z", {"m": Malo()}))


def test_otra_version_se_dice(carpeta, monkeypatch):
	r = guardado.guardar("x", {"a": 1})
	monkeypatch.setattr(guardado, "VERSION", "9.9.9")
	assert "9.9.9" in guardado.listar()[0]["abre"]
	with pytest.raises(guardado.ErrorPartida):
		guardado.cargar(r)


def test_trucos(carpeta):
	sim, j = _mision(bots=2)
	assert not sim.con_trucos
	sim.poner_trucos({"invulnerable": True, "municion": True, "reaparicion": True, "localizar": True})
	assert sim.con_trucos and sim.espera_reaparicion() == 0
	sim.aparecer(j)
	sim.dañar_soldado(j, 500, None, "granada", None)
	assert j.vivo and j.vida >= 100
	for r in j.ranuras:
		r.cargador = r.reserva = 0
	for _ in range(20):
		sim.paso(PASO)
	assert j.ranuras[0].cargador == j.ranuras[0].datos["cargador"]
	enemigos = [s for s in sim.soldados.values() if s.equipo != j.equipo and s.vivo]
	assert enemigos and all(sim.detectado(j.equipo, e.id) for e in enemigos)
	bot = next(s for s in sim.soldados.values() if s.es_bot and s.vivo)
	sim.dañar_soldado(bot, 500, None, "granada", None)
	assert not bot.vivo or getattr(bot, "incapacitado", False)      # los trucos son solo para quien juega
	sim.dañar_soldado(j, 999, None, "suicidio", None)
	assert not j.vivo


def test_por_la_pantalla(carpeta, app_robot):
	"""Guardar desde la pausa, salir, y seguirla desde el menú."""
	from juego.interfaz import partida
	from juego.interfaz.pantallas import MenuGuardadas, MenuPrincipal
	from juego.interfaz.pantallas_partida import menu_pausa
	app = app_robot
	app.poner(MenuPrincipal(app))
	m = next(c for c in campanas.listar() if c["id"] == "ww2_eeuu")["misiones"][0]
	j = partida.iniciar_local(app, m["ficha_mapa"], "mision", bots=4, mision=dict(m, bots={"A": 4, "B": 4}), campana={"id": "ww2_eeuu", "indice": 0, "total": 3})
	for _ in range(60):
		app.paso(1 / 30, [])
	j.f.sim.aparecer(j.f.sim.soldados[j.jid])
	for _ in range(30):
		app.paso(1 / 30, [])
	t = j.f.sim.t
	menu_pausa(app, j)
	next(o for o in app.pila[-1].opciones if (o.texto() if callable(o.texto) else o.texto).startswith("Guardar y salir")).accion()
	assert j not in app.pila and len(guardado.listar()) == 1
	app.poner(MenuGuardadas(app))
	n = partida.cargar_guardada(app, guardado.listar()[0]["ruta"])
	assert n is not None and math.isclose(n.f.sim.t, t, abs_tol=0.2) and n.info["campana"]["id"] == "ww2_eeuu"
	for _ in range(60):
		app.paso(1 / 30, [])
	assert n.f.sim.t > t and callable(n.info["revancha"])
	json.dumps(n.info["argumentos"], default=str)
	n.salir_partida()
