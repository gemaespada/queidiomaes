# Technical Architecture & Engineering Guide — `queidiomaes`

This document provides the deep technical reference for the **queidiomaes** backend service. It complements the root [README.md](../README.md) by detailing internal module responsibilities, architectural boundaries, service contracts, pivot translation routing, catalog storage budgeting, alternative NMT engine evaluation, error handling catalogs, and security controls.

---

## 1. Architectural Overview & Design Principles

`queidiomaes` follows a layered, modular architecture designed around **Separation of Concerns**, **SOLID principles**, and **Framework Independence**:

1. **HTTP & Presentation Layer (`queidiomaes.api`, `queidiomaes.main`)**
   - Built with **FastAPI**.
   - Handles HTTP routing, request deserialization, OpenAPI documentation generation, dependency injection, CORS enforcement, and centralized error serialization.
   - Contains zero business logic.
2. **Domain & Application Services Layer (`queidiomaes.services`)**
   - Pure Python business logic independent of FastAPI or HTTP primitives.
   - `LanguageDetectionService` encapsulates deterministic `langdetect` initialization, dynamic profile discovery, candidate probability ranking, and reliability heuristics.
   - `TranslationService` orchestrates input validation, optional source language auto-detection, bilingual language name enrichment (`name` in Spanish + `name_en` in English), route discovery (direct 1-hop vs. indirect 2-hop pivot), and delegation to an abstract `TranslationEngine`.
   - `ArgosTranslationEngine` implements `TranslationEngine` (Dependency Inversion / Open-Closed Principle), isolating all `argostranslate` calls so that additional local translation engines can be integrated via independent adapters without modifying `TranslationService` or any API router.
   - `ModelCatalogService` audits the 100-package official Argos Translate catalog dynamically, probes remote download sizes, calculates unpacked disk footprints, and plans/executes installations within a configurable storage budget (`MODEL_STORAGE_BUDGET_GB`).
3. **Contracts & Validation Layer (`queidiomaes.schemas`, `queidiomaes.utils`)**
   - Strict **Pydantic v2** models (`extra="forbid"` on request payloads, `frozen=True` on responses).
   - Dynamic ISO 639-1 / 639-3 and regional subtag bilingual name resolution backed by `pycountry` and its bundled `iso639-3` / `iso3166-1` Spanish gettext catalogs (`language_names.py`) with safe fallbacks.
4. **Core Infrastructure Layer (`queidiomaes.core`)**
   - Environment-driven configuration via `pydantic-settings` (`config.py`).
   - Framework-agnostic exception hierarchy (`exceptions.py`).
   - Privacy-preserving logging (`logging.py`) that never records user-submitted or translated texts.
   - Pure ASGI payload-limiting and security-headers middleware (`security.py`).
5. **Command-Line Model & Catalog Manager (`queidiomaes.cli.models`)**
   - Dedicated CLI (`queidiomaes-models`) to audit the catalog (`catalog-report`), install recommended high-coverage multilingual packages within a storage budget (`install-recommended`), or manage individual models (`list-installed`, `list-available`, `install`, `install-file`, `uninstall`).

```
+-----------------------------------------------------------------------+
|                         HTTP Client / Frontend                        |
+-----------------------------------+-----------------------------------+
                                    | JSON over HTTP
                                    v
+-----------------------------------------------------------------------+
|             ASGI Security & Payload Limit Middleware                  |
|         + CORS Middleware + Centralized Exception Handlers            |
+-----------------------------------+-----------------------------------+
                                    |
        +---------------------------+---------------------------+
        |                           |                           |
        v                           v                           v
+---------------+         +-------------------+       +-------------------+
| Health Router |         |  Detection Router |       | Translation Router|
|  GET /health  |         |    POST /detect   |       |  POST /translate  |
+-------+-------+         |GET /languages/det.|       |GET /languages/tra.|
        |                 +---------+---------+       +---------+---------+
        |                           |                           |
        +-------------+-------------+             +-------------+
                      |                           |
                      v                           v
        +---------------------------+   +---------------------------+
        | LanguageDetectionService  |<--|    TranslationService     |
        |  (langdetect + pycountry) |   | (Direct & Pivot Planner)  |
        +---------------------------+   +-------------+-------------+
                                                      |
                                                      v
                                        +---------------------------+
                                        |  TranslationEngine (ABC)  |
                                        +-------------+-------------+
                                                      |
                                                      v
                                        +---------------------------+
                                        |  ArgosTranslationEngine   |
                                        |  (Local Offline Models)   |
                                        +---------------------------+
```

---

## 2. Module Responsibilities

| Module Path | Responsibility |
| :--- | :--- |
| `src/queidiomaes/main.py` | Application factory (`create_app`), lifespan hooks, middleware registration, router mounting. |
| `src/queidiomaes/core/config.py` | `Settings` class backed by `pydantic-settings`; validates numeric bounds, pivot limits, storage budgets, and production security invariants. |
| `src/queidiomaes/core/exceptions.py` | Domain exception hierarchy rooted at `QueIdiomaEsError` with machine-readable `error_code` and HTTP status mapping. |
| `src/queidiomaes/core/logging.py` | Structured logger factory enforcing the privacy rule that user texts are never logged. |
| `src/queidiomaes/core/security.py` | Pure ASGI `SecurityAndLimitMiddleware` enforcing `max_request_body_bytes` on both `Content-Length` and chunked streams, plus HTTP security headers. |
| `src/queidiomaes/schemas/common.py` | Shared schemas: bilingual `LanguageInfo` (`code`, `name` in Spanish, `name_en` in English), `WarningInfo`, `ErrorDetail`, `ErrorResponse`. |
| `src/queidiomaes/schemas/health.py` | Schemas for `GET /health`: `HealthResponse`, `DetectionComponentHealth`, `TranslationComponentHealth`. |
| `src/queidiomaes/schemas/languages.py` | Schemas for `GET /languages/detection` and `GET /languages/translation` (`TranslationPairInfo` with direct/pivot routing metadata). |
| `src/queidiomaes/schemas/detection.py` | Request/response contracts for `POST /detect` (`DetectRequest`, `DetectResponse`, `DetectedLanguageCandidate`). |
| `src/queidiomaes/schemas/translation.py` | Request/response contracts for `POST /translate` (`TranslateRequest`, `TranslateResponse` with route transparency fields). |
| `src/queidiomaes/utils/language_names.py` | Dynamic ISO 639 bilingual name resolution (`get_language_name` in Spanish, `get_language_name_en` in English), regional qualifier handling (`zh-cn`, `zh-tw`, `pt-br`), and code alias bridging between `langdetect` and `argostranslate`. |
| `src/queidiomaes/utils/validators.py` | Reusable text length, whitespace, null-byte, alphabetic feature, and language code format validators. |
| `src/queidiomaes/services/detection.py` | `LanguageDetectionService`: deterministic seeding (`DetectorFactory.seed`), dynamic profile discovery from `langdetect`, probability extraction, and reliability warnings. |
| `src/queidiomaes/services/catalog.py` | `ModelCatalogService`: dynamic inspection of the 100-package Argos catalog, HTTP `HEAD` size probing, storage budget calculation, and Zip Slip validation (`verify_safe_argos_zip`). |
| `src/queidiomaes/services/translation/base.py` | Abstract `TranslationEngine` contract and cycle-free BFS shortest-route planner (`find_best_route`, `ResolvedTranslationRoute`). |
| `src/queidiomaes/services/translation/argos_engine.py` | `ArgosTranslationEngine`: inspects installed local packages, invalidates internal caches when packages change, and executes step-by-step offline neural translation. |
| `src/queidiomaes/services/translation/service.py` | `TranslationService`: coordinates text/code validation, optional source language auto-detection, direct/pivot route metadata enrichment, and engine invocation. |
| `src/queidiomaes/api/dependencies.py` | FastAPI dependency injection providers (`SettingsDep`, `DetectionServiceDep`, `TranslationServiceDep`). |
| `src/queidiomaes/api/error_handlers.py` | Centralized exception handlers mapping domain and validation errors to sanitized `ErrorResponse` payloads. |
| `src/queidiomaes/api/routers/*.py` | FastAPI route definitions for `/health`, `/languages/*`, `/detect`, and `/translate`. |
| `src/queidiomaes/cli/models.py` | `queidiomaes-models` CLI tool (`list-installed`, `list-available`, `catalog-report`, `install`, `install-recommended`, `install-file`, `uninstall`). |
| `tests/test_catalog_and_routing.py` | Unit tests for catalog discovery, deduplication, storage budget enforcement, direct prioritization, pivot routing, cycle prevention, and step failure handling. |
| `tests/test_real_argos_integration.py` | End-to-end integration tests (`@pytest.mark.integration`) verifying real direct (`es<->en`, `es<->pt`) and indirect pivot (`es->en->fr`, `de->en->es`, `ru->en->es`, `zh-cn->en->es`) neural translations across engine, service, CLI, and REST API. |

---

## 3. Configuration Reference

All settings are managed via environment variables (or a local `.env` file) parsed by `queidiomaes.core.config.Settings`:

| Variable | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `APP_NAME` | `str` | `queidiomaes` | Service title displayed in OpenAPI and `/health`. |
| `APP_VERSION` | `str` | `1.0.0` | Semantic version of the backend API. |
| `APP_ENV` | `str` | `development` | One of `development`, `testing`, `staging`, `production`. |
| `APP_DEBUG` | `bool` | `false` | Debug flag. Strictly forbidden (`false` required) when `APP_ENV=production`. |
| `LOG_LEVEL` | `str` | `INFO` | Logging verbosity (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`). |
| `HOST` | `str` | `127.0.0.1` | Host interface for Uvicorn server binding. |
| `PORT` | `int` | `8000` | TCP port for Uvicorn server binding. |
| `MIN_TEXT_LENGTH` | `int` | `1` | Minimum non-whitespace character count required for text inputs. |
| `MAX_TEXT_LENGTH` | `int` | `10000` | Maximum character length accepted for `/detect` and `/translate`. |
| `MAX_REQUEST_BODY_BYTES` | `int` | `65536` | Maximum raw HTTP request body size in bytes (enforced at ASGI stream level). |
| `CORS_ALLOWED_ORIGINS` | `list[str]` | `["http://localhost:3000", "http://localhost:5173", "http://127.0.0.1:3000", "http://127.0.0.1:5173"]` | Allowed frontend origins (JSON array or comma-separated). Wildcard `*` is forbidden in `production`. |
| `CORS_ALLOW_CREDENTIALS` | `bool` | `false` | Whether CORS requests may include credentials/cookies. |
| `CORS_ALLOWED_METHODS` | `list[str]` | `["GET", "POST", "OPTIONS"]` | Permitted HTTP methods for cross-origin requests. |
| `CORS_ALLOWED_HEADERS` | `list[str]` | `["Content-Type", "Accept", "X-Request-ID"]` | Permitted HTTP headers for cross-origin requests. |
| `LANGDETECT_SEED` | `int` | `0` | Base deterministic seed used for reproducible 3-seed consensus in `langdetect`. |
| `SHORT_TEXT_WARNING_THRESHOLD` | `int` | `20` | Minimum alphabetic character threshold for `confirmed` status on space-delimited scripts. |
| `MIN_CHARS_FOR_DETECTION` | `int` | `8` | Minimum alphabetic characters required to avoid `undetermined` on space-delimited scripts. |
| `MIN_CHARS_SINGLE_WORD_DETECTION` | `int` | `12` | Minimum alphabetic characters for a single space-delimited word to be `uncertain` instead of `undetermined`. |
| `MIN_WORDS_FOR_DETECTION` | `int` | `2` | Minimum words required to avoid `undetermined` on short space-delimited inputs. |
| `MIN_WORDS_FOR_CONFIRMED_DETECTION` | `int` | `3` | Minimum words required for `confirmed` status on space-delimited scripts. |
| `UNDETERMINED_CONFIDENCE_THRESHOLD` | `float` | `0.50` | Probability below which detection is classified as `undetermined`. |
| `LOW_CONFIDENCE_THRESHOLD` | `float` | `0.75` | Probability threshold below which a `LOW_CONFIDENCE` warning is attached (`uncertain`). |
| `AMBIGUITY_GAP_THRESHOLD` | `float` | `0.15` | Minimum probability difference between top-1 and top-2 candidates before triggering `AMBIGUOUS_LANGUAGE`. |
| `ALLOW_PIVOT_TRANSLATION` | `bool` | `true` | Enables automatic multi-hop pivot translation through an installed intermediate language when no direct model exists. |
| `MAX_TRANSLATION_HOPS` | `int` | `2` | Maximum neural translation steps allowed (`1` = direct only, `2` = single intermediate pivot language). |
| `MODEL_STORAGE_BUDGET_GB` | `float` | `5.0` | Maximum disk storage budget in GB for automated/recommended model installations. |

---

## 4. Dynamic Language Resolution, Bilingual Names & Pivot Routing

### 4.1. Four Distinct Language Sets
`queidiomaes` strictly distinguishes four concepts dynamically at runtime:
1. **Detectable Languages (`langdetect`)**: 55 language profiles discovered dynamically from `DetectorFactory.get_lang_list()`.
2. **Installed Translation Languages (`argostranslate`)**: Unique languages present in locally installed `.argosmodel` packages.
3. **Direct Translation Pairs (`route_type="direct"`, `steps_count=1`)**: Language pairs backed by an installed 1-hop neural model package (e.g., `es -> en`, `en -> fr`, `es -> pt`, `pt -> es`).
4. **Indirect Pivot Translation Pairs (`route_type="pivot"`, `steps_count=2`)**: Language pairs connected through a verified chain of installed direct packages via an intermediate language (e.g., `es -> en -> fr`, `de -> en -> es`, `zh -> en -> es`).

### 4.2. Route Planning Invariants (`TranslationEngine.find_best_route`)
- **Direct Prioritization**: A direct 1-hop installed model is **always** chosen over any multi-hop pivot route. For example, because both `es -> pt` (direct) and `es -> en -> pt` (pivot) are installed, translating `es -> pt` uses the direct 1-hop `es -> pt` package.
- **Cycle-Free Shortest-Path BFS**: When no direct package exists and `ALLOW_PIVOT_TRANSLATION=true`, a Breadth-First Search bounded by `MAX_TRANSLATION_HOPS=2` finds the shortest cycle-free route across installed direct packages, preferring English (`en`) as the hub when multiple paths of equal length exist.
- **Full Transparency**: Every `POST /translate` response explicitly reports `is_direct_translation`, `is_pivot_translation`, `route_type`, `intermediate_languages` (with `code`, `name`, `name_en`), `route_codes`, `steps_count`, and attaches a `PIVOT_TRANSLATION_USED` warning when an intermediate language was traversed.

---

## 5. Technical Evaluation of Alternative Local Open-Source NMT Engines

As part of Phase 3, alternative local open-source multilingual NMT engines were evaluated against `Argos Translate` across coverage, licensing, hardware footprint, and integration complexity:

| Criterion | **Argos Translate (OpenNMT / CTranslate2)** | **OPUS-MT (Helsinki-NLP Raw)** | **NLLB-200 (Meta AI 600M / 1.3B / 3.3B)** | **M2M-100 (Meta AI 418M / 1.2B)** | **MADLAD-400 (Google 3B / 7B / 10B)** | **IndicTrans2 (AI4Bharat)** |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Language Coverage** | **50 languages** (100 direct packages; **2,450 pairs** with 2-hop English pivot) | 100+ languages (fragmented single-pair checkpoints) | 200 languages | 100 languages | 419 languages | 22 Indic languages + English |
| **Weights License** | **CC-BY 4.0 / Open Corpora** (Commercial & academic use permitted) | **CC-BY 4.0** (Permissive) | **CC-BY-NC 4.0 (Non-Commercial ONLY)** | **MIT** | **Apache 2.0** (Permissive) | **MIT** (Indic region specialized) |
| **Code License** | **MIT** | MIT / Apache 2.0 | MIT | MIT | Apache 2.0 | MIT |
| **Model Disk Size** | **~62–272 MB per pair** (Modular on-demand; 24 models = ~2.65 GB) | ~300 MB per pair (PyTorch) / ~80 MB quantized | 2.5 GB (600M) to 13+ GB (3.3B) monolithic | 1.9 GB (418M) to 5.0 GB (1.2B) monolithic | **11.8 GB (3B FP32) / ~3.5 GB (INT8)** minimum | ~4.5 GB (1B parameters) |
| **RAM / GPU Needs** | **~300–600 MB RAM**, fast on **CPU** (INT8/auto via CTranslate2) | ~500 MB–1.5 GB RAM | 4–16 GB RAM; slow on CPU for 1.3B/3.3B | 3–8 GB RAM; moderate CPU latency | **6–16 GB RAM/VRAM**; very slow on laptop CPU | 4–8 GB RAM; GPU recommended |
| **Architectural Decision** | **Selected Primary Engine** | Already powers Argos v1.9 models under the hood | **Rejected** due to **CC-BY-NC 4.0** non-commercial restriction on weights | Viable secondary option, but lower quality per MB than OPUS-MT/Argos | **Rejected** for default laptop use due to 3B+ parameter CPU latency & size | **Rejected** as general engine (limited to Indic scripts) |

### Architectural Conclusion
1. **NLLB-200** must not be bundled in a general-purpose/commercial-ready open-source project because its model weights are strictly licensed under **CC-BY-NC 4.0 (Non-Commercial)**.
2. **MADLAD-400 (3B/7B/10B)** has a permissive Apache 2.0 license, but even its smallest 3B variant requires multi-gigabyte monolithic weights and exhibits high CPU latency without a dedicated GPU.
3. **Argos Translate** already packages quantized **CTranslate2** models derived from **OPUS-MT (CC-BY 4.0)** with modular per-pair downloads (~85 MB average), sub-second CPU inference, and zero external service dependency. By enabling 2-hop pivot routing (`ALLOW_PIVOT_TRANSLATION=true`) and expanding our installed local models to 24 packages (~2.65 GB, well within the 5 GB budget), `queidiomaes` now delivers **132 active translation pairs across 12 major languages** (and up to **2,450 pairs across 50 languages** if all 100 catalog packages are installed), while preserving the `TranslationEngine` abstraction for future pluggable adapters.

---

## 6. Error Handling Catalog

All errors returned by the API follow a uniform JSON envelope (`ErrorResponse`) and never expose stack traces, file paths, or user text payloads:

```json
{
  "error": {
    "code": "ERROR_CODE_IDENTIFIER",
    "message": "Human-readable description of the problem.",
    "details": {}
  }
}
```

| HTTP Status | Error Code | Trigger Condition |
| :--- | :--- | :--- |
| `400` | `MALFORMED_JSON_REQUEST` | Request body contains syntactically invalid JSON. |
| `400` | `INVALID_CONTENT_LENGTH` | `Content-Length` header is not a valid integer. |
| `404` | `RESOURCE_NOT_FOUND` | Requested URL path does not exist. |
| `405` | `METHOD_NOT_ALLOWED` | HTTP verb is not supported by the endpoint. |
| `413` | `PAYLOAD_TOO_LARGE` | Raw HTTP request body exceeds `MAX_REQUEST_BODY_BYTES`. |
| `422` | `REQUEST_VALIDATION_ERROR` | Missing required fields, extra forbidden fields, or wrong JSON data types. |
| `422` | `EMPTY_TEXT` | `text` field is an empty string `""`. |
| `422` | `WHITESPACE_ONLY_TEXT` | `text` field contains only spaces, tabs, or newlines. |
| `422` | `TEXT_TOO_SHORT` | Stripped text length is below `MIN_TEXT_LENGTH`. |
| `422` | `TEXT_TOO_LONG` | Text length exceeds `MAX_TEXT_LENGTH`. |
| `422` | `INVALID_TEXT_TYPE` | `text` is not a string. |
| `422` | `INVALID_TEXT_CHARACTERS` | `text` contains null bytes (`\x00`). |
| `422` | `INSUFFICIENT_LINGUISTIC_FEATURES` | `text` contains only digits, punctuation, or symbols without alphabetic characters. |
| `422` | `UNSUPPORTED_LANGUAGE_CODE` | `source_language` or `target_language` is malformed or does not correspond to a real language code. |
| `422` | `TRANSLATION_PAIR_NOT_AVAILABLE` | Models are installed, but neither a direct model nor a valid pivot route exists for the requested `source -> target` pair. |
| `503` | `NO_TRANSLATION_MODELS_INSTALLED` | `POST /translate` was called when zero local translation models are installed. |
| `500` / `503` | `TRANSLATION_ENGINE_ERROR` | Internal error inside the local translation engine or an intermediate pivot step. |
| `500` | `DETECTION_ENGINE_ERROR` | Unexpected failure inside `langdetect`. |
| `500` | `INTERNAL_SERVER_ERROR` | Fallback handler for any unexpected unhandled exception. |
