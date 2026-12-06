# 🌍 queidiomaes — Multilingual Language Detector & Neural Translator

![Cloudflare Pages](https://img.shields.io/badge/Cloudflare_Pages-queidiomaes.pages.dev-F38020?logo=cloudflare&logoColor=white)
![Workers AI M2M-100](https://img.shields.io/badge/Workers_AI-M2M--100_(100_languages)-F38020)
![React 19 + Vite](https://img.shields.io/badge/Frontend-React_19_+_TypeScript_+_Vite-61DAFB?logo=react&logoColor=black)
![Python 3.12 + FastAPI](https://img.shields.io/badge/Alternative_Backend-Python_3.12_+_FastAPI_+_Argos-009688?logo=fastapi&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)

> **🇪🇸 Español:** Aplicación web de **detección automática de idiomas en 3 estados de fiabilidad** y **traducción neuronal multilingüe** que mantiene **dos arquitecturas**:
> 1. **Versión web en producción ([https://queidiomaes.pages.dev](https://queidiomaes.pages.dev)):** frontend React 19 + Vite en Cloudflare Pages, detección en el Worker con `eld/medium` (60 idiomas) y traducción mediante **Cloudflare Workers AI (`@cf/meta/m2m100-1.2b`, 100 idiomas)**. En la versión web **la traducción no es local**: el texto se envía al servicio de IA de Cloudflare para traducirlo.
> 2. **Backend Python alternativo (`src/queidiomaes/`):** implementación original con **FastAPI + `langdetect` (55 perfiles) + Argos Translate**, pensada para ejecutar detección y traducción utilizando **modelos locales** en tu propio equipo o servidor.
>
> **🇬🇧 English:** Web application for **3-state automatic language detection** and **multilingual neural translation** featuring **two architectures**:
> 1. **Production web version ([https://queidiomaes.pages.dev](https://queidiomaes.pages.dev)):** React 19 + Vite frontend on Cloudflare Pages, language detection inside the Cloudflare Worker via `eld/medium` (60 languages), and translation via **Cloudflare Workers AI (`@cf/meta/m2m100-1.2b`, 100 languages)**. In the web version, **translation is not local**: text is sent to Cloudflare's AI service to be translated.
> 2. **Alternative Python backend (`src/queidiomaes/`):** original implementation with **FastAPI + `langdetect` (55 profiles) + Argos Translate**, enabling language detection and translation using **local models** on your own machine or server.

---

## 🏗️ Dos Arquitecturas del Proyecto / Two Project Architectures

> 🌐 **Web en producción / Live production app:** **https://queidiomaes.pages.dev**  
> Consulta el análisis técnico detallado en [`docs/CLOUDFLARE_WORKERS_ARCHITECTURE.md`](docs/CLOUDFLARE_WORKERS_ARCHITECTURE.md).

| Aspecto / Aspect | Versión web en producción (Cloudflare Pages) | Backend Python alternativo (`src/queidiomaes/`) |
| :--- | :--- | :--- |
| **Runtime** | Cloudflare Pages + Pages Functions (`_worker.js` + `_routes.json`) | Python 3.11/3.12 + FastAPI + Uvicorn |
| **Detección / Detection** | `eld/medium` en Cloudflare Workers (**60 idiomas**, 3 estados) | `langdetect` (**55 perfiles**, 3 estados) |
| **Traducción / Translation** | **Cloudflare Workers AI (`@cf/meta/m2m100-1.2b`)** — 100 idiomas, 9.900 pares directos | **Argos Translate** — modelos neuronales locales (directos + *pivot*) |
| **Dónde se traduce / Where translation runs** | **Servicio externo de IA (Cloudflare Workers AI)** — no es local | **Localmente** en el equipo o servidor donde se instalan los modelos |
| **Almacenamiento por `queidiomaes`** | No almacena textos ni conserva historiales | No almacena textos ni conserva historiales |

---

## ☁️ Versión Web en Producción (Cloudflare Pages) / Production Web Version

### 🇪🇸 Arquitectura y Privacidad (Versión Web)
- **Frontend en Cloudflare Pages:** La interfaz **React 19 + TypeScript + Vite** se sirve desde Cloudflare Pages en **https://queidiomaes.pages.dev**, en el mismo origen que la API.
- **API mediante Pages Functions en modo avanzado (`_worker.js` + `_routes.json`):** `scripts/build-pages-worker.mjs` empaqueta `worker/src/index.ts` en `frontend/dist/_worker.js` sin duplicar código, y `frontend/dist/_routes.json` enruta las 5 rutas de API (`/health`, `/languages/*`, `/detect`, `/translate`) al Worker.
- **Configuración declarativa:** [`wrangler.jsonc`](wrangler.jsonc) define `pages_build_output_dir: "./frontend/dist"`, el binding `AI`, las variables de entorno y `"SKIP_DEPENDENCY_INSTALL": "true"`. El respaldo para Workers independientes se conserva en [`wrangler.worker.jsonc`](wrangler.worker.jsonc).
- **Detección de idiomas en Cloudflare Workers (`eld/medium`):** 60 idiomas detectables ejecutados directamente en el Worker (`< 1 ms` CPU), nombres bilingües ES/EN vía `Intl.DisplayNames` y sistema de **3 estados** (`confirmed`, `uncertain`, `undetermined`).
- **Traducción mediante Cloudflare Workers AI (`@cf/meta/m2m100-1.2b`):** 100 idiomas oficiales de Meta M2M-100 (licencia MIT), **9.900 pares directos muchos-a-muchos**, con segmentación frase a frase para preservar saltos de línea y evitar omisiones. La traducción **requiere conexión a Cloudflare Workers AI** y está sujeta al **cupo gratuito diario** del Plan Free (10.000 Neurons/día, reinicio a las `00:00 UTC`; si se agota, devuelve HTTP 429).
- **Privacidad y separación de responsabilidades:**
  - **Garantías de la aplicación `queidiomaes`:** nuestra aplicación **no almacena los textos**, **no conserva historiales**, no utiliza bases de datos/KV/R2 para el contenido del usuario y no registra textos ni traducciones en logs ni en la consola del navegador.
  - **Tratamiento de datos por el proveedor externo (Cloudflare):** en la versión web **la traducción no es local**; el texto se envía a **Cloudflare Workers AI** para realizar la traducción (y la detección se procesa en la red de Cloudflare Workers). Según la [documentación oficial de uso de datos de Cloudflare Workers AI](https://developers.cloudflare.com/workers-ai/platform/data-usage/), para inferencias estándar sin servicios de almacenamiento ni registro en AI Gateway, Cloudflare documenta *Zero Data Retention* (no retiene entradas ni salidas una vez procesada la solicitud) y declara que no utiliza el contenido de clientes para entrenar modelos de IA. Estas garantías corresponden a las políticas vigentes del proveedor externo Cloudflare y están sujetas a sus términos oficiales. Si necesitas traducción con modelos locales sin enviar texto a un servicio externo de IA, utiliza el backend Python alternativo (`src/queidiomaes/`).

```bash
# Desarrollo y pruebas del Worker y del frontend
npm install
npm --prefix frontend install
npm run build:pages
npm run typecheck
npm run test

# Ejecutar en local en http://127.0.0.1:8787
npm run dev:local          # SPA + detección en workerd local (sin conexión a Workers AI)
# o con sesión de Cloudflare para probar traducciones contra Workers AI:
npx wrangler login
npm run dev

# Desplegar a Cloudflare Pages (https://queidiomaes.pages.dev)
npm run deploy:pages

# (Opcional) Desplegar el Worker de respaldo (*.workers.dev)
npm run deploy:worker
```

**Despliegue automático desde GitHub (Cloudflare Pages → Settings → Builds & deployments):**
- **Root directory:** `/`
- **Build command:** `npm ci && npm run build:cf`
- **Build output directory:** `frontend/dist` (declarado en `wrangler.jsonc` junto con el binding `AI` y `"SKIP_DEPENDENCY_INSTALL": "true"`, que evita que Cloudflare intente instalar el backend Python de `pyproject.toml`)

### 🇬🇧 Production Web Architecture & Privacy (Cloudflare Pages)
- **Frontend on Cloudflare Pages:** The **React 19 + TypeScript + Vite** SPA is served from Cloudflare Pages at **https://queidiomaes.pages.dev** on the same origin as the API.
- **API via Pages Functions Advanced Mode (`_worker.js` + `_routes.json`):** `scripts/build-pages-worker.mjs` bundles `worker/src/index.ts` into `frontend/dist/_worker.js` with zero code duplication, while `_routes.json` routes only the 5 API endpoints (`/health`, `/languages/*`, `/detect`, `/translate`) to Pages Functions.
- **GitHub auto-deploy configuration:** Root directory `/`, build command `npm ci && npm run build:cf`, output directory `frontend/dist` (`wrangler.jsonc` sets `"SKIP_DEPENDENCY_INSTALL": "true"` so Cloudflare skips `pyproject.toml` Python installation while preserving the Python backend untouched).
- **Language detection in Cloudflare Workers (`eld/medium`):** 60 detectable languages inside the Worker isolate (`< 1 ms` CPU), native `Intl.DisplayNames` ES/EN names, and the **3-state reliability contract** (`confirmed`, `uncertain`, `undetermined`).
- **Translation via Cloudflare Workers AI (`@cf/meta/m2m100-1.2b`):** 100 official M2M-100 languages (MIT weights), **9,900 direct many-to-many pairs**, with sentence-level segmentation to preserve formatting and avoid omissions. Translation **requires connectivity to Cloudflare Workers AI** and is subject to the Free Plan's **10,000 Neurons/day quota** (resets daily at `00:00 UTC`; returns HTTP 429 when exhausted).
- **Privacy and separation of responsibilities:**
  - **Application-level guarantees (`queidiomaes`):** the application **does not store user texts**, **does not keep translation history**, uses no database/KV/R2 persistence for user content, and never logs texts or translations to server logs or the browser console.
  - **External provider data handling (Cloudflare):** in the production web version, **translation is not local**; text is sent to **Cloudflare Workers AI** for translation (and detection runs on Cloudflare Workers). According to the official [Cloudflare Workers AI Data Usage documentation](https://developers.cloudflare.com/workers-ai/platform/data-usage/), for standard inferences without stateful storage services or AI Gateway logging, Cloudflare documents a *Zero Data Retention* policy (inputs and outputs are not retained after processing the request) and states that customer content is not used to train AI models. Those commitments belong to the external provider (Cloudflare) and remain subject to Cloudflare's official terms. If you require local translation models without sending text to an external AI service, use the alternative Python backend (`src/queidiomaes/`).

---

## 🏠 Backend Python Alternativo con Modelos Locales (`src/queidiomaes/`) / Alternative Local Python Backend

> **🇪🇸:** El backend original en Python (`src/queidiomaes/`) con **FastAPI**, **`langdetect`** (55 perfiles) y **Argos Translate** se conserva íntegro como implementación alternativa para quienes deseen ejecutar la detección y la traducción mediante **modelos locales** en su propio equipo o servidor, sin enviar textos a servicios externos de IA.  
> **🇬🇧:** The original Python backend (`src/queidiomaes/`) built with **FastAPI**, **`langdetect`** (55 profiles), and **Argos Translate** is preserved intact as an alternative implementation for users who want to run language detection and translation using **local models** on their own machine or server, without sending text to external AI services.

---

## 🧭 Índice de Navegación / Navigation Index

| 🇪🇸 Documentación en Español | 🇬🇧 English Documentation |
| :--- | :--- |
| [1. Presentación y Descripción Breve](#1-presentación-y-descripción-breve) | [1. Overview & Short Description](#1-overview--short-description) |
| [2. Objetivo de la Aplicación](#2-objetivo-de-la-aplicación) | [2. Application Goal](#2-application-goal) |
| [3. Funcionalidades Principales](#3-funcionalidades-principales) | [3. Key Features](#3-key-features) |
| [4. Tecnologías Utilizadas](#4-tecnologías-utilizadas) | [4. Technologies Used](#4-technologies-used) |
| [5. Arquitectura del Proyecto y Comparativa de Motores](#5-arquitectura-del-proyecto-y-comparativa-de-motores) | [5. Project Architecture & Engine Comparison](#5-project-architecture--engine-comparison) |
| [6. Requisitos Previos y Presupuesto de Almacenamiento](#6-requisitos-previos-y-presupuesto-de-almacenamiento) | [6. Prerequisites & Storage Budget](#6-prerequisites--storage-budget) |
| [7. Instalación](#7-instalación) | [7. Installation](#7-installation) |
| [8. Configuración](#8-configuración) | [8. Configuration](#8-configuration) |
| [9. Ejecución del Backend](#9-ejecución-del-backend) | [9. Running the Backend](#9-running-the-backend) |
| [10. Uso de la API REST](#10-uso-de-la-api-rest) | [10. Using the REST API](#10-using-the-rest-api) |
| [11. Ejemplos Reales de Solicitudes y Respuestas](#11-ejemplos-reales-de-solicitudes-y-respuestas) | [11. Real Request & Response Examples](#11-real-request--response-examples) |
| [12. Documentación Interactiva (Swagger / ReDoc)](#12-documentación-interactiva-swagger--redoc) | [12. Interactive API Docs (Swagger / ReDoc)](#12-interactive-api-docs-swagger--redoc) |
| [13. Idiomas Detectables (55 Perfiles con Nombres Bilingües)](#13-idiomas-detectables-55-perfiles-con-nombres-bilingües) | [13. Detectable Languages (55 Profiles with Bilingual Names)](#13-detectable-languages-55-profiles-with-bilingual-names) |
| [14. Idiomas Traducibles: Rutas Directas e Indirectas (Pivot)](#14-idiomas-traducibles-rutas-directas-e-indirectas-pivot) | [14. Translatable Languages: Direct & Indirect (Pivot) Routes](#14-translatable-languages-direct--indirect-pivot-routes) |
| [15. Gestión del Catálogo e Instalación de Modelos](#15-gestión-del-catálogo-e-instalación-de-modelos) | [15. Catalog Management & Installing Models](#15-catalog-management--installing-models) |
| [16. Pruebas Automatizadas y Calidad (116 Tests)](#16-pruebas-automatizadas-y-calidad-116-tests) | [16. Automated Testing & Quality Checks (116 Tests)](#16-automated-testing--quality-checks-116-tests) |
| [17. Seguridad y Privacidad](#17-seguridad-y-privacidad) | [17. Security & Privacy](#17-security--privacy) |
| [18. Estructura del Proyecto](#18-estructura-del-proyecto) | [18. Project Structure](#18-project-structure) |
| [19. Limitaciones Reales y Posibles Ampliaciones Futuras](#19-limitaciones-reales-y-posibles-ampliaciones-futuras) | [19. Known Limitations & Future Enhancements](#19-known-limitations--future-enhancements) |
| [20. Licencia](#20-licencia) | [20. License](#20-license) |
| [21. Agradecimientos](#21-agradecimientos) | [21. Acknowledgments](#21-acknowledgments) |

---

# 🇪🇸 Documentación en Español — Backend Python Alternativo y Referencia General

> **Nota de arquitectura:** La versión web pública en **https://queidiomaes.pages.dev** se ejecuta sobre **Cloudflare Pages + Cloudflare Workers (`eld/medium`) + Cloudflare Workers AI (`@cf/meta/m2m100-1.2b`)** (ver sección superior). Las secciones 1–19 a continuación documentan en detalle la implementación alternativa del **backend en Python (`src/queidiomaes/`)** con modelos locales.

## 1. Presentación y Descripción Breve

El **backend Python alternativo de queidiomaes** es un servicio desarrollado con **FastAPI** diseñado para ejecutar la detección y la traducción en tu propio equipo o servidor mediante modelos locales:

1. **Identificar automáticamente en qué idioma está escrito un texto**, devolviendo su código ISO, su **nombre completo en español e inglés** (`"Español"` / `"Spanish"`), probabilidades de confianza, candidatos alternativos y advertencias de fiabilidad ante textos muy cortos o ambiguos.
2. **Traducir textos con modelos locales abiertos** utilizando **Argos Translate** (basado en OpenNMT / CTranslate2 y corpus OPUS-MT), combinando **modelos directos (1 paso)** y **rutas intermedias o *pivot* (2 pasos a través de un idioma puente como el inglés)** para ejecutar la traducción directamente en el servidor local.

---

## 2. Objetivo de la Aplicación

El objetivo de **queidiomaes** es proporcionar una base backend robusta, modular, mantenible y bien documentada que funcione de manera autónoma mediante su API REST y que entregue toda la información necesaria (nombres completos de idiomas, disponibilidad real, rutas directas e indirectas y advertencias de calidad) para alimentar directamente un frontend web o móvil independiente sin que la interfaz tenga que mantener listas manuales de códigos ISO.

---

## 3. Funcionalidades Principales

- **Detección Dinámica de 55 Perfiles:** Descubre dinámicamente todos los perfiles instalados en `langdetect` (55 idiomas) sin listas reducidas artificiales.
- **Nombres Completos en Español e Inglés:** Resuelve dinámicamente cada código lingüístico mediante el estándar ISO 639/3166 (`pycountry` y sus catálogos `gettext` en español) entregando `code`, `name` (en español, p. ej. `"Español"`, `"Alemán"`, `"Chino (Simplificado)"`) y `name_en` (en inglés, p. ej. `"Spanish"`, `"German"`, `"Chinese (Simplified)"`), con fallback seguro al código si se añade un perfil desconocido.
- **Detección Determinista en Tres Estados de Fiabilidad (`confirmed`, `uncertain`, `undetermined`):** Combina consenso multi-semilla determinista (`DetectorFactory.seed`), longitud alfabética, número de palabras (adaptado a alfabetos con y sin espacios) y confianza calibrada:
  - **`confirmed`**: texto suficiente y alta estabilidad estadística.
  - **`uncertain`**: detección probable pero breve o con ambigüedad (confianza calibrada, nunca se presenta como 100 % confirmado).
  - **`undetermined`**: texto demasiado corto o ambiguo (p. ej., una sola palabra aislada); devuelve campos de idioma en `null` e invita a seleccionar manualmente el idioma de origen para evitar falsos positivos.
- **Traducción Directa + Traducción mediante Idioma Intermedio (Pivot):**
  - **Priorización de rutas directas (1 paso):** Si existe un modelo directo instalado (p. ej., `es -> en`, `en -> es`, `es -> pt` o `pt -> es`), se utiliza siempre de forma prioritaria.
  - **Rutas indirectas verificadas (2 pasos):** Cuando no existe un modelo directo entre dos idiomas (p. ej., `es -> fr`, `de -> es`, `ru -> es` o `zh-cn -> es`), el planificador BFS sin ciclos utiliza automáticamente un idioma intermedio instalado (como el inglés `en`: `es -> en -> fr`), verificando que todos los segmentos estén instalados.
  - **Transparencia total de ruta:** Cada respuesta indica `is_direct_translation`, `is_pivot_translation`, `route_type` (`"direct"`, `"pivot"` o `"identity"`), `intermediate_languages`, `route_codes` y `steps_count`, adjuntando una advertencia informativa (`PIVOT_TRANSLATION_USED`) cuando se emplea una ruta intermedia.
- **Cobertura Multilingüe Ampliada con Presupuesto de Almacenamiento:** Con **24 modelos directos instalados** (~2,65 GB en disco, dentro del presupuesto configurable de 5,00 GB), el entorno ofrece **12 idiomas traducibles**, **24 pares directos** y **108 pares indirectos** (**132 combinaciones totales de traducción**).
- **Auditoría Dinámica del Catálogo y CLI (`queidiomaes-models`):** Permite auditar los 100 paquetes oficiales (`catalog-report`), instalar lotes recomendados bajo presupuesto de disco (`install-recommended --budget-gb 5.0`), o instalar/desinstalar pares individuales con validación de integridad ZIP y protección contra *Zip Slip*.

---

## 4. Tecnologías Utilizadas

| Componente | Tecnología | Propósito |
| :--- | :--- | :--- |
| **Lenguaje** | Python 3.11 / 3.12+ | Lenguaje principal con tipado estático estricto (`mypy --strict`). |
| **Framework API** | FastAPI + Starlette | Construcción de la API REST, inyección de dependencias y documentación OpenAPI 3.1. |
| **Servidor ASGI** | Uvicorn | Ejecución de alto rendimiento de la aplicación ASGI. |
| **Validación y Configuración** | Pydantic v2 + `pydantic-settings` | Esquemas de entrada/salida inmutables y configuración por variables de entorno. |
| **Detección Lingüística** | `langdetect` | Detección probabilística basada en n-gramas sobre 55 perfiles lingüísticos. |
| **Estándares ISO Bilingües** | `pycountry` (`iso639-3` / `iso3166-1`) | Resolución dinámica de códigos lingüísticos y regionales a nombres completos en español e inglés. |
| **Traducción Neuronal Local** | `argostranslate` (CTranslate2 / OpenNMT / Stanza) | Motor de traducción neuronal gratuito, abierto y ejecutado 100 % en local. |
| **Pruebas Automatizadas** | `pytest` + `pytest-cov` + `httpx` | Suite de 116 pruebas automatizadas (100 ejecutadas en CI sin modelos + 16 de integración con modelos reales de Argos Translate). |
| **Calidad y Seguridad** | `ruff` + `mypy` + `pip-audit` | Linting (incluyendo reglas Bandit `S`), formato, verificación de tipos y auditoría de CVEs. |

---

## 5. Arquitectura del Proyecto y Comparativa de Motores

### 5.1. Arquitectura Modular por Capas
- **`core/`**: Configuración (`Settings`), excepciones de dominio (`QueIdiomaEsError`), logging privado y middleware ASGI (`SecurityAndLimitMiddleware`).
- **`schemas/`**: Contratos Pydantic independientes para solicitudes y respuestas con metadatos bilingües y de enrutamiento.
- **`utils/`**: Resolución bilingüe de nombres de idiomas (`language_names.py`) y validadores (`validators.py`).
- **`services/`**:
  - `LanguageDetectionService`: Detección determinista con `langdetect` y nombres bilingües.
  - `ModelCatalogService`: Auditoría dinámica del catálogo oficial de Argos Translate y planificación inteligente bajo presupuesto de disco.
  - `TranslationEngine` (interfaz abstracta con planificador BFS `find_best_route`) y `ArgosTranslationEngine` (adaptador local para Argos Translate).
  - `TranslationService`: Coordina validación, autodetección opcional del idioma de origen y ejecución de rutas directas o intermedias.
- **`api/`** y **`cli/`**: Endpoints REST FastAPI y herramienta CLI `queidiomaes-models`.

### 5.2. Evaluación Técnica de Motores NMT Locales Alternativos
Durante la Fase 3 se evaluaron motores multilingües alternativos ejecutables localmente frente a **Argos Translate**:

| Motor / Modelo | Idiomas | Licencia de los Pesos | Tamaño en Disco | Requisitos CPU / RAM | Decisión Arquitectónica |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Argos Translate (OPUS-MT / CTranslate2)** | **50 idiomas** (100 modelos directos; **2.450 pares** con pivot `en`) | **CC-BY 4.0 / Open Corpora** (Apto para uso comercial y académico) | **62–272 MB por par** (Modular bajo demanda; 24 modelos = ~2,65 GB) | **300–600 MB RAM**, inferencia rápida en **CPU** (CTranslate2) | **Motor Principal Seleccionado** |
| **NLLB-200 (Meta AI 600M / 1.3B / 3.3B)** | 200 idiomas | **CC-BY-NC 4.0 (Solo Uso NO Comercial)** | 2,5 GB a 13+ GB monolítico | 4–16 GB RAM; lento en CPU sin GPU dedicada | **Descartado** por licencia restrictiva **CC-BY-NC 4.0** de sus pesos |
| **MADLAD-400 (Google 3B / 7B / 10B)** | 419 idiomas | **Apache 2.0** | 3,5 GB (INT8) a 11,8+ GB monolítico | 6–16 GB RAM/VRAM; latencia elevada en CPU portátil | **Descartado** por coste desproporcionado de RAM/CPU en ordenadores personales |
| **M2M-100 (Meta AI 418M / 1.2B)** | 100 idiomas | **MIT** | 1,9 GB a 5,0 GB monolítico | 3–8 GB RAM; calidad inferior por MB frente a OPUS-MT | Mantenido como futura opción enchufable vía `TranslationEngine` |
| **IndicTrans2 (AI4Bharat)** | 22 idiomas índicos + `en` | **MIT** | ~4,5 GB | 4–8 GB RAM | **Descartado** como motor general por estar restringido a lenguas índicas |

Para el análisis completo, consulta la [Guía de Arquitectura y Documentación Técnica](docs/ARCHITECTURE_AND_TECHNICAL_GUIDE.md).

---

## 6. Requisitos Previos y Presupuesto de Almacenamiento

- **Python**: Versión `3.11` o `3.12` (recomendado `3.12` por disponibilidad de ruedas binarias precompiladas para `ctranslate2`, `sentencepiece` y `onnxruntime`).
- **Gestor de paquetes**: `uv` (recomendado) o `pip` con `venv`.
- **Almacenamiento y Presupuesto Configurable (`MODEL_STORAGE_BUDGET_GB`)**:
  - Entorno virtual base: ~500 MB.
  - Catálogo completo de Argos Translate (100 paquetes): **8,37 GB** de descarga (**~9,22 GB** descomprimido).
  - Presupuesto configurado por defecto para instalación recomendada: **5,00 GB** (`MODEL_STORAGE_BUDGET_GB=5.0`).
  - Instalación multilingüe actual en el entorno (**24 paquetes directos**): **2.649,92 MB (~2,59 GB)** en disco (51,8 % del presupuesto de 5 GB).

---

## 7. Instalación

### Opción A: Usando `uv` (Recomendado)

```bash
cd queidiomaes
uv venv --python 3.12 .venv
source .venv/bin/activate
uv pip install -e ".[dev]"
```

### Opción B: Usando `python -m venv` y `pip`

```bash
cd queidiomaes
python3.12 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -e ".[dev]"
```

---

## 8. Configuración

El proyecto funciona directamente con valores por defecto seguros. Para personalizarlos, copia `.env.example` a `.env`:

```bash
cp .env.example .env
```

Variables principales en `.env`:

```ini
APP_NAME=queidiomaes
APP_ENV=development
APP_DEBUG=false
HOST=127.0.0.1
PORT=8000
LOG_LEVEL=INFO

# Límites de seguridad
MAX_TEXT_LENGTH=10000
MIN_TEXT_LENGTH=1
MAX_REQUEST_BODY_BYTES=65536

# Orígenes CORS permitidos para el futuro Frontend
CORS_ALLOWED_ORIGINS=["http://localhost:3000","http://localhost:5173","http://127.0.0.1:3000","http://127.0.0.1:5173"]

# Parámetros de detección, rutas intermedias (pivot) y presupuesto de disco
LANGDETECT_SEED=0
SHORT_TEXT_WARNING_THRESHOLD=20
LOW_CONFIDENCE_THRESHOLD=0.75
AMBIGUITY_GAP_THRESHOLD=0.15
ALLOW_PIVOT_TRANSLATION=true
MAX_TRANSLATION_HOPS=2
MODEL_STORAGE_BUDGET_GB=5.0
```

---

## 9. Ejecución del Backend

```bash
# Modo desarrollo con recarga automática
.venv/bin/uvicorn queidiomaes.main:app --app-dir src --host 127.0.0.1 --port 8000 --reload

# Modo estable
.venv/bin/uvicorn queidiomaes.main:app --app-dir src --host 127.0.0.1 --port 8000
```

---

## 10. Uso de la API REST

| Método | Ruta | Descripción |
| :--- | :--- | :--- |
| `GET` | `/health` | Estado del backend diferenciando disponibilidad de detección (55 perfiles) y traducción (modelos instalados y pares totales). |
| `GET` | `/languages/detection` | Lista dinámica de los 55 idiomas detectables con código ISO, nombre completo en español (`name`) y en inglés (`name_en`). |
| `GET` | `/languages/translation` | Inventario dinámico de idiomas traducibles, pares directos (`direct_pairs`), pares indirectos (`pivot_pairs`) y rutas (`route_codes`). |
| `POST` | `/detect` | Detecta el idioma predominante devolviendo código, nombres completos en español e inglés, confianza, candidatos y advertencias. |
| `POST` | `/translate` | Traduce un texto por ruta directa o intermedia (pivot), autodetectando el idioma de origen si se omite y detallando la ruta seguida. |

---

## 11. Ejemplos Reales de Solicitudes y Respuestas

### 11.1. Estado del sistema con 24 modelos instalados (`GET /health`)

```bash
curl -s http://127.0.0.1:8000/health | python3 -m json.tool
```

```json
{
  "status": "healthy",
  "app_name": "queidiomaes",
  "version": "1.0.0",
  "environment": "development",
  "detection_available": true,
  "translation_available": true,
  "components": {
    "detection": {
      "status": "operational",
      "available": true,
      "engine": "langdetect",
      "supported_languages_count": 55,
      "deterministic_seed": 0,
      "message": "Language detection is operational with 55 language profiles."
    },
    "translation": {
      "status": "operational",
      "available": true,
      "engine_loaded": true,
      "engine": "argostranslate",
      "installed_models_count": 24,
      "available_pairs_count": 132,
      "message": "Translation engine is operational with 24 installed model(s) (24 direct pair(s), 108 pivot pair(s), 132 total available pair(s))."
    }
  }
}
```

### 11.2. Detectar el idioma con nombres completos bilingües (`POST /detect`)

```bash
curl -s -X POST http://127.0.0.1:8000/detect \
  -H "Content-Type: application/json" \
  -d '{"text": "La arquitectura modular facilita el mantenimiento y las pruebas automatizadas del sistema."}' \
  | python3 -m json.tool
```

```json
{
  "detected_language": {
    "code": "es",
    "name": "Español",
    "name_en": "Spanish"
  },
  "language_code": "es",
  "language_name": "Español",
  "language_name_en": "Spanish",
  "confidence": 0.9999,
  "is_reliable": true,
  "candidates": [
    {
      "code": "es",
      "name": "Español",
      "name_en": "Spanish",
      "confidence": 0.9999
    }
  ],
  "warnings": [],
  "warning": null
}
```

### 11.3. Traducción Directa (1 paso: Español → Portugués con modelo directo `es -> pt`)

```bash
curl -s -X POST http://127.0.0.1:8000/translate \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Buenos días, la traducción entre español y portugués utiliza un modelo directo.",
    "target_language": "pt"
  }' | python3 -m json.tool
```

```json
{
  "original_text": "Buenos días, la traducción entre español y portugués utiliza un modelo directo.",
  "translated_text": "Bom dia, a tradução entre espanhol e português utiliza um modelo direto.",
  "source_language": {
    "code": "es",
    "name": "Español",
    "name_en": "Spanish"
  },
  "source_language_code": "es",
  "source_language_name": "Español",
  "source_language_name_en": "Spanish",
  "target_language": {
    "code": "pt",
    "name": "Portugués",
    "name_en": "Portuguese"
  },
  "target_language_code": "pt",
  "target_language_name": "Portugués",
  "target_language_name_en": "Portuguese",
  "source_detected_automatically": true,
  "detection_confidence": 1.0,
  "is_direct_translation": true,
  "is_pivot_translation": false,
  "is_identity_translation": false,
  "route_type": "direct",
  "intermediate_languages": [],
  "route_codes": ["es", "pt"],
  "steps_count": 1,
  "engine": "argostranslate",
  "warnings": [],
  "info": "Translated directly from Español (es, auto-detected) to Portugués (pt)."
}
```

### 11.4. Traducción Indirecta mediante Idioma Intermedio (2 pasos: Español → Inglés → Francés)

```bash
curl -s -X POST http://127.0.0.1:8000/translate \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Buenos días, este texto se traduce del español al francés utilizando el inglés como idioma intermedio.",
    "target_language": "fr"
  }' | python3 -m json.tool
```

```json
{
  "original_text": "Buenos días, este texto se traduce del español al francés utilizando el inglés como idioma intermedio.",
  "translated_text": "Bonjour, ce texte est traduit de l'espagnol en français en utilisant l'anglais comme langue intermédiaire.",
  "source_language": {
    "code": "es",
    "name": "Español",
    "name_en": "Spanish"
  },
  "source_language_code": "es",
  "source_language_name": "Español",
  "source_language_name_en": "Spanish",
  "target_language": {
    "code": "fr",
    "name": "Francés",
    "name_en": "French"
  },
  "target_language_code": "fr",
  "target_language_name": "Francés",
  "target_language_name_en": "French",
  "source_detected_automatically": true,
  "detection_confidence": 1.0,
  "is_direct_translation": false,
  "is_pivot_translation": true,
  "is_identity_translation": false,
  "route_type": "pivot",
  "intermediate_languages": [
    {
      "code": "en",
      "name": "Inglés",
      "name_en": "English"
    }
  ],
  "route_codes": ["es", "en", "fr"],
  "steps_count": 2,
  "engine": "argostranslate",
  "warnings": [
    {
      "code": "PIVOT_TRANSLATION_USED",
      "message": "Indirect translation performed in 2 steps via intermediate language(s): Inglés / English (en). Minor stylistic or nuance loss may occur compared to a direct model."
    }
  ],
  "info": "Translated via intermediate pivot route (es -> en -> fr) from Español (es, auto-detected) to Francés (fr)."
}
```

---

## 12. Documentación Interactiva (Swagger / ReDoc)

- **Swagger UI:** `http://127.0.0.1:8000/docs`
- **ReDoc:** `http://127.0.0.1:8000/redoc`
- **OpenAPI 3.1 JSON:** `http://127.0.0.1:8000/openapi.json`

---

## 13. Idiomas Detectables (55 Perfiles con Nombres Bilingües)

`GET /languages/detection` descubre dinámicamente los **55 perfiles** de `langdetect` y devuelve su código junto con su nombre completo en español (`name`) e inglés (`name_en`):

| Código | Nombre (`name`) | English (`name_en`) | Código | Nombre (`name`) | English (`name_en`) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `af` | Afrikáans | Afrikaans | `lt` | Lituano | Lithuanian |
| `ar` | Árabe | Arabic | `lv` | Letón | Latvian |
| `bg` | Búlgaro | Bulgarian | `mk` | Macedonio | Macedonian |
| `bn` | Bengalí | Bengali | `ml` | Malabar | Malayalam |
| `ca` | Catalán | Catalan | `mr` | Maratí | Marathi |
| `cs` | Checo | Czech | `ne` | Nepalí | Nepali |
| `cy` | Galés | Welsh | `nl` | Neerlandés | Dutch |
| `da` | Danés | Danish | `no` | Noruego | Norwegian |
| `de` | Alemán | German | `pa` | Panyabí | Panjabi |
| `el` | Griego | Greek | `pl` | Polaco | Polish |
| `en` | Inglés | English | `pt` | Portugués | Portuguese |
| `es` | Español | Spanish | `ro` | Rumano | Romanian |
| `et` | Estonio | Estonian | `ru` | Ruso | Russian |
| `fa` | Persa | Persian | `sk` | Eslovaco | Slovak |
| `fi` | Finés | Finnish | `sl` | Esloveno | Slovenian |
| `fr` | Francés | French | `so` | Somalí | Somali |
| `gu` | Guyaratí | Gujarati | `sq` | Albanés | Albanian |
| `he` | Hebreo | Hebrew | `sv` | Sueco | Swedish |
| `hi` | Hindi | Hindi | `sw` | Suajili | Swahili |
| `hr` | Croata | Croatian | `ta` | Tamil | Tamil |
| `hu` | Húngaro | Hungarian | `te` | Telugú | Telugu |
| `id` | Indonesio | Indonesian | `th` | Tailandés | Thai |
| `it` | Italiano | Italian | `tl` | Tagalo | Tagalog |
| `ja` | Japonés | Japanese | `tr` | Turco | Turkish |
| `kn` | Canarés | Kannada | `uk` | Ucraniano | Ukrainian |
| `ko` | Coreano | Korean | `ur` | Urdú | Urdu |
| `zh-cn` | Chino (Simplificado) | Chinese (Simplified) | `vi` | Vietnamita | Vietnamese |
| `zh-tw` | Chino (Tradicional) | Chinese (Traditional) | | | |

---

## 14. Idiomas Traducibles: Rutas Directas e Indirectas (Pivot)

El backend diferencia dinámicamente cuatro niveles de cobertura:

1. **Idiomas detectables por `langdetect`:** 55 perfiles de serie.
2. **Catálogo oficial de Argos Translate:** **100 paquetes directos** entre **50 idiomas** (49 pares `X -> en`, 49 pares `en -> X`, más 2 pares directos hispano-lusos `es -> pt` y `pt -> es`).
3. **Modelos instalados actualmente en el entorno de desarrollo (24 paquetes directos, ~2,59 GB en disco):**
   - **12 idiomas activos:** Árabe (`ar`), Catalán (`ca`), Alemán (`de`), Inglés (`en`), Español (`es`), Francés (`fr`), Italiano (`it`), Japonés (`ja`), Neerlandés (`nl`), Portugués (`pt`), Ruso (`ru`) y Chino (`zh`).
   - **24 pares directos (1 paso):** `ar<->en`, `ca<->en`, `de<->en`, `es<->en`, `fr<->en`, `it<->en`, `ja<->en`, `nl<->en`, `pt<->en`, `ru<->en`, `zh<->en` y **`es<->pt`**.
   - **108 pares indirectos mediante idioma intermedio (2 pasos vía `en`):** Cualquier combinación entre los 12 idiomas instalados que no tenga modelo directo (p. ej. `es -> en -> fr`, `fr -> en -> de`, `de -> en -> es`, `ru -> en -> es`, `zh -> en -> es`, `ja -> en -> es`, `ar -> en -> es`, `ca -> en -> it`), sumando **132 pares de traducción reales verificados**.

---

## 15. Gestión del Catálogo e Instalación de Modelos

```bash
# 1. Auditar el catálogo oficial completo (100 paquetes), uso de disco y presupuesto
.venv/bin/queidiomaes-models catalog-report --probe-sizes

# 2. Listar los modelos instalados localmente con nombres en español e inglés (100% offline)
.venv/bin/queidiomaes-models list-installed

# 3. Simular o ejecutar una instalación inteligente multilingüe dentro de un presupuesto de almacenamiento (GB)
.venv/bin/queidiomaes-models install-recommended --languages es,fr,de,it,pt,ca,nl,zh,ja,ar,ru --budget-gb 5.0 --dry-run
.venv/bin/queidiomaes-models install-recommended --languages es,fr,de,it,pt,ca,nl,zh,ja,ar,ru --budget-gb 5.0

# 4. Consultar paquetes disponibles en el índice remoto (filtrando por origen o destino)
.venv/bin/queidiomaes-models list-available --from es

# 5. Instalar o desinstalar un par específico bajo demanda
.venv/bin/queidiomaes-models install --from pl --to en
.venv/bin/queidiomaes-models uninstall --from pl --to en

# 6. Instalar un archivo .argosmodel local (con validación ZIP y protección Zip Slip)
.venv/bin/queidiomaes-models install-file /ruta/al/paquete.argosmodel
```

---

## 16. Pruebas Automatizadas y Calidad (116 Tests)

La suite del backend Python cuenta con **116 pruebas automatizadas**, divididas en:
- **Categoría A — Pruebas Unitarias, de API, Catálogo, Presupuesto, Rutas y Seguridad (100 pruebas):** Se ejecutan en GitHub Actions (CI) sin descargar modelos externos de Argos Translate.
- **Categoría B — Pruebas de Integración Reales con Argos Translate (`@pytest.mark.integration`, 16 pruebas):** Requieren modelos reales de Argos Translate descargados localmente y verifican traducciones neuronales directas (`es->en`, `en->es`, `es->pt`, `pt->es`) e indirectas (`es->en->fr`, `fr->en->es`, `es->en->de`, `de->en->es`, `it->en->fr`, `ru->en->es`, `zh-cn->en->es`) tanto en el motor como a través de la API REST.

```bash
# Ejecutar las 116 pruebas (unitarias + integración con modelos reales de Argos) con cobertura
.venv/bin/pytest -v --cov=queidiomaes --cov-report=term-missing

# Ejecutar solo las 100 pruebas ejecutadas en CI (Categoría A, sin modelos Argos)
.venv/bin/pytest -v -m "not integration"

# Ejecutar solo las 16 pruebas de integración neuronal real (Categoría B)
.venv/bin/pytest -v -m integration

# Análisis estático Ruff, formato, tipado estricto Mypy y auditoría pip-audit
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
.venv/bin/mypy src tests
uvx pip-audit --path .venv/lib/python3.12/site-packages
```

---

## 17. Seguridad y Privacidad

1. **Garantías de la aplicación `queidiomaes` (en ambas arquitecturas):** La aplicación no almacena los textos introducidos, no conserva historiales de traducción y no registra contenidos privados en logs ni en respuestas de error.
2. **Diferencia clave de privacidad entre arquitecturas:**
   - **Versión web en producción (`https://queidiomaes.pages.dev`):** La detección corre en el Worker de Cloudflare (`eld/medium`) y **la traducción no es local**: el texto se envía a **Cloudflare Workers AI (`@cf/meta/m2m100-1.2b`)** para su traducción. El tratamiento de datos por parte del proveedor se rige por las políticas oficiales de Cloudflare ([documentación de uso de datos de Workers AI](https://developers.cloudflare.com/workers-ai/platform/data-usage/), donde Cloudflare documenta *Zero Data Retention* para inferencias estándar sin almacenamiento añadido y ausencia de entrenamiento con contenido de clientes), las cuales son garantías del proveedor externo y no de nuestra aplicación.
   - **Backend Python alternativo (`src/queidiomaes/`):** Cuando ejecutas este backend con modelos locales de Argos Translate, tanto la detección como la traducción se procesan localmente en tu equipo o servidor sin enviar texto a servicios externos de IA.
3. **Límite de Payload (`SecurityAndLimitMiddleware` y guardas del Worker):** Rechaza peticiones que superen `MAX_REQUEST_BODY_BYTES` (64 KB) devolviendo `413 Payload Too Large`.
4. **Validación ZIP y Protección Zip Slip (CLI Python):** Tanto `install` como `install-recommended` e `install-file` verifican la integridad del archivo `.argosmodel` y bloquean entradas con rutas absolutas o `..`.
5. **Cabeceras HTTP Defensivas y CORS Restringido:** Incluye `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, `X-Request-ID` y bloqueo de `*` en `production`.
6. **Dependencias Auditadas (`pip-audit` y `npm audit`):** Restricción `stanza>=1.12.2` contra `PYSEC-2026-3075` en Python y auditoría sin vulnerabilidades de producción en Node.

---

## 18. Estructura del Proyecto

```text
queidiomaes/
├── .env.example                           # Plantilla de variables de entorno
├── .gitignore                             # Exclusión de entornos, cachés, .env y modelos pesados
├── pyproject.toml                         # Configuración de paquete, dependencias, pytest, ruff y mypy
├── README.md                              # Documentación principal bilingüe (Español / Inglés)
├── docs/
│   └── ARCHITECTURE_AND_TECHNICAL_GUIDE.md # Guía técnica de arquitectura, rutas y comparativa NMT
├── src/
│   └── queidiomaes/
│       ├── __init__.py
│       ├── py.typed
│       ├── main.py                        # Factoría FastAPI, lifespan y middlewares
│       ├── api/
│       │   ├── dependencies.py            # Inyección de dependencias
│       │   ├── error_handlers.py          # Gestión centralizada y segura de excepciones
│       │   └── routers/                   # Endpoints: health, languages, detection, translation
│       ├── cli/
│       │   └── models.py                  # CLI queidiomaes-models (catálogo, presupuesto e instalación)
│       ├── core/                          # config.py, exceptions.py, logging.py, security.py
│       ├── schemas/                       # common.py, health.py, languages.py, detection.py, translation.py
│       ├── services/
│       │   ├── catalog.py                 # ModelCatalogService (auditoría de catálogo y presupuesto GB)
│       │   ├── detection.py               # LanguageDetectionService (55 perfiles + nombres bilingües)
│       │   └── translation/
│       │       ├── base.py                # TranslationEngine + planificador BFS ResolvedTranslationRoute
│       │       ├── argos_engine.py        # Adaptador local ArgosTranslationEngine (directo y pivot)
│       │       └── service.py             # TranslationService
│       └── utils/
│           ├── language_names.py          # Resolución dinámica ISO 639/3166 en español e inglés
│           └── validators.py              # Validadores de texto y códigos lingüísticos
└── tests/
    ├── conftest.py                        # Fixtures y FakeTranslationEngine con soporte de rutas
    ├── test_api_and_security.py           # Pruebas de endpoints, códigos HTTP, CORS y seguridad
    ├── test_catalog_and_routing.py        # Pruebas de catálogo, presupuesto, rutas pivot y ciclos
    ├── test_cli_models.py                 # Pruebas de la CLI y seguridad ZIP
    ├── test_detection.py                  # Pruebas multilingües de detección (18+ idiomas y alfabetos)
    ├── test_real_argos_integration.py     # 16 pruebas de integración neuronal real (directas y pivot)
    └── test_translation.py                # Pruebas unitarias de TranslationService y adaptador Argos
```

---

## 19. Limitaciones Reales y Posibles Ampliaciones Futuras

- **Pérdida leve de matices en rutas intermedias (pivot):** Una traducción en 2 pasos (`Origen -> Inglés -> Destino`) puede acumular pequeñas variaciones estilísticas o de género gramatical respecto a un modelo directo. Por ello, el backend prioriza siempre los modelos directos cuando existen (p. ej. `es <-> pt`) e informa con total transparencia (`route_type: "pivot"`, `intermediate_languages` y advertencia `PIVOT_TRANSLATION_USED`) cuando utiliza una ruta intermedia.
- **Textos ultracortos en `langdetect`:** En palabras sueltas o frases muy cortas con alta densidad de cognados compartidos, se recomienda especificar `source_language` o atender a las advertencias `SHORT_TEXT` y `LOW_CONFIDENCE`.
- **Ampliación hasta los 2.450 pares del catálogo:** Actualmente hay 24 paquetes instalados (132 pares). Cualquier usuario con ~9,5 GB disponibles puede instalar los 76 paquetes restantes con `queidiomaes-models install-recommended --budget-gb 10.0` para alcanzar las 2.450 combinaciones entre los 50 idiomas de Argos Translate.

---

## 🖥️ Frontend web (React + TypeScript + Vite)

La interfaz web vive en [`frontend/`](frontend/) y consume únicamente los endpoints reales de la API (`/health`, `/languages/detection`, `/languages/translation`, `/detect`, `/translate`):
- **En producción (`https://queidiomaes.pages.dev`):** se sirve desde Cloudflare Pages y se comunica con el mismo origen (Cloudflare Workers con `eld/medium` para detección y Cloudflare Workers AI `@cf/meta/m2m100-1.2b` para traducción; **la traducción en la web no es local**).
- **En desarrollo local:** puede apuntar tanto al Worker local (`VITE_API_BASE_URL=http://127.0.0.1:8787`) como al backend Python local (`VITE_API_BASE_URL=http://127.0.0.1:8000`).

**Funcionalidades:** detección automática con espera (*debounce*) y cancelación de peticiones obsoletas; nombre completo del idioma detectado; selección manual del idioma de origen cuando la detección es incierta; selector de destino alimentado por el catálogo dinámico del backend (traducción directa, ruta indirecta o «Solo detección», este último deshabilitado); traducción con estados de carga y error; ruta indirecta mostrada solo cuando el backend la devuelve (`Español → Inglés → Francés`); copiar original y traducción; intercambiar idiomas; limpiar; frases de ejemplo. La aplicación no almacena los textos, no conserva historiales ni escribe contenido del usuario en la consola.

**Requisitos:** Node.js 20+ y npm.

```bash
# Opción A: Desarrollo contra el backend Python local — http://127.0.0.1:8000
.venv/bin/uvicorn queidiomaes.main:app --app-dir src --host 127.0.0.1 --port 8000

# Opción B: Frontend en modo desarrollo — http://127.0.0.1:5173
cd frontend
cp .env.example .env.local     # opcional: ajusta VITE_API_BASE_URL (8787 Worker / 8000 Python)
npm install
npm run dev

# Pruebas, tipos y compilación de producción
npm test
npm run typecheck
npm run build
```

Variables (`frontend/.env.example`): `VITE_API_BASE_URL` (en producción en Cloudflare Pages usa el mismo origen automáticamente; en local por defecto `http://127.0.0.1:8787` o `http://127.0.0.1:8000` para FastAPI) y `VITE_DETECT_DEBOUNCE_MS` (por defecto `380`).

---

## 20. Licencia

Distribuido bajo la **Licencia MIT** (`Copyright (c) 2026 Gema Espada`). Consulta el texto íntegro en [`LICENSE`](LICENSE) (coherente con `pyproject.toml`).

---

## 21. Agradecimientos

- [**FastAPI**](https://fastapi.tiangolo.com/) y [**Pydantic**](https://docs.pydantic.dev/)
- [**langdetect**](https://pypi.org/project/langdetect/)
- [**Argos Translate**](https://www.argosopentech.com/) y [**OPUS-MT**](https://github.com/Helsinki-NLP/Opus-MT)
- [**pycountry**](https://pypi.org/project/pycountry/)

---
---

# 🇬🇧 English Documentation — Alternative Python Backend & General Reference

> **Architecture note:** The live production web app at **https://queidiomaes.pages.dev** runs on **Cloudflare Pages + Cloudflare Workers (`eld/medium`) + Cloudflare Workers AI (`@cf/meta/m2m100-1.2b`)** (see the top section). Sections 1–19 below document the preserved alternative **Python backend (`src/queidiomaes/`)** using local models.

## 1. Overview & Short Description

The **alternative Python backend of queidiomaes** is a **FastAPI** service built to run language detection and neural translation locally on your own machine or server:

1. **Automatic Language Detection:** Identifies the predominant language of any text across all 55 language profiles supported by `langdetect`, returning its ISO code, **full human-readable names in both Spanish (`name`) and English (`name_en`)**, confidence probabilities, ranked candidate languages, and reliability warnings.
2. **Local Open-Source Neural Translation:** Translates text using local open-source **Argos Translate** neural models (OpenNMT / CTranslate2 / OPUS-MT), combining **direct 1-hop models** and **2-hop intermediate *pivot* routes** directly on the host running the Python backend.

---

## 2. Application Goal

The goal of **queidiomaes** is to provide a rock-solid, modular, maintainable, and thoroughly tested backend API ready to power an independent web or mobile frontend. Every endpoint returns complete human-readable language names in Spanish and English alongside route transparency metadata so the frontend never needs to hardcode ISO code lists.

---

## 3. Key Features

- **Dynamic Discovery of 55 Detection Profiles:** Dynamically loads all 55 built-in `langdetect` profiles without artificial language whitelists.
- **Full Bilingual Language Names (`name` & `name_en`):** Dynamically resolves every ISO 639 / ISO 3166 code via `pycountry` and its bundled Spanish `gettext` catalogs into both Spanish (`"Español"`, `"Alemán"`, `"Chino (Simplificado)"`) and English (`"Spanish"`, `"German"`, `"Chinese (Simplified)"`), with safe fallbacks for custom codes.
- **Deterministic 3-State Detection Reliability (`confirmed`, `uncertain`, `undetermined`):** Combines deterministic multi-seed consensus (`DetectorFactory.seed`), alphabetic character count, word count (script-aware for space-delimited vs. CJK/non-space scripts), and calibrated confidence:
  - **`confirmed`**: sufficient linguistic evidence and high statistical stability.
  - **`uncertain`**: probable language detected, but short or ambiguous (calibrated confidence—never presented as 100% confirmed).
  - **`undetermined`**: text is too short or ambiguous (e.g., an isolated single word); returns `null` language fields and prompts manual source selection to prevent false positives.
- **Direct + Intermediate Pivot Translation Routing:**
  - **Direct Model Prioritization (1 hop):** Always uses a direct installed package (`es -> en`, `en -> es`, `es -> pt`, `pt -> es`) whenever available.
  - **Cycle-Free Intermediate Pivot Routing (2 hops):** When no direct package exists (e.g., `es -> fr`, `de -> es`, `ru -> es`, `zh-cn -> es`), the BFS route planner automatically chains verified installed packages through an intermediate hub language (`es -> en -> fr`).
  - **Full Route Transparency:** Every translation response includes `is_direct_translation`, `is_pivot_translation`, `route_type` (`"direct"`, `"pivot"`, or `"identity"`), `intermediate_languages`, `route_codes`, `steps_count`, and a `PIVOT_TRANSLATION_USED` warning when an intermediate language is traversed.
- **Expanded Multilingual Coverage within a Storage Budget:** With **24 installed direct packages** (~2.59 GB on disk, well within the configurable 5.00 GB budget), the development environment provides **12 translatable languages**, **24 direct pairs**, and **108 indirect pivot pairs** (**132 active translation combinations**).
- **Dynamic Catalog Auditor & CLI (`queidiomaes-models`):** Supports auditing all 100 official packages (`catalog-report`), running budget-aware batch installations (`install-recommended --budget-gb 5.0`), and installing/uninstalling individual packages with ZIP validation and *Zip Slip* protection.

---

## 4. Technologies Used

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Language** | Python 3.11 / 3.12+ | Core implementation with strict static type annotations (`mypy --strict`). |
| **API Framework** | FastAPI + Starlette | REST endpoints, dependency injection, and OpenAPI 3.1 specification. |
| **ASGI Server** | Uvicorn | High-performance ASGI HTTP server. |
| **Validation & Config** | Pydantic v2 + `pydantic-settings` | Immutable request/response contracts and environment configuration. |
| **Language Detection** | `langdetect` | N-gram probabilistic language detection across 55 built-in profiles. |
| **Bilingual ISO Names** | `pycountry` (`iso639-3` / `iso3166-1`) | Dynamic resolution of language and regional codes into Spanish and English names. |
| **Local Neural Translation** | `argostranslate` (CTranslate2 / OpenNMT / Stanza) | Free, open-source offline neural machine translation engine. |
| **Automated Testing** | `pytest` + `pytest-cov` + `httpx` | 116 automated tests (100 run in CI without models + 16 integration tests requiring real Argos Translate models). |
| **Code Quality & Security** | `ruff` + `mypy` + `pip-audit` | Static linting (Bandit `S` rules), formatting, type checking, and CVE auditing. |

---

## 5. Project Architecture & Engine Comparison

### 5.1. Layered Modular Architecture
- **`core/`**: Centralized `Settings`, framework-independent domain exceptions (`QueIdiomaEsError`), privacy-first logging, and pure ASGI payload-limit middleware (`SecurityAndLimitMiddleware`).
- **`schemas/`**: Dedicated Pydantic models for requests and responses with bilingual names and route metadata.
- **`utils/`**: Dynamic bilingual language name resolution (`language_names.py`) and input validators (`validators.py`).
- **`services/`**:
  - `LanguageDetectionService`: Wraps `langdetect` with deterministic seeding and bilingual names.
  - `ModelCatalogService`: Audits the 100-package official Argos catalog and enforces storage budgets.
  - `TranslationEngine` (abstract base class with cycle-free BFS `find_best_route`) and `ArgosTranslationEngine` (concrete Argos Translate adapter).
  - `TranslationService`: Orchestrates validation, optional source auto-detection, and direct/pivot execution.
- **`api/`** & **`cli/`**: Modular FastAPI routers and the `queidiomaes-models` CLI tool.

### 5.2. Technical Comparison of Alternative Local NMT Engines
Alternative local open-source multilingual NMT engines were evaluated against **Argos Translate**:

| Engine / Model | Languages | Weights License | Disk Footprint | CPU / RAM Needs | Architectural Decision |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Argos Translate (OPUS-MT / CTranslate2)** | **50 languages** (100 direct packages; **2,450 pairs** with `en` pivot) | **CC-BY 4.0 / Open Corpora** (Commercial & academic use permitted) | **62–272 MB per pair** (Modular on-demand; 24 models = ~2.59 GB) | **300–600 MB RAM**, fast on **CPU** (CTranslate2) | **Selected Primary Engine** |
| **NLLB-200 (Meta AI 600M / 1.3B / 3.3B)** | 200 languages | **CC-BY-NC 4.0 (Non-Commercial ONLY)** | 2.5 GB to 13+ GB monolithic | 4–16 GB RAM; slow on CPU without GPU | **Rejected** due to restrictive **CC-BY-NC 4.0** weights license |
| **MADLAD-400 (Google 3B / 7B / 10B)** | 419 languages | **Apache 2.0** | 3.5 GB (INT8) to 11.8+ GB monolithic | 6–16 GB RAM/VRAM; high CPU latency on laptops | **Rejected** due to disproportionate hardware requirements on personal computers |
| **M2M-100 (Meta AI 418M / 1.2B)** | 100 languages | **MIT** | 1.9 GB to 5.0 GB monolithic | 3–8 GB RAM; lower quality per MB than OPUS-MT | Supported as a future pluggable option via `TranslationEngine` |
| **IndicTrans2 (AI4Bharat)** | 22 Indic languages + `en` | **MIT** | ~4.5 GB | 4–8 GB RAM | **Rejected** as general engine (restricted to Indic languages) |

See the [Technical Architecture & Engineering Guide](docs/ARCHITECTURE_AND_TECHNICAL_GUIDE.md) for full details.

---

## 6. Prerequisites & Storage Budget

- **Python**: Version `3.11` or `3.12` (`3.12` recommended).
- **Package Manager**: `uv` (recommended) or `pip` + `venv`.
- **Disk Space & Storage Budget (`MODEL_STORAGE_BUDGET_GB`)**:
  - Base Python virtual environment: ~500 MB.
  - Full 100-package Argos Translate catalog: **8.37 GB** download (**~9.22 GB** unpacked).
  - Default configured storage budget for automatic installations: **5.00 GB** (`MODEL_STORAGE_BUDGET_GB=5.0`).
  - Current expanded multilingual installation (**24 direct packages**): **2,649.92 MB (~2.59 GB)** unpacked on disk (51.8% of the 5 GB budget).

---

## 7. Installation

### Option A: Using `uv` (Recommended)

```bash
cd queidiomaes
uv venv --python 3.12 .venv
source .venv/bin/activate
uv pip install -e ".[dev]"
```

### Option B: Using `python -m venv` and `pip`

```bash
cd queidiomaes
python3.12 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -e ".[dev]"
```

---

## 8. Configuration

Copy `.env.example` to `.env` to customize settings:

```bash
cp .env.example .env
```

```ini
APP_NAME=queidiomaes
APP_ENV=development
APP_DEBUG=false
HOST=127.0.0.1
PORT=8000
LOG_LEVEL=INFO

MAX_TEXT_LENGTH=10000
MIN_TEXT_LENGTH=1
MAX_REQUEST_BODY_BYTES=65536

CORS_ALLOWED_ORIGINS=["http://localhost:3000","http://localhost:5173","http://127.0.0.1:3000","http://127.0.0.1:5173"]

LANGDETECT_SEED=0
SHORT_TEXT_WARNING_THRESHOLD=20
LOW_CONFIDENCE_THRESHOLD=0.75
AMBIGUITY_GAP_THRESHOLD=0.15
ALLOW_PIVOT_TRANSLATION=true
MAX_TRANSLATION_HOPS=2
MODEL_STORAGE_BUDGET_GB=5.0
```

---

## 9. Running the Backend

```bash
# Development server with live reload
.venv/bin/uvicorn queidiomaes.main:app --app-dir src --host 127.0.0.1 --port 8000 --reload

# Standard mode
.venv/bin/uvicorn queidiomaes.main:app --app-dir src --host 127.0.0.1 --port 8000
```

---

## 10. Using the REST API

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Overall health differentiating detection readiness (55 profiles) and translation readiness (installed models & total pairs). |
| `GET` | `/languages/detection` | Dynamically returns all 55 detectable languages with ISO `code`, Spanish `name`, and English `name_en`. |
| `GET` | `/languages/translation` | Dynamically returns translatable languages, `direct_pairs`, `pivot_pairs`, and full routing metadata (`route_codes`). |
| `POST` | `/detect` | Detects the predominant language with code, Spanish & English names, confidence, candidates, and warnings. |
| `POST` | `/translate` | Translates text via direct or intermediate pivot routes, auto-detecting `source_language` when omitted. |

---

## 11. Real Request & Response Examples

See [Section 11 (Ejemplos Reales de Solicitudes y Respuestas)](#11-ejemplos-reales-de-solicitudes-y-respuestas) above for full JSON payloads of:
- `GET /health` with 24 installed models and 132 available pairs.
- `POST /detect` returning `{"code": "es", "name": "Español", "name_en": "Spanish"}`.
- `POST /translate` executing a **1-hop direct translation** (`es -> pt` using the direct Spanish-Portuguese model).
- `POST /translate` executing a **2-hop indirect pivot translation** (`es -> en -> fr` via English with `route_type: "pivot"`, `intermediate_languages`, and `PIVOT_TRANSLATION_USED`).

---

## 12. Interactive API Docs (Swagger / ReDoc)

- **Swagger UI:** `http://127.0.0.1:8000/docs`
- **ReDoc:** `http://127.0.0.1:8000/redoc`
- **OpenAPI 3.1 JSON Schema:** `http://127.0.0.1:8000/openapi.json`

---

## 13. Detectable Languages (55 Profiles with Bilingual Names)

`GET /languages/detection` dynamically loads all **55 `langdetect` profiles** and resolves both Spanish (`name`) and English (`name_en`) names via `pycountry` (see complete table in [Section 13](#13-idiomas-detectables-55-perfiles-con-nombres-bilingües)).

---

## 14. Translatable Languages: Direct & Indirect (Pivot) Routes

The backend dynamically distinguishes four levels of language coverage:
1. **Detectable languages (`langdetect`):** 55 built-in profiles.
2. **Official Argos Translate Catalog:** **100 direct packages** across **50 languages** (49 `X -> en` packages, 49 `en -> X` packages, plus 2 direct `es <-> pt` packages).
3. **Currently Installed Models in Development Environment (24 direct packages, ~2.59 GB on disk):**
   - **12 active languages:** Arabic (`ar`), Catalan (`ca`), German (`de`), English (`en`), Spanish (`es`), French (`fr`), Italian (`it`), Japanese (`ja`), Dutch (`nl`), Portuguese (`pt`), Russian (`ru`), and Chinese (`zh`).
   - **24 direct pairs (1 hop):** `ar<->en`, `ca<->en`, `de<->en`, `es<->en`, `fr<->en`, `it<->en`, `ja<->en`, `nl<->en`, `pt<->en`, `ru<->en`, `zh<->en`, and **`es<->pt`**.
   - **108 indirect pivot pairs (2 hops via `en`):** Every remaining combination among the 12 installed languages (e.g., `es -> en -> fr`, `fr -> en -> de`, `de -> en -> es`, `ru -> en -> es`, `zh -> en -> es`, `ja -> en -> es`, `ar -> en -> es`), totaling **132 verified translation pairs**.

---

## 15. Catalog Management & Installing Models

```bash
# 1. Audit the full 100-package official catalog, disk usage, and storage budget
.venv/bin/queidiomaes-models catalog-report --probe-sizes

# 2. List locally installed models with Spanish and English names (100% offline)
.venv/bin/queidiomaes-models list-installed

# 3. Preview or execute a budget-constrained multilingual installation (in GB)
.venv/bin/queidiomaes-models install-recommended --languages es,fr,de,it,pt,ca,nl,zh,ja,ar,ru --budget-gb 5.0 --dry-run
.venv/bin/queidiomaes-models install-recommended --languages es,fr,de,it,pt,ca,nl,zh,ja,ar,ru --budget-gb 5.0

# 4. Query downloadable packages from the remote index
.venv/bin/queidiomaes-models list-available --from es

# 5. Install or uninstall a specific direct pair on demand
.venv/bin/queidiomaes-models install --from pl --to en
.venv/bin/queidiomaes-models uninstall --from pl --to en

# 6. Install a local .argosmodel archive offline (with ZIP & Zip Slip validation)
.venv/bin/queidiomaes-models install-file /path/to/package.argosmodel
```

---

## 16. Automated Testing & Quality Checks (116 Tests)

The Python backend test suite comprises **116 automated `pytest` tests**:
- **Category A — Unit, API, Catalog, Budget, Routing & Security Tests (100 tests):** Executed in GitHub Actions (CI) without downloading external Argos Translate models.
- **Category B — Real Neural Integration Tests (`@pytest.mark.integration`, 16 tests):** Require real locally downloaded Argos Translate models and verify direct (`es->en`, `en->es`, `es->pt`, `pt->es`) and indirect pivot (`es->en->fr`, `fr->en->es`, `es->en->de`, `de->en->es`, `it->en->fr`, `ru->en->es`, `zh-cn->en->es`) neural translations across the engine, service, and FastAPI REST endpoints.

```bash
# Run all 116 tests (unit + real Argos models integration) with coverage report
.venv/bin/pytest -v --cov=queidiomaes --cov-report=term-missing

# Run ONLY the 100 CI unit/API tests (Category A, no Argos models required)
.venv/bin/pytest -v -m "not integration"

# Run ONLY Category B real neural integration tests (16 tests)
.venv/bin/pytest -v -m integration

# Run static linting, formatting check, strict mypy type checking, and pip-audit
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
.venv/bin/mypy src tests
uvx pip-audit --path .venv/lib/python3.12/site-packages
```

---

## 17. Security & Privacy

1. **Application-Level Guarantees (`queidiomaes`, both architectures):** The application does not store submitted texts, keeps no translation history, and never logs user content in server logs or error responses.
2. **Key Privacy Difference Between Architectures:**
   - **Production web version (`https://queidiomaes.pages.dev`):** Language detection runs inside the Cloudflare Worker (`eld/medium`), while **translation is not local**: text is sent to **Cloudflare Workers AI (`@cf/meta/m2m100-1.2b`)** for inference. Data handling during inference is governed by Cloudflare's official policies ([Cloudflare Workers AI Data Usage documentation](https://developers.cloudflare.com/workers-ai/platform/data-usage/), where Cloudflare documents *Zero Data Retention* for standard inferences without stateful storage and states that customer content is not used for model training). Those commitments are external provider policies rather than local on-device guarantees.
   - **Alternative Python backend (`src/queidiomaes/`):** When self-hosted with local Argos Translate models, both detection and translation run locally on your machine or server without sending text to external AI services.
3. **Payload Size Limiting (`SecurityAndLimitMiddleware` and Worker guards):** Enforces `MAX_REQUEST_BODY_BYTES` (64 KB), returning `413 Payload Too Large` on oversized payloads.
4. **ZIP Integrity & Zip Slip Protection (Python CLI):** `install`, `install-recommended`, and `install-file` validate `.argosmodel` ZIP headers and reject archives containing absolute paths or `..` traversal.
5. **Defensive HTTP Headers & Hardened CORS:** Attaches `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, `X-Request-ID`, and forbids `*` origins in `production`.
6. **Audited Dependencies (`pip-audit` & `npm audit`):** Enforces `stanza>=1.12.2` against `PYSEC-2026-3075` in Python and passes production `npm audit` with 0 vulnerabilities.

---

## 18. Project Structure

See the complete directory tree in [Section 18 (Estructura del Proyecto)](#18-estructura-del-proyecto) above.

---

## 19. Known Limitations & Future Enhancements

- **Minor nuance loss in 2-step pivot translations:** Translating through an intermediate language (`Source -> English -> Target`) can introduce slight stylistic or grammatical gender variations compared to a direct model. The backend mitigates this by always prioritizing direct models (`es <-> pt`) and transparently reporting `route_type: "pivot"`, `intermediate_languages`, and a `PIVOT_TRANSLATION_USED` warning whenever an intermediate hop is used.
- **Ultra-short texts in `langdetect`:** Single words or short sentences heavily dominated by shared Romance cognates should pass `source_language` explicitly or inspect the `SHORT_TEXT` / `LOW_CONFIDENCE` warnings.
- **Scaling up to all 2,450 catalog pairs:** With 24 packages installed (132 pairs), users with ~9.5 GB of disk space can install the remaining 76 packages via `queidiomaes-models install-recommended --budget-gb 10.0` to unlock all 2,450 combinations across the 50 Argos languages.

---

## 🖥️ Web Frontend (React + TypeScript + Vite)

The web interface lives in [`frontend/`](frontend/) and consumes only the real API endpoints (`/health`, `/languages/detection`, `/languages/translation`, `/detect`, `/translate`):
- **In production (`https://queidiomaes.pages.dev`):** served from Cloudflare Pages and connected to the same origin (Cloudflare Workers with `eld/medium` for detection and Cloudflare Workers AI `@cf/meta/m2m100-1.2b` for translation; **web translation is not local**).
- **In local development:** can target either the local Worker (`VITE_API_BASE_URL=http://127.0.0.1:8787`) or the local Python FastAPI backend (`VITE_API_BASE_URL=http://127.0.0.1:8000`).

**Features:** debounced automatic detection with cancellation of stale requests; full name of the detected language; manual source language override when detection is uncertain; target selector fed by the backend's dynamic catalog (direct translation, indirect route, or "Solo detección", the latter disabled); translation with loading and error states; indirect route shown only when the backend returns one (`Español → Inglés → Francés`); copy original and translation; swap languages; clear; example phrases. The application does not store texts, keeps no history, and never logs user input to the console.

**Requirements:** Node.js 20+ and npm.

```bash
# Option A: Local Python backend — http://127.0.0.1:8000
.venv/bin/uvicorn queidiomaes.main:app --app-dir src --host 127.0.0.1 --port 8000

# Option B: Frontend dev server — http://127.0.0.1:5173
cd frontend
cp .env.example .env.local     # optional: adjust VITE_API_BASE_URL (8787 Worker / 8000 Python)
npm install
npm run dev

# Tests, type checking and production build
npm test
npm run typecheck
npm run build
```

Variables (`frontend/.env.example`): `VITE_API_BASE_URL` (uses the same origin automatically in Cloudflare Pages production builds; defaults to `http://127.0.0.1:8787` in local dev, or `http://127.0.0.1:8000` for FastAPI) and `VITE_DETECT_DEBOUNCE_MS` (default `380`).

---

## 20. License

Distributed under the **MIT License** (`Copyright (c) 2026 Gema Espada`). See [`LICENSE`](LICENSE) for the full text (matching `pyproject.toml`).

---

## 21. Acknowledgments

- [**FastAPI**](https://fastapi.tiangolo.com/) & [**Pydantic**](https://docs.pydantic.dev/)
- [**langdetect**](https://pypi.org/project/langdetect/)
- [**Argos Translate**](https://www.argosopentech.com/) & [**OPUS-MT**](https://github.com/Helsinki-NLP/Opus-MT)
- [**pycountry**](https://pypi.org/project/pycountry/)
