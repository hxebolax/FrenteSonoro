"""1.4.12 (foro, Def-Leppard): los sonidos propios de un arma en un pack, con el juego abierto y en el editor."""
import shutil

import pytest

from editor import contenido, esquemas, modelo
from juego.audio import motor as M
from juego.audio import sonidos
from juego.nucleo import rutas


@pytest.fixture
def pack(tmp_path, monkeypatch):
	serie = rutas.sonidos() / "serie"
	carpeta = tmp_path / "mio"
	carpeta.mkdir()
	shutil.copy2(serie / "cerrojo.ogg", carpeta / "cerrojo.ogg")
	real = sonidos.ruta_pack
	monkeypatch.setattr(sonidos, "ruta_pack", lambda p: carpeta if p == "mio" else real(p))
	return carpeta


def test_volver_a_leer_el_pack_ya_elegido(pack):
	otro = rutas.sonidos() / "serie" / "casquillo.ogg"
	b = sonidos.Banco(M.MotorNulo(), "mio")
	assert b.de_arma("cerrojo", "mosin_nagant") == "cerrojo" and b.ignorados == []
	shutil.copy2(otro, pack / "cerrojo_mosin_nagant.ogg")
	shutil.copy2(otro, pack / "cerrojo_kar98k_2.ogg")          # un solo guion bajo: no es una toma
	shutil.copy2(otro, pack / "cerrojo.wav")                   # tapado por cerrojo.ogg
	assert b.recargar("mio") is False                          # sin pedirlo, el mismo pack no se vuelve a leer
	assert b.recargar(forzar=True) is True
	b.esperar()
	assert b.de_arma("cerrojo", "mosin_nagant") == "cerrojo_mosin_nagant"
	assert b.de_arma("cerrojo", "kar98k") == b.de_arma("cerrojo", "mosin_pu") == "cerrojo"
	assert b.ignorados == ["cerrojo.wav", "cerrojo_kar98k_2.ogg"]


def test_volver_a_leer_un_archivo_cambiado_y_uno_quitado(pack):
	b = sonidos.Banco(M.MotorNulo(), "mio")
	instaladas = []
	real = b._instalar
	b._instalar = lambda c, item: (instaladas.append(item[:2]), real(c, item))[1]
	shutil.copy2(rutas.sonidos() / "serie" / "casquillo.ogg", pack / "cerrojo.ogg")
	b.recargar(forzar=True)
	b.esperar()
	assert ("tomas", "cerrojo") in instaladas                  # misma ruta, otro contenido: se lee de nuevo
	(pack / "cerrojo.ogg").unlink()
	b.recargar(forzar=True)
	b.esperar()
	assert b.variantes["cerrojo"] >= 1 and str(pack) not in str(b.rutas["cerrojo"])


def test_un_sonido_para_toda_una_familia(pack):
	shutil.copy2(pack / "cerrojo.ogg", pack / "cerrojo_precision.ogg")
	b = sonidos.Banco(M.MotorNulo(), "mio")
	assert b.de_arma("cerrojo", "mosin_pu") == "cerrojo_precision"
	assert b.de_arma("cerrojo", "mosin_nagant") == "cerrojo"


def test_los_packs_de_serie_no_tienen_archivos_que_no_suenen():
	assert sonidos.Banco(M.MotorNulo(), "real_cc0").ignorados == []


def test_el_editor_conoce_los_sonidos_de_un_arma(tmp_path):
	origen = tmp_path / "x.wav"
	origen.write_bytes(b"RIFF")
	carpeta = tmp_path / "pack"
	carpeta.mkdir()
	contenido.poner_sonido(carpeta, "cerrojo_mosin_nagant", origen)
	contenido.poner_sonido(carpeta, "cerrojo_inventado", origen)
	assert [p.name for p in contenido.archivos_sobrantes(carpeta)] == ["cerrojo_inventado.wav"]
	e = next(e for e in contenido.cobertura_pack(carpeta) if e.clave == "cerrojo_mosin_nagant")
	assert e.en_pack and "Mosin" in e.descripcion
	assert "cerrojo_mosin_nagant: 1 variante" in contenido.resumen_pack(carpeta)


def test_la_base_de_un_arma_es_una_familia():
	familias = esquemas.familias_conocidas(rutas.data(), "armas")
	assert {"fusil", "subfusil", "precision"} <= set(familias) and "lee_enfield_no4" not in familias
	assert "tanque" in esquemas.familias_conocidas(rutas.data(), "vehiculos")
