/**
 * Distinctive visual element: Multilingual typographic marquee bands
 * showcasing greetings and words across writing systems (Latin, Japanese,
 * Chinese, Arabic, Cyrillic, Greek, Korean, Devanagari).
 */

import React from "react";

interface MarqueeWordItem {
  word: string;
  script: string;
  tone: "tone-serif" | "tone-italic" | "tone-sans" | "tone-accent" | "tone-coral";
  lang?: string;
  dir?: "ltr" | "rtl";
}

const PRIMARY_BAND_WORDS: readonly MarqueeWordItem[] = [
  { word: "HOLA", script: "ES", tone: "tone-accent", lang: "es" },
  { word: "HELLO", script: "EN", tone: "tone-sans", lang: "en" },
  { word: "BONJOUR", script: "FR", tone: "tone-italic", lang: "fr" },
  { word: "こんにちは", script: "JA", tone: "tone-serif", lang: "ja" },
  { word: "مرحبا", script: "AR", tone: "tone-coral", lang: "ar", dir: "rtl" },
  { word: "CIAO", script: "IT", tone: "tone-sans", lang: "it" },
  { word: "ЗДРАВСТВУЙТЕ", script: "RU", tone: "tone-serif", lang: "ru" },
  { word: "你好", script: "ZH", tone: "tone-accent", lang: "zh" },
  { word: "Γειά σου", script: "EL", tone: "tone-italic", lang: "el" },
  { word: "HALLO", script: "DE", tone: "tone-sans", lang: "de" },
  { word: "OLÁ", script: "PT", tone: "tone-serif", lang: "pt" },
  { word: "BON DIA", script: "CA", tone: "tone-italic", lang: "ca" },
  { word: "안녕하세요", script: "KO", tone: "tone-sans", lang: "ko" },
  { word: "नमस्ते", script: "HI", tone: "tone-coral", lang: "hi" },
];

const SECONDARY_BAND_WORDS: readonly MarqueeWordItem[] = [
  { word: "PALABRA", script: "Latín", tone: "tone-italic", lang: "es" },
  { word: "WORD", script: "Latin", tone: "tone-sans", lang: "en" },
  { word: "言葉", script: "漢字", tone: "tone-serif", lang: "ja" },
  { word: "PAROLE", script: "Latin", tone: "tone-accent", lang: "fr" },
  { word: "كلمة", script: "العربية", tone: "tone-serif", lang: "ar", dir: "rtl" },
  { word: "СЛОВО", script: "Кириллица", tone: "tone-sans", lang: "ru" },
  { word: "ΛΟΓΟΣ", script: "Ελληνικά", tone: "tone-coral", lang: "el" },
  { word: "词语", script: "简体", tone: "tone-serif", lang: "zh" },
  { word: "WORT", script: "Latein", tone: "tone-sans", lang: "de" },
  { word: "PALAVRA", script: "Latino", tone: "tone-italic", lang: "pt" },
  { word: "PARAULA", script: "Llatí", tone: "tone-serif", lang: "ca" },
  { word: "WOORD", script: "Latijn", tone: "tone-sans", lang: "nl" },
];

function renderWordGroup(
  items: readonly MarqueeWordItem[],
  groupKey: string,
): React.ReactNode {
  return (
    <div className="marquee-group" key={groupKey}>
      {items.map((item, idx) => (
        <React.Fragment key={`${groupKey}-${item.word}-${idx}`}>
          <span
            className={`marquee-word ${item.tone}`}
            lang={item.lang}
            dir={item.dir}
          >
            <span>{item.word}</span>
            <span className="marquee-script-label">{item.script}</span>
          </span>
          <span className="marquee-separator" aria-hidden="true">
            ·
          </span>
        </React.Fragment>
      ))}
    </div>
  );
}

export const MultilingualMarquee: React.FC = () => {
  return (
    <div
      className="marquee-wrapper"
      aria-label="Mosaico tipográfico de saludos y palabras en múltiples idiomas y alfabetos"
    >
      <div className="marquee-band band-primary">
        {renderWordGroup(PRIMARY_BAND_WORDS, "primary-a")}
        {renderWordGroup(PRIMARY_BAND_WORDS, "primary-b")}
      </div>
      <div className="marquee-band band-secondary" aria-hidden="true">
        {renderWordGroup(SECONDARY_BAND_WORDS, "secondary-a")}
        {renderWordGroup(SECONDARY_BAND_WORDS, "secondary-b")}
      </div>
    </div>
  );
};
