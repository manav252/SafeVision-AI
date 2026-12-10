# Roadmap

Ideas that would make SafeVision AI more useful. Items marked **good first issue** are small and
self-contained. Open an issue before starting larger items so the approach can be agreed first.

## Good first issues

- **CUDA support in the detector.** `SafetyDetector._select_device` only picks Apple `mps` or
  `cpu`. Use `cuda` when `torch.cuda.is_available()`, with a test that monkeypatches `torch`.
- **Configurable worker names.** `RiskEngine.WORKER_REGISTRY` is a hard-coded demo list. Load it
  from an optional CSV or environment variable and fall back to anonymous IDs (`Worker 1`, ...).
- **Plant signals API model.** `database/schema.sql` defines a `plant_signals` table, but there is
  no SQLAlchemy model or endpoint for it yet. Add the model and a `POST /plant-signals` route.
- **Pagination for events and alerts.** The list endpoints return at most 100 rows with no way to
  page. Add `limit`/`offset` query parameters with sensible bounds.

## Larger items

- **Split `app.py`.** The Streamlit dashboard is a single ~5,700-line file. Move each tab into its
  own module under a `dashboard/` package without changing behaviour.
- **Replace python-jose.** It still calls the deprecated `datetime.utcnow()`. PyJWT is a maintained
  drop-in for the HS256 tokens used here.
- **Database migrations.** Tables are created with `Base.metadata.create_all`. Add Alembic so schema
  changes can be applied to existing PostgreSQL databases.
- **Live RTSP streams.** Cameras store a `stream_url`, but the dashboard only processes uploaded
  videos. Add an RTSP reader with frame sampling.
