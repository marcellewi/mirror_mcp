# Mirror 0.5 · asistente personal de reflexión

Mirror toma el contexto que elegís de ChatGPT y Claude, lo guarda cifrado en tu equipo y deja una reflexión disponible en una pantalla local. Podés comprobar cada hecho en su mensaje original, revisar la interpretación y elegir un próximo paso.

## Abrir Mirror

1. En macOS o Linux con Python 3.11+, cloná el repositorio o descomprimí el ZIP en una carpeta donde puedas escribir. Para clonar:

   ```sh
   git clone https://github.com/marcellewi/mirror_mcp.git
   cd mirror_mcp
   ```

   Desde esa carpeta, arrancá Mirror:

   ```sh
   sh start-mirror.command
   ```

2. Abrí en tu navegador la dirección `http://127.0.0.1:…` que aparece en la terminal. El primer arranque prepara el entorno y el perfil. La instalación inicial de dependencias requiere acceso a PyPI. Los siguientes arranques reutilizan ese entorno.
3. En **Pegar un fragmento**, pegá tus propias palabras, elegí el origen y, si la conocés, indicá la fecha original con zona horaria (por ejemplo, `2026-12-01T10:00:00-03:00`). Marcá la casilla y pulsá **Guardar sólo este fragmento**. Se abre el registro que acabás de guardar. Podés borrarlo allí. La autorización vale para ese envío.
4. Volvé a **Reflexión** y pulsá **Programar y hacer la primera pasada**. Dejá Mirror abierto para las siguientes. Para probarlo con datos inventados, pegá “Mi meta es aprender grabado” con una fecha de hace cinco días y “Decidí practicar grabado el jueves” con una fecha de ayer. Abrí los dos enlaces bajo **Origen**. Una fecha desconocida se conserva como desconocida y ese fragmento queda fuera de las relaciones temporales.

La pantalla y el worker se ejecutan en un único proceso. Ctrl+C los detiene. Al volver a abrir, la dirección de acceso cambia y la agenda conserva su próximo vencimiento. Después de una suspensión prolongada hace una sola pasada pendiente. Para abrir otro perfil usá `MIRROR_PROFILE=diario sh start-mirror.command`. Cada perfil tiene sus propios permisos, bandejas y clave. El sistema operativo y el usuario local son el límite de acceso entre personas.

## Actualizar el contexto

- **Historial.** Solicitá el export oficial en cada cuenta. Colocá el ZIP o JSON en la bandeja del proveedor. Mirror revisa los archivos nuevos y modificados cada 15 segundos con la app abierta. Al habilitar una bandeja autorizás tanto los archivos compatibles presentes como los futuros. Para archivos grandes, completá primero la copia con una extensión temporal y renombrala al terminar. [Exportar ChatGPT](https://help.openai.com/en/articles/7260999-exporting-your-chatgpt-history-and-data) · [Exportar Claude](https://support.claude.com/en/articles/9450526-export-your-claude-data)
- **Memorias.** Usá las bandejas de memorias para texto revisado o JSON compatible. Mirror registra un resumen como tal y conserva su origen. [Memoria en ChatGPT](https://help.openai.com/en/articles/8590148-memory-in-chatgpt) · [Memoria en Claude](https://support.claude.com/en/articles/12123587-import-and-export-your-memory-from-claude)
- **Un mensaje nuevo.** Podés pegarlo en la primera pantalla. Para usar el flujo por conversación, en **Entrada**, habilitá la captura del proveedor, abrí **Preparar fragmento**, pegá sólo tus palabras, indicá la conversación y agregá la fecha original si la conocés. Revisá y confirmá. Desde Chrome también podés usar la extensión de `extension/` para exportar una selección revisada. Si guardás su JSON en la bandeja de selecciones habilitada, el worker lo importa con el permiso del proveedor.
- **Revisar o revocar.** **Entrada** muestra permisos, ruta de cada bandeja y las últimas 12 operaciones con fecha, cantidades y errores sin texto ni nombres de archivo. Desactivar la bandeja detiene su lectura. Revocar la captura del proveedor bloquea nuevos fragmentos incluso si la bandeja de selecciones sigue activa. **Evidencia** permite borrar lo que ya guardaste.

La adquisición automática comienza cuando un archivo llega a una bandeja autorizada. Obtener un export nuevo desde la cuenta o elegir otro fragmento sigue siendo una acción de la persona. Los servicios externos pueden cambiar sus formatos. [Capacidades y límites comprobados](docs/ADQUISICION.md)

## Usar una reflexión

**Objetivos** permite crear y editar un objetivo propio. Cada edición conserva la revisión y su fecha. **Reflexión** muestra observación, hipótesis, otra explicación y un paso practicable. Una importación conserva la reflexión publicada si sus citas siguen vigentes. Si cambia o desaparece un mensaje citado, Mirror la retira hasta la próxima pasada. Los enlaces bajo **Origen** llevan al registro cifrado correspondiente con su texto, fecha, proveedor e identificadores. Se puede borrar desde allí con confirmación. Las revisiones anteriores de un objetivo también se eliminan al borrar su registro.

El motor local busca una meta y una decisión propia ligadas por un término relevante, con al menos 24 horas entre ambas y dentro de los 180 días anteriores a la corrida. Si falta señal, la agenda registra **Sin evidencia suficiente**. Es una heurística de reflexión no clínica y puede pasar por alto paráfrasis. Una relación propuesta tampoco demuestra que una decisión se haya ejecutado. [Método y formatos](docs/CLI.md) · [Fuentes curadas](sources.json)

## Datos y operación

- La clave AES-256-GCM por perfil y la bóveda viven en carpetas privadas separadas. El estado cifrado incluye los mensajes, objetivos y revisiones, permisos, resultados e historial de importaciones. Los archivos que depositás en las bandejas y los JSON de la extensión son copias originales en claro. Podés quitarlos después de confirmar la importación. El comando `erase --confirm` elimina la bóveda y su clave. Los originales, bandejas y respaldos requieren gestión aparte.
- El escritorio escucha exclusivamente en loopback. Tratá la dirección temporal como privada mientras el proceso corre. Se comprueban la cabecera Host, la ruta de sesión y un valor de confirmación por proceso para los formularios. Mirror escapa texto al presentar los registros y omite logs de solicitudes. El escritorio no incluye servicios públicos, scripts remotos, telemetría, correo o un proveedor LLM activo.
- La CLI conserva los comandos de v0.3. `inbox-on chatgpt`, `inbox-off chatgpt`, `scan --retry`, `status` y `worker` funcionan sin navegador. Ejecutalos con el Python del entorno, por ejemplo `.venv/bin/python mirror.py status`. El detalle de límites, migración de v0.2 y respaldo está en [la guía de CLI](docs/CLI.md).

## Comprobación reproducible

En un equipo con Lynx instalado, el siguiente recorrido crea una instalación aislada y usa ZIP, conversación y perfiles sintéticos. La suite de desarrollo requiere las dependencias opcionales. El recorrido incluye entrada por teclado, almacenamiento, agenda, lectura de fuentes, reinicio y borrado.

```sh
.venv/bin/python -m pip install -r requirements-checks.txt
.venv/bin/python checks/desk_flow.py --lynx lynx
.venv/bin/python -m unittest -v test_mirror test_v04
```

El navegador verificado para el recorrido completo fue Lynx. La prueba de v0.5 incluye el pegado puntual, la verificación de las dos citas y el reinicio. La extensión tiene un procedimiento separado para un runner Linux. [Resultados y límites de v0.5](docs/VALIDACION-v05.md) · [Pruebas de base v0.4](docs/VALIDACION.md)
