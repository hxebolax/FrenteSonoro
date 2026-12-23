"""1.4.12: qué dirección dar a los amigos (juego/red/alcance.py) y «Lo básico en una página»."""
import socket
import struct
import threading

from juego.red import alcance, protocolo


def test_stun_lee_la_direccion():
	tid = b"0123456789ab"
	ip = struct.unpack(">I", socket.inet_aton("93.184.216.34"))[0] ^ alcance.MAGIA
	atr = struct.pack(">HHBBHI", 0x0020, 8, 0, 1, 1234, ip)
	assert alcance._leer_stun(struct.pack(">HHI", 0x0101, len(atr), alcance.MAGIA) + tid + atr, tid) == "93.184.216.34"
	assert alcance._leer_stun(b"basura", tid) == ""


def test_explica_cada_caso(monkeypatch):
	monkeypatch.setattr(alcance, "direcciones_locales", lambda: ("192.168.1.5", ""))
	monkeypatch.setattr(alcance, "direccion_publica", lambda: "93.184.216.34")
	monkeypatch.setattr(alcance, "responde", lambda *a: False)
	monkeypatch.setattr(alcance, "direccion_del_router", lambda: "100.70.1.1")
	r = alcance.comprobar(27960)
	assert r["compartida"] and "comparte" in " ".join(alcance.explicar(r))
	monkeypatch.setattr(alcance, "direccion_del_router", lambda: "93.184.216.34")
	r = alcance.comprobar(27960)
	assert not r["compartida"] and "cortafuegos" in " ".join(alcance.explicar(r))
	assert "Todavía no hay" in " ".join(alcance.explicar(alcance.comprobar(27960, False)))
	monkeypatch.setattr(alcance, "responde", lambda *a: True)
	assert "está abierto" in " ".join(alcance.explicar(alcance.comprobar(27960)))
	monkeypatch.setattr(alcance, "direccion_publica", lambda: "")
	assert "¿Hay conexión?" in " ".join(alcance.explicar(alcance.comprobar(27960)))


def test_responde_solo_con_un_servidor_del_juego():
	from juego.red.servidor import Servidor
	s = Servidor(["campo_instruccion"], puerto=0, bots_por_equipo=0, descubrir=False)
	s.host = "127.0.0.1"
	h = threading.Thread(target=s.escuchar, daemon=True)
	h.start()
	assert s.listo.wait(5)
	try:
		assert alcance.responde("127.0.0.1", s.puerto)
	finally:
		s.parar.set()
		h.join(3)
	assert not alcance.responde("127.0.0.1", s.puerto, 0.5)


def test_lo_basico_nombra_teclas_reales(app_robot):
	from juego.interfaz import lo_basico
	lineas = lo_basico.lineas(app_robot)
	assert len(lineas) == len(lo_basico.BASICO) + 1
	todo = " ".join(lineas)
	assert "sin tecla" not in todo and "espacio" in todo and "{" not in todo
	assert sum("Con el mando" in x for x in lineas) >= 14
	assert len(lo_basico.empezar()) == len(lo_basico.EMPEZAR)


def test_no_hay_nombres_sin_definir():
	"""Un nombre sin importar dejó sin abrir las misiones sueltas: solo se ve al entrar en esa pantalla."""
	import builtins
	import dis
	import types
	from pathlib import Path
	malos = []

	def mira(cod, conocidos, archivo):
		for i in dis.get_instructions(cod):
			if i.opname == "LOAD_GLOBAL" and i.argval not in conocidos:
				malos.append(f"{archivo}:{cod.co_firstlineno} {i.argval}")
		for c in cod.co_consts:
			if isinstance(c, types.CodeType):
				mira(c, conocidos, archivo)

	def globales(cod):
		out = {i.argval for i in dis.get_instructions(cod) if i.opname in ("STORE_NAME", "STORE_GLOBAL")}
		for c in cod.co_consts:
			if isinstance(c, types.CodeType):
				out |= {i.argval for i in dis.get_instructions(c) if i.opname == "STORE_GLOBAL"} | globales(c) if c.co_name != "<module>" else set()
		return out
	raiz = Path(__file__).resolve().parent.parent
	for f in [*(raiz / "juego").rglob("*.py"), *(raiz / "editor").glob("*.py")]:
		t = f.read_text(encoding="utf-8")
		if " import *" in t:
			continue
		cod = compile(t, str(f), "exec")
		mira(cod, globales(cod) | set(dir(builtins)) | {"__file__", "__name__", "__annotations__", "__conditional_annotations__"}, f.name)
	assert malos == []


def test_se_abren_las_misiones_sueltas_y_el_creador_de_objetivos(app_robot):
	from juego.interfaz.pantallas import MenuMision
	from juego.simulacion import generador_misiones as gm
	for m in gm.listar():
		app_robot.poner(MenuMision(app_robot, m))
		assert app_robot.pila[-1].opciones


def test_las_zonas_de_los_objetivos_existen_en_cada_idioma(monkeypatch):
	"""En inglés y en chino «vuelve a la base» mandaba a la base enemiga: la zona no se encontraba por su nombre."""
	from juego.mundo import catalogo
	from juego.nucleo import i18n
	from juego.simulacion import campanas, generador_misiones as gm
	from juego.simulacion.modos import es_zona
	monkeypatch.setenv("FRENTE_TODOS_LOS_MODS", "1")
	antes = i18n.actual()
	try:
		for idioma in ("es", "en", "zh"):
			i18n.cargar(idioma)
			ms = [m for c in campanas.listar() for m in c["misiones"]] + [m for m in gm.listar() if not m.get("_usuario")]
			malas = []
			for m in ms:
				zonas = {z for o in m["objetivos"] for z in (o.get("zona"), o.get("extraccion")) if z and "pos" not in o or z and z == o.get("extraccion")}
				if zonas:
					hay = catalogo.construir(m.get("ficha_mapa") or catalogo.ficha(m["mapa"])).zonas
					malas += [(m["id"], z) for z in zonas if not any(es_zona(h, z) for h in hay)]
			assert malas == [], idioma
	finally:
		i18n.cargar(antes)
