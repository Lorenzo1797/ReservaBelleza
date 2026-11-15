# Matriz de defensa — preguntas probables del profesor (Fabio López)

| Pregunta | Respuesta | Evidencia |
|---|---|---|
| ¿Cómo evitan dobles reservas? | Bloqueo `FOR UPDATE` del profesional y revisión de intervalos en la misma transacción; re-chequeo de activo tras el bloqueo | TEST-143, `test_concurrency.py` |
| ¿Y a nivel de base de datos? | No hay `btree_gist`; riesgo D-6 aceptado y documentado | `arquitectura_tecnica.md` §4 |
| ¿Qué pasa con el domicilio? | Traslado antes y después (D-3); estimación manual por zona | TEST-151..158 |
| ¿Se puede desactivar un profesional con citas futuras? | No: 409 `professional_has_future_appointments` con detalle (D-1) | TEST-139..143 |
| ¿Y si cambio el horario con citas ya agendadas? | Pide confirmación explícita; las citas quedan anotadas en el historial (D-2) | TEST-144..150 |
| ¿Reprogramar valida lo mismo que crear? | Sí (D-7) | TEST-159..166 |
| ¿Qué significan los informes? | Atendidas = COMPLETED; Canceladas = CANCELLED; Ausencias = NO_SHOW; "Tiempo comprometido" no es tiempo atendido (D-5) | TEST-167 |
| ¿Clientes duplicados? | Advertencia por teléfono/nombre normalizados, confirmable (D-8) | TEST-168..172 |
| ¿Inyección en búsqueda? | `%` y `_` se escapan (D-9); ORM parametrizado | TEST-173..174 |
| ¿Límites horarios? | Día hasta 23:59, sin turnos nocturnos (D-10) | TEST-175..178 |
| ¿Errores de BD expuestos? | `DataError` → 400 solo para errores de dato de cliente; resto 500 genérico (F-01) | TEST-179..180 |
| ¿Seguridad HTTP? | Cabeceras, CORS explícito, docs conmutables, `.env` ignorado, `npm audit` y `pip-audit` sin vulnerabilidades | TEST-181..183, `evidencias_seguridad.md` |
| ¿Dos bots a la vez? | Bloqueo asesor de PostgreSQL | TEST-184 |
| ¿Por qué el cliente no cancela? | Decisión de alcance D-4 | `funcional/05` |
| ¿Varios negocios? | Fuera de alcance, D-11 | `funcional/05` |
| ¿Se probó con Telegram real? | Parcial: TG-01..03 PASS, TG-04 apertura positiva; TG-05 y TG-07..12 NOT RUN (una sola cuenta) | `evidencias_pruebas_qa.md` |
| ¿Qué limitaciones quedan? | L-01, L-02, L-03, L-05; QA visual NOT RUN; TEST-018 solo con emisor simulado | `funcional/06` |
