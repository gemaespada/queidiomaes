/**
 * Block C: Main Translator Workbench
 * Handles debounced, race-condition-safe automatic language detection,
 * manual source override, dynamic target language availability grouping,
 * language swapping, clipboard copying, clearing, and local neural translation.
 */

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  BackendApiError,
  detectLanguage,
  getDetectDebounceMs,
  translateText,
} from "../api/client";
import type {
  DetectResponse,
  LanguageInfo,
  TranslateResponse,
  TranslationLanguagesResponse,
} from "../types/api";
import {
  areCodesEquivalent,
  buildSourceLanguageOptions,
  buildTargetLanguageOptions,
  formatBackendPivotRoute,
  getCandidateCodes,
} from "../utils/languageCatalog";

const MAX_TEXT_LENGTH = 10000;

interface TranslatorWorkbenchProps {
  detectionLanguages: LanguageInfo[];
  translationCatalog: TranslationLanguagesResponse | null;
  externalSeedText?: { text: string; suggestedTarget?: string; nonce: number } | null;
}

export const TranslatorWorkbench: React.FC<TranslatorWorkbenchProps> = ({
  detectionLanguages,
  translationCatalog,
  externalSeedText,
}) => {
  const [sourceText, setSourceText] = useState<string>("");
  const [sourceSelection, setSourceSelection] = useState<string>("auto");
  const [targetLanguage, setTargetLanguage] = useState<string>("en");

  // Detection state
  const [detectionResult, setDetectionResult] = useState<DetectResponse | null>(
    null,
  );
  const [isDetecting, setIsDetecting] = useState<boolean>(false);
  const [detectionError, setDetectionError] = useState<string | null>(null);

  // Translation state
  const [translationResult, setTranslationResult] =
    useState<TranslateResponse | null>(null);
  const [isTranslating, setIsTranslating] = useState<boolean>(false);
  const [translationError, setTranslationError] = useState<string | null>(null);

  // Clipboard feedback state
  const [copiedSource, setCopiedSource] = useState<boolean>(false);
  const [copiedTranslation, setCopiedTranslation] = useState<boolean>(false);

  // Monotonic sequence counters & AbortControllers to prevent race conditions
  const detectSeqRef = useRef<number>(0);
  const detectAbortRef = useRef<AbortController | null>(null);
  const translateAbortRef = useRef<AbortController | null>(null);
  const sourceSelectRef = useRef<HTMLSelectElement | null>(null);

  // Active effective source language code (manual selection or auto-detected when determined)
  const effectiveSourceCode = useMemo<string | null>(() => {
    if (sourceSelection !== "auto") {
      return sourceSelection;
    }
    if (detectionResult?.detection_status === "undetermined") {
      return null;
    }
    return detectionResult?.language_code ?? null;
  }, [sourceSelection, detectionResult]);

  // Build dynamic source & target options from backend catalogs
  const sourceOptions = useMemo(
    () => buildSourceLanguageOptions(detectionLanguages, translationCatalog),
    [detectionLanguages, translationCatalog],
  );

  const targetOptions = useMemo(
    () =>
      buildTargetLanguageOptions(
        detectionLanguages,
        translationCatalog,
        effectiveSourceCode,
      ),
    [detectionLanguages, translationCatalog, effectiveSourceCode],
  );

  // Group target options for clear visual distinction in the <select>
  const groupedTargets = useMemo(() => {
    const direct = targetOptions.filter((o) => o.availability === "direct");
    const pivot = targetOptions.filter((o) => o.availability === "pivot");
    const translatable = targetOptions.filter(
      (o) => o.availability === "translatable",
    );
    const detectionOnly = targetOptions.filter(
      (o) => o.availability === "detection_only",
    );
    return { direct, pivot, translatable, detectionOnly };
  }, [targetOptions]);

  // Ensure targetLanguage defaults to a valid enabled option when catalog loads
  useEffect(() => {
    const enabledTargets = targetOptions.filter((o) => !o.disabled);
    if (enabledTargets.length === 0) {
      return;
    }
    const currentIsValid = enabledTargets.some((o) => o.code === targetLanguage);
    if (!currentIsValid) {
      const preferred =
        enabledTargets.find((o) => o.code === "en") ??
        enabledTargets.find((o) => o.code === "es") ??
        enabledTargets[0];
      setTargetLanguage(preferred.code);
    }
  }, [targetOptions, targetLanguage]);

  // Automatically pick a sensible complementary target language when auto-detect identifies the same language
  useEffect(() => {
    if (
      effectiveSourceCode &&
      areCodesEquivalent(effectiveSourceCode, targetLanguage)
    ) {
      const enabledTargets = targetOptions.filter(
        (o) => !o.disabled && !areCodesEquivalent(o.code, effectiveSourceCode),
      );
      if (enabledTargets.length > 0) {
        const fallback =
          enabledTargets.find((o) => o.code === "en") ??
          enabledTargets.find((o) => o.code === "es") ??
          enabledTargets[0];
        setTargetLanguage(fallback.code);
      }
    }
  }, [effectiveSourceCode, targetLanguage, targetOptions]);

  // Execute live language detection with race-condition protection
  const runLanguageDetection = useCallback(async (textToDetect: string) => {
    const trimmed = textToDetect.trim();
    if (!trimmed) {
      detectAbortRef.current?.abort();
      setIsDetecting(false);
      setDetectionResult(null);
      setDetectionError(null);
      return;
    }

    // Check if there is at least one letter before calling /detect
    const hasLetter = /\p{L}/u.test(trimmed);
    if (!hasLetter) {
      detectAbortRef.current?.abort();
      setIsDetecting(false);
      setDetectionResult(null);
      setDetectionError(
        "El texto no contiene suficientes letras o palabras para identificar un idioma.",
      );
      return;
    }

    detectAbortRef.current?.abort();
    const controller = new AbortController();
    detectAbortRef.current = controller;
    const seq = ++detectSeqRef.current;

    setIsDetecting(true);
    setDetectionError(null);

    try {
      const response = await detectLanguage(
        { text: textToDetect },
        controller.signal,
      );
      // Ignore stale responses if a newer request has started
      if (seq !== detectSeqRef.current) {
        return;
      }
      setDetectionResult(response);
      setDetectionError(null);
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        return;
      }
      if (seq !== detectSeqRef.current) {
        return;
      }
      setDetectionResult(null);
      if (err instanceof BackendApiError) {
        setDetectionError(err.message);
      } else {
        setDetectionError("No se pudo detectar el idioma del texto.");
      }
    } finally {
      if (seq === detectSeqRef.current) {
        setIsDetecting(false);
      }
    }
  }, []);

  // Debounced detection effect on sourceText changes
  useEffect(() => {
    const trimmed = sourceText.trim();
    if (!trimmed) {
      detectAbortRef.current?.abort();
      detectSeqRef.current += 1;
      setIsDetecting(false);
      setDetectionResult(null);
      setDetectionError(null);
      return;
    }

    const delay = getDetectDebounceMs();
    const timerId = window.setTimeout(() => {
      void runLanguageDetection(sourceText);
    }, delay);

    return () => {
      window.clearTimeout(timerId);
    };
  }, [sourceText, runLanguageDetection]);

  // Handle selecting an example phrase from Block D
  const appliedSeedNonceRef = useRef<number | null>(null);
  useEffect(() => {
    if (!externalSeedText || appliedSeedNonceRef.current === externalSeedText.nonce) {
      return;
    }
    appliedSeedNonceRef.current = externalSeedText.nonce;
    setSourceSelection("auto");
    setSourceText(externalSeedText.text);
    setTranslationResult(null);
    setTranslationError(null);

    if (externalSeedText.suggestedTarget) {
      const suggested = externalSeedText.suggestedTarget.toLowerCase();
      const canUseSuggested = targetOptions.some(
        (o) => o.code === suggested && !o.disabled,
      );
      if (canUseSuggested) {
        setTargetLanguage(suggested);
      }
    }
  }, [externalSeedText, targetOptions]);

  // Cleanup in-flight requests on unmount
  useEffect(() => {
    return () => {
      detectAbortRef.current?.abort();
      translateAbortRef.current?.abort();
    };
  }, []);

  // Check if Swap Languages is valid for the current source & target combination
  const canSwapLanguages = useMemo<boolean>(() => {
    if (!effectiveSourceCode || !targetLanguage) {
      return false;
    }
    if (areCodesEquivalent(effectiveSourceCode, targetLanguage)) {
      return false;
    }
    const srcCandidates = getCandidateCodes(effectiveSourceCode);
    const sourceCanBeTarget = targetOptions.some(
      (opt) => !opt.disabled && srcCandidates.includes(opt.code),
    );
    const targetCanBeSource = sourceOptions.some(
      (opt) => opt.canTranslateFrom && opt.code === targetLanguage,
    );
    return sourceCanBeTarget && targetCanBeSource;
  }, [effectiveSourceCode, targetLanguage, targetOptions, sourceOptions]);

  const handleSwapLanguages = () => {
    if (!canSwapLanguages || !effectiveSourceCode) {
      return;
    }
    const srcCandidates = getCandidateCodes(effectiveSourceCode);
    const resolvedNewTarget =
      targetOptions.find(
        (opt) => !opt.disabled && srcCandidates.includes(opt.code),
      )?.code ?? effectiveSourceCode;

    const previousTarget = targetLanguage;
    setSourceSelection(previousTarget);
    setTargetLanguage(resolvedNewTarget);

    if (translationResult?.translated_text) {
      setSourceText(translationResult.translated_text);
      setTranslationResult(null);
      setTranslationError(null);
    }
  };

  const handleTranslate = async () => {
    const trimmed = sourceText.trim();
    if (!trimmed || isTranslating) {
      return;
    }

    translateAbortRef.current?.abort();
    const controller = new AbortController();
    translateAbortRef.current = controller;

    setIsTranslating(true);
    setTranslationError(null);

    try {
      const response = await translateText(
        {
          text: sourceText,
          target_language: targetLanguage,
          source_language: sourceSelection === "auto" ? null : sourceSelection,
        },
        controller.signal,
      );
      setTranslationResult(response);
      // If auto-detection ran on the backend during translation, sync detection state if missing
      if (sourceSelection === "auto" && !detectionResult) {
        void runLanguageDetection(sourceText);
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        return;
      }
      setTranslationResult(null);
      if (err instanceof BackendApiError) {
        setTranslationError(err.message);
      } else {
        setTranslationError("No se pudo completar la traducción.");
      }
    } finally {
      setIsTranslating(false);
    }
  };

  const handleClear = () => {
    detectAbortRef.current?.abort();
    translateAbortRef.current?.abort();
    detectSeqRef.current += 1;
    setSourceText("");
    setDetectionResult(null);
    setDetectionError(null);
    setIsDetecting(false);
    setTranslationResult(null);
    setTranslationError(null);
    setIsTranslating(false);
  };

  const handleCopyText = async (
    text: string,
    kind: "source" | "translation",
  ) => {
    if (!text) {
      return;
    }
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(text);
      }
      if (kind === "source") {
        setCopiedSource(true);
        window.setTimeout(() => setCopiedSource(false), 1800);
      } else {
        setCopiedTranslation(true);
        window.setTimeout(() => setCopiedTranslation(false), 1800);
      }
    } catch {
      // Clipboard write may be restricted in non-secure context; ignore gracefully
    }
  };

  // Format indirect route strictly from backend fields
  const pivotRouteLabel = useMemo(
    () => formatBackendPivotRoute(translationResult),
    [translationResult],
  );

  const selectedManualSourceName = useMemo(() => {
    if (sourceSelection === "auto") {
      return null;
    }
    return (
      sourceOptions.find((o) => o.code === sourceSelection)?.name ??
      sourceSelection
    );
  }, [sourceSelection, sourceOptions]);

  return (
    <section
      className="workbench-section"
      id="traductor"
      aria-label="Traductor y detector de idiomas"
    >
      <div className="container">
        <div className="workbench-card">
          {/* Top Language Selector Bar */}
          <div className="workbench-controls">
            {/* Source Language Selector */}
            <div className="selector-group">
              <div className="selector-header">
                <label
                  htmlFor="source-language-select"
                  className="selector-label"
                >
                  Idioma de origen
                </label>
                {sourceSelection !== "auto" && (
                  <button
                    type="button"
                    className="auto-reset-btn"
                    onClick={() => setSourceSelection("auto")}
                  >
                    Volver a detección automática
                  </button>
                )}
              </div>
              <select
                ref={sourceSelectRef}
                id="source-language-select"
                className="language-select"
                value={sourceSelection}
                onChange={(e) => {
                  setSourceSelection(e.target.value);
                  setTranslationResult(null);
                  setTranslationError(null);
                }}
              >
                <option value="auto">
                  {!detectionResult
                    ? "Detección automática"
                    : detectionResult.detection_status === "undetermined"
                      ? "Detección automática (sin determinar)"
                      : detectionResult.detection_status === "uncertain" &&
                          detectionResult.language_name
                        ? `Detección automática (probable: ${detectionResult.language_name})`
                        : detectionResult.language_name
                          ? `Detección automática (${detectionResult.language_name})`
                          : "Detección automática"}
                </option>
                <optgroup label="Con traducción disponible">
                  {sourceOptions
                    .filter((o) => o.canTranslateFrom)
                    .map((opt) => (
                      <option key={opt.code} value={opt.code}>
                        {opt.name} ({opt.name_en})
                      </option>
                    ))}
                </optgroup>
                <optgroup label="Solo detección (traducción no disponible)">
                  {sourceOptions
                    .filter((o) => !o.canTranslateFrom)
                    .map((opt) => (
                      <option key={opt.code} value={opt.code}>
                        {opt.name} ({opt.name_en}) — Solo detección
                      </option>
                    ))}
                </optgroup>
              </select>
            </div>

            {/* Swap Languages Button */}
            <button
              type="button"
              className="swap-button"
              onClick={handleSwapLanguages}
              disabled={!canSwapLanguages}
              aria-label="Intercambiar idioma de origen y destino"
              title={
                canSwapLanguages
                  ? "Intercambiar idioma de origen y destino"
                  : "Selecciona o detecta un par de idiomas traducible para intercambiarlos"
              }
            >
              <span aria-hidden="true">⇄</span>
            </button>

            {/* Target Language Selector */}
            <div className="selector-group">
              <div className="selector-header">
                <label
                  htmlFor="target-language-select"
                  className="selector-label"
                >
                  Idioma de destino
                </label>
              </div>
              <select
                id="target-language-select"
                className="language-select"
                value={targetLanguage}
                onChange={(e) => {
                  setTargetLanguage(e.target.value);
                  setTranslationResult(null);
                }}
              >
                {groupedTargets.direct.length > 0 && (
                  <optgroup label="Traducción directa disponible">
                    {groupedTargets.direct.map((opt) => (
                      <option key={opt.code} value={opt.code}>
                        {opt.name} ({opt.name_en}) — Traducción directa
                      </option>
                    ))}
                  </optgroup>
                )}

                {groupedTargets.pivot.length > 0 && (
                  <optgroup label="Traducción mediante idioma puente">
                    {groupedTargets.pivot.map((opt) => (
                      <option key={opt.code} value={opt.code}>
                        {opt.name} ({opt.name_en}) — Ruta indirecta
                      </option>
                    ))}
                  </optgroup>
                )}

                {groupedTargets.translatable.length > 0 && (
                  <optgroup label="Idiomas con traducción disponible">
                    {groupedTargets.translatable.map((opt) => (
                      <option key={opt.code} value={opt.code}>
                        {opt.name} ({opt.name_en})
                      </option>
                    ))}
                  </optgroup>
                )}

                {groupedTargets.detectionOnly.length > 0 && (
                  <optgroup label="Solo detección (Traducción no disponible)">
                    {groupedTargets.detectionOnly.map((opt) => (
                      <option
                        key={opt.code}
                        value={opt.code}
                        disabled={opt.disabled}
                      >
                        {opt.name} ({opt.name_en}) — Solo detección
                      </option>
                    ))}
                  </optgroup>
                )}
              </select>
            </div>
          </div>

          {/* Two-Column Workbench Panels */}
          <div className="workbench-panels">
            {/* LEFT PANEL: Original Text & Detection Indicator */}
            <div className="editor-panel source-panel">
              <div>
                <div className="panel-top-meta">
                  {isDetecting ? (
                    <span
                      className="detection-badge neutral"
                      aria-live="polite"
                    >
                      Detectando idioma…
                    </span>
                  ) : sourceSelection !== "auto" ? (
                    <span
                      className="detection-badge"
                      data-testid="detected-language-badge"
                    >
                      <span>Idioma seleccionado: {selectedManualSourceName}</span>
                    </span>
                  ) : detectionResult ? (
                    detectionResult.detection_status === "undetermined" ? (
                      <span
                        className="detection-badge undetermined"
                        data-testid="detected-language-badge"
                        data-status="undetermined"
                        aria-live="polite"
                      >
                        <span>No se puede determinar con seguridad</span>
                      </span>
                    ) : detectionResult.detection_status === "uncertain" ? (
                      <span
                        className="detection-badge uncertain"
                        data-testid="detected-language-badge"
                        data-status="uncertain"
                        aria-live="polite"
                      >
                        <span>
                          Detección probable: {detectionResult.language_name} (
                          {detectionResult.language_name_en})
                        </span>
                        {detectionResult.confidence !== null && (
                          <span className="confidence-tag">
                            ~{Math.round(detectionResult.confidence * 100)}% ·
                            Incertidumbre
                          </span>
                        )}
                      </span>
                    ) : (
                      <span
                        className="detection-badge confirmed"
                        data-testid="detected-language-badge"
                        data-status="confirmed"
                        aria-live="polite"
                      >
                        <span>
                          ✓ Idioma detectado: {detectionResult.language_name} (
                          {detectionResult.language_name_en})
                        </span>
                        {detectionResult.confidence !== null && (
                          <span className="confidence-tag">
                            {Math.round(detectionResult.confidence * 100)}%
                          </span>
                        )}
                      </span>
                    )
                  ) : (
                    <span className="detection-badge neutral">
                      Escribe o pega un texto para detectar su idioma
                    </span>
                  )}
                </div>

                <textarea
                  id="source-text-input"
                  className="source-textarea"
                  aria-label="Texto original para detectar idioma y traducir"
                  placeholder="Escribe o pega aquí un texto en cualquier idioma…"
                  maxLength={MAX_TEXT_LENGTH}
                  value={sourceText}
                  onChange={(e) => {
                    setSourceText(e.target.value);
                    if (!e.target.value.trim()) {
                      setTranslationResult(null);
                      setTranslationError(null);
                    }
                  }}
                />

                {/* State 3: Undetermined banner for too-short or ambiguous inputs */}
                {sourceSelection === "auto" &&
                  detectionResult?.detection_status === "undetermined" && (
                    <div
                      className="notice-banner undetermined"
                      role="status"
                      data-testid="detection-undetermined-banner"
                    >
                      <div>
                        <strong>No se puede determinar con seguridad.</strong>{" "}
                        El texto es demasiado corto o ambiguo para identificar
                        el idioma con fiabilidad. Escribe más contexto o
                        selecciona manualmente el idioma de origen para
                        traducir.
                      </div>
                      <div className="candidate-chips">
                        <button
                          type="button"
                          className="candidate-chip-btn"
                          onClick={() => sourceSelectRef.current?.focus()}
                        >
                          Seleccionar idioma de origen
                        </button>
                      </div>
                    </div>
                  )}

                {/* State 2: Probable detection with uncertainty banner */}
                {sourceSelection === "auto" &&
                  detectionResult?.detection_status === "uncertain" && (
                    <div
                      className="notice-banner warning"
                      role="status"
                      data-testid="detection-uncertainty-banner"
                    >
                      <div>
                        <strong>Detección con incertidumbre:</strong> El texto es
                        breve o comparte rasgos entre varios idiomas. Si no es{" "}
                        <strong>{detectionResult.language_name}</strong>, puedes
                        elegir el idioma manualmente:
                      </div>
                      <div className="candidate-chips">
                        {detectionResult.candidates.slice(0, 3).map((cand) => (
                          <button
                            key={cand.code}
                            type="button"
                            className="candidate-chip-btn"
                            onClick={() => {
                              setSourceSelection(cand.code);
                              setTranslationError(null);
                            }}
                          >
                            Usar {cand.name} (~
                            {Math.round(cand.confidence * 100)}%)
                          </button>
                        ))}
                        <button
                          type="button"
                          className="candidate-chip-btn"
                          onClick={() => sourceSelectRef.current?.focus()}
                        >
                          Elegir otro idioma
                        </button>
                      </div>
                    </div>
                  )}

                {detectionError && (
                  <div className="notice-banner error" role="alert">
                    {detectionError}
                  </div>
                )}
              </div>

              {/* Source Panel Footer */}
              <div className="panel-footer">
                <span
                  className={`char-counter ${
                    sourceText.length > MAX_TEXT_LENGTH * 0.9 ? "limit-near" : ""
                  }`}
                  aria-live="polite"
                >
                  {sourceText.length.toLocaleString("es-ES")} /{" "}
                  {MAX_TEXT_LENGTH.toLocaleString("es-ES")} caracteres
                </span>

                <div className="toolbar-actions">
                  <button
                    type="button"
                    className={`btn-secondary ${copiedSource ? "copied" : ""}`}
                    onClick={() => void handleCopyText(sourceText, "source")}
                    disabled={!sourceText}
                    aria-label="Copiar texto original"
                  >
                    {copiedSource ? "✓ Original copiado" : "Copiar original"}
                  </button>

                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={handleClear}
                    disabled={!sourceText && !translationResult}
                    aria-label="Limpiar texto original y traducción"
                  >
                    Limpiar
                  </button>
                </div>
              </div>
            </div>

            {/* RIGHT PANEL: Translation Output & Indirect Route Badge */}
            <div className="editor-panel target-panel">
              <div>
                <div className="panel-top-meta">
                  {translationResult ? (
                    <span className="detection-badge neutral">
                      Traducción en {translationResult.target_language_name} (
                      {translationResult.target_language_name_en})
                    </span>
                  ) : (
                    <span className="detection-badge neutral">
                      Resultado de la traducción
                    </span>
                  )}

                  {/* Discreet Indirect Route Indicator (only shown when indirect/pivot) */}
                  {pivotRouteLabel && (
                    <span
                      className="route-badge"
                      data-testid="pivot-route-indicator"
                      title="Traducción realizada mediante un idioma puente intermedio"
                    >
                      <span className="route-badge-label">Ruta indirecta:</span>
                      <span>{pivotRouteLabel}</span>
                    </span>
                  )}
                </div>

                <div
                  className="translation-output-box"
                  aria-live="polite"
                  data-testid="translation-output"
                >
                  {isTranslating ? (
                    <div className="translation-loading" role="status">
                      <span className="spinner-dot" aria-hidden="true" />
                      <span>Traduciendo texto localmente…</span>
                    </div>
                  ) : translationResult ? (
                    <span>{translationResult.translated_text}</span>
                  ) : (
                    <span className="translation-placeholder">
                      Pulsa «Traducir» para obtener la traducción en el idioma de
                      destino seleccionado.
                    </span>
                  )}
                </div>

                {translationError && (
                  <div
                    className="notice-banner error"
                    role="alert"
                    data-testid="translation-error-banner"
                  >
                    {translationError}
                  </div>
                )}
              </div>

              {/* Target Panel Footer */}
              <div className="panel-footer">
                <div className="toolbar-actions">
                  <button
                    type="button"
                    className={`btn-secondary ${
                      copiedTranslation ? "copied" : ""
                    }`}
                    onClick={() =>
                      void handleCopyText(
                        translationResult?.translated_text ?? "",
                        "translation",
                      )
                    }
                    disabled={!translationResult?.translated_text}
                    aria-label="Copiar traducción"
                  >
                    {copiedTranslation
                      ? "✓ Traducción copiada"
                      : "Copiar traducción"}
                  </button>
                </div>

                <button
                  type="button"
                  className="btn-primary-translate"
                  onClick={() => void handleTranslate()}
                  disabled={!sourceText.trim() || isTranslating}
                  data-testid="translate-submit-button"
                >
                  {isTranslating ? "Traduciendo…" : "Traducir"}
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
};
