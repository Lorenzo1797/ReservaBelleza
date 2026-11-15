# Checklist de entrega — ReservaBelleza (SDD 7.8)

Fecha: 2026-11-15. Estados: HECHO (con evidencia) · PENDIENTE · NOT RUN. Marcado por revisión; Lorenzo debe certificar lo humano.

| # | Ítem | Estado | Evidencia / nota |
|---|---|---|---|
| 1 | Repositorio con código y commits | HECHO | `master`: `9fb3583`, `e608f64`; los cambios de Fase 7 **no están commiteados** (decide Lorenzo) |
| 2 | README con instalación, variables y ejecución | HECHO | `README.md` |
| 3 | `.env.example` sin secretos | HECHO | Solo placeholders; `escaneo_secretos_fase7.txt` |
| 4 | `.env` fuera de Git | HECHO | `git check-ignore`, historial sin `.env` |
| 5 | Migraciones aplican en BD vacía | HECHO | El fixture `engine` ejecuta `alembic upgrade head` en cada suite |
| 6 | Backend arranca y `/health` responde | HECHO | `test_health_and_schema`; uso local por Lorenzo |
| 7 | Pruebas backend pasan | HECHO | 232 passed (`pytest_fase8.txt`) |
| 8 | Pruebas frontend, typecheck y build | HECHO | 31 passed, build OK (`frontend_fase8.txt`) |
| 9 | `npm audit` sin vulnerabilidades | HECHO | 0 |
| 10 | Auditoría de dependencias Python | HECHO | `pip-audit` 2.10.1 sin vulnerabilidades conocidas (`pip_audit_fase8.txt`) |
| 11 | Autenticación Telegram validada en backend | HECHO (pruebas) | Con datos firmados sintéticos; con `initData` real: PARCIAL (TG-04) |
| 12 | Reglas de agenda (solapamientos, pausas, domicilio) | HECHO | TEST-001..020, `06_matriz_cobertura_qa.md` |
| 13 | Permisos de cuatro roles | HECHO (automatizado) | Cuentas reales de otros roles: NOT RUN |
| 14 | Bot responde `/start`, `/reservar`, `/mis_citas` | HECHO | TG-01..03 PASS (Lorenzo) |
| 15 | Mini App abre desde Telegram | PARCIAL | TG-04: apertura como admin observada |
| 16 | Notificaciones y recordatorios | PARCIAL | Probado con emisor simulado; envío real NOT RUN |
| 17 | Informes | HECHO (automatizado) | Revisión visual NOT RUN |
| 18 | Revisión visual (recepcionista, escritorio, oscuro, flujo a COMPLETED) | NOT RUN | — |
| 19 | Manual de usuario y evidencias de IA | HECHO / PENDIENTE | `manual_usuario.md`, `evidencias_uso_ia.md`; campos de certificación de Lorenzo pendientes |
| 20 | Prueba de demostración completa por HTTPS real | PENDIENTE | Requiere túnel y Lorenzo |
| 21 | Documentos técnicos (arquitectura, modelo de datos, matriz de defensa) | HECHO | `arquitectura_tecnica.md`, `modelo_datos.md`, `matriz_defensa_fabio.md` |
| 22 | Hallazgos de la auditoría (D-1, D-2, D-3, D-5, D-7..D-10, F-01) | HECHO (automatizado) | TEST-139..184; D-6 riesgo aceptado; D-4 y D-11 decisiones de alcance |
| 23 | Cambios del sprint sin commitear | PENDIENTE | Lorenzo decide el commit; `Proyecto Final.pdf` no debe versionarse |
| 24 | Swagger/OpenAPI desactivado en despliegue | PENDIENTE (config) | `ENABLE_API_DOCS=false` en el `.env` real; Lorenzo lo decide |

Antes de entregar, Lorenzo debe: revisar y hacer commit; certificar TG-04/TG-06; completar los campos pendientes de `evidencias_uso_ia.md`; decidir sobre L-01, L-02, L-03 y L-05.
