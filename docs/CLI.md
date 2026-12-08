# Guía de la CLI de Mirror

Mirror convierte exports autorizados de ChatGPT y Claude en una bóveda personal cifrada. En una fecha programada busca un objetivo y una decisión posterior sobre el mismo tema. Si encuentra evidencia suficiente, deja una reflexión con dos citas verificables, una hipótesis, otra explicación y un paso para probar. Es una herramienta de reflexión no clínica.

## Probar en cinco minutos

Se requiere Python 3.11 o superior sobre Linux o macOS. El proceso de Mirror funciona sin conexión. La instalación inicial de dependencias puede requerir red.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
sh examples/demo.sh
```

La demo usa un directorio temporal. Importa un objetivo sobre cerámica del 1 de mayo y una decisión del 4 de mayo, repite la primera importación y ejecuta la agenda con un reloj fijo. Al terminar limpia ese perfil sintético.

## Empezar con un perfil personal

```sh
python mirror.py init
python mirror.py import chatgpt /ruta/export-chatgpt.zip --consent
python mirror.py import claude /ruta/export-claude.zip --consent
python mirror.py import chatgpt-memory /ruta/memorias-elegidas.txt --consent
python mirror.py import claude-memory /ruta/memories.json --consent
python mirror.py schedule --hours 168
python mirror.py worker
```

El worker comprueba la agenda al arrancar y cada 15 segundos por defecto mientras el equipo está encendido. Abrí otra terminal con el mismo entorno y ejecutá `python mirror.py show` para leer la última reflexión, `status` para ver el próximo vencimiento o `list` para cotejar las citas con sus mensajes. Los dos comandos que muestran contenido personal lo imprimen en la terminal. Para pausar la agenda usá `schedule --off`. Ctrl+C detiene el proceso. El instalador no registra tareas en el sistema. Para un despliegue personal supervisado, configurá el gestor de procesos de tu usuario para ejecutar `/ruta/.venv/bin/python /ruta/mirror.py worker` al iniciar sesión y reiniciarlo si falla, con la misma cuenta y las mismas carpetas. Un cron de usuario también puede invocar `tick` periódicamente. Sólo se procesa un vencimiento pendiente tras una suspensión.

Cada perfil se selecciona antes del comando, por ejemplo `python mirror.py --profile diario init`. Usá un perfil por persona y por combinación de cuentas de origen. `schedule --start` y `tick --at` aceptan una fecha ISO con zona. La agenda avanza desde la pasada efectiva y expresa los horarios en UTC. Un resultado `abstained` significa que Mirror buscó evidencia y decidió guardar silencio. `not_due` indica que todavía no venció el intervalo.

## Qué entra en la bóveda

| Entrada | Formatos y alcance |
| --- | --- |
| ChatGPT | ZIP con archivos conversations.json o conversations-NNN.json, o un JSON individual. Sigue current_node hasta la raíz. Si falta, acepta sólo una única hoja. Guarda mensajes de usuario y asistente con texto. |
| Claude | ZIP o JSON con uuid, chat_messages, sender, created_at y bloques de texto o campo text. Descarta herramientas, archivos y razonamiento estructurado. |
| Memorias | `chatgpt-memory` y `claude-memory` aceptan texto revisado, Markdown, listas JSON de textos u objetos con text/content/memory y un contenedor memories. Para Claude se admite también conversations_memory y un mapa project_memories. Se puede apuntar al ZIP si contiene un único archivo de memorias compatible. Los fixtures documentan los formatos ensayados. |
| Mirror 0.2 | `import legacy /ruta/mirror.db --consent` abre en lectura la tabla notes. Migrá una base por perfil. Las claves nuevas, la agenda y las reflexiones se crean en v0.3. La base antigua sigue bajo control de su dueño. |

El ID canónico deriva de proveedor, tipo, conversación e ID del mensaje. Conserva rol, fecha UTC y texto. En una reimportación cuenta altas, modificaciones, registros iguales y bajas de la rama anterior. Para cada conversación incluida toma el archivo elegido como su última instantánea. Las conversaciones ausentes quedan intactas. Un archivo defectuoso cancela toda la operación. Para una selección sin identificador nativo, la identidad deriva del texto, la fecha declarada y la conversación. Copias con otra procedencia se conservan por separado para poder rastrearlas. Las memorias se etiquetan como resúmenes y los mensajes del asistente conservan su rol. Las fechas desconocidas quedan vacías. No se asigna la fecha de importación como fecha de lo ocurrido.

Límites del MVP: 64 MiB de JSON seleccionado por importación, archivo de entrada de historial/memoria de hasta 256 MiB, 500.000 caracteres por mensaje y 96 MiB para el estado del perfil. Si un ZIP excede el límite por sus adjuntos, elegí los JSON de conversaciones por separado. Los formatos de ambos proveedores pueden cambiar. El contador de omisiones permite revisar una rama inactiva o un mensaje sin texto. Las imágenes y adjuntos no se interpretan.

## Incorporar un fragmento nuevo

En Chrome, cargá la carpeta `extension/` desde la pantalla de extensiones como extensión sin empaquetar. Seleccioná un fragmento que hayas escrito en una conversación de chatgpt.com/c/… o claude.ai/chat/… y elegí **Revisar selección en Mirror**. Revisá el texto, el identificador de conversación y la fecha original si la conocés. Confirmá la autoría y guardá el JSON. También podés pegar el fragmento manualmente en el formulario desde el botón de la extensión. El único permiso que pide es el menú contextual. El borrador del menú vive hasta un minuto en memoria o hasta que se abre la revisión. Cerrar la revisión descarta lo que no se haya guardado.

```sh
python mirror.py grant claude
python mirror.py import selection /ruta/mirror-selection.json --consent
python mirror.py revoke claude
```

La revocación impide la próxima captura de ese origen hasta que la habilites otra vez. Para un flujo sin extensión, pasá el texto elegido por entrada estándar a `capture` con el proveedor autorizado, `--thread`, `--own-words` y `--consent`. Agregá `--at` sólo cuando conozcas la fecha original. El JSON descargado y los exports originales contienen texto en claro. Después de importar, podés eliminar esas copias por separado. La extensión no tiene permisos sobre el sitio, cookies, historial ni portapapeles.

## Cómo interpreta la evidencia

La regla local reconoce declaraciones explícitas en primera persona en español o inglés. Busca una meta inicial y una decisión posterior con al menos un término significativo compartido, separadas por 24 horas o más dentro de los 180 días anteriores a la pasada. Usa la oración inicial de cada mensaje. Cuando hay varias asociaciones posibles, elige la decisión más reciente y el objetivo compatible más reciente. Las fechas, extractos e identificadores aparecen en cada evidencia. Usa la lente de intenciones de implementación para proponer un próximo paso. Una sola palabra compartida puede asociar temas diferentes. La hipótesis queda abierta y la persona puede comprobarla en ambos mensajes. El método pierde paráfrasis, objetivos implícitos, negaciones complejas, ironía y otras formas de expresión. La salida se redacta en español. No predice que una decisión se haya cumplido.

`sources` muestra 16 fuentes con enlace, autor, tipo y una pregunta o perspectiva de lectura. Las nuevas entradas distinguen estudios empíricos de Gollwitzer y Brandstätter y de Deci y colaboradores de ensayos de Burkeman y Graham. El catálogo aporta marcos para reflexionar. Los hechos personales se fundamentan exclusivamente en los mensajes citados. [Catálogo](../sources.json)

## Cifrado, borrado y versión anterior

El perfil usa AES-256-GCM con clave aleatoria por perfil y nonce aleatorio de 96 bits por escritura. Cifra registros, procedencia, agenda, permisos y reflexión. Guarda la bóveda en `~/.local/share/mirror-v3/` y la clave en `~/.config/mirror-keys/`. Ambas carpetas se crean con modo 0700 y los archivos nuevos con 0600. Se pueden configurar por separado con `MIRROR_DATA_DIR` y `MIRROR_KEY_DIR`. La clave es un archivo local protegido por el sistema operativo. Un proceso que ya actúe como el usuario puede leerla. Un respaldo recuperable necesita ambas piezas, custodiadas por separado. Perder la clave impide descifrar la bóveda. Los nombres de perfil, tamaños y tiempos de modificación quedan visibles. [Cifrado autenticado](https://cryptography.io/en/latest/hazmat/primitives/aead/)

`delete ID --confirm` elimina el registro y la reflexión derivada. Guarda el ID cifrado para omitirlo en futuras importaciones del mismo origen. Las copias de distinta procedencia tienen sus propios IDs. `erase --confirm` elimina la clave y la bóveda de ese perfil. Las copias externas, exports, sesiones de terminal y respaldos requieren borrado independiente. El disco puede retener versiones históricas según su configuración. Un bloqueo por perfil y reemplazo atómico serializan importación, agenda y eliminación. Si el equipo falla durante la inicialización y queda una clave huérfana, preservala hasta comprobar si hay una bóveda que recuperar. Un fallo antes del reemplazo puede dejar un temporal con permisos privados en la carpeta de la operación.

v0.3 parte del commit v0.2 `11446a169113eec485a7bb2e15826406fc837924`. El prototipo, incluido su dashboard, queda recuperable en ese commit. La CLI sigue disponible junto al escritorio de v0.4. En esta versión no se registran proveedores de modelos, adaptadores SMTP ni herramientas MCP de lectura de la bóveda. Por diseño, ni una instrucción dentro de un chat ni una variable de entorno de v0.2 activa envíos externos.

## Evidencia y pruebas

La investigación está en [Adquisición de contexto](ADQUISICION.md). Las pruebas vigentes están en [Validación](VALIDACION.md).
