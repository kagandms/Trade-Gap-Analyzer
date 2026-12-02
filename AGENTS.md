# Agent Instructions — Trade Gap Analyzer

## Environment & Dependencies
- Python 3.12+ (`pyproject.toml`, `requirements-dev.txt`), async UN Comtrade ETL (`aiohttp`/`asyncio`), PostgreSQL/Supabase (`schema.sql`), Streamlit (`dashboard.py`, `dashboard_story.py`).
- Install dev tools: `pip install -e . -r requirements-dev.txt`

## Commands
| Task | Command |
|------|---------|
| Run unit/ETL tests | `pytest test_etl.py test_integrity.py -q` |
| Run integration tests (needs Postgres) | `pytest tests/test_integration.py -q` |
| Lint (Ruff) | `ruff check .` |
| Supabase keep-alive ping | `python keep_alive.py` |

## External References
| Need | File |
|------|------|
| Overview & architecture | `README.md` |
| Contribution rules | `CONTRIBUTING.md` |
| Database schema | `schema.sql` |
| Documentation | `docs/index.md` |
| CI & keep-alive workflows | `.github/workflows/ci.yml`, `.github/workflows/keep_alive.yml` |

## Key Conventions & Invariants
- Preserve atomic PostgreSQL idempotency (`ON CONFLICT`) in `etl.py` and keep `schema.sql` / `init_db.py` synchronized.
- Keep async fetching non-blocking (`aiohttp`/`asyncio`) and Docker execution non-root (`appuser`).
- Never commit `DATABASE_URL`, UN Comtrade keys, `.env` files, or generated `etl_log.jsonl*` / `.DS_Store` artifacts; use `.env.example` for placeholders.
- Keep `keep_alive.py` compatible with `.github/workflows/keep_alive.yml`.
