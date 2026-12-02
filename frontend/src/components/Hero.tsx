/**
 * Block B: Editorial Hero with Animated Multilingual Frieze
 */

import React from "react";
import { MultilingualMarquee } from "./MultilingualMarquee";

interface HeroProps {
  isEdgeWorkersRuntime?: boolean;
}

export const Hero: React.FC<HeroProps> = ({ isEdgeWorkersRuntime = false }) => {
  return (
    <section className="hero-section" id="top" aria-labelledby="hero-heading">
      <div className="container">
        <div className="hero-header">
          <span className="hero-kicker">
            {isEdgeWorkersRuntime
              ? "Diversidad lingüística · Edge Workers y traducción neuronal"
              : "Diversidad lingüística · Detección y traducción neuronal"}
          </span>
          <h1 className="hero-title" id="hero-heading">
            Cada idioma abre un mundo.
          </h1>
          <p className="hero-subtitle">
            Identifica un idioma y descubre cómo se dice en otro.
          </p>
        </div>
      </div>

      <MultilingualMarquee />
    </section>
  );
};
