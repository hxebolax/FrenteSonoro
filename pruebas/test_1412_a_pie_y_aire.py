"""1.4.12: ir a cubierto, bucear, «¡Esperadme!», el apoyo aéreo y los objetivos que no terminan sin quien juega."""
import pytest

from juego.ia.bots import Comandante
from juego.mundo import catalogo
from juego.simulacion import apoyo_aereo, armas_sim, campanas, datos, modos, movimientos
from juego.nucleo import cifrado, rutas
from juego.simulacion.entidades import Entrada
from juego.simulacion.simulacion import PASO, Simulacion


def _corre(sim, segundos, hasta=None):
	ev = []
	for _ in range(int(segundos / PASO)):
		sim.paso(PASO)
		ev += sim.sacar_eventos()
		if hasta and hasta():
			break
	return ev


def _estados(ev, tipo):
	return [e["estado"] for e in ev if e["tipo"] == tipo]


@pytest.fixture
def valle(sim_valle):
	j = sim_valle.añadir_soldado("J", "A", False)
	sim_valle.aparecer(j)
	sim_valle.sacar_eventos()
	return sim_valle, j


def test_a_cubierto_te_tapa_y_se_cancela(valle):
	sim, j = valle
	o = next(o for o in sim.mapa.obstaculos if o.tipo in ("muro", "sacos", "tronco", "arbol") and sim.mapa.dentro_mapa(o.x, o.y, 60))
	j.pos[:] = [o.x, o.y - 6, sim.mapa.suelo(o.x, o.y - 6)[0]]
	movimientos.ir_a_cubierto(sim, j)
	ev = _corre(sim, 8, lambda: not j.__dict__.get("a_cubierto"))
	est = _estados(ev, "cobertura")
	assert est and est[-1] in ("llegas", "ya", "nada")
	if est[-1] == "llegas":
		assert j.postura == "agachado"
	j.a_cubierto = {"camino": [(j.pos[0] + 5, j.pos[1])], "peligro": (0, 0, 0), "motivo": "delante", "tapa": ("muro", ""), "hasta": sim.t + 9, "quieto": 0.0}
	assert movimientos.paso_cobertura(sim, j, Entrada(adelante=1.0), PASO) is None and j.a_cubierto is None
	assert _estados(sim.sacar_eventos(), "cobertura") == ["cancelada"]


def test_bucear_gasta_aire_y_sales_solo():
	sim = Simulacion(catalogo.construir(catalogo.ficha("cabo_tormenta")), modos.crear("conquista"), {"tickets": 100}, semilla=5)
	j = sim.añadir_soldado("J", "A", False)
	sim.aparecer(j)
	m = sim.mapa
	x, y = next((x, y) for x in range(40, int(m.tamano) - 40, 20) for y in range(40, int(m.tamano) - 40, 20) if m.profundidad(x, y) > 5)
	j.pos[:] = [x, y, 0.0]
	_corre(sim, 0.5)
	assert j.nadando
	movimientos.bucear(sim, j)
	assert j.sumergido and not sim.detectado("B", j.id)
	ev = _corre(sim, movimientos.AIRE + 2, lambda: not j.sumergido)
	est = _estados(ev, "buceo")
	assert "aire" in est and est[-1] == "fuera" and not j.sumergido and j.aire < 3
	movimientos.bucear(sim, j)
	assert not j.sumergido                                          # aún sin aliento
	_corre(sim, 9)
	assert j.aire == movimientos.AIRE


def test_esperadme(valle):
	sim, j = valle
	sim._pedir_espera(j)
	assert _estados(sim.sacar_eventos(), "espera") == ["nadie"]
	b = sim.añadir_soldado("B1", "A", True)
	sim.aparecer(b)
	v = next(v for v in sim.vehiculos.values() if v.equipo == "A" and v.categoria == "tierra" and len(v.asientos) > 1)
	v.asientos[0].ocupante, b.vehiculo, b.asiento = b.id, v.id, 0
	j.pos[:] = [v.pos[0] + 12, v.pos[1], v.pos[2]]
	sim._pedir_espera(j)
	assert sim.esperando_a(v) is not None and "te_espero" in [e.get("mensaje") for e in sim.sacar_eventos()]
	j.vehiculo = v.id
	assert sim.esperando_a(v) is None                               # has subido: sigue su camino


def test_el_apoyo_aereo_respeta_ejercito_y_fecha():
	h = cifrado.leer_json(rutas.data() / "datos" / "comandante.json")["habilidades"]
	assert apoyo_aereo.variante(h["pasada"], "eeuu", "1942-06-01") is None
	assert "Thunderbolt" in apoyo_aereo.variante(h["pasada"], "eeuu", "1944-06-06")["nombre"]
	assert apoyo_aereo.variante(h["pasada"], "usmc", "1945-02-19")["carga"] == "napalm"
	assert "AC-47" in apoyo_aereo.variante(h["canonero"], "eeuu_vietnam", "1968-01-31")["nombre"]
	assert "AC-130" in apoyo_aereo.variante(h["canonero"], "eeuu_vietnam", "1972-04-13")["nombre"]
	assert apoyo_aereo.variante(h["canonero"], "vietnam_norte", "1972-04-13") is None


def test_las_armas_nuevas_salen_en_su_fecha():
	def ids(f, clase):
		return [a if isinstance(a, str) else a.get("id") for a in datos.principales(clase, "eeuu_vietnam", f)]
	assert "m16a1_xm148" in ids("1967-06-01", "asalto") and "m16a1_m203" not in ids("1967-06-01", "asalto")
	assert "m16a1_m203" in ids("1970-06-01", "asalto") and "m16a1_xm148" not in ids("1970-06-01", "asalto")
	assert "garand" in " ".join(str(a) for a in datos.principales("asalto", "eeuu", "1944-06-06")).lower()


def test_los_bots_no_rematan_el_objetivo_sin_ti():
	for c in campanas.listar():
		for m in c["misiones"]:
			if m["objetivos"][0]["tipo"] == "destruir" and not m.get("travesia"):
				break
		else:
			continue
		break
	eq = m["equipo_jugador"]
	sim = Simulacion(catalogo.construir(m["ficha_mapa"]), None, {"tickets": 100}, semilla=3)
	ia = Comandante(sim, "normal")
	j = sim.añadir_soldado("J", eq, False)
	ia.crear_bots(eq, 2, escuadra_jugador=1, con_jugador=j.id)
	sim.poner_modo(modos.crear("mision", m))
	sim.modo.jugador_id = j.id
	_corre(sim, 0.2)
	ob = sim.objetivos[sim.modo.objetivos[0]["_objetivo"]]
	bot = next(s for s in sim.soldados.values() if s.es_bot and s.equipo == eq)
	j.pos[:] = [ob.pos[0] + 400, ob.pos[1], 0] if ob.pos[0] < sim.mapa.tamano / 2 else [ob.pos[0] - 400, ob.pos[1], 0]
	for _ in range(60):
		armas_sim._dañar_objetivo(sim, ob, 200, bot)
	assert ob.vida > 0 and "mision_te_esperan" in [e["tipo"] for e in sim.sacar_eventos()]
	j.pos[:] = [ob.pos[0] + 8, ob.pos[1], ob.pos[2]]
	if not j.vivo:
		sim.aparecer(j)
		j.pos[:] = [ob.pos[0] + 8, ob.pos[1], ob.pos[2]]
	for _ in range(5):
		armas_sim._dañar_objetivo(sim, ob, 200, bot)
	assert ob.vida <= 0


def test_ninguna_campana_se_gana_sola():
	"""Cada misión tiene al menos un objetivo que pide algo a quien juega, no solo aguantar mientras los demás hacen."""
	pide = {"capturar", "defender", "destruir", "eliminar", "llegar", "destruir_vehiculos", "sigilo", "eliminar_oficial", "rescatar", "recoger", "puesto_tirador",
			"contener", "contrafrancotirador", "escoltar", "emerger", "proteger"}
	for c in campanas.listar():
		for i, m in enumerate(c["misiones"]):
			assert {o["tipo"] for o in m["objetivos"]} & pide, (c["id"], i)


def test_las_escuadrillas_despegan_sin_estrellarse():
	"""Arrancaban todos a la vez, uno detrás de otro, y chocaban entre ellos o con el seto del final de la pista."""
	m = next(c for c in campanas.listar() if c["id"] == "pl_303")["misiones"][3]
	eq = m["equipo_jugador"]
	sim = Simulacion(catalogo.construir(m["ficha_mapa"]), None, {"tickets": 100}, semilla=3)
	ia = Comandante(sim, "normal")
	j = sim.añadir_soldado("J", eq, False)
	j.escuadra = 1
	ia.crear_bots("B", 9, escuadra_jugador=1, con_jugador=j.id)
	ia.crear_bots("A", 12)
	sim.poner_modo(modos.crear("mision", m))
	sim.modo.jugador_id = j.id
	ev = _corre(sim, 42)
	assert not [e for e in ev if e["tipo"] == "vehiculo_choque" and sim.vehiculos[e["vehiculo"]].categoria == "aire"]
	assert sum(e["tipo"] == "despegue" for e in ev) >= 14
	guardado = [sim.vehiculos[i] for i, s in sim.modo._reservados.items() if s == j.id]
	assert len(guardado) == 1 and datos.tipo_base(guardado[0].tipo) == "caza" and not sim.modo._estorba(sim, guardado[0])[0]


def test_el_fuego_propio_no_destruye_tu_deposito(valle):
	from juego.simulacion.entidades import Objetivo
	sim, j = valle
	enemigo = sim.añadir_soldado("E", "B", True)
	ob = Objetivo(sim.nuevo_id(), "Depósito", "deposito", [j.pos[0] + 9, j.pos[1], j.pos[2]], 600.0, 600.0, "A", 5.0)
	armas_sim._dañar_objetivo(sim, ob, 100, j)
	assert ob.vida == 600
	armas_sim._dañar_objetivo(sim, ob, 100, enemigo)
	assert ob.vida == 500


def test_de_dentro_de_un_vehiculo_siempre_se_sale(valle):
	"""Una lancha o un carro que se te echa encima no te deja encerrado: alejarse de su centro siempre se puede."""
	sim, j = valle
	x, y, z = j.pos
	v = sim.crear_vehiculo({"tipo": "m4_sherman", "equipo": "A", "pos": [x + 1.0, y, z], "rumbo": 0.0})
	r = float(v.datos.get("radio", 2.0)) * 0.8
	assert sim._choque_vehiculo(x, y, z) is v
	assert sim._choque_vehiculo(x - 0.1, y, z, desde=(x, y)) is None           # hacia fuera, sí
	assert sim._choque_vehiculo(x + 0.1, y, z, desde=(x, y)) is v              # hacia dentro, no
	assert sim._choque_vehiculo(v.pos[0] - r + 0.05, y, z, desde=(v.pos[0] - r - 0.05, y)) is v      # desde fuera no se entra


def test_el_desembarco_manda_a_la_playa_de_enfrente():
	"""«Llega a la playa» mandaba a la primera playa del mapa, hasta a 950 metros de donde se desembarca."""
	import math

	from juego.mundo import catalogo
	from juego.simulacion import campanas, modos
	from juego.simulacion.simulacion import Simulacion
	vistas = 0
	for c in campanas.listar():
		for ms in c["misiones"]:
			o = ms["objetivos"][0]
			if ms.get("plantilla") != "desembarco" or o.get("zona") != "La playa":
				continue
			sim = Simulacion(catalogo.construir(ms["ficha_mapa"]), None, {"tickets": 200}, semilla=1)
			m = modos.crear("mision", ms)
			sim.poner_modo(m)
			b = sim.banderas[next(x["bandera"] for x in ms["objetivos"][1:] if "bandera" in x)]["pos"]
			assert math.dist(m._punto(sim, m.objetivos[0])[:2], b[:2]) < 450, ms["id"]
			vistas += 1
	assert vistas >= 5
