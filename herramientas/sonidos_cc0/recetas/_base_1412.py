"""Pack real del juego base, 1.4.12: bucear, M16 con silenciador, cañón del Me 262, avión cañonero y batallas en el mar.
Orden: build.py _base_1412, docs.py _base_1412 y componer_1412.py. El revisor de siempre: verify.py _base_1412."""
from _comun import *

a("bucear", 484184, 0.95, 1.05, fi=0.08, fo=0.25)
a("bucear__2", 484184, 2.95, 0.95, fi=0.08, fo=0.25)
NOTE["bucear"] = "Movimientos bajo el agua, grabados con el micrófono sumergido: una brazada de quien bucea."
a("bucear_entrar", 434978, 1.33, 1.60, fo=0.4)
NOTE["bucear_entrar"] = "Una zambullida en una piscina, muy de cerca."
a("bucear_salir", 761566, 1.85, 1.60, fo=0.4)
NOTE["bucear_salir"] = "Alguien que sale del agua, grabado al llegar a la superficie."
a("bucear_sin_aire", 539823, 0.2, 1.60, fo=0.3)
NOTE["bucear_sin_aire"] = "Burbujas de agua; encima va un latido rápido (ver Composición)."
a("bucear_jadeo", 169931, 0.05, 2.30, fo=0.3)
NOTE["bucear_jadeo"] = "Un hombre que toma aire al llegar a la superficie del agua."

a("disparo_m16_silenciado", 740120, 0.0, 0.11, fo=0.03, lufs=-20)
a("disparo_m16_silenciado__2", 182815, 1.00, 0.60, fo=0.25, lufs=-20)
a("disparo_m16_silenciado__3", 182815, 3.00, 0.60, fo=0.25, lufs=-20)
NOTE["disparo_m16_silenciado"] = ("No hay grabaciones CC0 de un M16 con silenciador. La primera toma es el primer tiro de una ráfaga recreada "
                                  "de fusil silenciado; las otras dos, un fusil de precisión con silenciador grabado de verdad (vídeo del "
                                  "Gobierno de Estados Unidos).")
a("disparo_mk108", 854186, 0.26, 0.27, fo=0.05)
a("disparo_mk108__2", 854186, 0.54, 0.50, fo=0.2)
a("disparo_mk108__3", 162259, 0.16, 0.30, fo=0.08)
NOTE["disparo_mk108"] = ("No hay grabaciones CC0 del MK 108. Son cañones automáticos modernos de un calibre parecido, grabados de verdad (vídeos "
                         "del Gobierno de Estados Unidos).")
a("canonero_rafaga", 611449, 0.4, 2.60, fi=0.02, fo=0.35)
NOTE["canonero_rafaga"] = "Un cañón rotativo M61 disparando una ráfaga: el mismo mecanismo de tambor que las ametralladoras del avión cañonero."
a("canonero_40", 162259, 23.52, 1.00, fo=0.3)
NOTE["canonero_40"] = "Un cañón automático Mk 46 de 30 milímetros, tiro a tiro; se repite cuatro veces, como un cargador del Bofors (ver Composición)."
a("canonero_105", 161343, 0.06, 0.74, fo=0.3)
NOTE["canonero_105"] = "Un obús de artillería al disparar (vídeo del Ejército de Estados Unidos)."

a("motor_vapor", 587171, 0.5, 5.8, loop=1.0)
NOTE["motor_vapor"] = "La máquina de vapor compuesta del barco de ruedas Meissen, de 1885, funcionando en su sala de máquinas."
a("erizo_caen", 50623, 1.70, 0.60, fo=0.2)
NOTE["erizo_caen"] = "Piedras que caen al agua, una detrás de otra (ver Composición)."
a("casco_cruje", 496836, 1.0, 3.0, fi=0.15, fo=0.6)
a("casco_cruje__2", 496836, 4.4, 3.2, fi=0.15, fo=0.6)
NOTE["casco_cruje"] = "La puerta de metal de un búnker, muy pesada, que gime al moverse: el mismo quejido del acero de un casco bajo presión."
a("embestida", 321482, 0.12, 1.40, fo=0.4)
NOTE["embestida"] = "Un golpe grande en una plancha de metal; se suman el quejido del acero y el agua (ver Composición)."
a("barco_hunde", 556714, 0.2, 5.4, fi=0.05, fo=0.8)
NOTE["barco_hunde"] = "Metal que se dobla despacio; se suman el quejido del acero, el agua y las burbujas (ver Composición)."
a("bengala_luz", 675636, 3.42, 2.60, fo=0.8)
NOTE["bengala_luz"] = "Una pistola de bengalas al disparar, con la bengala que sube y arde."
a("erizo_salva", 854478, 0.0, None)
NOTE["erizo_salva"] = "Un mortero real; el disparo se repite veinticuatro veces seguidas, como la salva del erizo (ver Composición)."
