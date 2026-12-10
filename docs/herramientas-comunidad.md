# Herramientas y agentes de la comunidad (GitHub) — revisión 2026-12-10

Estrellas y fechas tomadas de la búsqueda de GitHub ese día. Solo se ha leído el código de
los dos clientes de Voicemod; del resto se ha visto la descripción.

## Voicemod
| Repo | Para qué |
|---|---|
| Bean-Tools/voicemod-websocket (TS, 2026) | Cliente de la Control API. **Leído**: confirma puertos (59129, 20000, 39273…), ruta `ws://host:puerto/v1`, `registerClient` con `clientKey`, `getVoices`, `loadVoice` con `voiceID`, respuesta `payload.status.code` y aviso "Pending authentication". anim90 ya sigue este protocolo. |
| MekhyW/Voicemod-Control-API | Copia del ejemplo oficial de Voicemod (GitLab). |
| bitfocus/companion-module-voicemod-api | Módulo de Companion (Stream Deck) — referencia de acciones. |

## Sincronización labial
| Repo | Para qué |
|---|---|
| DanielSWolf/rhubarb-lip-sync (★2.9k) | CLI que saca las formas de boca (A–H, X) a partir del audio. Mejora clara sobre la boca por volumen de anim90. Tiene un reconocedor fonético que no depende del idioma, apto para español. **Integración recomendada.** |

## Voz (tu voz clonada → voces de personajes, sin Voicemod)
| Repo | Para qué |
|---|---|
| RVC-Project/Retrieval-based-Voice-Conversion-WebUI (★39k) | Conversión de voz: entrenas un modelo por personaje con ≤10 min de audio y conviertes tus grabaciones. |
| IAHispano/Applio (★4k) | Interfaz sencilla de RVC (comunidad hispana). |
| DrewThomasson/ebook2audiobook, BoltzmannEntropy/xtts2-ui | TTS con clonación (XTTS) para voces provisionales con tu timbre. |
| dvdsosa/F5-TTS-Spanish-API | F5-TTS afinado para español, como API local. |

## Animación 2D / guiones
| Repo | Para qué |
|---|---|
| jaisurya-dev-art/rigby2d (★500) | Editor de esqueletos 2D: auto-rig de PSD por capas. Útil si dibujas tus personajes a mano por piezas. |
| Automate-Animation/synctoon | Animación 2D automática desde guion + audio en Python (enfoque parecido a anim90). |
| opentoonz/opentoonz, synfig/synfig | Software 2D completo para planos que requieran animación a mano. |
| Tagirijus/fountain, MasonEgger/fountain-py | Parsers Fountain en Python (anim90 tiene el suyo). |

## Agentes y skills para Claude Code
| Repo | Para qué |
|---|---|
| VoltAgent/awesome-claude-code-subagents (★27k) | Más de 100 subagentes especializados. |
| wshobson/agents (★43k) | Plugins, agentes, skills y comandos. |
| hesreallyhim/awesome-claude-code (★60k) | Índice curado de recursos. |
| kaomei/stickman-video-director (★11k) | Skill: guion → vídeo animado para YouTube (referencia de flujo). |
| edenfunf/reelmimic (★2k) | Clona el estilo de animación 2D de un vídeo de referencia con Claude Code. |
| ahujasid/mcp-for-blender (★38k), EL4CTEO/blender-skills | Control de Blender por MCP / skills, por si algún día se pasa a 3D con toon shading. |

Antes de instalar cualquiera, revisa su licencia y su código: son proyectos de terceros.
