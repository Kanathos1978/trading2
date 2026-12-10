# Motor de animación 90s (anim90) — Plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** CLI en Python que convierte un guion (Fountain o la "biblia" del usuario) en un episodio MP4 de estética de TV de los 90, con repositorios de personajes, escenarios y voces (grabaciones del usuario + Voicemod + filtros locales).

**Architecture:** Paquete `anim90/`. El guion se parsea a un modelo (`Episodio`), el planificador lo convierte en planos con duraciones tomadas del audio, el renderizador dibuja cada plano con cairo (vectorial) a 12 dibujos/s y lo envía por tubería a ffmpeg por escena (en paralelo y cacheado), y al final se concatena, se mezcla el audio y se normaliza para YouTube.

**Tech Stack:** Python 3.11+, pycairo, numpy, PyYAML, websockets (Voicemod), sounddevice (solo atril en Windows, opcional), ffmpeg, espeak-ng (voz provisional opcional), pytest.

**Spec:** `docs/superpowers/specs/2026-12-10-motor-animacion-90-design.md`

## Global Constraints

- Salida: 1920×1080 16:9 por defecto, `--formato 4:3` con bandas; 24 fps de salida, dibujo a 12 fps.
- Audio final AAC 48 kHz, normalizado a −14 LUFS (`loudnorm=I=-14:TP=-1.5:LRA=11`).
- El render nunca depende de Voicemod: orden de resolución de cada línea = procesada por Voicemod → grabación cruda + filtros locales → voz provisional sintética + filtros locales → silencio de duración estimada.
- Ids de línea estables: `ep{NN}_e{escena:02d}_l{n:03d}_{PERSONAJE_ID}`.
- Todo texto de usuario (CLI, mensajes) en español.

## Review Focus

- Personaje del guion sin ficha en `personajes/` → aviso y se dibuja con una ficha genérica, no se cae el render.
- Encabezado de escena sin escenario que coincida → escenario `caverna` por defecto con aviso.
- Línea sin grabación ni espeak-ng instalado → silencio con duración estimada por palabras (2,6 palabras/s).
- Acotación en mitad de la línea (`texto (apunta) texto`) → se quita del audio/subtítulo y cambia la expresión.
- Re-render tras cambiar una sola escena → solo esa escena se vuelve a dibujar (caché por hash).

---

### Task 1: Modelo de guion, parser Fountain e importador de la biblia
**Files:** Create `anim90/guion.py`, `anim90/importar.py`, `tests/test_guion.py`, `tests/test_importar.py`
**Interfaces — Produces:**
- `Linea(personaje:str, texto:str, acotaciones:list[str], vo:bool, senas:bool, id:str)`, `Accion(texto)`, `Nota(clave, valor)`, `Escena(numero:int, encabezado:str, elementos:list, bloque:Bloque|None)`, `Bloque(titulo, inicio:float|None, fin:float|None)`, `Episodio(titulo, numero:int, escenas, bloques)`
- `parsear_fountain(texto:str, numero_episodio:int=1) -> Episodio`
- `importar_biblia(texto:str) -> str` (devuelve Fountain)
- [ ] Tests: escena con `DININ\n(susurrando)\nMedianoche.` → `Linea("DININ","Medianoche.",["susurrando"],False,False,"ep01_e02_l001_DININ")`; `DRIZZT (V.O.)` → `vo=True`; acotación con "señas" → `senas=True`; acotación interna se separa del texto; `# BLOQUE 1: X [[bloque 00:00-04:30]]` → `Bloque("BLOQUE 1: X",0,270)`; importar la biblia: `VOZ EN OFF (DRIZZT): …` → `DRIZZT (V.O.)`, `ESCENA 3. EXT. …` → encabezado con `#3#`, `Prompt Google Flow:` → nota `prompt`, `Audio / SFX:` → nota `sfx`, corta en `PARTE II`.
- [ ] Implementar, pasar tests, commit.

### Task 2: Repositorios de personajes y escenarios
**Files:** Create `anim90/proyecto.py`, `anim90/personajes.py`, `anim90/escenarios.py`, `tests/test_repos.py`
**Interfaces — Produces:**
- `Proyecto.cargar(ruta) -> Proyecto` con `.personajes: dict[id, Personaje]`, `.escenarios: dict[id, Escenario]`, `.voces: dict[id, PerfilVoz]`, `.config`
- `Proyecto.personaje_por_nombre(nombre_guion:str) -> Personaje` (por alias, mayúsculas; genérico + aviso si no existe)
- `Proyecto.escenario_para(encabezado:str) -> Escenario` (subcadena más larga de `coincide`; `caverna` + aviso si nada)
- `Personaje`: `id, nombre, alias, cuerpo` (`bebe|delgado|normal|musculoso|imponente`), `altura`, `paleta` (piel, sombra_piel, pelo, ojos, ropa, ropa2, capa, detalle), `pelo` (`largo|trenzado|corto|despeinado|capucha`), `ropa` (`armadura|tunica|tunica_embarazada|harapos|capa_noble`), `armas: list[str]`, `rasgos: list[str]` (p. ej. `sin_rostro`), `pose_defecto`
- [ ] Tests: alias "MATRONA MALICIA" → id `malicia`; nombre desconocido → genérico con aviso; "INT. CASA DO'URDEN - SALA DE AUDIENCIAS" → `sala_audiencias`; desconocido → `caverna`.
- [ ] Implementar, commit.

### Task 3: Dibujo de personajes (cairo) y hoja de modelo
**Files:** Create `anim90/dibujo_personaje.py`, `tests/test_dibujo.py`
**Interfaces — Produces:** `dibujar_personaje(ctx, p:Personaje, x, y_pies, escala, pose:str, expresion:str, boca:int(0-3), parpadeo:bool, mirando:int(+1|-1), t:float)`; `hoja_modelo(p) -> cairo.ImageSurface`. Poses: `de_pie, brazos_cruzados, senalar, en_guardia, conjurar, arrodillado, manos_juntas, senas`. Expresiones: `neutral, enfadado, triste, sorprendido, sonrisa_malvada, asustado, cansado, desprecio, susurro`.
- [ ] Test: cada pose×expresión dibuja sin excepción y deja píxeles no transparentes dentro de la caja del personaje; contorno negro presente.
- [ ] Implementar (contorno grueso, color plano + una sombra dura, miembros como trazos con contorno), commit.

### Task 4: Escenarios procedurales y efectos 90s
**Files:** Create `anim90/dibujo_escenario.py`, `anim90/efectos.py`, `tests/test_escenarios.py`
**Interfaces — Produces:** `dibujar_escenario(ctx, e:Escenario, t:float)` para tipos `caverna, ciudad, interior, callejon, balcon`; `PostProceso(ancho, alto, grano, vhs, viñeta).aplicar(buf:np.ndarray, frame:int)`; `infravision(buf)`.
- [ ] Test: cada tipo dibuja sin excepción; postproceso conserva forma y tipo del buffer.
- [ ] Implementar, commit.

### Task 5: Voces (perfiles, filtros locales, caché, Voicemod)
**Files:** Create `anim90/voces.py`, `anim90/voicemod.py`, `tests/test_voces.py`, `tests/test_voicemod.py`
**Interfaces — Produces:** `PerfilVoz(id, voicemod_voz, espeak:{voz,tono,velocidad}, filtros:list[str])`; `cadena_ffmpeg(perfil) -> str`; `resolver_audio(proyecto, linea) -> Path` (orden de Global Constraints, caché por hash en `cache/voces/`); `hoja_grabacion(episodio, destino)` (CSV); `VoicemodCliente(clave, puertos=(59129,20000,39273,42152,43782,46667,35679,37170,38501,33952,30546), acciones=dict)` con `async conectar()`, `async voces()`, `async cargar_voz(id)`; `atril(...)` (Windows, sounddevice).
- [ ] Tests: cadena de filtros para tono +3 semitonos contiene `asetrate` y `atempo`; sin grabación ni espeak → WAV de silencio de duración estimada; `VoicemodCliente` contra servidor WebSocket falso: registra cliente con la clave y envía `loadVoice` con el id.
- [ ] Implementar, commit.

### Task 6: Planificador
**Files:** Create `anim90/planificador.py`, `tests/test_planificador.py`
**Interfaces — Produces:** `Plano(escena, inicio, dur, tipo:'titulo'|'general'|'medio'|'primer_plano', foco, linea, audio:Path|None, reparto:list[Actor], efecto:str|None, subtitulo:str|None)`; `Actor(personaje_id, x, pose, expresion, mirando)`; `planificar(ep, proyecto, duraciones:dict[id,float], ajustar_bloques:bool) -> list[Plano]`. Reglas: título 4 s; cada escena abre con plano general (≥3 s); acción = general 2,5–8 s; línea = medio o primer plano alternando, dur = audio + 0,35 s; señas = 0,9 s por cada 3 palabras con subtítulo; notas `[[cam …]]`, `[[pose X p]]`, `[[en escena: …]]`, `[[efecto infravision]]`, `[[pausa n]]`; con `ajustar_bloques`, los planos generales/acción se estiran para llegar a la duración del bloque.
- [ ] Tests: reparto incluye personajes nombrados en acciones; personajes a la izquierda miran a la derecha; acotación "furiosa" → `enfadado`; ajuste de bloque alcanza la duración objetivo ±1 s.
- [ ] Implementar, commit.

### Task 7: Render, audio y entrega YouTube + CLI
**Files:** Create `anim90/render.py`, `anim90/audio.py`, `anim90/youtube.py`, `anim90/cli.py`, `anim90/__main__.py`, `tests/test_render.py`
**Interfaces — Produces:** `render_episodio(proyecto, guion_path, salida, escenas:range|None, preview:bool, formato:str, ajustar:bool)`; CLI `python -m anim90 {importar,hoja-modelo,voces hoja|generar|voicemod-lista,atril,render}`.
- [ ] Test (preview 320×180, 1 escena): genera MP4 con vídeo y audio, duración ≈ suma de planos ±0,5 s; `.srt` y `capitulos.txt` existen; segundo render reutiliza la caché.
- [ ] Implementar (segmentos por escena en paralelo → concat → mezcla audio con ambiente procedural → loudnorm), commit.

### Task 8: Proyecto de la serie y muestra
**Files:** Create `series/el_elfo_oscuro/{proyecto.yaml,personajes/*.yaml,voces/*.yaml,escenarios/*.yaml,guiones/ep01.fountain}`, `README.md`
- [ ] Fichas de personajes a partir de las hojas de personaje del usuario; escenarios para las 12 escenas; guion importado de la biblia.
- [ ] Renderizar muestra escenas 1–5 y hojas de modelo; revisar fotogramas; commit.
