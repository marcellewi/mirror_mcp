# Mirror 0.4 · auditoría y validación

## Qué cambió desde v0.3

La rama de trabajo fue feature/local-reflection, con base b5634d1a9f9383e6f02ad7611d3b6bcc3ccd4922. En v0.3 la persona tenía que ejecutar un comando por archivo o por captura. El worker podía programar análisis y el comando show imprimía JSON. Faltaban la edición de objetivos, el historial de importaciones y una prueba del resultado visible en un navegador.

Se eligieron bandejas de ingreso por perfil y origen. La persona controla qué copia entra y cuándo deja de leerse. También se añadió una pantalla de loopback para autorizar, revisar y guardar una selección en un solo formulario. El instalador abre el mismo escritorio que procesa las importaciones y la agenda. La extensión sigue siendo opcional.

## Recorrido observado con Lynx 2.9.2

1. Desde un directorio temporal se inició el lanzador con un entorno virtual nuevo, clave nueva y agenda pausada. La prueba abrió la URL aleatoria de loopback en Lynx, con un perfil sin datos.
2. En sesiones interactivas de Lynx se recorrieron los controles con Tab y se pulsaron los botones para habilitar las bandejas ChatGPT y Claude. Se colocó un ZIP sintético en cada carpeta. El proceso del escritorio los importó por sí mismo. La prueba consultó la cuenta de registros para esperar a que terminara.
3. Lynx abrió una conversación de muestra servida por HTTP en el propio equipo. El guion eligió la línea sintética visible. Con el origen habilitado, se escribió esa línea en el formulario real del navegador, junto con la conversación y la fecha, y se confirmó la casilla con el teclado. Se reiteró el envío y se comprobó la revocación. La selección de la línea de prueba fue programática. No hubo acceso al portapapeles de una persona ni a un chat privado.
4. Desde el navegador se pulsó **Programar y hacer la primera pasada**. El worker real produjo una observación que relacionaba una meta de cerámica de ChatGPT con la decisión posterior sobre el taller. Lynx mostró hipótesis, alternativa y paso siguiente. Se abrió el enlace al hecho de origen y se cotejaron conversación, ID y extracto. El motor no afirmó que se hubiera asistido al taller.
5. Se detuvo el proceso y volvió a abrirse con el mismo perfil. La reflexión y el próximo vencimiento persistieron. Reescanear los dos ZIP devolvió dos archivos sin cambios. Otro perfil tenía cero registros. En la pantalla se creó y editó un objetivo, se consultó su revisión anterior, se borró un registro y se comprobó el retiro de la reflexión. El recorrido inspeccionó los bytes cifrados y el estado resumido. Las verificaciones de repetición, rechazo, edición y borrado usan el envío de formularios HTTP de Lynx con el valor de confirmación leído de la página.

## Pruebas que se pueden repetir

```sh
python -B -m unittest -v test_mirror test_v04
node --test checks/menu.test.cjs checks/review.test.cjs
python -B checks/mcp_client.py
python -B checks/desk_flow.py --lynx /ruta/a/lynx
```

| Componente | Resultado y alcance |
| --- | --- |
| Núcleo y CLI | 9 pruebas heredadas aprobadas. Verifican historial y memorias de ambos proveedores, rama activa, correcciones, reimportación, agenda concurrente, abstención, migración de notas v0.2, claves, aislamiento y borrado. |
| Regresiones v0.4 | 6 pruebas nuevas aprobadas. Cubren permisos y sustitución de carpeta, archivos parciales o inválidos, enlaces simbólicos y duros, recuperación tras corregir una entrada, privacidad del estado, revisiones concurrentes, carga multipart y controles de acceso del escritorio. Incluyen el contrato del proveedor y la persistencia de una reflexión durante la incorporación de contexto ajeno a sus citas. |
| Navegador local | Lynx de Debian, HTTP real en loopback y worker en otro proceso. La prueba usó la pantalla del producto para agregar una selección y leer una reflexión, y comprobó persistencia al reiniciar. |
| Chrome/Chromium | Chrome for Testing se intentó con un perfil efímero y el sandbox activo. El sistema denegó la creación del socket Unix de ProcessSingleton antes de cargar la extensión. El navegador gestionado rechazó el protocolo file y no pudo conectar al loopback del proceso. Las pruebas de Node con API simulada pasaron. El menú nativo, su permiso de instalación y el portapapeles de Chrome siguen sin validación en este equipo. |
| Exportaciones | Se probaron ZIP y estructuras representativas, archivos de memoria revisados y casos inválidos. Todos los mensajes fueron sintéticos. No se descargaron exports de una cuenta real. |
| MCP | El cliente del SDK ejecutó initialize, list_tools y call_tool por stdio. La única herramienta recibió el argumento sintético elegido. No se probaron clientes autenticados de ChatGPT o Claude ni lectura de sus historiales. |
| LLM | Se probó el formato de Chat Completions con un doble HTTP en loopback. El contrato requiere consentimiento para exactamente dos extractos, omite IDs y conversación, y comprueba la forma de la respuesta. No lee credenciales ni registra transporte de producción. No se midió la calidad de ningún modelo externo. [Referencia oficial](https://developers.openai.com/api/reference/resources/chat) |
| Correo y despliegue público | Inactivos. El resultado se consulta dentro del escritorio local. |

## Ensayar Chrome en un equipo con navegador aislado

Instalá las dependencias de checks, elegí un ejecutable compatible de Chrome for Testing y ejecutá:

```sh
MIRROR_TEST_CHROME=/ruta/a/chrome python checks/browser_flow.py
MIRROR_TEST_CHROME=/ruta/a/chrome python checks/browser_flow.py --native-menu
```

El primer comando prepara un sitio sintético de loopback y la extensión de producción. Selecciona, copia y pega mediante acciones del navegador, confirma la revisión y comprueba descarga, importación, permiso, revocación y reflexión. El segundo inicia Chrome visible con una copia temporal de la extensión cuyo archivo de orígenes sólo contiene la página local de prueba. Se pide al operador elegir **Revisar selección en Mirror** en el menú nativo. El programa continúa al aparecer la revisión y coteja el texto. La edición entregada conserva únicamente chatgpt.com/c y claude.ai/chat en su lista de orígenes y pide sólo contextMenus. Estos dos comandos son procedimientos para reproducir en un equipo compatible.

## Operación y publicación

Las carpetas se autorizan de una en una. La aplicación comprueba identidad, propietario y permisos de la carpeta, abre hijos directos regulares sin seguir enlaces y registra una firma de archivo dentro de la bóveda. Una importación inválida revierte las filas del archivo completo. Los originales permanecen en su ubicación. Tras corregir una copia, cambiar el permiso o terminar la descarga, **Revisar bandejas y reintentar errores** permite procesarla de nuevo. Una copia con otro nombre pasa por la deduplicación canónica. Para pausar sólo la generación de reflexiones usá **Pausar agenda**. Para detener o revocar la adquisición usá los controles de **Entrada**.

La distribución pública contiene solo código, documentación y datos sintéticos. No incluye exportaciones, claves, bóvedas ni resultados personales.
