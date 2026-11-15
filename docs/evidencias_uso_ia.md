# Evidencias de uso de IA — ReservaBelleza

Registro verificable del desarrollo asistido por IA. Solo contiene lo que consta en el repositorio o en las instrucciones de Lorenzo durante las sesiones. Lo que solo él puede certificar está marcado **[PENDIENTE — Lorenzo]**. No se incluyen porcentajes de código generado ni prompts reconstruidos de memoria.

## 1. Herramientas y roles
| Herramienta | Uso | Fuente |
|---|---|---|
| Claude Sonnet 5.5 | Planificación y especificación (Fases 1–2); la orden de cierre de Fase 4 indica explícitamente "Modelo: Claude sonnet 5.5 — Effort Medium" | Instrucciones de Lorenzo; plan SDD en `docs/spec/` |
| Claude Haiku 5.5 | Implementación, según Lorenzo | Declaración de Lorenzo **[PENDIENTE — Lorenzo: confirmar fases y sesiones concretas; el repositorio no contiene registro del modelo usado por commit]** |
| ChatGPT | Apoyo en planificación, revisión y redacción de instrucciones, según Lorenzo | Declaración de Lorenzo **[PENDIENTE — Lorenzo: adjuntar enlaces o exportaciones de conversaciones si las conserva]** |
| Asistente de código en VS Code (Copilot SDK) | Implementación de Fases 3–5 y cierres documentales en sesiones con checkpoints | Historial de sesión local (no versionado) |

## 2. Flujo de trabajo real (por fases)
Lorenzo autorizó una fase a la vez; la IA entregó informe de cierre y se detuvo hasta nueva autorización. Documentado en `docs/PROGRESS.md`.

| Fase | Actividad asistida | Revisión / decisión humana |
|---|---|---|
| 1 | Auditoría del entorno y congelación de alcance | Lorenzo confirmó la configuración de Docker (Configuración C) |
| 2 | Consolidación de requisitos, matriz de permisos y trazabilidad; propuestas G-01..G-15 y D-01..D-10 | Lorenzo aprobó expresamente G-03, G-04, G-05, G-08, G-09, G-10, G-11, G-14, D-01 y D-08 y ordenó correcciones de trazabilidad (AC-017..024, TEST-021+, RF-018); el resto sigue `[PROPUESTO]` |
| 3 | Arquitectura, backend base, bot, Docker | Lorenzo configuró token y administradores en `.env` y probó el bot real (`/start`, `/help`, `/ayuda`) |
| 4 | Backend de negocio, 122→137 pruebas | Lorenzo ordenó: snapshots históricos de cita, gestión y revocación de personal, regla de confirmación tardía (409), auditoría de concurrencia, reconciliación de pruebas, y luego aprobó técnicamente la fase |
| 5 | Mini App, notificaciones, recordatorios, informes | En revisión; validación real en Telegram pendiente |

## 3. Ejemplos reales de aportaciones de la IA
- Detectó 6 RF y 4 AC ausentes en la tabla de trazabilidad original del plan y propuso completarla (`docs/funcional/01`).
- Propuso el patrón de bandeja de salida (outbox) para que un fallo de Telegram no revierta citas; cubierto por TEST-113 y TEST-115.
- Bloqueo determinista de profesionales y pruebas de concurrencia contra PostgreSQL real (TEST-102 a 105; `pytest_concurrencia_x5.txt`).

## 4. Correcciones humanas y limitaciones de la IA (reales)
- Lorenzo exigió congelar precio, nombre y duración en cada cita: la primera versión usaba el servicio vigente.
- Lorenzo exigió un mecanismo de revocación de personal: no existía en la primera entrega de Fase 4.
- El primer informe de Fase 4 declaró 122 pruebas aprobadas mientras aparecían ejecuciones de pytest con código de salida 1; Lorenzo exigió reconciliarlo. Causa: PowerShell devuelve 1 cuando los warnings de pytest salen por stderr; no hubo pruebas fallidas.
- En el cierre de Fase 5, la IA declaró evidencias de frontend y eliminar una BD temporal sin comprobarlo: el archivo `frontend_fase5.txt` tenía codificación mezclada (UTF-16/UTF-8) y el borrado falló por usar el usuario `postgres` en lugar de `reserva`. Ambos se corrigieron en el cierre del 2026-11-15.
- Pendientes de documentar por la IA y completados después: manual de usuario, evidencias de QA y sincronización de los documentos funcionales 01–03.

## 5. Validación por pruebas
La IA asiste; el estudiante decide y valida mediante pruebas (plan SDD). Resultados reales en `docs/evidencias_pruebas_qa.md` y `docs/evidencias/`.

## 6. Declaración de Lorenzo
**[PENDIENTE — Lorenzo]** Fechas y duración de las sesiones, prompts clave que desee citar, qué partes revisó línea por línea, y firma/fecha de la declaración de uso crítico de IA.
