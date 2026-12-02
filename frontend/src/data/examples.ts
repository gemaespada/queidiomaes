/**
 * Curated multilingual example phrases across different writing systems.
 * Selecting an example inserts its text into the source input and triggers
 * the normal live backend language detection flow (never inventing translations).
 */

export interface ExamplePhraseItem {
  id: string;
  labelLanguageEs: string;
  scriptTag: string;
  suggestedTargetCode: string;
  text: string;
}

export const EXAMPLE_PHRASES: readonly ExamplePhraseItem[] = [
  {
    id: "es-editorial",
    labelLanguageEs: "Español",
    scriptTag: "Latín",
    suggestedTargetCode: "fr",
    text: "Cada idioma guarda una manera única de mirar el mundo, nombrar los matices y conectar a las personas.",
  },
  {
    id: "en-literature",
    labelLanguageEs: "Inglés",
    scriptTag: "Latin",
    suggestedTargetCode: "es",
    text: "Language is the archive of history and the bridge that allows different cultures to understand one another.",
  },
  {
    id: "fr-culture",
    labelLanguageEs: "Francés",
    scriptTag: "Latin",
    suggestedTargetCode: "es",
    text: "Traduire, c'est voyager d'une langue à l'autre en préservant la musique et l'intention des mots.",
  },
  {
    id: "de-philosophy",
    labelLanguageEs: "Alemán",
    scriptTag: "Lateinisch",
    suggestedTargetCode: "es",
    text: "Die Vielfalt der Sprachen bereichert unser Denken und eröffnet neue Perspektiven auf die Welt.",
  },
  {
    id: "pt-lusofonia",
    labelLanguageEs: "Portugués",
    scriptTag: "Latino",
    suggestedTargetCode: "es",
    text: "Bom dia, a proximidade entre o português e o espanhol permite uma tradução direta fluida e natural.",
  },
  {
    id: "it-arte",
    labelLanguageEs: "Italiano",
    scriptTag: "Latino",
    suggestedTargetCode: "es",
    text: "La bellezza di una lingua vive nelle sue parole quotidiane, nella letteratura e nel dialogo aperto.",
  },
  {
    id: "ru-cyrillic",
    labelLanguageEs: "Ruso",
    scriptTag: "Кириллица",
    suggestedTargetCode: "es",
    text: "Современные технологии позволяют мгновенно распознавать языки и переводить тексты без потери смысла.",
  },
  {
    id: "zh-hanzi",
    labelLanguageEs: "Chino",
    scriptTag: "汉字",
    suggestedTargetCode: "es",
    text: "语言是人类文明的桥梁，通过文字的交流我们能够理解不同的文化与思想。",
  },
];
