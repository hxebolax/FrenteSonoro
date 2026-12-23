"""Guardar y cargar partidas sin conexión (1.4.12).

Cada partida es un archivo de ``data/partidas/guardadas``: una línea JSON con los datos para la lista (título, fecha,
versión, mods) y, detrás, la partida entera comprimida. Los dos trozos van firmados con una clave que se crea una vez en
este equipo (``data/config/clave_partidas.bin``) y no sale de él: solo se abren las partidas hechas aquí. Además, al leer
la partida solo se admiten clases del propio juego y unas pocas de Python, así que un archivo ajeno no puede ejecutar nada.

Una partida guardada solo se abre con la misma versión del juego y los mismos mods activos: por dentro la simulación
cambia de una versión a otra, y abrirla a medias daría fallos raros. En ese caso se dice claramente y no se borra.
"""
from __future__ import annotations

import hashlib
import hmac
import io
import json
import os
import pickle
import secrets
import time
import zlib
from pathlib import Path

from .. import VERSION
from ..nucleo import mods, registro, rutas
from ..nucleo.i18n import tr

log = registro.log("guardado")
FORMATO = 1
MAXIMO = 20                     # partidas que se conservan; al pasar, hay que borrar alguna
_MODULOS = {"builtins": {"set", "frozenset", "bytearray", "complex", "range", "slice", "object"},
			"collections": {"deque", "defaultdict", "OrderedDict", "Counter"}, "random": {"Random"}, "copyreg": {"_reconstructor", "__newobj__"},
			"array": {"array", "_array_reconstructor"}, "numpy": {"ndarray", "dtype"}, "numpy._core.multiarray": {"_reconstruct", "scalar"},
			"numpy._core.numeric": {"_frombuffer"}, "numpy.core.multiarray": {"_reconstruct", "scalar"}}


class ErrorPartida(Exception):
	"""No se puede guardar o abrir la partida; el texto se le dice a quien juega."""


def carpeta() -> Path:
	p = rutas.partidas() / "guardadas"
	p.mkdir(parents=True, exist_ok=True)
	return p


def _clave() -> bytes:
	p = rutas.config() / "clave_partidas.bin"
	try:
		k = p.read_bytes()
		if len(k) == 32:
			return k
	except OSError:
		pass
	k = secrets.token_bytes(32)
	p.write_bytes(k)
	return k


def _firma(cabecera: bytes, cuerpo: bytes) -> str:
	return hmac.new(_clave(), cabecera + b"\n" + hashlib.sha256(cuerpo).digest(), hashlib.sha256).hexdigest()


class _Lector(pickle.Unpickler):
	def find_class(self, modulo, nombre):
		if nombre in _MODULOS.get(modulo, ()):
			return super().find_class(modulo, nombre)
		if modulo.startswith("juego.") and "." not in nombre:
			c = super().find_class(modulo, nombre)
			if isinstance(c, type):                  # solo clases, nunca funciones sueltas
				return c
		raise ErrorPartida(tr("La partida guardada tiene algo que no es del juego y no se abre."))


def _mods() -> list[str]:
	return sorted(m["id"] for m in mods.activos())


def listar() -> list[dict]:
	"""Las partidas guardadas, de la más nueva a la más vieja: su cabecera más «ruta» y «abre» (vacío, o por qué no se puede)."""
	out = []
	for p in carpeta().glob("*.partida"):
		try:
			with open(p, "rb") as f:
				firma, linea = f.readline(200), f.readline(100000)
			c = json.loads(linea)
			c["ruta"] = p
			c["abre"] = _pega(c)
			c["_firma"] = firma
			out.append(c)
		except (OSError, ValueError):
			log.warning("Partida guardada ilegible: %s", p.name)
	return sorted(out, key=lambda c: c.get("fecha", 0), reverse=True)


def _pega(c: dict) -> str:
	if c.get("formato") != FORMATO or c.get("version") != VERSION:
		return tr("Se guardó con la versión {a} y tienes la {b}: solo se puede abrir con la misma versión.").format(a=c.get("version", "?"), b=VERSION)
	if c.get("mods") != _mods():
		return tr("Se guardó con otros mods activados: {m}. Actívalos igual y podrás abrirla.").format(m=", ".join(c.get("mods") or []) or tr("ninguno"))
	return ""


def guardar(titulo: str, datos: dict, resumen: str = "", ruta: Path | None = None) -> Path:
	"""Guarda ``datos`` (con la simulación dentro). ``ruta``: sustituye a esa partida."""
	if ruta is None and len(list(carpeta().glob("*.partida"))) >= MAXIMO:
		raise ErrorPartida(tr("Ya tienes {n} partidas guardadas, el máximo: borra alguna en Jugar, Cargar una partida.").format(n=MAXIMO))
	cuerpo = zlib.compress(pickle.dumps(datos, protocol=5), 3)
	cab = json.dumps({"formato": FORMATO, "version": VERSION, "mods": _mods(), "titulo": titulo, "resumen": resumen, "fecha": time.time()}, ensure_ascii=False).encode("utf-8")
	ruta = ruta or carpeta() / f"{time.strftime('%Y%m%d_%H%M%S')}_{secrets.token_hex(2)}.partida"
	tmp = ruta.with_suffix(".tmp")
	with open(tmp, "wb") as f:
		f.write(_firma(cab, cuerpo).encode() + b"\n" + cab + b"\n" + cuerpo)
		f.flush()
		os.fsync(f.fileno())
	os.replace(tmp, ruta)
	return ruta


def cargar(ruta: Path) -> dict:
	try:
		firma, cab, cuerpo = Path(ruta).read_bytes().split(b"\n", 2)
		cabecera = json.loads(cab)
	except (OSError, ValueError) as e:
		raise ErrorPartida(tr("El archivo de la partida está estropeado o ya no está.")) from e
	if not hmac.compare_digest(firma, _firma(cab, cuerpo).encode()):
		raise ErrorPartida(tr("Esta partida no se guardó en este equipo, o el archivo ha cambiado, y por seguridad no se abre."))
	pega = _pega(cabecera)
	if pega:
		raise ErrorPartida(pega)
	try:
		return _Lector(io.BytesIO(zlib.decompress(cuerpo))).load()
	except ErrorPartida:
		raise
	except Exception as e:
		log.exception("No se puede leer la partida")
		raise ErrorPartida(tr("El archivo de la partida está estropeado o ya no está.")) from e


def borrar(ruta: Path) -> None:
	Path(ruta).unlink(missing_ok=True)
