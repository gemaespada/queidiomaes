/**
 * Block A: Editorial Header
 * Minimalist, high-craft header with typographic wordmark and live language coverage indicator.
 */

import React from "react";
import type { HealthResponse } from "../types/api";

interface HeaderProps {
  health: HealthResponse | null;
  translatableCount: number;
}

export const Header: React.FC<HeaderProps> = ({ health, translatableCount }) => {
  const detectionCount =
    health?.components?.detection?.supported_languages_count ?? 55;
  const isHealthy = health?.status === "healthy";

  return (
    <header className="site-header">
      <div className="container header-inner">
        <a href="#top" className="brand-mark" aria-label="queidiomaes — Inicio">
          <span className="brand-wordmark">
            queidiomaes<span className="brand-dot">.</span>
          </span>
          <span className="brand-tag">Atlas de detección y traducción multilingüe</span>
        </a>

        <nav className="header-nav" aria-label="Navegación principal">
          <a href="#traductor" className="nav-link">
            Traductor
          </a>
          <a href="#ejemplos" className="nav-link">
            Ejemplos
          </a>
          {health && (
            <span
              className="coverage-pill"
              title={health.components.translation.message}
              aria-live="polite"
            >
              <span
                className={`status-dot ${isHealthy ? "" : "degraded"}`}
                aria-hidden="true"
              />
              <span>
                {detectionCount} detectables · {translatableCount} traducibles
              </span>
            </span>
          )}
        </nav>
      </div>
    </header>
  );
};
