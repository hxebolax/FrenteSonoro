r"""Los sonidos nuevos de la 1.4.12: bucear, el M16 con silenciador, el cañón del Me 262, el avión cañonero y el mar.

Uso: .venv\Scripts\python.exe herramientas\datos_1412_sonidos.py

Añade las entradas al catálogo (data/sonidos/catalogo.json). Después se generan con herramientas\generar_sonidos.py y, para
el pack de grabaciones reales, con herramientas\sonidos_cc0 (recetas\_base_1412.py y componer_1412.py). Toca solo sus propias
entradas y se puede repetir.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "herramientas"))
from datos_china import _escribir, _leer  # noqa: E402

CATALOGO = RAIZ / "data" / "sonidos" / "catalogo.json"
CUERPO, ARMAS, VEHICULOS, MANDO = "Cuerpo y movimiento", "Armas", "Vehículos", "Mando y logística"


def sec(*eventos) -> dict:
	"""Una secuencia: (segundo, familia, params, ganancia[, duración])."""
	out = []
	for e in eventos:
		d = {"t": e[0], "familia": e[1], "params": e[2], "g": e[3]}
		if len(e) > 4:
			d["dur"] = e[4]
		out.append(d)
	return {"familia": "secuencia", "params": {"eventos": out, "sala": "ninguno", "mezcla_sala": 0.2}}


def burbujas(caudal: float) -> dict:
	return {"tipo": "burbujas", "caudal": caudal}


def tnt(kg: float, metros: float, entorno: str = "campo") -> dict:
	return {"kg_tnt": kg, "distancia": metros, "escombros": 0.0, "entorno": entorno, "mezcla_entorno": 0.3}


def acero(tamano: float, fuerza: float, f1: float | None = None, impactor: str = "acero") -> dict:
	d = {"material": "acero", "forma": "placa", "tamano": tamano, "impactor": impactor, "fuerza": fuerza}
	return dict(d, f1=f1) if f1 else d


def tiro(calibre: float, canon: float, metros: float, **mas) -> dict:
	return {"calibre_mm": calibre, "canon_m": canon, "accion": "ninguna", "casquillo": False, "distancia": metros, "entorno": "campo",
			"mezcla_entorno": 0.25, **mas}


def s(clave, grupo, descripcion, receta, duracion, lufs, respaldo, variantes=1, categoria="efectos", bucle=False) -> dict:
	return {"clave": clave, "categoria": categoria, "grupo": grupo, "bucle": bucle, "descripcion": descripcion, "receta": receta,
			"params": {"duracion": duracion, "lufs": lufs}, "variantes": variantes, "respaldo": respaldo}


SONIDOS = [
	s("bucear", CUERPO, "Brazada bajo el agua: estás buceando. El agua se mueve, sorda, sin chapoteo.",
	  sec((0, "whoosh", {"objeto": "palo", "velocidad": 6}, 0.5), (0.1, "liquido", burbujas(1.2), 0.5, 0.9)), 1.1, -23.0, "nadar", 2),
	s("bucear_entrar", CUERPO, "Metes la cabeza bajo el agua: el chapuzón corto y las burbujas que se cierran encima.",
	  sec((0, "liquido", {"tipo": "salpicadura", "caudal": 2.0}, 0.8, 0.5), (0.25, "liquido", burbujas(3.5), 0.7, 1.1)), 1.4, -20.0, "caida_agua"),
	s("bucear_salir", CUERPO, "Sales a la superficie: el agua que escurre al sacar la cabeza.",
	  sec((0, "liquido", burbujas(2.5), 0.4, 0.4), (0.25, "liquido", {"tipo": "salpicadura", "caudal": 2.5}, 0.9, 0.9)), 1.3, -20.0, "caida_agua"),
	s("bucear_sin_aire", CUERPO, "Se te acaba el aire bajo el agua: se te escapan las burbujas y el corazón late deprisa. Sal a respirar.",
	  sec((0, "liquido", burbujas(5.0), 0.9, 0.9), (0.2, "latido", {"ppm": 130}, 0.7, 1.3)), 1.6, -19.0, "caida_agua"),
	s("bucear_jadeo", CUERPO, "Sales sin aire: la bocanada y los jadeos al llegar a la superficie.",
	  sec((0, "liquido", {"tipo": "salpicadura", "caudal": 2.0}, 0.6, 0.6),
		  (0.15, "voz", {"tipo": "jadeo", "voz": "hombre", "intensidad_voz": 0.95}, 1.0, 2.0)), 2.2, -19.0, "caida_agua"),
	s("disparo_m16_silenciado", ARMAS, "Disparo del M16 con silenciador: un chasquido seco y el golpe del cierre, sin el estampido.",
	  sec((0, "arma_fuego", {"calibre_mm": 5.56, "canon_m": 0.45, "supresor": True, "accion": "ninguna", "casquillo": False, "distancia": 3,
							 "entorno": "ninguno", "mezcla_entorno": 0.0}, 1.0, 0.4),
		  (0.02, "golpe", acero(0.06, 0.6, 2300), 0.4), (0.06, "golpe", acero(0.05, 0.5, 2900), 0.35)), 0.45, -19.0, "disparo_silenciado", 3),
	s("disparo_mk108", ARMAS, "El cañón de 30 milímetros del Me 262: golpes graves y lentos, como un martillo neumático.",
	  sec((0, "arma_fuego", tiro(30.0, 0.58, 8), 1.0, 0.6), (0.03, "golpe", acero(0.4, 0.8), 0.4)), 0.6, -14.0, "canon_antiaereo", 3),
	s("canonero_rafaga", VEHICULOS, "El avión cañonero dispara sus ametralladoras de tambor: un rugido continuo que cae del cielo.",
	  sec(*[(round(i * 0.02, 3), "arma_fuego", tiro(7.62, 0.56, 120), 0.6, 0.35) for i in range(100)]), 2.8, -15.0, "disparo_ametralladora_pesada",
	  categoria="vehiculos"),
	s("canonero_40", VEHICULOS, "El avión cañonero dispara el Bofors de 40 milímetros: cuatro golpes secos seguidos, muy arriba.",
	  sec(*[(round(i * 0.5, 2), "arma_fuego", tiro(40.0, 2.2, 90), 1.0, 0.9) for i in range(4)]), 2.6, -14.0, "canon_antiaereo", categoria="vehiculos"),
	s("canonero_105", VEHICULOS, "El avión cañonero dispara el obús de 105 milímetros: un solo trueno grave desde el cielo.",
	  sec((0, "explosion_tnt", tnt(3.0, 110.0), 1.0)), 3.0, -14.0, "canon_artilleria", categoria="vehiculos"),
	s("motor_vapor", VEHICULOS, "La máquina de vapor de un carguero o de un escolta: el golpe lento de los pistones y el soplido del vapor.",
	  {"familia": "ambiente", "params": {"capas": [
		  {"familia": "motor", "params": {"tipo": "barco", "rpm": 180}, "g": 0.9},
		  {"familia": "viento", "params": {"velocidad": 12.0, "rafagas": 0.8, "silbido": 0.1}, "g": 0.35}], "sala": "ninguno", "mezcla_sala": 0.2}},
	  6.0, -18.0, "motor_buque", categoria="vehiculos", bucle=True),
	s("erizo_salva", ARMAS, "El erizo lanza su salva: veinticuatro golpes seguidos de mortero en la proa, en algo más de dos segundos.",
	  sec(*[(round(i * 0.1, 2), "explosion_tnt", tnt(0.08, 12.0), 0.7 + 0.3 * (i % 3) / 2, 0.8) for i in range(24)]), 3.2, -15.0, "disparo_mortero"),
	s("erizo_caen", ARMAS, "Las bombas del erizo caen al agua en círculo: una lluvia de chapuzones. Si una toca al submarino, estalla.",
	  sec(*[(round(i * 0.07 + (i * 7 % 5) * 0.012, 3), "liquido", {"tipo": "salpicadura", "caudal": 2.0 + i % 3}, 0.7, 0.5) for i in range(24)]),
	  2.4, -18.0, "caida_agua"),
	s("casco_cruje", VEHICULOS, "El casco del submarino cruje por la presión: vas demasiado hondo.",
	  sec((0, "golpe", acero(3.0, 0.6), 0.8), (0.5, "golpe", acero(4.0, 0.5), 0.7), (0.9, "golpe", acero(2.4, 0.4), 0.6),
		  (1.6, "golpe", acero(3.5, 0.7), 0.8)), 3.0, -19.0, "inmersion", 2),
	s("embestida", VEHICULOS, "Dos barcos chocan: el golpe del acero, el casco que se rasga y el agua que salta.",
	  sec((0, "explosion_tnt", tnt(1.5, 40.0), 0.6), (0, "golpe", acero(4.0, 1.0), 1.0), (0.25, "golpe", acero(2.5, 0.9), 0.8),
		  (0.6, "golpe", acero(3.2, 0.8), 0.7), (0.5, "liquido", {"tipo": "salpicadura", "caudal": 5.0}, 0.6, 1.6)), 3.0, -14.0, "vehiculo_choque",
	  categoria="vehiculos"),
	s("barco_hunde", VEHICULOS, "Un barco se hunde: las planchas que gimen, el agua que entra y el aire que sale a borbotones.",
	  sec((0, "explosion_tnt", tnt(20.0, 200.0), 0.7), (0.8, "golpe", acero(5.0, 0.8), 0.7), (1.7, "golpe", acero(4.2, 0.7), 0.7),
		  (2.8, "golpe", acero(5.5, 0.8), 0.6), (1.2, "liquido", {"tipo": "salpicadura", "caudal": 6.0}, 0.6, 3.0),
		  (2.5, "liquido", burbujas(6.0), 0.9, 3.4)), 6.0, -15.0, "explosion_submarina"),
	s("bengala_luz", MANDO, "Un escolta dispara un proyectil iluminante: el cañonazo, y la bengala que chisporrotea en lo alto. Te han visto.",
	  sec((0, "explosion_tnt", tnt(1.0, 60.0), 0.9), (1.2, "explosion_tnt", tnt(0.05, 60.0), 0.4),
		  (1.3, "fuego", {}, 0.4, 2.2)), 3.5, -16.0, "bengala_disparo"),
]


def catalogo() -> bool:
	t, crlf = _leer(CATALOGO)
	cat = json.loads(t)
	faltan = [x for x in SONIDOS if not any(e.get("clave") == x["clave"] for e in cat["sonidos"])]
	if not faltan:
		return False
	fin = t.rindex("]")
	nuevos = ",\n".join("  " + json.dumps(x, ensure_ascii=False, indent=1).replace("\n", "\n  ") for x in faltan)
	t = t[:fin].rstrip() + ",\n" + nuevos + "\n " + t[fin:]
	json.loads(t)
	return _escribir(CATALOGO, t, crlf)


if __name__ == "__main__":
	print("Cambiado: catalogo.json" if catalogo() else "Nada que cambiar: ya estaba al día")
