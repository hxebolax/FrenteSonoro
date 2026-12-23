"""Barcos y armas de las campañas del Atlántico (1.4.12). Uso: .venv\\Scripts\\python.exe herramientas\\datos_1412_atlantico.py

Añade a data/datos lo que falte (si ya está, lo pone al día). Fuentes: adjuntos/investigacion_atlantico_1412.md.
"""
import copy
import json
import sys
from pathlib import Path

DATOS = Path(__file__).resolve().parent.parent / "data" / "datos"
INFO = "1.4.12: herramientas/datos_1412_atlantico.py (campañas del Atlántico). Gobierno automático en juego/simulacion/travesia.py."


def armas(a: dict) -> dict:
	n = a["canon_naval"]
	cub = {**n, "cadencia": 0.3, "cargador": 1, "reserva": 45, "recarga": 3.5, "alcance": 1200, "_info": INFO}
	return {
		"canon_cubierta_88": {**cub, "nombre": "Cañón de cubierta de 88 mm", "daño": 150, "daño_vehiculo": 260, "penetracion_mm": 90,
							  "descripcion": "El cañón de la cubierta del submarino tipo VII. Solo dispara en superficie y no es el antiaéreo de 88: no comparten munición."},
		"canon_cubierta_105": {**cub, "nombre": "Cañón de cubierta de 105 mm", "daño": 170, "daño_vehiculo": 330, "penetracion_mm": 100,
							   "descripcion": "El cañón de cubierta del submarino grande tipo IX. Solo dispara en superficie."},
		"canon_naval_102": {**n, "nombre": "Cañón de 102 mm (4 pulgadas)", "daño_vehiculo": 300, "cadencia": 0.3, "_info": INFO,
							"descripcion": "El cañón de las corbetas y balandras de escolta británicas."},
		"erizo": {"nombre": "Erizo (Hedgehog)", "arquetipo": "carga_profundidad", "modo": "erizo", "daño": 0, "radio": 24, "alcance": 210, "cadencia": 0.2,
				  "cargador": 1, "reserva": 6, "recarga": 14.0, "daño_vehiculo": 900, "sonido": "erizo_salva", "sonido_recarga": "recarga_canon",
				  "sonido_explosion": "explosion_submarina",
				  "descripcion": "Veinticuatro bombas que salen por delante de la proa y caen en corro a unos 210 metros. Solo estallan si tocan un casco: si no oyes "
								 "nada, no has dado. Así no se pierde el contacto del sonar, como pasa con las cargas. En servicio de verdad desde finales de 1942.",
				  "_info": INFO},
	}


def vehiculos(v: dict) -> dict:
	d = v["destructor_tribal"]
	s = v["u_boot_vii"]

	def escolta(nombre, desc, vida, vel, giro, radio, capitan, otros, desde="1939-09-01"):
		x = copy.deepcopy(d)
		x.update(nombre=nombre, descripcion=desc, vida=vida, velocidad_max=vel, giro=giro, radio=radio, _info=INFO, desde=desde, canon_auto=capitan[0])
		x["asientos"] = [{"nombre": "capitán", "armas": capitan, "torreta": True, "protegido": True}] + [
			{"nombre": n, "armas": [w], "torreta": True} for n, w in otros]
		return x

	def mercante(nombre, desc, vida, vel, radio, motor="motor_vapor", giro=5):
		return {"nombre": nombre, "categoria": "agua", "locomocion": "agua_profunda", "vida": vida, "blindaje": 0, "velocidad_max": vel, "marcha_atras": 2,
				"aceleracion": 0.5, "giro": giro, "radio": radio, "alto": 11, "reaparicion": 0, "motor": motor, "calado": 5,
				"asientos": [{"nombre": "puente", "armas": [], "protegido": True}], "descripcion": desc, "_info": INFO, "desde": "1939-09-01"}

	aa, am = ("antiaéreo", "canon_antiaereo"), ("ametrallador", "ametralladora_vehiculo")
	viib, ixb = copy.deepcopy(s), copy.deepcopy(s)
	viib.update(nombre="U-Boot tipo VIIB", _info=INFO, velocidad_max=8.6,
				descripcion="Hermano mayor del tipo VIIC, con los mismos cinco tubos. De este tipo era el U-99 de Otto Kretschmer.")
	ixb.update(nombre="U-Boot tipo IXB", _info=INFO, vida=1500, velocidad_max=8.8, giro=8, radio=9, desde="1939-12-01",
			   descripcion="El submarino grande, de largo alcance: podía cruzar el Atlántico y volver. Seis tubos y un cañón de cubierta de 105 milímetros. "
						   "El U-123 llegó con él hasta el cabo Hatteras.")
	ixb["asientos"][1]["armas"] = ["canon_cubierta_105", "ametralladora_vehiculo"]
	viib["asientos"][1]["armas"] = ["canon_cubierta_88", "ametralladora_vehiculo"]
	vii = copy.deepcopy(s)
	vii["asientos"][1]["armas"] = ["canon_cubierta_88", "ametralladora_vehiculo"]
	return {
		"u_boot_vii": vii, "u_boot_viib": viib, "u_boot_ixb": ixb,
		"corbeta_flower": escolta("Corbeta clase Flower", "Un casco de ballenero con un cañón, sonar y cargas de profundidad. Se movían tanto que se decía que "
								  "cabeceaban hasta sobre la hierba mojada. Ellas llevaron el peso de la escolta.", 1500, 8.2, 17, 9,
								  ["canon_naval_102", "carga_profundidad"], [aa, am], "1940-04-01"),
		"corbeta_flower_1943": escolta("Corbeta clase Flower (1943)", "La corbeta de 1940 con radar centimétrico y erizo en la proa.", 1500, 8.2, 17, 9,
									   ["canon_naval_102", "carga_profundidad", "erizo"], [aa, am], "1942-11-01"),
		"balandra_stork": escolta("Balandra de escolta HMS Stork", "El buque del comandante Walker: seis cañones de 102 milímetros, sonar y muchas cargas.", 1900, 9.6, 15, 10,
								  ["canon_naval_102", "carga_profundidad"], [aa, am]),
		"destructor_vw": escolta("Destructor clase V y W", "Destructores de la Primera Guerra Mundial convertidos en escoltas, como el Walker, el Vanoc y el Vidette.",
								 1900, 11.0, 13, 11, ["canon_naval_102", "carga_profundidad"], [aa, am]),
		"fragata_river": escolta("Fragata clase River", "Más grande y cómoda que la corbeta, hecha para cruzar el océano entero. De esta clase era la Tay.", 1900, 10.0, 14, 10,
								 ["canon_naval_102", "carga_profundidad", "erizo"], [aa, am], "1942-05-01"),
		"carguero_vapor": mercante("Carguero de vapor", "Un vapor viejo y lento, cargado de madera, acero o grano. La mayor parte de los convoyes eran barcos así, con tripulaciones civiles.", 900, 5.5, 12),
		"petrolero": mercante("Petrolero", "Llevaba el combustible sin el que no volaba un avión ni andaba un tanque. Cuando ardía, ardía el mar.", 1500, 6.2, 14),
		"buque_liberty": mercante("Buque Liberty", "El carguero que los astilleros estadounidenses soldaban por secciones, algunos en pocas semanas. Más de 2.700.", 1300, 5.8, 13)
		| {"desde": "1941-09-27"},
		"ballenero_factoria": mercante("Ballenero factoría", "Un barco enorme para despedazar ballenas en alta mar. En la guerra llevaba petróleo. El Kosmos II, vacío, intentó embestir a un submarino.",
									   7000, 7.9, 18, giro=9),
	}


def _poner(archivo: str, nuevos: dict) -> None:
	r = DATOS / archivo
	d = json.loads(r.read_text(encoding="utf-8"))
	d.update(nuevos)
	r.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
	a = json.loads((DATOS / "armas.json").read_text(encoding="utf-8"))
	v = json.loads((DATOS / "vehiculos.json").read_text(encoding="utf-8"))
	na, nv = armas(a), vehiculos(v)
	_poner("armas.json", na)
	_poner("vehiculos.json", nv)
	print(f"{len(na)} armas y {len(nv)} barcos.")
	return 0


if __name__ == "__main__":
	sys.exit(main())
