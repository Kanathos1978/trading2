from anim90.guion import parsear_fountain, Linea, Accion, Nota

GUION = """Title: El Elfo Oscuro

# BLOQUE 1: Prólogo [[bloque 00:00-04:30]]

EXT. ANTÍPODA OSCURA - TÚNELES #1#

[[sfx: goteo]]

DRIZZT (V.O.)
Jamás una estrella acaricia esta tierra.

EXT. MIRADOR DE TIER BRECHE #2#

DININ DO'URDEN cruza un arco.

DININ
(susurrando)
Medianoche. La hora señalada.

EL SIN ROSTRO
(subtítulos - lenguaje de señas)
¿Has traído mi paga?

MASOJ
Durante cuatro años he trabajado. (apunta a Alton con una sonrisa pérfida) Quizá tendría que darte las gracias.
"""


def test_linea_con_acotacion_e_id_estable():
    ep = parsear_fountain(GUION, numero_episodio=1)
    e2 = ep.escenas[1]
    lineas = [x for x in e2.elementos if isinstance(x, Linea)]
    assert lineas[0] == Linea("DININ", "Medianoche. La hora señalada.", ["susurrando"], False, False, "ep01_e02_l001_DININ")


def test_voz_en_off():
    ep = parsear_fountain(GUION)
    l = [x for x in ep.escenas[0].elementos if isinstance(x, Linea)][0]
    assert l.personaje == "DRIZZT" and l.vo is True


def test_senas():
    ep = parsear_fountain(GUION)
    l = [x for x in ep.escenas[1].elementos if isinstance(x, Linea)][1]
    assert l.senas is True and l.personaje == "EL SIN ROSTRO"


def test_acotacion_interna_se_separa():
    ep = parsear_fountain(GUION)
    l = [x for x in ep.escenas[1].elementos if isinstance(x, Linea)][2]
    assert l.texto == "Durante cuatro años he trabajado. Quizá tendría que darte las gracias."
    assert l.acotaciones == ["apunta a Alton con una sonrisa pérfida"]


def test_bloque_y_notas_y_acciones():
    ep = parsear_fountain(GUION)
    assert ep.titulo == "El Elfo Oscuro"
    b = ep.bloques[0]
    assert (b.titulo, b.inicio, b.fin) == ("BLOQUE 1: Prólogo", 0, 270)
    assert ep.escenas[0].bloque is b and ep.escenas[1].bloque is b
    assert ep.escenas[0].numero == 1
    assert ep.escenas[0].encabezado == "EXT. ANTÍPODA OSCURA - TÚNELES"
    assert Nota("sfx", "goteo") in ep.escenas[0].elementos
    assert Accion("DININ DO'URDEN cruza un arco.") in ep.escenas[1].elementos


def test_accion_forzada_con_exclamacion():
    ep = parsear_fountain("INT. SALA #1#\n\n!DININ ENTRA.\n")
    assert ep.escenas[0].elementos == [Accion("DININ ENTRA.")]
