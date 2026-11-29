# Final · F0 Arranque: rama, carpetas y endpoint del 27B

**Responsable:** Santi · **Hito:** H0 (19:30) · **Depende de:** nada

## Contexto
Entrega hoy 29/11 (repo, landing, informe de 3 páginas por Moodle); presentación 1-2/12.
Plan completo en `docs/final/plan.md`. El cambio sobre dgm-arca: Qwen3.8-27B-FP8 del servicio
central como cuarto cerebro y un multiagente ligero.

## Qué hay que hacer
- [x] Rama `final` y commit de los docs sueltos de la fase 1.
- [ ] Carpetas `scripts/final/`, `reports/final/`, `site/`.
- [ ] URL, nombre del modelo y clave del servicio central (documento guía). `curl` a `/v1/chat/completions`.
- [ ] **Plan B a las 19:30** si no responde: Qwen3-8B local (~16 GB) como cerebro grande.

## Hecho cuando
Hay una respuesta del 27B en la terminal de la DGX, y la URL está en `.env` como `UMBRAL_BIG_URL`.
