/**
 * Root Application Component for queidiomaes
 * Orchestrates initial loading of dynamic language catalogs (/health, /languages/detection,
 * /languages/translation) and connects the four editorial page blocks.
 */

import React, { useEffect, useState } from "react";
import {
  fetchDetectionLanguages,
  fetchHealth,
  fetchTranslationLanguages,
} from "./api/client";
import { ExamplePhrases } from "./components/ExamplePhrases";
import { Header } from "./components/Header";
import { Hero } from "./components/Hero";
import { TranslatorWorkbench } from "./components/TranslatorWorkbench";
import type { ExamplePhraseItem } from "./data/examples";
import type {
  HealthResponse,
  LanguageInfo,
  TranslationLanguagesResponse,
} from "./types/api";

export const App: React.FC = () => {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [detectionLanguages, setDetectionLanguages] = useState<LanguageInfo[]>(
    [],
  );
  const [translationCatalog, setTranslationCatalog] =
    useState<TranslationLanguagesResponse | null>(null);
  const [catalogError, setCatalogError] = useState<string | null>(null);
  const [seedExample, setSeedExample] = useState<{
    text: string;
    suggestedTarget?: string;
    nonce: number;
  } | null>(null);

  useEffect(() => {
    const controller = new AbortController();

    async function loadCatalogs() {
      try {
        const [healthRes, detRes, transRes] = await Promise.all([
          fetchHealth(controller.signal),
          fetchDetectionLanguages(controller.signal),
          fetchTranslationLanguages(controller.signal),
        ]);
        setHealth(healthRes);
        setDetectionLanguages(detRes.languages);
        setTranslationCatalog(transRes);
        setCatalogError(null);
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        setCatalogError(
          "No se pudo cargar el catálogo de idiomas desde el backend. Verifica que el servidor FastAPI esté activo en el puerto configurado.",
        );
      }
    }

    void loadCatalogs();
    return () => {
      controller.abort();
    };
  }, []);

  const handleSelectExample = (example: ExamplePhraseItem) => {
    setSeedExample({
      text: example.text,
      suggestedTarget: example.suggestedTargetCode,
      nonce: Date.now(),
    });
    const workbenchEl = document.getElementById("traductor");
    if (workbenchEl && typeof workbenchEl.scrollIntoView === "function") {
      workbenchEl.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  };

  const translatableCount =
    translationCatalog?.translatable_languages_count ??
    translationCatalog?.target_languages.length ??
    0;

  return (
    <div className="app-shell">
      <Header health={health} translatableCount={translatableCount} />

      <main>
        <Hero />

        {catalogError && (
          <div className="container" style={{ marginTop: "1rem" }}>
            <div className="notice-banner error" role="alert">
              {catalogError}
            </div>
          </div>
        )}

        <TranslatorWorkbench
          detectionLanguages={detectionLanguages}
          translationCatalog={translationCatalog}
          externalSeedText={seedExample}
        />

        <ExamplePhrases onSelectExample={handleSelectExample} />
      </main>

      <footer className="site-footer">
        <div className="container footer-inner">
          <span>
            <strong>queidiomaes</strong> · Detección multilingüe y traducción
            neuronal ejecutada localmente.
          </span>
          <span>
            Privacidad por diseño: tus textos no se almacenan ni se envían a
            servicios externos.
          </span>
        </div>
      </footer>
    </div>
  );
};

export default App;
