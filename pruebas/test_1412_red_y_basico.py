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
