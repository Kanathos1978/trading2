from anim90.importar import importar_biblia
from anim90.guion import parsear_fountain, Linea, Nota

BIBLIA = """SERIE: EL ELFO OSCURO (Temporada 1)
Biblia de Producción — Episodio 1: "Sombras de Menzoberranzan"
PARTE I: GUION TÉCNICO Y PROMPTS DE ESCENA
BLOQUE 1: Prólogo y el Reloj de Narbondel (00:00 - 04:30)
ESCENA 1. EXT. ANTÍPODA OSCURA - TÚNELES - NOCHE ETERNA
Prompt Google Flow: Cinematic wide shot, dark subterranean cavern network,
jagged stalactites.
Audio / SFX: Goteo de agua resonando en cavernas gigantes.
VOZ EN OFF (DRIZZT): Jamás una estrella acaricia esta tierra. Ésta es la Antípoda Oscura.
Un mundo sin sol.
ESCENA 3. EXT. CALLEJÓN DE SORCERE - TORRE DE HECHICERÍA
Acción: EL SIN ROSTRO se arrodilla ante Dinin.
DININ: (Subtítulos - Lenguaje de señas) Tendrás tu poción.
Página 1 de 7
MATRONA MALICIA: (Exhausta) ¡El nombre del niño es Drizzt!
PARTE II: HOJAS DE PERSONAJES (CHARACTER SHEETS)
Drizzt Do'Urden (Bebé / Niño)
"""


def test_importa_biblia_a_fountain():
    f = importar_biblia(BIBLIA)
    ep = parsear_fountain(f)
    assert ep.titulo == "EL ELFO OSCURO"
    assert ep.meta["episode"] == "Episodio 1: Sombras de Menzoberranzan"
    assert [e.numero for e in ep.escenas] == [1, 3]
    assert ep.escenas[0].encabezado == "EXT. ANTÍPODA OSCURA - TÚNELES - NOCHE ETERNA"
    assert (ep.bloques[0].inicio, ep.bloques[0].fin) == (0, 270)
    e1 = ep.escenas[0].elementos
    assert Nota("prompt", "Cinematic wide shot, dark subterranean cavern network, jagged stalactites.") in e1
    assert Nota("sfx", "Goteo de agua resonando en cavernas gigantes.") in e1
    l = [x for x in e1 if isinstance(x, Linea)][0]
    assert l.vo and l.personaje == "DRIZZT"
    assert l.texto == "Jamás una estrella acaricia esta tierra. Ésta es la Antípoda Oscura. Un mundo sin sol."
    l3 = [x for x in ep.escenas[1].elementos if isinstance(x, Linea)]
    assert l3[0].senas and l3[0].texto == "Tendrás tu poción."
    assert l3[1].personaje == "MATRONA MALICIA" and l3[1].acotaciones == ["Exhausta"]
    assert "HOJAS DE PERSONAJES" not in f and "Página" not in f
