# MCP 2.4 sobre Native Skills 2.2 — propuesta para revisión

Estado: ACEPTADO para implementación por autorización explícita de Jacobo.
M1–M4 están en validación local sobre 2.4.0.dev0; no es una release certificada.
Sustituye la línea de trabajo Agent Skills 2.3 por MCP 2.4; A2A 2.5 queda después.
Ningún PASS histórico certifica este diseño.

## Base y alcance

Partir del commit público 2.2.0
`84c8ad9211e12d13234f8476ac7b0ee2592927a4`, en un clon limpio independiente.
No arrastrar `_skill_package.py`, manifiestos, exportadores, Contexts declarados
en Skill ni cambios de contenedor de Tools del experimento 2.3.
Conservar el objeto Skill nativo, `load_skill`, las firmas y contratos actuales.
No modificar el README Tokyo durante esta fase de diseño.

MCP agrega un transporte opcional entre Tools autorizadas, no un Runtime ni un
Framework nuevo. No requiere modelo. Las instrucciones de Skill siguen siendo
las del caller. No hay conversión de scripts, discovery de paquetes ni SKILL.md.

## Gramática mínima propuesta

Solo dos fábricas adicionales accesibles desde `import agentic_systems as toolkit`:

```python
# ADICIÓN 2.4.0.dev0, NO DISPONIBLE EN 2.2.0
server = toolkit.mcp_server(name="tokyo-pricing", tools=(quote, check_budget))
server.run(host="127.0.0.1", port=8765)  # explícito, bloqueante, /mcp
```

En otro proceso del ejemplo local:

```python
# ADICIÓN 2.4.0.dev0, NO DISPONIBLE EN 2.2.0
with toolkit.mcp_client(
    url="http://127.0.0.1:8765/mcp", timeout_s=5,
) as client:
    inventory = client.discover()  # solo metadata, no invoca Tools
    remote_quote = client.tool(
        "quote", input_schema=QuoteInput, output_schema=QuoteOutput,
    )
    remote_budget = client.tool(
        "check_budget", input_schema=BudgetInput, output_schema=BudgetOutput,
    )
    pricing = toolkit.skill(
        name="pricing", tools=(remote_quote, remote_budget),
        instructions="Use quote for prices and check_budget for the budget.",
    )
    result = remote_quote.run({"quantity": 6})
```

`client.tool` devuelve exactamente una Tool nativa adaptada y seleccionada por el
caller; no una clase pública de RemoteTool. Requerir contratos Pydantic locales
en el primer perfil evita inferir tipos desde JSON Schema arbitrario. Sus nombres
wire y locales son iguales; colisiones se rechazan, no se renombran. Se podrán
registrar más adelante alias explícitos si un caso real lo necesita.

El proceso servidor debe declarar sus Tools con schemas de entrada/salida
explícitos. En la primera rebanada se admite el subconjunto object JSON Schema
2020-12, referencias locales y valores JSON finitos; se rechazan referencias
externas, vocabularios no soportados y conversiones ambiguas. Comparar y validar
contratos antes del primer `tools/call`; no usar solo el nombre como contrato.

Las fábricas no abren red. Entrar al cliente establece transporte y negociación;
`discover` lista descriptores acotados; seleccionar con `tool` autoriza solo ese
nombre en ese cliente. El servidor también restringe el despacho a su tuple
explícita de Tools. Un cambio posterior de schema invalida el binding; no produce
un nuevo permiso. Es metadata no confiable, no se agrega como instrucciones.

En el servidor propio se congela el registro durante su vida útil. En un servidor
externo se fija el descriptor al bind y se invalida cuando una notificación o
relistado revele cambio. MCP no ofrece una precondición atómica de schema entre
listado y llamada: no se puede garantizar ausencia de drift durante esa ventana,
ni deshacer efectos remotos por validar el output después. Documentar este límite
y no presentar el hash del descriptor como autorización o protección atómica.

## Reutilización y límites de ejecución

La Tool adaptada usa el mismo camino de validación, `.run`, `.arun`, nodo Graph y
`RunResult` de 2.2. La función adaptadora recibe el modelo de entrada validado y
serializa sus campos. Una Skill con varias Tools se ejecuta mediante Graph;
el runtime Python conserva su contrato actual de una Tool por actor.

Cliente con sesión y loop propietarios; un puente de llamadas soporta sync y
async sin crear `asyncio.run()` por operación ni mover sesiones entre loops.
El cierre ocurre en su Task propietaria y alcanza los recursos creados por ese
cliente. Probar concurrencia, cierre durante RPC y uso después del cierre.
Si el puente no puede preservar estos contratos, detener esa rebanada y revisar
el ADR; no cambiar `Tool.arun` o el Runtime para ocultar una incompatibilidad.

Aplicar el menor plazo entre deadline de ejecución ya existente y timeout del
cliente. No extenderlo por notificaciones de progreso. Cancelar la espera y la
RPC de forma correlacionada; no afirmar que se revocaron efectos remotos. Un
timeout deja resultado remoto desconocido, no autoriza replay.

Retornar el `structuredContent` validado como datos de negocio de la Tool local.
`isError`, error JSON-RPC, HTTP fallido, output inválido y respuesta sin contenido
estructurado deben producir fallo nativo con categorías explícitas. No interpretar
texto como JSON ni convertir un diccionario de error en éxito.

Un evento Tool local por invocación; conservar correlación remota separada con
request ID, operación y estado. No fabricar linaje servidor ni duplicar el evento
local. Si el SDK no expone correlación fiable, será un gate pendiente explícito.
Conservar `RunResult.check_invariants()`, evidencia serializable y composición.

Context, Memory, estado y credenciales nunca viajan implícitamente por MCP. Un
servidor puede usar un Context local por composición explícita existente. Publicar
o leer recursos requiere selección independiente de URI y datos, con límites de
bytes/tipos; no convertir recursos en Context o instrucciones automáticamente.
El diseño de recursos es una rebanada separada, no un nuevo constructor Context.

## SDK y versión de protocolo

La referencia inicial propuesta es el SDK oficial **`mcp==1.30.0`** y el perfil
**MCP 2025-11-25**, no el protocolo actual 2026-07-28. La rama 1.x está en
mantenimiento con correcciones críticas. Su wheel publicado tiene SHA256
`666edb5009503e1047c9d60346a756f94b261f05cc2625f23d41c728ffc484d0`.
La consulta de metadata/tag se hizo en M0. Instalación y resolución se registran
por separado en la evidencia M1–M4, sin cambiar el perfil acordado.

Motivo: los extras `strands` y `all` de Systems 2.2 exigen `mcp>=1,<2`.
Introducir SDK 2.x produciría un conflicto de resolver con esa base. Un pin 1.x
no demuestra que todas las dependencias transitivas sean compatibles: resolver
y probar `[mcp]`, `[strands,mcp]` y `[all]` antes de implementaciones amplias.
Si no pasan, registrar bloqueo y presentar alternativas, no elevar el pin ni
aislar procesos en secreto. El paquete base seguirá sin depender de MCP.

Proponer un extra opcional `[mcp]` con el pin validado y un lock con hashes de la
evidencia. Importar core sin ese extra debe seguir funcionando; el uso explícito
de MCP sin dependencia emite un error de instalación claro. No instalar `[cli]`.
Una futura migración a SDK 2.x/protocolo 2026 requiere su propio análisis conjunto
con Strands; no se prometerá en la release por el nombre genérico de MCP.

## Transporte inicial y permisos

Primero Streamable HTTP en loopback literal IPv4, proceso servidor separado y
arranque explícito; sin launchers de scripts recibidos ni subprocess discovery.
Stdio estándar se evaluará después con comando local fijo/argumentos explícitos,
sin shell ni herencia indiscriminada de ambiente. No habilitar transports por
fallback. No implementar sampling, roots, elicitation, prompts o tareas remotas
como efecto de anunciar capacidades; negociar solo las que se implementen.

Origin/Host validados; rechazar bind en todas las interfaces, userinfo en URL,
redirecciones y endpoints fuera de la autorización. El perfil sin credenciales
se restringe al control local sintético; no constituye aislamiento de usuarios
locales ni autenticación de producción. HTTPS/OAuth y auth del servidor serán
un gate separado antes de aceptar endpoints externos.

Credenciales como recursos de transporte prestados, fuera de Context, repr,
configuración serializada y trazas; sin autolectura de `.env`. No renovar, registrar
clientes OAuth ni abrir login como efecto colateral. Redactar incluso errores y
logs del SDK antes de conservar evidencia.

El SDK 1.30.0 tiene recuperación SSE y helpers que siguen redirects del mismo
origen; sus viejos argumentos de timeout/auth del transporte están deprecados e
ignorados. Configurar un `httpx.AsyncClient` propio, timeout total y guard físico
de destino/método/request ID. Prohibir replay de `tools/call` por defecto. Separar
handshake/listado/cancelación de invocación y de cualquier recuperación GET.
El perfil inicial no habilita resumption; demostrar con stubs que el SDK no evade
la política, o marcar transporte bloqueado. No basta con `max_retries=0` del actor.

## Plan de rebanadas y evidencia

| Slice | Resultado revisable | Gate antes de avanzar |
| --- | --- | --- |
| M0 | Este ADR, checkpoint 2.3, base 2.2 aislada | Revisar gramática propuesta; no API pública implementada |
| M1 | Resolver extra opcional, lock, SDK real con stubs físicos | Core sin extra; perfiles de instalación, negociación explícita, límites y cero replay/redirect |
| M2 | Servidor de quote/check_budget e inventario | Allowlist y schemas; construcción/discovery sin ejecutar negocio |
| M3 | Adaptador cliente a Tool nativa | Validación, error mapping, run/arun, deadline, cancelación, cierre y correlación |
| M4 | Tokyo loopback server/client | quantity=6 →26460 centavos, presupuesto=30000 →within_budget=true; sin Graph y con Agent/Graph/System, invariantes |
| M5 | Recursos explícitos y prueba de interoperabilidad externa | Sin conversión/inyección implícita; límites, URI, credenciales y redacción |
| M6 | Regresiones y artefacto candidato 2.4 | Suite offline instalada, core sin extras, CI/mutación del hash nuevo, Wallet separado, documentación |

M4 sin Graph debe probar Tool.run y un Agent con python-runtime y una Tool;
la secuencia quote→check_budget se compone con código explícito o Graph, nunca
se altera la regla del Python actor para ejecutar varias Tools mágicamente.
El ejemplo sintético MCP no sustituye los cálculos ni el README Tokyo aprobado.

Negativos obligatorios: input/output schema incorrecto, nombre ausente, permiso
denegado, schema drift, nombre duplicado, mensaje JSON-RPC malformado, ID erróneo,
respuesta textual, `isError=true`, respuesta demasiado grande, paginación cíclica,
timeout sin replay, cancelación/cierre concurrentes, fallo después de despacho,
redirect mismo/cross-origin, destino no autorizado y secretos en errores.

Agnosticidad: misma Tool y Skill en Graph/Python como control, Native/OpenAI Agents/
Strands con modelos y transportes de proveedor simulados. No repetir inferencias
pagadas. Un PASS de transporte simulado no certifica proveedores reales.

Wallet 1.5.0 declara `agentic-systems<=2.2.0`; instalación normal con 2.4 queda
bloqueada por ese rango. Mantener el repo separado. Solo una propuesta Wallet
1.5.1 que amplíe rango, con pruebas instaladas normales y pip check 2.2/2.4 más
receipts/budget/no repetición, puede cerrar esa compatibilidad. No usar --no-deps
como evidencia de instalación compatible.

## 2.5 A2A después

Agent Card anuncia capacidades opacas de Agent/System; delegación de trabajos con
payload estructurado y evidencia. No depende de SKILL.md ni expone internals.
No se implementa A2A ni se añade su gramática en esta fase; requiere otro ADR.

## Fuentes oficiales fijadas para este diseño

- [MCP 2025-11-25: Tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)
- [Transportes 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
- [Cancelación 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25/basic/utilities/cancellation)
- [Autorización 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization)
- [SDK oficial 1.30.0](https://github.com/modelcontextprotocol/python-sdk/tree/v1.30.0)
- [SDK 1.30.0: versión de protocolo](https://github.com/modelcontextprotocol/python-sdk/blob/v1.30.0/src/mcp/types.py)
- [SDK 1.30.0: transporte](https://github.com/modelcontextprotocol/python-sdk/blob/v1.30.0/src/mcp/client/streamable_http.py)
- [Metadata wheel y requisitos SDK 1.30.0](https://pypi.org/pypi/mcp/1.30.0/json)
- [SDK 2.0: cambios de API y protocolo](https://github.com/modelcontextprotocol/python-sdk/releases/tag/v2.0.0)

Durante M0 no se ejecutaron inferencias, servidores MCP, instalaciones ni pruebas
MCP. Esa evidencia histórica no certifica la implementación posterior. La fase
M1–M4 permite únicamente stubs y loopback sintético, con cero inferencias nuevas.
No push, publicación, merge, tag o cambio de release pública.
