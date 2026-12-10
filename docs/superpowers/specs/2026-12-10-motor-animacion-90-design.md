# Motor de animación estilo años 90 — Diseño

Fecha: 2026-12-10 · Estado: pendiente de aprobación

## Intención y porqué

El usuario quiere producir una **serie fan para YouTube** sobre el elfo oscuro de R. A. Salvatore,
empezando por la adaptación de *La morada*. Cada episodio dura **20–25 minutos** y nace de un
**guion cinematográfico** escrito por el usuario. Es un proyecto largo y hecho por afición, así que
lo que más importa es:

1. **Consistencia**: cada personaje se ve y suena igual en todos los planos y episodios.
2. **Rendimiento de producción**: pasar de guion a vídeo sin animar a mano plano a plano.
3. **Estética de serie de TV de los 90**: animación limitada, contorno grueso, colores planos,
   fondos pintados, grano/VHS opcional.

## Objetivos

- Repositorio de **personajes** (aspecto, paleta, piezas, expresiones, poses) reutilizable.
- Repositorio de **voces**: una voz por personaje derivada de la voz clonada del usuario +
  filtros de **Voicemod**, con filtros propios de reserva cuando Voicemod no está disponible.
- Repositorio de **escenarios** (fondos de la Antípoda Oscura, Menzoberranzan, etc.).
- Lector de guion en formato **Fountain** (estándar de texto plano para guiones) con anotaciones
  propias para cámara, posiciones y acciones.
- Render a **MP4 1080p listo para YouTube**: audio normalizado a −14 LUFS, subtítulos `.srt`,
  capítulos (una línea por escena) y miniatura.

## No-objetivos

- No es un editor gráfico interactivo (se trabaja con archivos de texto + CLI + previsualizaciones).
- No hace animación fotograma a fotograma dibujada a mano ni 3D.
- No genera el guion ni copia texto de la novela: la adaptación la escribe el usuario.

## Anti-objetivos (fracaso aunque "funcione")

- Que un personaje cambie de aspecto entre planos o episodios.
- Que un episodio de 25 min tarde días en renderizar o exija GPU / servicios de pago.
- Que el motor dependa de Voicemod para poder renderizar (debe funcionar sin él).

## Restricciones

- Voicemod es una app de escritorio (Windows/macOS). Se controla mediante su **Control API**
  (WebSocket local, requiere *clientKey* de desarrollador). No procesa archivos: la voz se
  reproduce por su entrada y se graba su salida en el PC del usuario.
- Contenido de Wizards of the Coast: el motor es genérico; los ejemplos incluidos usan personajes
  originales. Publicar es responsabilidad del usuario (Política de Contenido Fan de WotC).
- Debe correr en CPU con Python 3 + ffmpeg.

## Enfoques considerados

| Enfoque | Ventajas | Inconvenientes |
|---|---|---|
| **A. Muñecos vectoriales por piezas animados por código** (elegido) | Consistencia total, gratis, rápido, sin GPU; piezas sustituibles por dibujos del usuario | Animación limitada (fiel al estilo TV de los 90) |
| B. Imagen IA por plano + movimiento de cámara | Arte más rico | GPU o API de pago, consistencia difícil en cientos de planos, coste por episodio |
| C. 3D con *toon shading* (Blender) | Animación real, cámara libre | Modelado y *rigging* de cada personaje: semanas antes de la primera escena |

Se elige **A** (decisión de Claude, el usuario habló de resultados): es el único que cumple
consistencia y ritmo de producción. Las piezas pueden ser formas vectoriales definidas en YAML o
imágenes PNG/SVG (dibujadas por el usuario o generadas fuera), así que el arte puede mejorar sin
cambiar el motor.

## Diseño

### Estructura de un proyecto de serie

```
mi_serie/
  proyecto.yaml          # resolución, fps, estilo 90s, rutas
  personajes/*.yaml      # repositorio de personajes
  voces/*.yaml           # repositorio de voces
  escenarios/*.yaml      # fondos
  guiones/ep01.fountain  # guiones
  cache/                 # audio de diálogos ya generado (por hash)
  salida/                # mp4, srt, capitulos.txt, miniatura.png
```

### Personajes (`personajes/<id>.yaml`)
- Paleta con nombre (piel, pelo, ojos, ropa…), grosor de contorno, altura.
- Esqueleto simple 2D (cadera, torso, cabeza, brazos y piernas en 2 segmentos) con piezas
  vectoriales (polígonos/elipses/curvas) o imágenes por pieza.
- Bocas por forma (cerrada, media, abierta, "o", "m"), ojos (abiertos, entrecerrados, cerrados).
- Expresiones (`enfadado`, `triste`, `sorprendido`…) = combinación de cejas/ojos/boca.
- Poses (`de_pie`, `en_guardia`, `señalar`, `brazos_cruzados`…) = ángulos por articulación.
- Comando de **hoja de modelo** (model sheet) que renderiza el personaje en todas sus poses y
  expresiones para revisarlo.

### Voces (`voces/<id>.yaml`)
- `origen`: de dónde sale la voz base: `grabacion` (archivos del usuario por línea), un proveedor
  TTS con la voz clonada (enchufable) o `sintetica` (marcador para pruebas).
- `voicemod`: id de voz de Voicemod y parámetros.
- `filtros_locales`: cadena de reserva con ffmpeg (tono, formantes aproximados, EQ, eco/caverna,
  radio…), usada si no hay Voicemod o para pruebas.
- Puente Voicemod (`voicemod_bridge`): script para el PC del usuario que se conecta a la Control
  API, carga la voz del personaje, reproduce la línea por la entrada de Voicemod y graba la
  salida. Los resultados van a `cache/` y el render los reutiliza.

### Guion (Fountain + anotaciones)
- Encabezado de escena (`INT. MENZOBERRANZAN - CASA DO'URDEN - NOCHE`) → escenario.
- Nombre en mayúsculas + diálogo → línea de voz del personaje; acotación entre paréntesis →
  expresión/pose (`(enfadado)`).
- Notas `[[ ... ]]` para instrucciones de motor: `[[cam: zoom 1.3 lento]]`,
  `[[en escena: DRIZZT izq, ZAKNAFEIN der]]`, `[[pose ZAKNAFEIN en_guardia]]`, `[[pausa 2]]`.
- Acción sin anotación → texto en pantalla opcional / pausa calculada por longitud.

### Render
- 1920×1080 (16:9) por defecto; opción 4:3 con bandas para un look más fiel. 24 fps de salida
  con animación "en doses" (12 dibujos/s).
- Planificador: convierte el guion en planos con duración (de la duración real del audio).
- Sincronización labial por amplitud del audio (boca cerrada/media/abierta), parpadeo automático,
  respiración ligera, cámara (encuadre, zoom, paneo) según anotaciones.
- Acabado 90s: contorno grueso, colores planos con sombra dura, grano y aberración de VHS
  opcionales.
- Fotogramas a ffmpeg por tubería (sin miles de PNG en disco). Mezcla de audio, normalización
  −14 LUFS, música/ambiente opcional por escena.

### Interfaz
CLI `anim90`: `nuevo`, `personaje hoja`, `voces generar`, `voces probar`, `render`, `preview`
(render rápido a baja resolución de una escena).

## Decisiones del usuario
- Serie fan para YouTube, adaptación de *La morada* como primer arco.
- Personajes con estética siempre igual; voces derivadas de su voz clonada + Voicemod.

## Decisiones de Claude (corregibles)
- Enfoque A, Python + Pillow/cairo + numpy + ffmpeg, guion en Fountain.
- 16:9 1080p por defecto, 4:3 opcional; −14 LUFS; capítulos y SRT automáticos.
- Ejemplos con personajes originales, no de la novela.

## Pendiente de confirmar con el usuario
- Dónde vive la voz clonada (¿ElevenLabs, Voicemod Voice Lab, grabaciones propias, otro?).
- Que el PC con Voicemod es Windows y que puede pedir una *clientKey* de la Control API.

## Lo que queda al constructor
Formato exacto de piezas YAML, algoritmo de cámara, nombres internos de módulos, pruebas.
