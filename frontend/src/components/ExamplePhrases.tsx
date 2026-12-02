/**
 * Block D: Curated Multilingual Examples
 * Selecting an example inserts its text into the source input and activates
 * the normal live language detection flow without inventing translations.
 */

import React from "react";
import { EXAMPLE_PHRASES, type ExamplePhraseItem } from "../data/examples";

interface ExamplePhrasesProps {
  onSelectExample: (example: ExamplePhraseItem) => void;
}

export const ExamplePhrases: React.FC<ExamplePhrasesProps> = ({
  onSelectExample,
}) => {
  return (
    <section
      className="examples-section"
      id="ejemplos"
      aria-labelledby="examples-heading"
    >
      <div className="container">
        <div className="section-heading-row">
          <h2 className="section-title" id="examples-heading">
            Explora frases en distintos idiomas
          </h2>
          <p className="section-caption">
            Selecciona cualquier fragmento para cargarlo en el detector y probar su traducción.
          </p>
        </div>

        <div className="examples-grid" role="list">
          {EXAMPLE_PHRASES.map((item) => (
            <button
              key={item.id}
              type="button"
              role="listitem"
              className="example-card"
              onClick={() => onSelectExample(item)}
              aria-label={`Probar ejemplo en ${item.labelLanguageEs}: ${item.text}`}
            >
              <div className="example-card-meta">
                <span className="example-lang-tag">{item.labelLanguageEs}</span>
                <span className="example-script-tag">{item.scriptTag}</span>
              </div>
              <p className="example-quote">“{item.text}”</p>
            </button>
          ))}
        </div>
      </div>
    </section>
  );
};
