# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Docker support with multi-stage Dockerfile
- Docker Compose for local development with PostgreSQL
- GitHub Actions CI pipeline with testing and Docker build
- Pre-commit hooks configuration (black, flake8, isort, mypy)
- Multi-period analysis (2023 vs 2024 comparison)
- HS-2 sectoral breakdown visualization
- Time-series export trend charts
- Export share pie/donut chart
- Choropleth-ready data export
- Exponential backoff with jitter for API rate limits
- M49 code normalization (handles 51 vs 051 format)
- No-data countries tracking and JSON report
- Structured JSON logging (etl_log.jsonl)
- Performance metrics collection (pipeline_stats.json)
- Checkpoint/resume mechanism for interrupted pipelines
- --resume and --debug CLI flags
- Composite database indexes for query optimization
- Materialized view for trade gap summary
- CONTRIBUTING.md with development guidelines
- CHANGELOG.md (this file)

### Changed
- Refactored `fetch_data` to `fetch_data_with_retry` with proper retry logic
- Enhanced `analysis.py` with argparse and year-over-year comparison
- Enhanced `visualize.py` with multiple visualization types and CLI options
- Updated `schema.sql` with additional indexes and NOT NULL constraints
- Improved error messages with more context

### Fixed
- Rate limit 429 error causing "period invalid" errors on retry
- Missing ISO mapping warnings due to M49 padding differences

## [1.0.0] - 2026-01-14

### Added
- Initial ETL pipeline for UN Comtrade API
- Pydantic data validation
- Idempotent database loading (delete-write pattern)
- Trade gap analysis with SQL aggregation
- Basic visualization (top exporters bar chart)
- Unit tests for ETL components
- countries.json with 229 M49-to-ISO mappings
