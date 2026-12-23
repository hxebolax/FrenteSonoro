"""«Lo básico en una página» y «Por dónde empezar» (1.4.12, foro: karlos). Con las teclas y los botones que tenga puestos
cada persona, no con los de serie."""
from __future__ import annotations

from ..nucleo.i18n import es, tr

# (qué se consigue, acciones del teclado, acción en el mando o «texto:» si es una palanca o un gatillo)
BASICO = (
	(es("Andar"), ("adelante", "atras", "izquierda", "derecha"), es("palanca izquierda")),
	(es("Girar"), ("girar_izq", "girar_der"), es("palanca derecha")),
	(es("Correr, mientras la mantienes"), ("correr",), es("palanca izquierda a fondo")),
	(es("Buscar al enemigo más cercano y girarte hacia él"), ("blanco_sig", "encarar"), "blanco_sig"),
	(es("Disparar"), ("disparar",), es("gatillo derecho")),
	(es("Recargar"), ("recargar",), "recargar"),
	(es("Cambiar de arma"), ("arma_1", "arma_2", "arma_3"), "arma_sig"),
	(es("Lanzar una granada"), ("granada",), "granada"),
	(es("Agacharte o levantarte"), ("agachar",), "agachar"),
	(es("Ir a la cobertura más cercana"), ("cobertura",), "cobertura"),
	(es("Subir a un vehículo, bajar, recoger o abrir"), ("usar",), "usar"),
	(es("Qué hay que hacer ahora"), ("objetivo",), "objetivo"),
	(es("Que un sonido te guíe hasta un sitio: elige adónde"), ("baliza",), "baliza"),
	(es("Tu vida, tu arma y tu munición"), ("estado",), ""),
	(es("Dónde estás"), ("donde",), "donde"),
	(es("Las teclas de este momento"), ("ayuda",), "ayuda"),
)
EMPEZAR = (
	es("Primero, los tutoriales: Jugar, Entrenamiento y tutoriales. Con «Moverse y orientarse» y «Combate a pie» ya puedes jugar. Los de vehículos, aviación y sigilo pueden esperar."),
	es("Después, las misiones sueltas: Jugar, Misiones. Van de menos a más y «Bautismo de fuego» es la primera."),
	es("Tu primera campaña: «Marea de Acero», que está pensada para empezar y sube de dificultad poco a poco."),
	es("Las campañas históricas son más largas y más duras. Si te gusta volar, prueba «Los del 303», pero antes haz el tutorial de aviación."),
	es("Si una misión se te atasca, baja la dificultad en Opciones, Juego y ayudas. También hay trucos en Opciones, Trucos: con ellos no se gana experiencia, pero la historia sigue."),
	es("No hace falta aprenderse todas las teclas. Mayúsculas y F1 abre la lista de todo lo que puedes hacer en ese momento: eliges con las flechas y se hace."),
)


def _boton(app, accion: str) -> str:
	mando = app.mando
	for b, a in mando.asignacion("pie").items():
		if a == accion:
			return mando.nombre_boton(b)
	for b, a in mando.asignacion("segunda").items():
		if a == accion:
			return mando.nombre_boton("back+" + b)
	return ""


def lineas(app) -> list[str]:
	out = [tr("Con estas {n} cosas ya puedes jugar. Lo demás, cuando te haga falta.").format(n=len(BASICO))]
	for que, acciones, mando in BASICO:
		teclas = ", ".join(app.teclado.texto_teclas(a) for a in acciones)
		boton = _boton(app, mando) if mando and " " not in mando else tr(mando) if mando else ""
		out.append(tr("{q}: {t}.").format(q=tr(que), t=teclas) + (" " + tr("Con el mando: {b}.").format(b=boton) if boton else ""))
	return out


def empezar() -> list[str]:
	return [tr(x) for x in EMPEZAR]
