# Validación y operación local · 8 de diciembre de 2026

El bundle original pasó git bundle verify y git fsck --full. Su rama main apuntaba a `11446a169113eec485a7bb2e15826406fc837924`. Los 11 archivos del ZIP original coincidieron byte por byte con ese árbol. El desarrollo conservó ese commit como ancestro de la rama feature/local-reflection.

## Ejecutar las verificaciones

```sh
python -m pip install -r requirements-checks.txt
python -B -m unittest -v test_mirror
node --test checks/menu.test.cjs checks/review.test.cjs
python -B checks/mcp_client.py
sh examples/demo.sh
```

La aplicación necesita cryptography. Las comprobaciones opcionales usan Node, el cliente MCP o Playwright según el comando. Las pruebas crean perfiles temporales, datos sintéticos y claves efímeras. No requieren cuentas personales ni un proveedor de inferencia.

| Verificación | Resultado observado |
| --- | --- |
| Instalación limpia | Se creó un entorno virtual nuevo, se instaló requirements.txt y se ejecutó la demo con ese intérprete. |
| Nueve pruebas Python por la CLI real | Pasaron. Incluyen ZIP de ambas plataformas, JSON directo, memorias JSON y texto, importación v0.2, rama activa, edición, repetición y cancelación atómica de una importación inválida. |
| Agenda y abstención | Dos tick simultáneos produjeron generated y not_due. La pasada siguiente sobre la misma evidencia devolvió unchanged. Una pasada fuera de ventana y otra sólo con resúmenes devolvieron abstained. El worker ejecutado como proceso independiente generó una reflexión y se detuvo sin emitir contenido por stdout o stderr. |
| Privacidad y borrado | Se comprobó el rechazo antes del permiso y después de revocarlo, aislamiento entre perfiles, claves distintas, ausencia del texto y del identificador de conversación en los bytes cifrados, rechazo de un byte alterado, borrado de evidencia y reflexión, omisión del ID borrado al reimportar y eliminación de archivo y clave del perfil. |
| Dos pruebas JavaScript | Pasaron con APIs del navegador simuladas. Se validaron URL y marco, borrador de un uso, vencimiento, consentimiento, fecha y limpieza del formulario. El controlador real produjo un Blob JSON que atravesó la CLI real: permiso, importación, repetición, revocación y reflexión con un hecho de historial y uno de selección. |
| MCP | El SDK Python 1.29.0 negoció initialize, list_tools y call_tool con el servidor por stdio. La prueba del proceso verificó la huella de los bytes suministrados y el rechazo de lecturas no expuestas. |
| Chrome instalado | Se obtuvo Chrome for Testing 158.0.8127.107 y se comprobó su versión. Al crear un perfil de prueba, el entorno rechazó el socket local de arranque antes de cargar la extensión. La interacción con el menú nativo y la instalación en Chrome siguen sin verificar. |
| Aplicaciones y servicios externos | No se probaron clientes autenticados, exports de cuentas reales, proveedores, correos ni entrega remota. La aplicación no ofrece esas salidas. La calidad personal de los insights necesita evaluación optativa por la persona. |

Para repetir la comprobación del formulario en Chrome en un equipo que permita lanzar un navegador, configurá `MIRROR_TEST_CHROME` con la ruta al ejecutable Chrome for Testing y ejecutá `python checks/browser_flow.py`. El test abre un perfil efímero, pone el contexto en modo offline y comprueba descarga e importación. La confirmación manual final del menú nativo consiste en seleccionar un fragmento sintético en una página de conversación autorizada, abrir **Revisar selección en Mirror** y cotejar el texto antes de descartarlo o exportarlo.

## Dos hechos de la demo

El objetivo del 1 de mayo de 2026 aparece en ChatGPT, conversación demo-azul, mensaje g1, ID `d8864e3e2fe41cfd6eb79a74d7c799ed2245e3a299737b9c42891dc607f8cd6d`. La decisión del 4 de mayo aparece en Claude, conversación demo-ocre, mensaje d1, ID `4ae35e0a4cef4bde39d327229e166752966572072c73d28d7996b1d484bfbafc`. El mensaje de asistente que propone comprar un horno quedó fuera de la evidencia. El informe vincula tentativamente el taller con la meta de cerámica y reconoce que puede tratarse de situaciones distintas. La decisión de ir al taller tampoco prueba que la visita haya ocurrido.

## Entrega y publicación

El ZIP contiene el árbol versionado de la entrega. El bundle conserva el prototipo y la rama de implementación. Se puede recuperar la rama con `git clone --branch feature/local-reflection mirror-mcp-v0.3.git.bundle mirror-mcp`.

La distribución pública contiene solo código, documentación y datos sintéticos. No incluye exportaciones, claves, bóvedas ni resultados personales.
