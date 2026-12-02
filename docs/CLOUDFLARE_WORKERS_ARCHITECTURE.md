# ☁️ queidiomaes — Arquitectura Cloudflare Workers (0 €/mes) y Guía de Despliegue

> **🇪🇸 Resumen:** Replanteamiento arquitectónico completo de **queidiomaes** para desplegar y ejecutar toda la aplicación (frontend React + API REST + detección en 3 estados + traducción neuronal en 100 idiomas) en **Cloudflare Workers** sin servidor propio, sin VPS, sin tarjeta de crédito y con coste **0 €/mes**.  
> **🇬🇧 Summary:** Complete architectural redesign of **queidiomaes** to deploy and run the full stack (React SPA + REST API + 3-state language detection + 100-language neural translation) on **Cloudflare Workers** with zero external servers, zero credit card, and **€0/month**.

---

## 1. Diagnóstico: por qué el backend original (Python + FastAPI + Argos) no cabe en Cloudflare Workers

| Requisito / Límite | Backend original (FastAPI + Argos) | Límite Cloudflare Workers (Plan Free) | Compatibilidad |
| :--- | :--- | :--- | :--- |
| **Runtime** | Python + CTranslate2 / SentencePiece (C++ nativo) | V8 Isolate (JS/TS/WASM; sin extensiones nativas C++ ni filesystem persistente) | ❌ Incompatible |
| **Tamaño de modelos** | **2,59 GB** (24 modelos en `~/.local/share/argos-translate`) | **3 MiB comprimido** (script Worker) + sin disco local | ❌ Incompatible |
| **Memoria RAM** | 300–600 MB por proceso | **128 MB** por isolate | ❌ Incompatible |
| **Tiempo de CPU** | 100–900 ms CPU por traducción | **10 ms CPU** por petición (el tiempo de espera de red/I/O no cuenta) | ❌ Incompatible |
| **Infraestructura** | Requiere Mac encendido o VPS (4–15 €/mes) | **0 €/mes**, sin servidor propio, subdominio `*.workers.dev` | — |

> **Conservación segura:** El backend original en `src/queidiomaes/` y sus pruebas (`tests/`) **no se han eliminado**; se conservan intactos como opción autoalojada 100 % offline en equipo local o VPS.

---

## 2. Comparativa técnica honesta de alternativas (0 €/mes, sin tarjeta)

| Alternativa | Coste real | Sin tarjeta | Cobertura de traducción | Privacidad | Encaje en Cloudflare Workers | Decisión |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1. Cloudflare Workers + Workers Static Assets + `eld/medium` + Workers AI (`@cf/meta/m2m100-1.2b`)** | **0 €/mes** (100k req/día, 10.000 Neurons/día, assets ilimitados) | ✅ Sí (Plan Free; al agotarse el cupo diario simplemente devuelve error hasta las 00:00 UTC, sin cobros) | **60 idiomas detectables** (`eld/medium`) + **100 idiomas traducibles / 9.900 pares directos** (Meta M2M-100 1.2B, licencia MIT) | **Detección 100 % en el Worker** sin almacenamiento ni logs. **Traducción en Cloudflare Workers AI**: *Zero Data Retention* y sin entrenamiento de modelos con datos del usuario (el texto transita de forma efímera por la red edge GPU de Cloudflare) | ✅ **Nativo al 100 %** (596 KiB gzipped, `< 1 ms` CPU para detección; la espera a `env.AI.run` es I/O y no consume el límite de 10 ms CPU) | 🏆 **ELEGIDA** |
| **2. Bergamot / Firefox Translations (WASM en el navegador)** | 0 €/mes | ✅ Sí | ~15–25 pares principalmente europeos (vía inglés) | Máxima (100 % en el dispositivo del visitante) | ⚠️ No corre en Workers; obliga a cada visitante a descargar decenas de MB por par en su navegador y penaliza móviles/batería | ❌ Descartada como motor principal |
| **3. APIs gratuitas públicas externas (MyMemory / LibreTranslate público)** | 0 €/mes | ✅ Sí | Amplia, pero muy limitada (500 bytes/req o 5.000 chars/día; instancias públicas saturadas o con API key de pago) | ❌ **Inaceptable en MyMemory** (almacena y comparte públicamente los textos en una memoria colaborativa) | ⚠️ Frágil y comprometida en privacidad | ❌ Descartada |
| **4. Backend Python en PaaS gratuito (Render / Railway / Koyeb)** | 0 €/mes con *cold starts* y límites de RAM | ⚠️ Muchas piden tarjeta o suspenden a los 15 min | Limitada por RAM (512 MB no sostienen Argos + CTranslate2 de forma estable) | Controlable | ❌ No cumple el objetivo de correr íntegramente en Cloudflare Workers | ❌ Descartada |

---

## 3. Arquitectura elegida (Unificada en un único Worker)

```text
Navegador del usuario (https://queidiomaes.<subdominio>.workers.dev)
        │
        ├── GET /, /assets/*  ──────────────────► Cloudflare Workers Static Assets
        │                                         (React 19 + TypeScript + Vite SPA, gratis e ilimitado)
        │
        └── GET  /health
            GET  /languages/detection
            GET  /languages/translation
            POST /detect   ─────────────────────► Worker TypeScript (worker/src/index.ts)
            POST /translate                       ├── Detección local en V8: eld/medium (60 idiomas, < 1 ms CPU)
                                                  │   • 3 estados: confirmed / uncertain / undetermined
                                                  │   • Confianza calibrada (<= 85 % si uncertain)
                                                  │   • Nombres ES/EN vía Intl.DisplayNames (0 KB)
                                                  └── Traducción neuronal: env.AI.run("@cf/meta/m2m100-1.2b")
                                                      • 100 idiomas oficiales de M2M-100 (9.900 pares directos)
                                                      • Fragmentación automática de textos largos por párrafos
                                                      • Atajo de identidad (origen == destino) sin gastar Neurons
                                                      • Gestión explícita de límite diario (HTTP 429)
```

### Métricas reales verificadas con `wrangler deploy --dry-run`

| Métrica | Medido en `queidiomaes` | Límite Cloudflare Workers Free | Margen |
| :--- | :--- | :--- | :--- |
| **Tamaño del Worker comprimido (gzip)** | **596,48 KiB** | 3.072 KiB (3 MiB) | **80,6 % libre** |
| **Tamaño del Worker sin comprimir** | 2.736,32 KiB | — | Holgado |
| **Assets estáticos (`frontend/dist/`)** | 4 archivos (~80 KiB gzip) | 20.000 archivos / 25 MiB por archivo | **Gratis e ilimitado** |
| **Tiempo CPU de detección (`eld/medium`)** | `< 1–2 ms` | 10 ms CPU por petición | **Dentro de límite** |
| **Tiempo I/O de `env.AI.run()`** | No cuenta como CPU | I/O asíncrono no penaliza CPU | **Compatible** |
| **Vulnerabilidades de producción (`npm audit --omit=dev`)** | **0** (root y `frontend/`) | — | Limpio |

---

## 4. Transparencia sobre privacidad y límites reales del plan gratuito

### Privacidad
1. **Sin almacenamiento ni logs de contenido:** El Worker no escribe nunca los textos originales ni las traducciones en logs, bases de datos, KV, R2 ni analíticas.
2. **Detección en el isolate del Worker:** `/detect` se ejecuta íntegramente en memoria dentro del Worker mediante `eld/medium`, sin llamar a ningún servicio externo.
3. **Traducción en Cloudflare Workers AI:** `/translate` envía el texto de forma transitoria al binding nativo `env.AI` (`@cf/meta/m2m100-1.2b`). Según la política oficial de Cloudflare Workers AI, las peticiones estándar de inferencia aplican **Zero Data Retention (ZDR)** (no se retienen entradas ni salidas tras procesar la respuesta) y **no se utilizan para entrenar modelos**. Aun así, a diferencia del backend local con Argos, el texto **sí sale del dispositivo del usuario** para procesarse en la red edge de Cloudflare, lo cual se comunica de forma explícita tanto aquí como en el pie de página de la interfaz.

### Límites del Plan Free de Cloudflare (0 €/mes, sin tarjeta)
- **Peticiones al Worker:** hasta **100.000 peticiones/día** (el HTML/CSS/JS estático servido por Workers Static Assets es ilimitado y no consume cuota de peticiones del Worker).
- **Cloudflare Workers AI (`@cf/meta/m2m100-1.2b`):** **10.000 Neurons gratuitos/día** (se reinician a las `00:00 UTC`). A 31.050 Neurons por millón de tokens de entrada y salida, equivale aproximadamente a **~160.000 tokens de entrada + ~160.000 tokens de salida diarios** (cientos o miles de traducciones cotidianas al día).
- **Si se agota el cupo diario:** En el plan gratuito **no se genera ningún cargo**; Cloudflare rechaza nuevas inferencias hasta las `00:00 UTC` y el Worker devuelve un error controlado **HTTP 429 (`TRANSLATION_QUOTA_EXCEEDED`)** con un mensaje claro en español para el usuario.
- **Idiomas solo de detección:** `eld/medium` detecta 60 idiomas; 3 de ellos (`eu` euskera, `ku` kurdo y `te` telugu) no forman parte de los 100 idiomas oficiales de M2M-100, por lo que la interfaz los muestra honestamente como *Solo detección* y el backend devuelve HTTP 422 si se intenta traducir desde ellos.

---

## 5. Desarrollo local y pruebas

```bash
# 1. Instalar dependencias (raíz + frontend)
npm install
npm --prefix frontend install

# 2. Compilar el frontend React/Vite hacia frontend/dist/
npm run build:frontend

# 3. Verificación de tipos, pruebas automatizadas (Worker + Frontend) y bundle dry-run
npm run typecheck
npm run test
npm run deploy:dry-run

# 4. Ejecutar localmente la app unificada (SPA + API) en http://127.0.0.1:8787
#    - Sin iniciar sesión en Cloudflare (detección real + SPA real en workerd):
npm run dev:local

#    - Con sesión de Cloudflare para ejecutar traducciones reales en Workers AI:
npx wrangler login
npm run dev
```

---

## 6. Despliegue gratuito en Cloudflare Pages (`https://queidiomaes.pages.dev`) y respaldo en Workers

### Despliegue principal en Cloudflare Pages (Modo Avanzado `_worker.js` + `_routes.json`)
El proyecto utiliza **Cloudflare Pages en Modo Avanzado**, reutilizando al 100 % el código de `worker/src/index.ts` sin duplicarlo:
- `scripts/build-pages-worker.mjs` compila `worker/src/index.ts` a `frontend/dist/_worker.js` (**567,91 KiB gzipped**) y genera `frontend/dist/_routes.json` para que solo `/health`, `/languages/*`, `/detect` y `/translate` ejecuten Functions mientras los archivos estáticos se sirven directamente desde el CDN de Pages.
- `wrangler.jsonc` declara `name: "queidiomaes"`, `pages_build_output_dir: "./frontend/dist"`, `ai: { binding: "AI" }` y las variables de entorno.
- `wrangler.worker.jsonc` conserva la configuración del Worker independiente de respaldo (`*.workers.dev`).

#### Opción A — Despliegue mediante Wrangler CLI
```bash
npx wrangler login
npm run deploy:pages
```
Publica directamente la rama de producción (`main`) en **`https://queidiomaes.pages.dev`**.

#### Opción B — Despliegue automático desde GitHub (Cloudflare Pages)
En Cloudflare Dashboard → **Workers & Pages → `queidiomaes` → Settings → Builds & deployments**:
- **Root directory:** `/`
- **Build command:** `npm ci && npm run build:cf`
- **Build output directory:** `frontend/dist`

Cloudflare Pages leerá automáticamente `wrangler.jsonc` para aplicar el binding `AI`, las variables de entorno y `"SKIP_DEPENDENCY_INSTALL": "true"` (evitando que el contenedor de build ejecute `pip install .` sobre el `pyproject.toml` del backend Python preservado).

#### Respaldo en Cloudflare Workers (`*.workers.dev`)
```bash
npm run deploy:worker
```
