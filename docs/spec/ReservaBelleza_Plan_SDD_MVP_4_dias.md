# RESERVABELLEZA — PLAN DE CONSTRUCCIÓN SDD (MVP UNIVERSITARIO)

**Proyecto:** Aplicativo 4 — ReservaBelleza  
**Asignatura:** Ingeniería de Software 3 — Universidad de Caldas  
**Responsable del desarrollo:** Lorenzo López Gómez  
**Docente:** Fabio Andrés López Salazar  
**Metodología:** Spec-Driven Development (SDD)  
**Límite objetivo de construcción:** máximo cuatro días de trabajo concentrado  
**Canal principal:** Telegram Bot, complementado con Telegram Mini App  
**Estado:** Propuesta de especificación; las decisiones marcadas `[PROPUESTO]` requieren revisión del estudiante.

> **Propósito de este documento:** reunir, en un solo archivo Markdown, las siete secciones de ingeniería que produciría Project Design Factory. El alcance se limita a los requisitos funcionales y metodológicos descritos por el profesor para ReservaBelleza. No pretende definir un producto comercial, multiempresa o listo para producción.

## Base de alcance y reglas de interpretación

### Fuente de requisitos

La fuente funcional principal es la descripción oficial de **Aplicativo 4. ReservaBelleza** del documento *Asignación y descripción de los aplicativos* de Ingeniería de Software 3. De ella se toman los actores, módulos, flujo general y límites del sistema. También se respetan los lineamientos académicos generales: desarrollo individual, SDD antes de programar, uso crítico y documentado de IA, Telegram como interfaz principal, Mini App cuando se requiera una interfaz visual más completa y lógica de negocio/autenticación/autorización/validaciones/persistencia en el backend.

No se incorporan como obligaciones del proyecto características que Fabio no haya solicitado expresamente. Las decisiones técnicas que hacen viable la construcción en cuatro días se identifican como propuestas.

### Alcance de cuatro días

El objetivo es entregar una aplicación académica pequeña, ejecutable y demostrable que cubra los procesos esenciales. El límite de cuatro días se refiere a la construcción del MVP, no a desarrollar una plataforma comercial completa.

Para mantener el alcance:

- Se administra **un establecimiento por instalación**. El establecimiento se configura en modo `MULTI_PROFESSIONAL` o `INDEPENDENT`. No se construye un SaaS multiempresa ni un marketplace.
- El modo independiente utiliza un único perfil profesional asociado al administrador. El modo multi-profesional permite registrar varios profesionales.
- Se utiliza un único catálogo de servicios del establecimiento.
- La disponibilidad se basa en horarios semanales del establecimiento y de cada profesional. Las pausas se representan como intervalos no laborables. No se construye un motor avanzado de turnos, calendarios externos o excepciones recurrentes complejas.
- La atención a domicilio es opcional. Cuando se activa, se registran zonas de cobertura y un tiempo de desplazamiento configurado. No se integran mapas, GPS ni cálculo automático de rutas.
- El cliente solicita una cita. El administrador o recepcionista la confirma. El personal puede modificarla o cancelarla según su rol.
- Se implementa un recordatorio automático sencillo por Telegram, con una única antelación predeterminada. No se construye un sistema complejo de campañas o colas.
- Los reportes se limitan a listados, contadores y servicios más solicitados. No se construye analítica avanzada ni exportación de informes.
- La aplicación es una demostración académica. No incluye pagos, facturación, suscripciones, marketplace, inventario, IA interna, integraciones con calendarios ni despliegue comercial.

### Etiquetas

- `[CONFIRMADO]`: requisito explícito en la descripción o lineamientos de Fabio.
- `[PROPUESTO]`: decisión mínima recomendada para poder implementar y demostrar el requisito.
- `[PENDIENTE]`: decisión que debe confirmar Lorenzo antes de considerarse regla definitiva.

Una propuesta de este documento no se considera aprobada automáticamente. La IA asiste; el estudiante decide y valida mediante pruebas.

### Stack técnico propuesto

Para reducir la curva de aprendizaje y aprovechar herramientas conocidas, se propone evaluar y mantener una sola combinación sencilla:

| Capa | Tecnología propuesta | Uso limitado en el MVP |
|---|---|---|
| Backend | Python + FastAPI | API REST, reglas de negocio, validaciones y permisos |
| Persistencia | PostgreSQL + SQLAlchemy + Alembic | Datos, relaciones, migraciones y transacciones |
| Bot | aiogram 3 | `/start`, apertura de Mini App y mensajes/notificaciones |
| Mini App | React + TypeScript + Vite | Interfaz móvil integrada a Telegram |
| Estilos | CSS modular o Tailwind CSS, según el entorno ya disponible | Componentes visuales reutilizables sin sistema de diseño complejo |
| Ejecución local | PostgreSQL en Docker Compose; backend, bot y frontend en procesos locales | Desarrollo y demostración |

Estas tecnologías son una **propuesta**, no requisitos impuestos por Fabio. No se añaden Redis, Celery, RabbitMQ, microservicios, Kubernetes ni bases de datos adicionales. Las versiones concretas se fijarán al instalar dependencias compatibles; no se deben inventar números de versión.

---

# SECCIÓN 1. `01_product_discovery.md` — DESCUBRIMIENTO DEL PRODUCTO

## 1.1 Resumen del producto

**ReservaBelleza** es una aplicación para gestionar citas en peluquerías, barberías, salones de uñas, spas, centros de estética y para profesionales independientes. [CONFIRMADO]

Su propósito es centralizar la consulta de servicios, la selección de profesional cuando aplique, la disponibilidad y la solicitud/gestión de citas. Telegram es el canal principal. El bot permite iniciar la interacción y recibir mensajes; la Mini App facilita las operaciones que necesitan una presentación visual, como explorar servicios y elegir fechas y horas. [CONFIRMADO / PROPUESTO]

## 1.2 Problema

La programación manual de citas dificulta coordinar profesionales, servicios de distinta duración, horarios y atención en diferentes lugares. Puede producir citas duplicadas, tiempos muertos y pérdida de información de los clientes. [CONFIRMADO]

ReservaBelleza busca resolver ese problema mediante una agenda centralizada que calcule disponibilidad por profesional y duración del servicio, y que permita al negocio administrar las citas.

## 1.3 Actores y responsabilidades

| ID | Actor | Responsabilidad dentro del MVP |
|---|---|---|
| `ACT-001` | Administrador del establecimiento | Configura los datos del negocio, servicios, tarifas, profesionales, horarios, permisos y reglas básicas de atención. |
| `ACT-002` | Profesional | Define o consulta su disponibilidad y gestiona las citas que tiene asignadas. |
| `ACT-003` | Recepcionista o empleado | Programa, confirma, modifica y cancela citas de acuerdo con sus permisos. |
| `ACT-004` | Cliente | Consulta servicios, selecciona profesional cuando corresponda y solicita una cita. |
| `ACT-005` | Telegram | Canal externo de interacción y entrega de notificaciones; no sustituye las validaciones del backend. |

## 1.4 Necesidades y objetivos

| ID | Necesidad | Objetivo del MVP |
|---|---|---|
| `NEED-001` | Administrar servicios, precios y duraciones. | `GOAL-001`: permitir que el administrador mantenga un catálogo básico. |
| `NEED-002` | Coordinar profesionales y disponibilidad. | `GOAL-002`: registrar profesionales y sus servicios/horarios. |
| `NEED-003` | Evitar citas duplicadas y cruces. | `GOAL-003`: calcular disponibilidad durante el intervalo completo y validar cada reserva en el backend. |
| `NEED-004` | Permitir que clientes soliciten citas. | `GOAL-004`: completar el flujo de consulta y solicitud desde Telegram. |
| `NEED-005` | Coordinar la operación diaria. | `GOAL-005`: permitir al personal consultar y gestionar citas asignadas o del establecimiento según sus permisos. |
| `NEED-006` | Conservar información básica del cliente y sus citas. | `GOAL-006`: asociar datos básicos e historial a cada cliente. |
| `NEED-007` | Informar cambios y próximas citas. | `GOAL-007`: enviar confirmaciones, avisos de cambios/cancelaciones y un recordatorio sencillo por Telegram. |
| `NEED-008` | Consultar la actividad del establecimiento. | `GOAL-008`: mostrar historial y reportes operativos básicos. |

## 1.5 Alcance

### Incluido

1. Perfil de un establecimiento o profesional independiente.
2. Selección del modo `MULTI_PROFESSIONAL` o `INDEPENDENT`.
3. Catálogo de servicios con nombre, descripción breve, tarifa y duración.
4. Registro de profesionales y asignación de los servicios que pueden prestar.
5. Horarios semanales del establecimiento y disponibilidad semanal de cada profesional.
6. Consulta de franjas disponibles y solicitud de cita.
7. Atención en el establecimiento y opción de domicilio cuando el negocio la configure.
8. Gestión de datos básicos de clientes, historial de citas y observaciones breves.
9. Confirmación, modificación y cancelación de citas por personal autorizado.
10. Gestión del estado de atención por el profesional.
11. Notificaciones de eventos y un recordatorio automático sencillo.
12. Historial y reportes básicos.

### Fuera del MVP

- Administración de múltiples establecimientos dentro de una misma cuenta/instancia.
- Marketplace, directorio público o búsqueda geográfica de negocios.
- Pagos, anticipos, facturación o sanciones económicas.
- Gestión de inventario o venta de productos.
- Integración con Google Calendar, Apple Calendar o mapas/rutas en tiempo real.
- Códigos complejos de invitación, jerarquías configurables o permisos personalizados por cada acción.
- Analítica avanzada, pronósticos, gráficos sofisticados o exportación de reportes.
- Aplicación móvil nativa independiente de Telegram.

## 1.6 Contexto de uso y concepto

El usuario inicia el bot. Desde el bot puede abrir la Mini App. La Mini App presenta vistas de acuerdo con el rol autenticado: cliente, administración/recepción o profesional. El backend identifica al usuario, aplica permisos y realiza las operaciones sobre la base de datos. [PROPUESTO]

La Mini App debe ser visualmente cuidada, móvil primero y sencilla de navegar. No se requiere replicar tres aplicaciones: se implementa una sola interfaz con navegación y funciones condicionadas por rol.

## 1.7 Supuestos y decisiones pendientes

| ID | Decisión | Estado / propuesta mínima |
|---|---|---|
| `OPEN-001` | ¿El cliente solicita y el personal confirma? | `[PROPUESTO]` Sí. La solicitud crea una cita `PENDING`; administrador/recepcionista la confirma. |
| `OPEN-002` | ¿Cómo se configura el tiempo de desplazamiento a domicilio? | `[PROPUESTO]` Un número de minutos asociado a la zona. No se calcula ruta real. |
| `OPEN-003` | ¿Cuándo se envía el recordatorio? | `[PROPUESTO]` Un único recordatorio 24 horas antes para citas confirmadas. |
| `OPEN-004` | ¿Cómo se identifica a los trabajadores? | `[PROPUESTO]` Asociación por Telegram ID realizada por el administrador; sin invitaciones automatizadas. |
| `OPEN-005` | ¿Se necesita permitir que el cliente cancele o reprograme desde la app? | `[PROPUESTO]` No en el MVP. La modificación/cancelación la realiza administrador o recepcionista, como indica la descripción de responsabilidades. |

## 1.8 Riesgos iniciales

| Riesgo | Impacto | Mitigación mínima |
|---|---|---|
| Cálculo incorrecto de disponibilidad | Citas superpuestas o agenda incorrecta | Función de dominio única y pruebas de límites/solapamiento. |
| Telegram o Mini App no conecta | No se puede demostrar el flujo principal | Probar bot, URL HTTPS y Mini App desde el primer día. |
| Exceso de funcionalidades | No terminar en cuatro días | Congelar el alcance de esta especificación; no añadir mejoras sin retirar otra tarea. |
| Permisos mal aplicados | Acceso a citas ajenas | Validar cada operación en backend por rol y profesional/establecimiento. |
| Recordatorios no enviados | Cliente desinformado | Proceso periódico simple y estado persistido para no duplicar envíos. |

## 1.9 Criterio de salida de Discovery

La fase está completa cuando problema, actores, necesidades, alcance y exclusiones están claros y se han trasladado a requisitos verificables. No se considera que una regla pendiente esté aprobada por aparecer en este documento.

---

# SECCIÓN 2. `02_functional_specification.md` — ESPECIFICACIÓN FUNCIONAL

## 2.1 Objetivo

Definir qué debe hacer el MVP de ReservaBelleza y cómo verificarlo. Esta sección es el contrato funcional para la implementación. [CONFIRMADO: SDD exige especificaciones y criterios de aceptación antes de programar]

## 2.2 Requisitos funcionales

| ID | Requisito funcional del MVP | Actor principal | Prioridad |
|---|---|---|---|
| `RF-001` | El sistema permitirá al administrador registrar/editar el perfil del establecimiento: nombre, tipo, datos de contacto, dirección y modo operativo (`MULTI_PROFESSIONAL` o `INDEPENDENT`). | Administrador | MUST |
| `RF-002` | El administrador podrá configurar los días y horas de atención del establecimiento. | Administrador | MUST |
| `RF-003` | El administrador podrá crear, editar, activar/desactivar servicios y definir nombre, descripción, tarifa y duración en minutos. | Administrador | MUST |
| `RF-004` | El administrador podrá registrar/editar profesionales y asociar cada profesional con los servicios que puede prestar. | Administrador | MUST |
| `RF-005` | El administrador y cada profesional podrán definir o consultar la disponibilidad semanal del profesional. | Admin / Profesional | MUST |
| `RF-006` | El sistema calculará las franjas disponibles según horario del negocio, horario del profesional, duración del servicio y citas activas. | Backend / Cliente | MUST |
| `RF-007` | El cliente podrá consultar servicios y solicitar una cita seleccionando servicio, profesional cuando aplique, fecha y franja disponible. | Cliente | MUST |
| `RF-008` | En modo independiente, el sistema asignará automáticamente el único profesional y no mostrará un selector innecesario. | Cliente | MUST |
| `RF-009` | El establecimiento podrá habilitar o deshabilitar atención a domicilio. Si la habilita, podrá registrar zonas y minutos de desplazamiento. | Administrador | MUST cuando habilita domicilio |
| `RF-010` | Para citas a domicilio, el backend verificará que la zona esté habilitada y considerará el tiempo de desplazamiento en el intervalo bloqueado. | Backend | MUST cuando habilita domicilio |
| `RF-011` | El sistema registrará datos básicos del cliente y asociará su historial de citas. | Sistema / Recepción | MUST |
| `RF-012` | El administrador o recepcionista podrá crear citas, confirmar solicitudes, modificar citas y cancelarlas. | Admin / Recepción | MUST |
| `RF-013` | El profesional podrá consultar las citas asignadas y actualizar su estado a atendida/completada o no asistió. | Profesional | MUST |
| `RF-014` | El sistema enviará mensajes de Telegram para informar creación/solicitud, confirmación, modificación y cancelación de citas. | Sistema | MUST |
| `RF-015` | El sistema enviará un recordatorio automático sencillo antes de una cita confirmada. | Sistema | MUST |
| `RF-016` | El personal autorizado podrá consultar el historial de citas del establecimiento, limitado por su rol. | Admin / Recepción / Profesional | MUST |
| `RF-017` | El administrador podrá consultar reportes básicos: citas por estado, ocupación por profesional y servicios más solicitados. | Administrador | MUST |
| `RF-018` | El administrador podrá vincular usuarios internos mediante su Telegram ID y asignarles uno de los roles predefinidos `RECEPTIONIST` o `PROFESSIONAL`. | Administrador | MUST |
| `RF-019` | El backend aplicará permisos diferenciados para administrador, profesional, recepcionista y cliente en cada operación protegida. | Backend | MUST |

## 2.3 Requisitos no funcionales

| ID | Requisito | Criterio verificable |
|---|---|---|
| `RNF-001` | Integridad de agenda | El backend debe rechazar una reserva que se superponga con otra cita activa del mismo profesional. |
| `RNF-002` | Seguridad de identidad | La Mini App solo podrá obtener una sesión después de validar los datos firmados de Telegram en backend. |
| `RNF-003` | Autorización | Ningún rol podrá ejecutar operaciones que no le correspondan. Las comprobaciones se harán en backend, no solo en la interfaz. |
| `RNF-004` | Usabilidad | La Mini App será responsive y utilizable en pantalla móvil; formularios y errores tendrán etiquetas/mensajes claros. |
| `RNF-005` | Mantenibilidad | El código estará separado en módulos de API, dominio/servicios, persistencia, bot y frontend. |
| `RNF-006` | Ejecutabilidad | El proyecto podrá iniciarse localmente siguiendo instrucciones documentadas y con configuración por variables de entorno. |

## 2.4 Actores y permisos

| Capacidad | Administrador | Recepcionista | Profesional | Cliente |
|---|---:|---:|---:|---:|
| Editar perfil y horarios del negocio | Sí | No | No | No |
| Crear/editar/desactivar servicios | Sí | No | No | No |
| Gestionar profesionales y sus servicios | Sí | No | No | No |
| Definir disponibilidad propia | Sí, como titular | No | Sí | No |
| Consultar catálogo | Sí | Sí | Sí | Sí |
| Solicitar una cita | Sí, como operación interna | Sí | No requerido | Sí |
| Crear cita en nombre de cliente | Sí | Sí | No | No |
| Confirmar, modificar o cancelar citas | Sí | Sí | Solo gestionar su cita dentro de las acciones permitidas | No en MVP |
| Consultar agenda completa | Sí | Sí | No | No |
| Consultar agenda propia | Sí | Sí | Sí | No |
| Marcar completada/no asistió | Sí | Sí | Sí, solo citas asignadas | No |
| Consultar reportes | Sí | No en MVP | No | No |
| Consultar historial de citas del negocio | Sí | Sí | Solo sus citas asignadas | No |

## 2.5 Reglas de negocio

| ID | Regla |
|---|---|
| `BR-001` | Un profesional solo puede prestar los servicios que tenga asociados en el establecimiento. |
| `BR-002` | La duración de la cita se obtiene del servicio seleccionado; no se recibe como valor confiable desde el frontend. |
| `BR-003` | Una cita activa ocupa el intervalo completo desde su hora de inicio hasta la hora de finalización del servicio. |
| `BR-004` | Dos citas activas del mismo profesional no pueden solaparse. Los intervalos se interpretan como `[inicio, fin)`, por lo que dos citas consecutivas exactas son válidas. |
| `BR-005` | La cita debe estar dentro del horario del establecimiento y de la disponibilidad del profesional. |
| `BR-006` | En modo `INDEPENDENT` solo habrá un profesional activo asociado al negocio y se asignará automáticamente. |
| `BR-007` | En modo `MULTI_PROFESSIONAL`, el cliente podrá escoger entre los profesionales habilitados para el servicio. |
| `BR-008` | Si domicilio está desactivado, no se podrá solicitar una cita a domicilio. Si está activo, la zona debe pertenecer a la lista configurada. |
| `BR-009` | Para domicilio, el intervalo bloqueado incluirá la duración del servicio más el tiempo de desplazamiento configurado. La forma exacta de contabilizar ese margen es una decisión técnica propuesta y debe mostrarse de forma consistente. |
| `BR-010` | Las citas `PENDING` y `CONFIRMED` ocupan disponibilidad. Las citas `CANCELLED`, `COMPLETED` y `NO_SHOW` no bloquean nuevos turnos futuros. |
| `BR-011` | Toda operación de modificación, confirmación o cancelación debe verificar rol y registrar el cambio de estado. |
| `BR-012` | El cliente solo puede crear solicitudes y recibir información relacionada con las reservas que él mismo realiza; la consulta del historial operativo corresponde al personal autorizado. |

**Decisión propuesta para el margen a domicilio:** almacenar por separado `service_end_at` y `blocked_end_at`. El cliente ve la duración real del servicio; la agenda bloquea el margen configurado adicionalmente. Para mantener el MVP simple, el margen se suma después del servicio. `[PROPUESTO / PENDIENTE de validación]`

## 2.6 Estados de una cita

| Estado | Significado | Bloquea agenda | Transiciones permitidas |
|---|---|---:|---|
| `PENDING` | Solicitud creada por cliente, pendiente de confirmación del negocio | Sí | `CONFIRMED`, `CANCELLED` |
| `CONFIRMED` | Cita confirmada por el negocio | Sí | `CANCELLED`, `COMPLETED`, `NO_SHOW` |
| `CANCELLED` | Cita cancelada | No | Estado terminal para el MVP |
| `COMPLETED` | Servicio realizado | No para nuevos intervalos futuros | Estado terminal |
| `NO_SHOW` | Cliente no asistió | No para nuevos intervalos futuros | Estado terminal |

El administrador/recepcionista confirma, modifica o cancela. El profesional consulta sus asignaciones y marca la cita como `COMPLETED` o `NO_SHOW`. Los cambios relevantes registran actor y fecha/hora.

## 2.7 Flujos principales

### `FLOW-001` — Solicitud de cita por cliente

1. El cliente inicia el bot con `/start`.
2. El bot muestra el nombre del establecimiento y un botón para abrir la Mini App.
3. La Mini App obtiene los datos firmados de Telegram y los envía al backend para validación.
4. El cliente consulta los servicios, precio y duración.
5. Selecciona modalidad presencial o domicilio, cuando esta última esté habilitada.
6. Selecciona profesional cuando el establecimiento tiene varios; en modo independiente se asigna automáticamente.
7. Selecciona fecha y franja disponible.
8. Revisa el resumen y solicita la cita.
9. El backend vuelve a validar disponibilidad y registra `PENDING`.
10. El bot informa que la solicitud quedó registrada.

### `FLOW-002` — Confirmación y gestión por personal

1. Administrador o recepcionista abre su Mini App.
2. Consulta solicitudes pendientes y agenda.
3. Confirma, modifica o cancela una cita.
4. El backend valida permisos y disponibilidad en cada modificación.
5. El sistema registra el cambio y notifica al cliente.

### `FLOW-003` — Gestión por profesional

1. El profesional abre el bot y la Mini App.
2. Consulta su agenda.
3. Define o consulta sus franjas semanales de disponibilidad.
4. Al terminar la atención, actualiza la cita a `COMPLETED` o `NO_SHOW`.

### `FLOW-004` — Atención a domicilio

1. El establecimiento activa domicilio y registra zonas.
2. Configura el tiempo de desplazamiento por zona.
3. El cliente escoge una zona habilitada e introduce la dirección.
4. El backend calcula el intervalo bloqueado usando la duración del servicio y el margen de desplazamiento.
5. El backend rechaza zonas no habilitadas o franjas que excedan disponibilidad.

## 2.8 Criterios de aceptación mínimos

| ID | Dado | Cuando | Entonces |
|---|---|---|---|
| `AC-001` | El administrador configura un establecimiento en modo independiente | Guarda el perfil | El sistema utiliza un único profesional asociado al titular y no solicita seleccionar entre varios. |
| `AC-002` | El negocio está en modo multi-profesional | El cliente escoge un servicio | Solo se muestran profesionales habilitados para ese servicio. |
| `AC-003` | Existe un servicio con tarifa y duración | El cliente abre el catálogo | Se muestran el nombre, precio y duración configurados. |
| `AC-004` | El profesional tiene horario configurado | El cliente consulta una fecha | Solo se ofrecen franjas dentro del horario del negocio y del profesional. |
| `AC-005` | El profesional tiene una cita activa | Otro cliente solicita un intervalo que se solapa | El backend rechaza la segunda solicitud y no crea una cita duplicada. |
| `AC-006` | Una cita termina exactamente cuando inicia otra | Se intenta reservar el segundo turno | La reserva se permite, siempre que ambos intervalos cumplan los horarios. |
| `AC-007` | Domicilio está activo y la zona está configurada | El cliente solicita una cita a domicilio | El backend verifica la zona y suma el margen de desplazamiento configurado al intervalo bloqueado. |
| `AC-008` | Domicilio está desactivado o la zona no existe | El cliente solicita domicilio | El backend rechaza la solicitud. |
| `AC-009` | El cliente solicita un horario disponible | Confirma la solicitud | Se crea una cita `PENDING` y se informa al cliente por Telegram. |
| `AC-010` | Hay una cita `PENDING` | El recepcionista confirma | La cita pasa a `CONFIRMED` y el cliente recibe un mensaje. |
| `AC-011` | Hay una cita activa | El recepcionista modifica o cancela | El backend valida la operación, registra el cambio y actualiza la disponibilidad. |
| `AC-012` | Un profesional consulta su agenda | Marca una cita asignada como completada o no asistió | El sistema actualiza el estado y registra la operación. |
| `AC-013` | El administrador o recepcionista consulta el historial | Selecciona el rango/cliente | Solo ve registros del establecimiento y de acuerdo con su rol. |
| `AC-014` | Un usuario intenta una acción de otro rol | El backend recibe la petición | La operación es rechazada, aunque se intente invocar la API directamente. |
| `AC-015` | Una cita confirmada se aproxima a la hora de atención | Se ejecuta el proceso de recordatorios | El sistema envía como máximo un recordatorio programado para esa cita. |
| `AC-016` | Existen citas completadas, canceladas y ausencias | El administrador consulta reportes | Se muestran totales por estado, ocupación básica y servicios más solicitados. |

## 2.9 Exclusiones funcionales explícitas

No son requisitos del MVP: pagos, anticipos, multas, facturación, reseñas, promociones, fidelización, inventario, marketplace, búsqueda geográfica, mapa en tiempo real, recomendaciones con IA, múltiples sucursales, suscripciones ni aplicación nativa.

## 2.10 Trazabilidad resumida

| Necesidad | Objetivo | Requisitos |
|---|---|---|
| `NEED-001` | `GOAL-001` | `RF-003`, `AC-003` |
| `NEED-002` | `GOAL-002` | `RF-004`, `RF-005`, `AC-002`, `AC-004` |
| `NEED-003` | `GOAL-003` | `RF-006`, `RF-007`, `BR-003`, `BR-004`, `AC-005`, `AC-006` |
| `NEED-004` | `GOAL-004` | `RF-007`, `RF-008`, `AC-009` |
| `NEED-005` | `GOAL-005` | `RF-012`, `RF-013`, `AC-010`, `AC-011`, `AC-012` |
| `NEED-006` | `GOAL-006` | `RF-011`, `RF-016`, `AC-013` |
| `NEED-007` | `GOAL-007` | `RF-014`, `RF-015`, `AC-009`, `AC-010`, `AC-015` |
| `NEED-008` | `GOAL-008` | `RF-017`, `AC-016` |

---

# SECCIÓN 3. `03_technical_architecture.md` — ARQUITECTURA TÉCNICA

## 3.1 Estilo arquitectónico

**Propuesta:** monolito modular con una API REST, un bot de Telegram y una Mini App React, todos dentro de un mismo repositorio y compartiendo reglas de negocio. No se implementan microservicios. [PROPUESTO]

El objetivo es mantener responsabilidades separadas sin introducir infraestructura que no sea necesaria para un proyecto individual de cuatro días.

## 3.2 Componentes

| Componente | Responsabilidad |
|---|---|
| `Mini App` | Vistas para cliente, administrador/recepción y profesional. No decide reglas de disponibilidad ni permisos. |
| `Telegram Bot` | `/start`, botón de apertura de Mini App, ayuda básica y envío de notificaciones/recordatorios. |
| `API FastAPI` | Autenticación, autorización, validación de entradas y exposición de operaciones. |
| `Servicios de dominio` | Lógica de negocios, cálculo de disponibilidad y ciclo de vida de citas. |
| `Persistencia` | Consultas y transacciones sobre PostgreSQL. |
| `Proceso de recordatorios` | Consulta periódica de citas confirmadas y envía recordatorios pendientes. |

## 3.3 Stack propuesto

| Tecnología | Motivo | Límite para el MVP |
|---|---|---|
| Python/FastAPI | Desarrollo rápido de API tipada y validaciones. | Una sola aplicación backend. |
| PostgreSQL | Relaciones, transacciones y concurrencia de reservas. | Una base de datos. |
| SQLAlchemy/Alembic | Modelos y migración inicial. | No construir abstracciones sofisticadas. |
| aiogram | Manejo de comandos y comunicación con Telegram. | Bot pequeño, sin sistema conversacional complejo. |
| React/TypeScript/Vite | Mini App interactiva y responsive. | Una SPA con vistas por rol. |
| CSS modular o Tailwind | Estilo uniforme con rapidez. | Elegir una opción, no mezclar frameworks. |

## 3.4 Modelo de datos mínimo

El modelo se limita a las entidades requeridas para la agenda.

| Entidad | Campos principales | Propósito |
|---|---|---|
| `Business` | `id`, `name`, `category`, `operation_mode`, `address`, `contact`, `opening_hours`, `home_service_enabled` | Perfil y configuración del único establecimiento de la instalación. |
| `User` | `id`, `telegram_user_id`, `display_name`, `phone` | Identidad Telegram y datos básicos de usuario. |
| `BusinessRole` | `user_id`, `role`, `professional_id` nullable | Relación del usuario con el negocio y rol asignado. |
| `Service` | `id`, `name`, `description`, `price`, `duration_minutes`, `active`, `home_service_enabled` | Catálogo, tarifa y duración. |
| `Professional` | `id`, `name`, `telegram_user_id` nullable, `active` | Profesionales registrados. |
| `ProfessionalService` | `professional_id`, `service_id` | Servicios que puede prestar cada profesional. |
| `Availability` | `id`, `professional_id`, `weekday`, `start_time`, `end_time` | Intervalos semanales disponibles. Se permiten varias filas por día para representar pausas. |
| `CoverageZone` | `id`, `name`, `travel_minutes`, `active` | Zonas de domicilio y margen de desplazamiento. |
| `Client` | `id`, `telegram_user_id`, `name`, `phone`, `notes` | Datos básicos y observaciones breves del cliente. |
| `Appointment` | `id`, `client_id`, `professional_id`, `service_id`, `start_at`, `service_end_at`, `blocked_end_at`, `modality`, `zone_id`, `address`, `status`, `created_by`, `reminder_sent_at` | Reserva y ciclo de vida de la cita. |
| `AppointmentHistory` | `id`, `appointment_id`, `actor_user_id`, `old_status`, `new_status`, `changed_at`, `note` | Registro básico de cambios. |

`Business` contiene un único registro activo para el MVP. Esta limitación es intencional; no se construye aislamiento multi-tenant entre múltiples negocios. Los roles siguen limitados a ese establecimiento.

## 3.5 Reglas técnicas de agenda

1. Obtener la duración del servicio desde la base de datos.
2. Consultar horarios del establecimiento y del profesional para el día.
3. Obtener las citas `PENDING` y `CONFIRMED` del profesional.
4. Generar horas de inicio candidatas en incrementos fijos de 30 minutos `[PROPUESTO]`.
5. Para cada hora candidata, calcular `service_end_at = start_at + duration_minutes`.
6. En domicilio, calcular `blocked_end_at = service_end_at + travel_minutes`; en atención en local, `blocked_end_at = service_end_at`.
7. Rechazar candidatas que excedan los intervalos disponibles o se crucen con una cita activa.
8. Al confirmar la solicitud, repetir toda la validación en backend dentro de una transacción.

Se usan intervalos semiabiertos `[start_at, blocked_end_at)`: una cita puede iniciar exactamente cuando termina el intervalo bloqueado anterior.

### Protección contra doble reserva

Todas las creaciones y modificaciones de cita deben pasar por un único servicio de dominio. Dentro de una transacción PostgreSQL:

- bloquear la fila del profesional (`SELECT ... FOR UPDATE`);
- volver a consultar citas activas del profesional;
- comprobar solapamientos;
- insertar o modificar la cita solo si sigue disponible;
- confirmar la transacción.

La segunda solicitud concurrente para el mismo profesional espera el bloqueo y revalida después de que la primera termine. No se implementan varios mecanismos de concurrencia redundantes. La prueba de concurrencia es obligatoria.

## 3.6 Integración Telegram

- El bot utiliza `/start` para presentar ReservaBelleza y el botón que abre la Mini App.
- La Mini App utiliza el SDK de Telegram Web Apps para obtener `initData`.
- El frontend envía `initData` al backend; el backend verifica su firma con el token del bot y su vigencia antes de emitir una sesión.
- Los endpoints obtienen el usuario y rol desde la sesión validada; nunca confían en un `role`, `professional_id` o `business_id` arbitrario enviado por el navegador.
- El backend utiliza la Bot API para notificar al usuario. Para que el bot pueda enviar mensajes, el usuario debe haber iniciado previamente el bot.

La Mini App se sirve por HTTPS para las pruebas reales dentro de Telegram. Para el desarrollo local se puede utilizar el túnel HTTPS que Lorenzo ya conoce, si continúa disponible.

## 3.7 Contratos de API mínimos

Las rutas son propuestas y pueden ajustarse manteniendo los mismos contratos funcionales.

| Método y ruta | Uso | Acceso |
|---|---|---|
| `POST /api/auth/telegram` | Validar `initData` y crear sesión | Público con validación criptográfica |
| `GET /api/business` / `PUT /api/business` | Consultar/editar perfil y horarios del negocio | Lectura según rol / Admin para editar |
| `GET /api/services` / `POST /api/services` / `PATCH /api/services/{id}` | Catálogo de servicios | Lectura pública limitada / Admin para cambios |
| `GET /api/professionals` / `POST /api/professionals` / `PATCH /api/professionals/{id}` | Profesionales y servicios habilitados | Admin; lectura para cliente según flujo |
| `GET /api/availability` | Consultar franjas disponibles | Cliente y personal autenticado |
| `POST /api/appointments` | Solicitar o registrar cita | Cliente, Admin, Recepción |
| `GET /api/appointments` | Consultar agenda/historial | Filtrado por rol |
| `PATCH /api/appointments/{id}` | Confirmar, modificar o cancelar | Admin/Recepción |
| `PATCH /api/appointments/{id}/status` | Marcar completada o no asistió | Profesional asignado, Admin/Recepción |
| `POST /api/staff/roles` / `GET /api/staff` | Vincular personal por Telegram ID y consultar roles asignados | Admin |
| `GET /api/reports/summary` | Contadores y servicios más solicitados | Admin |

Las respuestas deben tener esquemas consistentes. Errores previstos: `400` entrada inválida, `401` sesión inválida, `403` permiso insuficiente, `404` recurso inexistente y `409` conflicto de disponibilidad.

## 3.8 Experiencia visual propuesta

La Mini App será una SPA mobile-first con un estilo sobrio de belleza y bienestar:

- Fondo marfil o blanco cálido, texto grafito y un acento terracota/cobre discreto.
- Tarjetas limpias para servicios con nombre, precio y duración.
- Calendario compacto y botones de horarios con estados disponibles/no disponibles.
- Resumen visible antes de enviar la solicitud.
- Agenda interna en lista diaria/semanal sencilla; no construir un calendario complejo tipo Google Calendar.
- Navegación inferior en móvil y menú sencillo para administración.
- Estados de carga, vacío, error y éxito.
- Componentes consistentes para botones, campos, tarjetas, etiquetas de estado y diálogos de confirmación.

No se requieren animaciones avanzadas, ilustraciones personalizadas ni un dashboard empresarial. La calidad visual se obtiene mediante consistencia, buen espaciado, tipografía y jerarquía visual.

## 3.9 Decisiones arquitectónicas

| ADR | Decisión propuesta | Justificación |
|---|---|---|
| `ADR-001` | Monolito modular | Menor complejidad y suficiente para el tamaño académico. |
| `ADR-002` | Un negocio por instalación con modo independiente/multi-profesional | Cubre ambos modelos solicitados sin implementar SaaS multiempresa. |
| `ADR-003` | Bot + Mini App | El bot es la entrada y canal de mensajes; Mini App permite elegir servicios, profesional y horario visualmente. |
| `ADR-004` | PostgreSQL y bloqueo de fila por profesional durante la reserva | Protege la agenda con una transacción simple y comprobable. |
| `ADR-005` | Horarios semanales con varios intervalos por día | Permite jornada y pausas sin desarrollar calendario avanzado. |
| `ADR-006` | Recordatorio único mediante proceso periódico sencillo | Cumple el requisito de recordatorio sin añadir Redis o una cola externa. |

Estas decisiones permanecen `[PROPUESTO]` hasta que Lorenzo las revise.

---

# SECCIÓN 4. `04_implementation_plan.md` — PLAN DE IMPLEMENTACIÓN EN CUATRO DÍAS

## 4.1 Estrategia

Se utilizarán entregas verticales: cada funcionalidad debe conectar interfaz, API, reglas de negocio y base de datos antes de considerarse terminada. No se desarrollará una capa completa aislada durante días sin integrarla.

El alcance se congela al iniciar el Día 1. Cualquier nueva idea se registra como posterior al MVP y no se implementa dentro de los cuatro días.

## 4.2 Priorización

### MUST — se construye en los cuatro días

- Bot de Telegram con `/start` y botón de apertura de Mini App.
- Validación de identidad Telegram en backend.
- Perfil de un establecimiento y selector de modo independiente/multi-profesional.
- Catálogo de servicios con tarifa y duración.
- Registro de profesionales y asociación con servicios.
- Horario del negocio y disponibilidad semanal de profesionales.
- Consulta de disponibilidad por servicio, profesional y fecha.
- Solicitud de cita desde cliente.
- Confirmación, modificación y cancelación por administrador/recepción.
- Consulta de agenda del profesional y actualización a completada/no asistió.
- Atención a domicilio opcional con zona y margen de desplazamiento sencillo.
- Ficha básica de cliente e historial de citas.
- Mensajes Telegram para solicitud, confirmación, modificación y cancelación.
- Un recordatorio automático previo a la cita.
- Historial y reportes básicos.
- Pruebas de los flujos principales y demostración ejecutable.

### SIMPLIFICADO — se implementa en su forma más sencilla

- Un solo establecimiento activo por instalación.
- Horarios semanales; sin excepciones por vacaciones/festivos en el MVP.
- Disponibilidad en intervalos de 30 minutos.
- Un único recordatorio 24 horas antes.
- Una sola zona horaria, `America/Bogota`.
- Reportes en tablas y contadores, sin gráficos avanzados.
- Asociación de empleados por Telegram ID desde administración; sin invitaciones automáticas.
- Un margen de desplazamiento por zona; sin mapas ni rutas.

### POST-MVP — no se construye en estos cuatro días

- Múltiples negocios/tenants por instancia.
- Sucursales.
- Marketplace o directorio global.
- Pagos, anticipos, sanciones o facturación.
- Sincronización con calendarios externos.
- Mapas, GPS y cálculo de distancias en vivo.
- Campañas, notificaciones masivas y preferencias avanzadas.
- Reportería avanzada, exportación, analítica o predicciones.
- Permisos configurables por cada botón/acción.
- Aplicaciones nativas o portal web separado de Telegram.

## 4.3 Plan diario

### Día 1 — Base ejecutable y configuración

**Objetivo:** iniciar el proyecto completo y lograr que bot, Mini App, backend y base de datos se comuniquen.

Tareas:

1. Crear/organizar repositorio y variables de entorno; excluir secretos y archivos locales de Git.
2. Levantar PostgreSQL local.
3. Crear backend FastAPI, conexión a base de datos y migración inicial.
4. Crear modelos mínimos: Business, User/Role, Service, Professional, Availability, Appointment, Client.
5. Crear bot aiogram con `/start` y botón de apertura de Mini App.
6. Crear Mini App React con diseño base, lectura de `initData` y navegación inicial.
7. Implementar validación de `initData` en backend y sesión por rol.
8. Crear perfil del establecimiento, modo operativo y gestión básica del catálogo.

**Entrega del día:** el bot abre la Mini App; el administrador puede autenticarse y configurar el negocio y al menos un servicio.

**Criterio de cierre:** backend y frontend arrancan; PostgreSQL persiste datos; la autenticación no depende de un `user_id` enviado sin validar.

### Día 2 — Profesionales, horarios y reserva completa

**Objetivo:** completar el núcleo del producto: disponibilidad real y solicitud de cita desde Telegram.

Tareas:

1. CRUD mínimo de profesionales.
2. Asociar servicios a cada profesional.
3. Definir horarios semanales del negocio y de profesionales; pausas representadas con intervalos separados.
4. Implementar cálculo de disponibilidad por fecha, duración, profesional y citas activas.
5. En modo independiente, asignar automáticamente el profesional único.
6. En modo multi-profesional, permitir seleccionar un profesional habilitado.
7. Implementar solicitud de cita desde la Mini App.
8. Revalidar disponibilidad y crear la cita dentro de una transacción PostgreSQL con bloqueo de fila del profesional.
9. Mostrar resumen y resultado de la solicitud en la Mini App.

**Entrega del día:** un cliente puede consultar servicios, ver horarios disponibles y solicitar una cita que queda almacenada como `PENDING`.

**Criterio de cierre:** una segunda cita que se cruza con la primera es rechazada en backend; las citas consecutivas exactas pueden reservarse.

### Día 3 — Operación del negocio, domicilio y mensajes

**Objetivo:** permitir que el establecimiento gestione las citas y el profesional atienda su agenda.

Tareas:

1. Vista de solicitudes pendientes y agenda para administrador/recepción.
2. Acciones de confirmar, modificar y cancelar citas.
3. Vista de agenda del profesional y acciones `COMPLETED` / `NO_SHOW`.
4. Ficha básica de cliente e historial asociado.
5. Activar/desactivar modalidad a domicilio; CRUD sencillo de zonas y minutos de desplazamiento.
6. Integrar margen de desplazamiento en cálculo de disponibilidad.
7. Enviar mensajes de Telegram tras solicitud, confirmación, modificación y cancelación.
8. Añadir proceso periódico simple para recordar una vez las citas confirmadas próximas a cumplirse.
9. Verificar permisos de cada rol en backend.

**Entrega del día:** el personal administra las reservas, el profesional consulta y actualiza su agenda, y cliente/personal reciben mensajes relevantes.

**Criterio de cierre:** todos los flujos esenciales de cita están conectados y los errores de notificación no eliminan ni revierten una cita guardada.

### Día 4 — Reportes, pruebas, pulido y demostración

**Objetivo:** estabilizar y presentar un MVP coherente.

Tareas:

1. Vista de historial con filtros básicos por fecha/estado/profesional.
2. Reporte mínimo con conteo por estado, ocupación por profesional y servicios más solicitados.
3. Ejecutar pruebas backend para horarios, duración, solapamientos, permisos y transiciones.
4. Probar el flujo real desde Telegram en móvil y verificar Mini App mediante HTTPS.
5. Corregir errores críticos y revisar mensajes/estados visuales.
6. Verificar diseño responsive y coherencia visual.
7. Preparar datos de demostración y README de ejecución.
8. Completar evidencias reales de uso de IA y pruebas.
9. Preparar un guion breve de demostración.

**Entrega del día:** aplicación ejecutable, flujos principales verificados, datos de demostración y documentación básica.

**Criterio de cierre:** no hay defectos bloqueantes en reserva, permisos o disponibilidad; se puede repetir la demostración con datos controlados.

## 4.4 Dependencias y ruta crítica

`PostgreSQL y modelos → autenticación Telegram → negocio/servicios/profesionales → horarios → cálculo de disponibilidad → solicitud de cita → gestión administrativa → notificaciones/recordatorios → historial/reportes → pruebas integrales`.

El bot y la Mini App se inician el Día 1 para detectar temprano problemas con Telegram y HTTPS. La ruta crítica es la reserva de extremo a extremo; los reportes y refinamientos visuales no deben bloquearla.

## 4.5 Definition of Done del MVP

Una funcionalidad está terminada cuando:

- cumple su requisito funcional;
- valida datos en backend;
- verifica permisos en backend;
- persiste correctamente los datos;
- muestra un resultado entendible en Telegram/Mini App;
- tiene al menos una prueba o verificación documentada;
- no rompe los flujos ya terminados.

El proyecto no se considerará listo solo porque el frontend se vea correcto o porque el servidor responda.

---

# SECCIÓN 5. `05_development_blueprint.md` — BLUEPRINT TÉCNICO DE CONSTRUCCIÓN

## 5.1 Estructura sugerida del repositorio

```text
reservabelleza/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── api/
│   │   ├── services/
│   │   ├── repositories/
│   │   ├── bot/
│   │   └── jobs/
│   ├── migrations/
│   └── tests/
├── frontend/
│   ├── src/
│   │   ├── api/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── hooks/
│   │   ├── styles/
│   │   └── main.tsx
│   └── package.json
├── docs/
│   ├── manual_usuario.md
│   └── evidencias_uso_ia.md
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

La estructura es orientativa. Si el repositorio ya contiene una estructura funcional, el agente de código debe inspeccionarla y adaptar el plan sin reescrituras innecesarias.

## 5.2 Módulos backend

| Módulo | Responsabilidad principal |
|---|---|
| `auth` | Validar `initData` y construir el contexto del usuario/rol. |
| `business` | Perfil, modo de operación, horario del negocio y configuración de domicilio. |
| `services` | Catálogo, tarifa, duración y modalidad. |
| `professionals` | Profesionales, servicios habilitados y disponibilidad semanal. |
| `availability` | Calcular franjas candidatas y detectar intervalos ocupados. |
| `appointments` | Crear, confirmar, modificar, cancelar y actualizar estados. |
| `clients` | Datos básicos y consulta de historial. |
| `notifications` | Mensajes de eventos y recordatorio único. |
| `reports` | Consultas agregadas básicas. |
| `bot` | Comandos, botón Mini App y envío de notificaciones Telegram. |

No crear una capa o servicio independiente si una función pequeña y probada resuelve la necesidad.

## 5.3 Modelo de datos y restricciones

- Utilizar claves primarias y foráneas.
- `price` se almacena como valor decimal apropiado; la interfaz lo presenta en COP.
- `duration_minutes` debe ser un entero positivo.
- Cada `ProfessionalService` debe vincular un profesional y un servicio existentes.
- Cada cita referencia cliente, servicio y profesional.
- El `status` debe ser un conjunto controlado de valores.
- Guardar fechas de cita en `timestamptz` y presentar en `America/Bogota`.
- `service_end_at` representa el final del servicio. `blocked_end_at` representa el final del intervalo reservado, incluyendo desplazamiento si aplica.
- Las citas activas para disponibilidad son `PENDING` y `CONFIRMED`.

## 5.4 Contratos de operación

### Disponibilidad

**Entrada:** `service_id`, fecha, modalidad, `professional_id` opcional y zona opcional.  
**Salida:** lista de profesionales elegibles y franjas de inicio disponibles.  
**Validaciones:** servicio activo, profesional habilitado, horarios del negocio/profesional, duración, zona de cobertura y citas activas.

### Solicitud de cita

**Entrada:** servicio, profesional cuando aplique, fecha/hora, modalidad, zona/dirección cuando aplique y datos mínimos de contacto.  
**Salida:** cita `PENDING` con identificador y resumen.  
**Validaciones:** usuario autenticado, servicio activo, profesional habilitado, intervalo completo disponible y modalidad autorizada.

### Gestión de cita

**Entrada:** ID de cita y acción solicitada.  
**Salida:** estado actualizado o conflicto.  
**Validaciones:** rol, relación con el profesional/establecimiento, transición válida y disponibilidad si se cambia el horario/profesional.

## 5.5 Mini App: pantallas mínimas

### Cliente

1. **Inicio/establecimiento:** nombre, contacto y acción `Reservar cita`.
2. **Servicios:** tarjetas con nombre, descripción breve, precio y duración.
3. **Selección:** modalidad, zona/dirección si domicilio, profesional cuando aplique.
4. **Disponibilidad:** fecha y botones de franjas.
5. **Resumen:** información completa y botón `Solicitar cita`.
6. **Resultado:** confirmación de que la solicitud fue recibida y su estado actual.

### Administrador/recepción

1. **Agenda:** lista de citas del día con estado y profesional.
2. **Solicitudes:** confirmar solicitudes pendientes.
3. **Gestión:** modificar o cancelar una cita.
4. **Configuración básica:** negocio, servicios, profesionales y horarios.
5. **Clientes:** datos básicos e historial.
6. **Personal y permisos:** vincular Telegram ID y asignar rol predefinido.
7. **Resumen:** contadores y servicios más solicitados.

### Profesional

1. **Mi agenda:** citas asignadas por fecha.
2. **Disponibilidad:** consultar y editar intervalos semanales propios.
3. **Detalle de cita:** datos necesarios para la atención.
4. **Estado:** marcar completada o no asistió.

Estas pantallas pueden compartir componentes y rutas. No se construyen tres frontends separados.

## 5.6 Diseño visual

- Diseño mobile-first, pensado para abrirse desde Telegram.
- Paleta propuesta: marfil/blanco cálido, grafito y acento terracota o cobre apagado.
- Tipografía clara, jerarquía visual y espacios consistentes.
- Tarjetas de servicio con precio/duración visibles.
- Calendario sencillo con franjas táctiles amplias.
- Estados de cita representados con texto e indicador visual, no solo color.
- Formularios cortos y mensajes concretos.
- Confirmación antes de acciones destructivas.
- Estados `loading`, `empty`, `error` y `success`.

La interfaz debe verse terminada y coherente, pero no necesita animaciones, paneles complejos ni gráficos decorativos.

## 5.7 Bot de Telegram

Comandos mínimos:

- `/start`: bienvenida, identificación y botón para abrir la Mini App.
- `/reservar`: abrir la experiencia de solicitud de cita.
- `/mis_citas`: mostrar próximas citas del usuario, si la consulta cabe en una respuesta sencilla; si no, ofrecer abrir la Mini App.
- `/ayuda`: instrucciones breves.

Notificaciones de backend:

- solicitud recibida;
- cita confirmada;
- cita modificada;
- cita cancelada;
- recordatorio previo.

No construir conversaciones guiadas extensas para cada operación: la Mini App resuelve los formularios y calendarios.

## 5.8 Recordatorio

Proceso propuesto: un único ciclo periódico en el proceso del bot consulta citas `CONFIRMED` cuya hora está dentro de la ventana de recordatorio (24 horas) y que aún no tienen `reminder_sent_at`. Tras enviar, guarda la fecha de envío. El proceso debe evitar duplicar el recordatorio. No se añade Redis ni un sistema de colas.

El proceso se considera una capacidad sencilla de MVP: no se promete alta disponibilidad ni reintentos distribuidos. Si Telegram falla, se registra el error y la cita permanece guardada.

## 5.9 Variables de entorno

Como mínimo, definir nombres como:

- `DATABASE_URL`
- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_ADMIN_IDS`
- `JWT_SECRET_KEY`
- `MINI_APP_URL`
- `APP_TIMEZONE`

Los valores reales deben permanecer en `.env`, excluido de Git. Nunca incluir secretos en el frontend, capturas, README ni respuestas de API.

## 5.10 Handoff al asistente de código

El agente de código debe:

1. Leer este documento completo y revisar los archivos existentes antes de modificar.
2. Confirmar stack y estructura detectada.
3. Implementar primero una versión vertical funcional del flujo de reserva.
4. Trabajar en tareas pequeñas, sin reescribir el repositorio completo.
5. No añadir funcionalidades fuera de alcance.
6. No inventar reglas comerciales; preguntar o dejar la regla como pendiente.
7. Ejecutar pruebas relevantes tras cada incremento e informar resultados reales.
8. No afirmar que una prueba pasó si no se ejecutó.
9. Mantener requisitos, API, modelo de datos y frontend consistentes.
10. Detenerse y solicitar decisión ante cambios de arquitectura, modelo de datos o reglas de negocio relevantes.

---

# SECCIÓN 6. `06_quality_assurance_plan.md` — PLAN DE ASEGURAMIENTO DE CALIDAD

## 6.1 Objetivo

Definir pruebas pequeñas y prioritarias que permitan verificar que ReservaBelleza cumple los flujos requeridos por Fabio. Este plan describe pruebas pendientes de ejecución; no afirma que hayan sido superadas.

## 6.2 Estrategia

- Pruebas unitarias del cálculo de intervalos y transiciones.
- Pruebas de integración para API y PostgreSQL.
- Pruebas de autorización por rol.
- Pruebas manuales del flujo real de Telegram y Mini App.
- Verificación de compilación/type-check del frontend.

No es necesario construir una plataforma de automatización de QA ni buscar porcentajes de cobertura arbitrarios.

## 6.3 Casos de prueba mínimos

| ID | Escenario | Resultado esperado | Prioridad |
|---|---|---|---|
| `TEST-001` | Consultar un servicio activo | Se muestra nombre, tarifa y duración correctos. | Alta |
| `TEST-002` | Profesional no habilitado para un servicio | No aparece como elegible y backend rechaza la reserva directa. | Alta |
| `TEST-003` | Servicio que cabe dentro del horario | Se ofrecen franjas que cubren su duración completa. | Alta |
| `TEST-004` | Servicio que excede la hora de cierre | La franja no aparece disponible. | Alta |
| `TEST-005` | Profesional con intervalo de pausa | No se ofrecen reservas que invadan la pausa. | Alta |
| `TEST-006` | Una cita activa ya ocupa parte del intervalo | Se rechaza una segunda cita superpuesta. | Crítica |
| `TEST-007` | Dos citas consecutivas exactas | Se permite la segunda cuando inicia al terminar la primera. | Alta |
| `TEST-008` | Dos solicitudes concurrentes al mismo profesional y horario | Solo una se guarda; la otra recibe conflicto. | Crítica |
| `TEST-009` | Modo independiente | El profesional único se asigna automáticamente. | Alta |
| `TEST-010` | Modo multi-profesional | El cliente puede seleccionar profesionales habilitados. | Alta |
| `TEST-011` | Domicilio desactivado o zona no configurada | El backend rechaza la modalidad/zona. | Alta |
| `TEST-012` | Domicilio con tiempo de desplazamiento | El intervalo bloqueado incluye el margen configurado. | Alta |
| `TEST-013` | Recepcionista confirma una solicitud | Estado cambia a `CONFIRMED` y se registra el actor. | Alta |
| `TEST-014` | Recepcionista modifica/cancela una cita | Agenda se actualiza y se registra el cambio. | Alta |
| `TEST-015` | Profesional consulta y actualiza una cita asignada | Ve solo su agenda y puede marcar completada/no asistió. | Alta |
| `TEST-016` | Cliente intenta consultar la cita de otra persona | Backend rechaza el acceso. | Alta |
| `TEST-017` | Usuario intenta una función administrativa sin rol | Backend responde sin ejecutar la operación. | Alta |
| `TEST-018` | Recordatorio de cita confirmada | Se envía una vez y se marca como enviado. | Media |
| `TEST-019` | Consulta de historial y reporte | Los registros y conteos coinciden con las citas de prueba. | Media |
| `TEST-020` | Abrir bot y Mini App en Telegram móvil | La Mini App abre por HTTPS y completa el flujo principal. | Crítica |

## 6.4 Criterios de aceptación globales

El MVP podrá considerarse funcional para demostración cuando:

- El bot abre la Mini App.
- El cliente consulta servicios y solicita una cita.
- El backend impide solapamientos.
- Admin/recepción confirma, modifica y cancela.
- El profesional consulta su agenda y actualiza estados.
- La modalidad a domicilio puede habilitarse y considerar zona/margen.
- Se conserva historial básico del cliente y de las citas.
- Se envían mensajes y al menos un recordatorio automatizado en una prueba controlada.
- Se muestran reportes operativos básicos.
- Los permisos se validan en backend.

## 6.5 Evidencias

Para cada prueba ejecutada, registrar:

| Campo | Contenido |
|---|---|
| ID | `TEST-###` |
| Fecha | Fecha real de ejecución |
| Entorno | Local / Telegram / base de datos de prueba |
| Acción | Comando, petición o pasos manuales realmente ejecutados |
| Resultado esperado | Según este plan |
| Resultado observado | Resultado real |
| Estado | `PASS`, `FAIL` o `NOT RUN` |
| Evidencia | Log, captura o salida de prueba |

Nunca marcar `PASS` por inferencia. Si no se ejecuta, conservar `NOT RUN`.

## 6.6 Priorización de defectos

- **Bloqueante:** no se puede solicitar/gestionar una cita o se producen reservas incompatibles.
- **Alto:** falla autorización, se exponen datos ajenos o no funciona la integración principal con Telegram.
- **Medio:** una función secundaria no funciona, pero existe una alternativa clara para la demostración.
- **Bajo:** detalle visual o texto que no impide el uso.

Se corrigen primero todos los defectos bloqueantes y de seguridad; después los de prioridad alta.

---

# SECCIÓN 7. `07_security_and_release_plan.md` — SEGURIDAD Y ENTREGA

## 7.1 Alcance de seguridad

Aplicar controles básicos que protejan identidad, permisos, citas y datos de clientes durante el uso académico. Este documento no constituye certificación de seguridad ni evaluación legal.

## 7.2 Controles mínimos

| ID | Riesgo | Control mínimo |
|---|---|---|
| `SEC-001` | Suplantación de identidad mediante datos manipulados del frontend | Validar criptográficamente `initData` de Telegram en backend antes de crear sesión. |
| `SEC-002` | Uso de funciones de otro rol | Validar rol en cada endpoint sensible; ocultar botones en frontend no es suficiente. |
| `SEC-003` | Acceso a cita de otra persona | Verificar en backend que el cliente es propietario de la cita o que el rol interno está autorizado. |
| `SEC-004` | Exposición del token del bot o clave JWT | Guardar secretos en `.env`, mantenerlo fuera de Git y no incluir secretos en el bundle frontend. |
| `SEC-005` | Doble reserva | Validar intervalo dentro de transacción y bloqueo del profesional. |
| `SEC-006` | Exposición excesiva de datos | Mostrar al cliente solo sus citas; al profesional solo datos necesarios para sus citas; limitar observaciones a personal autorizado. |
| `SEC-007` | Entrada malformada o maliciosa | Validar datos con Pydantic, utilizar ORM/consultas parametrizadas y no renderizar HTML no confiable. |

## 7.3 Identidad y permisos

- El administrador inicial se identifica mediante un Telegram ID configurado de forma segura para la instalación.
- Los usuarios del personal se vinculan por Telegram ID y rol mediante la función administrativa simplificada.
- Los clientes se identifican mediante el `telegram_user_id` verificado.
- La sesión del backend debe estar firmada y tener expiración.
- Las operaciones sensibles verifican rol, propiedad y relación con el profesional.
- No se aceptan roles ni permisos enviados libremente por React.

## 7.4 Protección de datos

Guardar solo los datos necesarios para cumplir la actividad: nombre, identificador de Telegram, teléfono opcional, citas y observaciones pertinentes. No se desarrolla una historia clínica ni se solicitan detalles sensibles innecesarios. Restringir las observaciones a los roles internos autorizados.

## 7.5 Configuración segura

- `.env` debe estar excluido de Git.
- Proporcionar `.env.example` únicamente con nombres y valores de ejemplo no secretos.
- No colocar `TELEGRAM_BOT_TOKEN`, `JWT_SECRET_KEY` ni `DATABASE_URL` en variables públicas del frontend.
- Restringir CORS al origen utilizado por la Mini App.
- No devolver trazas internas al cliente.
- Usar HTTPS para abrir la Mini App desde Telegram.

## 7.6 Ejecución y demostración

**Entorno objetivo:** local, con PostgreSQL, API, bot y frontend. La Mini App se expone por HTTPS usando el túnel disponible y previamente probado. No se necesita desplegar infraestructura comercial para cumplir el objetivo académico.

Antes de la demostración:

1. Verificar que PostgreSQL inicia y conserva datos.
2. Verificar que la API responde.
3. Verificar que el bot recibe `/start`.
4. Verificar que la Mini App abre mediante HTTPS.
5. Verificar que las credenciales reales permanecen fuera del repositorio.
6. Cargar datos de prueba de un establecimiento, servicios y profesionales.
7. Crear una cita de prueba y demostrar rechazo de solapamiento.
8. Confirmar una cita y mostrar el mensaje de Telegram.
9. Mostrar agenda del profesional y actualización de estado.
10. Mostrar historial y reporte básico.

## 7.7 Riesgos residuales y limitaciones conocidas

- Un único establecimiento por instalación; no es una plataforma multiempresa.
- Recordatorios dependientes de que el proceso local esté activo y Telegram permita enviar mensajes.
- El cliente debe haber iniciado el bot para que este pueda enviarle mensajes.
- No hay garantía de alta disponibilidad, recuperación ante desastres, escalabilidad comercial o monitoreo 24/7.
- El tiempo de desplazamiento a domicilio es una configuración manual, no una estimación geográfica.
- La demostración requiere conectividad a Internet y que el túnel HTTPS esté disponible.

Estas limitaciones son deliberadas para el MVP universitario y no deben ocultarse en la sustentación.

## 7.8 Checklist final de entrega

- [ ] Aplicación arranca siguiendo el README.
- [ ] Bot Telegram inicia y abre la Mini App.
- [ ] Administrador configura negocio, catálogo y profesionales.
- [ ] Modo independiente y modo multi-profesional se comportan correctamente.
- [ ] Profesionales tienen servicios habilitados y horarios definidos.
- [ ] Cliente consulta servicios y solicita cita.
- [ ] Disponibilidad considera duración del servicio.
- [ ] Sistema rechaza solapamientos para un mismo profesional.
- [ ] Domicilio puede configurarse con zona y tiempo de desplazamiento.
- [ ] Recepción confirma, modifica y cancela citas.
- [ ] Profesional consulta su agenda y marca resultado de atención.
- [ ] Se conserva historial básico del cliente y de citas.
- [ ] Se envían notificaciones y se verifica un recordatorio.
- [ ] El administrador consulta historial y reportes básicos.
- [ ] Permisos validados en backend.
- [ ] Pruebas ejecutadas registradas con resultados reales.
- [ ] Evidencias reales de uso de IA registradas.
- [ ] Manual breve y documentación de ejecución disponibles.
- [ ] No hay secretos en Git.
- [ ] Se ensayó el flujo de demostración completo.

---

**Fin del Plan de Construcción SDD de ReservaBelleza — MVP universitario de cuatro días.**
