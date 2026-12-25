"""1.4.13: los avisos del mando dicen los botones con los nombres elegidos en Opciones, no siempre los de Xbox."""
import pytest

from juego.interfaz import menus, pantallas, pantallas_aprender, pantallas_partida


def nombres(app, cual):
	app.cfg.poner("mando.nombres", cual)
	app.voz.registro.clear()


@pytest.mark.parametrize("cual, salir", [("xbox", "o B dos veces"), ("ps", "o Círculo dos veces"), ("nintendo", "o A dos veces"),
										 ("posicion", "o botón derecho dos veces")])
def test_probar_el_mando_dice_el_boton_de_salir(app_robot, cual, salir):
	app = app_robot
	nombres(app, cual)
	app.poner(pantallas.MenuMando(app))
	app.poner(pantallas.PruebaMando(app))
	assert salir in app.voz.registro[-1]
	app.mando.captura("b")
	app.mando.captura("b")                               # y con ese botón, dos veces, se sale
	assert isinstance(app.pila[-1], pantallas.MenuMando)


def test_probar_el_mando_dice_para_que_sirve_vista(app_robot):
	app = app_robot
	nombres(app, "ps")
	app.poner(pantallas.PruebaMando(app))
	app.mando.captura("back")
	assert app.voz.registro[-1].startswith("Botón Share o Crear") and "tu estado" in app.voz.registro[-1]
	app.cfg.poner("mando.modificador_pegajoso", True)
	app.mando.captura("back")                            # sigue escuchando, y con el modificador pegajoso hace otra cosa
	assert "el siguiente botón hace su segunda acción" in app.voz.registro[-1]


def test_las_opciones_del_mando_cambian_de_nombres_sin_salir(app_robot):
	app = app_robot
	nombres(app, "xbox")
	m = pantallas.MenuMando(app)
	app.poner(m)
	textos = lambda: " ".join(o.texto_completo() + " " + menus._txt(o.ayuda) for o in m.opciones)
	assert "manteniendo botón Vista" in textos()
	app.cfg.poner("mando.nombres", "ps")
	assert "manteniendo botón Share o Crear" in textos() and "Vista" not in textos()


def test_los_demas_avisos_usan_los_nombres_elegidos(app_robot):
	app = app_robot
	nombres(app, "ps")
	entrada = menus.EntradaTexto(app, "Nombre", lambda v: None)
	app.poner(entrada)
	entrada._tecla_mando(pantallas.pygame.K_HOME)
	assert "L1 y R1 saltan" in app.voz.registro[-1] and "Equis acepta y Círculo cancela" in app.voz.registro[-1]
	explorador = app.mando.con_nombres(pantallas_partida._txt_ayuda_explorador())
	assert "Equis pone la baliza y Círculo sale" in explorador
	campo = pantallas_aprender.PantallaCampoTiro.ayuda(entrada)
	assert "Equis para disparar" in campo and "Círculo para terminar" in campo


@pytest.mark.parametrize("idioma", ["en", "zh"])
def test_las_traducciones_no_llevan_los_botones_fijos(app_robot, idioma):
	import json
	import re
	from pathlib import Path
	textos = json.loads((Path(__file__).parent.parent / "data" / "idiomas" / idioma / "textos.json").read_text(encoding="utf-8"))["textos"]
	con_huecos = {k: v for k, v in textos.items() if "{a}" in k and "mando" in k or "{back}" in k}
	assert len(con_huecos) >= 10
	for k, v in con_huecos.items():
		assert not re.search(r"(?<![A-Za-z0-9{])(LB|RB|View|A|B|X|Y)(?![A-Za-z0-9}])", v), v
