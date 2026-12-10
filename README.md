# anim90 — motor de animación estilo años 90

Convierte un guion en un episodio de animación con estética de serie de TV de los 90: contorno
grueso, colores planos con sombra dura, animación limitada a 12 dibujos por segundo, fondos pintados,
grano y VHS. Mantiene un **repositorio de personajes** (siempre iguales), un **repositorio de voces**
(tus grabaciones + Voicemod + filtros propios) y un **repositorio de escenarios**.

El primer proyecto es `series/el_elfo_oscuro/` (episodio 1 importado de la biblia de producción).

## Instalación

```bash
pip install -r requirements.txt      # pycairo, numpy, PyYAML, websockets
# ffmpeg en el PATH (obligatorio) · espeak-ng (opcional: voz provisional) · pdftotext o pypdf (importar PDF)
```

En el PC con Voicemod (Windows), además: `pip install sounddevice soundfile`.

## Flujo de trabajo

Todas las órdenes llevan `-p <carpeta del proyecto>`:

```bash
P=series/el_elfo_oscuro

# 1. Guion: importar la biblia (PDF o texto) a Fountain y añadir notas de dirección
python -m anim90 importar biblia_ep02.pdf -o $P/guiones/ep02.fountain

# 2. Personajes: revisar sus hojas de modelo (poses y expresiones)
python -m anim90 -p $P hoja-modelo              # → $P/salida/hojas_modelo/*.png

# 3. Voces: hoja de grabación con el nombre de archivo de cada línea
python -m anim90 -p $P voces hoja $P/guiones/ep01.fountain

# 4a. Grabar a través de Voicemod (atril: muestra la línea, carga la voz del personaje y graba)
python -m anim90 -p $P voces voicemod-lista                  # ids de voces de Voicemod
python -m anim90 -p $P atril $P/guiones/ep01.fountain --personaje DININ --dispositivo 5
# 4b. …o grabar en crudo y pasarlo después por Voicemod con un cable virtual
python -m anim90 -p $P procesar $P/guiones/ep01.fountain --salida-disp 7 --entrada-disp 5

# 5. Render rápido para revisar y render final
python -m anim90 -p $P render $P/guiones/ep01.fountain --escenas 1-5 --preview
python -m anim90 -p $P render $P/guiones/ep01.fountain --ajustar-bloques
```

El render deja en `$P/salida/`: el MP4 (1080p, 24 fps, audio a −14 LUFS), los subtítulos `.srt`,
los capítulos para la descripción de YouTube y una miniatura. Cada escena se dibuja en paralelo y se
guarda en caché: si cambias una escena, solo se vuelve a dibujar esa.

## De dónde sale cada voz

Para cada línea el motor usa, en este orden:

1. `voces_procesadas/ep01/<id>.wav`: ya pasada por Voicemod (atril o procesar).
2. `grabaciones/ep01/<id>.wav`: tu grabación cruda, con los `filtros` del personaje.
3. Voz provisional con espeak-ng y los `filtros` del personaje (suena robótica: solo sirve para cuadrar tiempos).
4. Silencio con la duración estimada.

Los `<id>` (p. ej. `ep01_e04_l002_BRIZA`) vienen en la hoja de grabación.

### Voicemod

- Voicemod debe estar abierto en el PC. Pon tu clave de la Control API en `proyecto.yaml` →
  `voicemod.clave` (o en la variable de entorno `VOICEMOD_CLAVE`).
- Para cada personaje, en `voces/<id>.yaml`, pon `voicemod_voz:` con el id de la voz (lo da
  `voces voicemod-lista`).
- Los nombres de las órdenes de la API (`registerClient`, `getVoices`, `loadVoice`) y los puertos se
  pueden cambiar en `proyecto.yaml` → `voicemod.acciones` / `voicemod.puertos` si tu versión de
  Voicemod usa otros.

## Formato del guion (Fountain + notas)

```
# BLOQUE 2: La Conspiración [[bloque 04:30-09:00]]

INT. CASA DO'URDEN - SALA DE AUDIENCIAS #4#

[[en escena: DININ, MATRONA MALICIA, BRIZA]]
[[pose MATRONA MALICIA sentado]]

Dinin entra con arrogancia.

BRIZA
(furiosa)
Atacaremos antes del resplandor de la mañana.

DRIZZT (V.O.)
Texto de la voz en off.
```

- Las acotaciones cambian la expresión: susurrando, furiosa, desprecio, sonrisa, exhausta, aterrado…
- `(… señas)` → sin audio, con gestos y subtítulo en pantalla.
- Notas: `[[cam: zoom 1.3]]`, `[[cam: primer_plano DININ]]`, `[[cam: paneo der]]`,
  `[[pose NOMBRE pose]]`, `[[en escena: A, B, C]]`, `[[efecto infravision]]`, `[[pausa 2]]`.
- `--ajustar-bloques` estira los planos de ambiente para que cada BLOQUE dure lo que marca su tiempo.
  Así se llega a los 20–25 minutos.

## Repositorios (YAML)

- `personajes/<id>.yaml`: alias del guion, cuerpo (`delgado|normal|musculoso|imponente|bebe`),
  sexo, altura, pelo (`largo|trenzado|corto|despeinado|capucha`), ropa
  (`armadura|capa_noble|tunica|tunica_embarazada|harapos|panales`), armas
  (`cimitarras|espada_corta|ballesta_mano|varita|latigo|latigo_serpientes`), rasgos (`sin_rostro|capa`),
  paleta de colores y pose por defecto.
- `voces/<id>.yaml`: `voicemod_voz`, `filtros` (tono en semitonos, grave, agudo, eco, coro, vibrato,
  distorsión, volumen) y `espeak` (voz provisional).
- `escenarios/<id>.yaml`: tipo (`caverna|ciudad|interior|callejon|balcon`), `coincide` (texto del
  encabezado de escena), props (`trono|velas|altar_arana|estanterias|espejo|telaranas|setas|niebla`),
  paleta, ambiente sonoro, efecto e `imagen` (opcional: un fondo pintado en PNG de 1920×1080).

## Pruebas

```bash
python -m pytest -q
```
