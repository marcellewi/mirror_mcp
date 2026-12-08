# Mirror 0.5 · Qué se probó

## Del primer arranque a una reflexión

El [README](../README.md) explica cómo arrancar con Python 3.11+ en Linux o macOS. En Linux se probó la instalación desde cero, con un entorno virtual nuevo, una bóveda temporal y un navegador Lynx 2.9.2. El lanzador inició el escritorio y el worker real.

La prueba escribió un objetivo en el formulario de inicio con el teclado. Envió la segunda entrada desde Lynx, comprobó el rechazo sin confirmación y repitió el envío autorizado. Quedaron dos eventos, cero permisos de captura permanentes y cero bandejas habilitadas. El worker publicó la reflexión. Se abrió el registro de cada cita y se comprobó su texto. El origen y la fecha del pegado son declaraciones de la persona. Una fecha desconocida impide usar ese evento como evidencia temporal.

Otro perfil del mismo ensayo recibió dos ZIP sintéticos a través de sus bandejas. Se verificaron la agenda, la revocación, el reinicio del escritorio, el próximo vencimiento, la edición de un objetivo y la retirada de un resultado tras borrar su fuente. El perfil vacío de control quedó aislado.

## Qué acepta el importador

- **ChatGPT.** El ZIP de la prueba contiene dos JSON numerados con tres conversaciones en total, una bifurcación y un bloque de imagen. Se sigue la rama activa. Se cuentan por separado los nodos de otras ramas, mensajes ocultos o dirigidos a herramientas, bloques sin texto, referencias a adjuntos y archivos fuera del historial. OpenAI confirma que un export grande puede incluir JSON numerados. La representación de nodos y ramas se contrastó con una descripción técnica pública de terceros. [Exportación de OpenAI](https://help.openai.com/en/articles/9106926-transfer-exported-conversations-between-chatgpt-accounts) · [Estructura del árbol](https://github.com/eamonma/chatgpt-etl/blob/main/spec.md)
- **Claude.** La muestra contiene bloques de texto, un resultado de herramienta, referencias en `attachments` y `files`, y un mensaje anterior con texto sin bloques. Sólo se usa el campo de texto alternativo cuando faltan los bloques o están vacíos. Los adjuntos y el texto extraído que contienen se omiten. La ayuda oficial describe qué incluye el export. Los nombres de campos se contrastaron con el código de un conversor público. [Exportación de Anthropic](https://support.claude.com/en/articles/9450526-export-your-claude-data) · [Conversor de referencia](https://gist.github.com/Londeren/6b337c9d90023219293839722d31118e)
- **Resultados.** La CLI incorporó cuatro mensajes de ChatGPT y dos de Claude. Repetir ambos archivos dejó seis registros. Las dos citas de la reflexión correspondían al objetivo y la decisión de los mensajes humanos. El adjunto, la rama descartada, el mensaje oculto y el texto de la herramienta quedaron fuera.
- **Archivos parciales.** Un JSON truncado, una estructura desconocida o un salto entre partes numeradas revierte la importación completa del archivo. El motivo aparece en el escritorio sin incluir texto ni nombres de archivo. En un JSON numerado suelto se concilian sólo los mensajes presentes. Sin un índice del proveedor es imposible detectar una parte final omitida o confirmar que archivos numerados en secuencia pertenecen al mismo export. Conviene elegir el ZIP original. Las pruebas usaron únicamente [muestras sintéticas](../examples/synthetic/v05), sin validar exports de cuentas reales.

## Proveedor opcional y citas

El motor local genera la observación y la hipótesis. El ensayo independiente de un proveedor sólo permite elegir una de tres preguntas de reflexión predefinidas. Antes del envío, el adaptador vuelve a abrir los dos registros, verifica sus identificadores, autoría, procedencia, fecha y extractos, y consume un permiso de un solo uso para ese perfil. El cuerpo contiene dos extractos de hasta 300 caracteres con alias E1 y E2. Se solicita `store: false`. El texto de cada extracto puede contener datos personales.

El doble HTTP devolvió citas correctas, referencias ajenas, extractos cambiados, pares invertidos o incompletos y un campo con una afirmación inventada. Sólo se aceptó la respuesta completa con ambos pares exactos y una pregunta permitida. También se comprobaron el rechazo de una respuesta interrumpida, el vencimiento del permiso, la revocación antes de iniciar el envío y el descarte de una respuesta en curso tras revocar. Un envío ya iniciado puede haber llegado al destinatario. El adaptador no guarda respuestas, permisos ni conversaciones del proveedor. No se conectó un modelo real ni se midió su calidad. [Contrato de la API](https://developers.openai.com/api/reference/resources/chat)

## Repetir los ensayos

Desde el entorno creado por el instalador, con Lynx y Node instalados:

```sh
.venv/bin/python -m pip install -r requirements-checks.txt
.venv/bin/python -B -m unittest -v test_mirror test_v04
.venv/bin/python -B checks/desk_flow.py --lynx lynx
.venv/bin/python -B checks/mcp_client.py
node --test checks/menu.test.cjs checks/review.test.cjs
```

Pasaron 17 pruebas Python, dos pruebas Node con API de extensión simulada, el recorrido Lynx y la prueba del SDK MCP por stdio. El cliente MCP sólo transfirió el argumento sintético de una herramienta. Los hosts autenticados, el acceso continuo al historial, el correo y las notificaciones externas quedaron fuera del ensayo. La documentación de ChatGPT asigna el soporte MCP completo a Business y Enterprise/Edu. Mirror puede funcionar en un equipo con una exportación personal o un fragmento elegido. [Conexiones MCP](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt)

### Menú nativo de Chromium · pendiente de ejecución

El navegador gestionado permite operar pestañas y páginas. No ofrece una operación para instalar esta extensión desempaquetada y accionar su menú nativo. En el entorno de procesos la prueba anterior se detuvo antes de cargar la extensión al crear el socket del perfil. No se repitió ese lanzamiento. El manifiesto entregado depende de un service worker de fondo que Firefox no ejecuta con esta configuración. [Pruebas de extensiones en Chrome](https://developer.chrome.com/docs/extensions/how-to/test/end-to-end-testing) · [Compatibilidad de Firefox](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/manifest.json/background)

En un runner Linux dedicado que ya permita ejecutar Chromium con su sandbox, instalá Chrome for Testing o el Chromium de Playwright, las dependencias de checks y los paquetes de sistema `xvfb xauth dbus-x11 xdotool at-spi2-core python3-pyatspi`. Ejecutá como usuario sin privilegios:

```sh
MIRROR_TEST_CHROME=/ruta/al/chrome MIRROR_CHECK_PYTHON="$PWD/.venv/bin/python" sh checks/run_native_linux.sh
```

El guion crea un display, sesión D-Bus, perfil y sitio sintético temporales. Cambia sólo las reglas de origen en la copia de prueba de la extensión para aceptar la página local. Selecciona texto, abre el menú con el teclado y activa el ítem por su nombre mediante AT-SPI. Comprueba confirmación, archivo descargado, importación con permiso local, repetición, revocación y reflexión. Un fallo al encontrar el menú hace fallar el ensayo. La carga desempaquetada tampoco ensaya una instalación desde la tienda. La ruta de pegado del primer arranque funciona independientemente de esta prueba.
