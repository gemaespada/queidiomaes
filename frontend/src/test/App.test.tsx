import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import type {
  DetectResponse,
  DetectionLanguagesResponse,
  HealthResponse,
  TranslateResponse,
  TranslationLanguagesResponse,
} from "../types/api";
import {
  buildTargetLanguageOptions,
  formatBackendPivotRoute,
} from "../utils/languageCatalog";

const MOCK_HEALTH: HealthResponse = {
  status: "healthy",
  app_name: "queidiomaes",
  version: "1.0.0",
  environment: "testing",
  detection_available: true,
  translation_available: true,
  components: {
    detection: {
      status: "operational",
      available: true,
      engine: "langdetect",
      supported_languages_count: 55,
      deterministic_seed: 0,
      message: "Language detection operational.",
    },
    translation: {
      status: "operational",
      available: true,
      engine_loaded: true,
      engine: "argostranslate",
      installed_models_count: 4,
      available_pairs_count: 6,
      message: "Translation engine operational.",
    },
  },
};

const MOCK_DETECTION_LANGUAGES: DetectionLanguagesResponse = {
  engine: "langdetect",
  total: 4,
  languages: [
    { code: "es", name: "Español", name_en: "Spanish" },
    { code: "en", name: "Inglés", name_en: "English" },
    { code: "fr", name: "Francés", name_en: "French" },
    { code: "sv", name: "Sueco", name_en: "Swedish" },
  ],
};

const MOCK_TRANSLATION_LANGUAGES: TranslationLanguagesResponse = {
  engine: "argostranslate",
  available_engines: ["argostranslate"],
  available: true,
  allow_pivot_translation: true,
  installed_models_count: 4,
  translatable_languages_count: 3,
  direct_pairs_count: 4,
  pivot_pairs_count: 2,
  total_pairs_count: 6,
  languages: [
    { code: "en", name: "Inglés", name_en: "English" },
    { code: "es", name: "Español", name_en: "Spanish" },
    { code: "fr", name: "Francés", name_en: "French" },
  ],
  source_languages: [
    { code: "en", name: "Inglés", name_en: "English" },
    { code: "es", name: "Español", name_en: "Spanish" },
    { code: "fr", name: "Francés", name_en: "French" },
  ],
  target_languages: [
    { code: "en", name: "Inglés", name_en: "English" },
    { code: "es", name: "Español", name_en: "Spanish" },
    { code: "fr", name: "Francés", name_en: "French" },
  ],
  direct_pairs: [],
  pivot_pairs: [],
  pairs: [
    {
      source_code: "es",
      source_name: "Español",
      source_name_en: "Spanish",
      target_code: "en",
      target_name: "Inglés",
      target_name_en: "English",
      package_version: "1.9",
      is_direct: true,
      route_type: "direct",
      intermediate_codes: [],
      intermediate_languages: [],
      route_codes: ["es", "en"],
      steps_count: 1,
      engine: "argostranslate",
    },
    {
      source_code: "en",
      source_name: "Inglés",
      source_name_en: "English",
      target_code: "es",
      target_name: "Español",
      target_name_en: "Spanish",
      package_version: "1.0",
      is_direct: true,
      route_type: "direct",
      intermediate_codes: [],
      intermediate_languages: [],
      route_codes: ["en", "es"],
      steps_count: 1,
      engine: "argostranslate",
    },
    {
      source_code: "en",
      source_name: "Inglés",
      source_name_en: "English",
      target_code: "fr",
      target_name: "Francés",
      target_name_en: "French",
      package_version: "1.9",
      is_direct: true,
      route_type: "direct",
      intermediate_codes: [],
      intermediate_languages: [],
      route_codes: ["en", "fr"],
      steps_count: 1,
      engine: "argostranslate",
    },
    {
      source_code: "fr",
      source_name: "Francés",
      source_name_en: "French",
      target_code: "en",
      target_name: "Inglés",
      target_name_en: "English",
      package_version: "1.9",
      is_direct: true,
      route_type: "direct",
      intermediate_codes: [],
      intermediate_languages: [],
      route_codes: ["fr", "en"],
      steps_count: 1,
      engine: "argostranslate",
    },
    {
      source_code: "es",
      source_name: "Español",
      source_name_en: "Spanish",
      target_code: "fr",
      target_name: "Francés",
      target_name_en: "French",
      package_version: null,
      is_direct: false,
      route_type: "pivot",
      intermediate_codes: ["en"],
      intermediate_languages: [{ code: "en", name: "Inglés", name_en: "English" }],
      route_codes: ["es", "en", "fr"],
      steps_count: 2,
      engine: "argostranslate",
    },
    {
      source_code: "fr",
      source_name: "Francés",
      source_name_en: "French",
      target_code: "es",
      target_name: "Español",
      target_name_en: "Spanish",
      package_version: null,
      is_direct: false,
      route_type: "pivot",
      intermediate_codes: ["en"],
      intermediate_languages: [{ code: "en", name: "Inglés", name_en: "English" }],
      route_codes: ["fr", "en", "es"],
      steps_count: 2,
      engine: "argostranslate",
    },
  ],
  message: "4 direct models installed.",
};

const MOCK_DETECT_ES: DetectResponse = {
  detected_language: { code: "es", name: "Español", name_en: "Spanish" },
  language_code: "es",
  language_name: "Español",
  language_name_en: "Spanish",
  confidence: 0.9999,
  detection_status: "confirmed",
  status_message: null,
  word_count: 5,
  alphabetic_char_count: 25,
  is_reliable: true,
  candidates: [
    { code: "es", name: "Español", name_en: "Spanish", confidence: 0.9999 },
  ],
  warnings: [],
  warning: null,
};

const MOCK_DETECT_UNCERTAIN: DetectResponse = {
  detected_language: { code: "es", name: "Español", name_en: "Spanish" },
  language_code: "es",
  language_name: "Español",
  language_name_en: "Spanish",
  confidence: 0.72,
  detection_status: "uncertain",
  status_message:
    "Detección probable: Español (Spanish), pero el texto es breve o presenta incertidumbre.",
  word_count: 2,
  alphabetic_char_count: 10,
  is_reliable: false,
  candidates: [
    { code: "es", name: "Español", name_en: "Spanish", confidence: 0.72 },
    { code: "pt", name: "Portugués", name_en: "Portuguese", confidence: 0.28 },
  ],
  warnings: [{ code: "SHORT_TEXT", message: "Texto demasiado corto." }],
  warning: "Texto demasiado corto.",
};

const MOCK_DETECT_UNDETERMINED: DetectResponse = {
  detected_language: null,
  language_code: null,
  language_name: null,
  language_name_en: null,
  confidence: null,
  detection_status: "undetermined",
  status_message:
    "No se puede determinar con seguridad: el texto es demasiado corto o ambiguo.",
  word_count: 1,
  alphabetic_char_count: 5,
  is_reliable: false,
  candidates: [],
  warnings: [
    {
      code: "INSUFFICIENT_TEXT_LENGTH",
      message: "El texto es demasiado corto para determinar el idioma con seguridad.",
    },
  ],
  warning: "El texto es demasiado corto para determinar el idioma con seguridad.",
};

const MOCK_TRANSLATE_DIRECT: TranslateResponse = {
  original_text: "Buenos días, mundo.",
  translated_text: "Good morning, world.",
  source_language: { code: "es", name: "Español", name_en: "Spanish" },
  source_language_code: "es",
  source_language_name: "Español",
  source_language_name_en: "Spanish",
  target_language: { code: "en", name: "Inglés", name_en: "English" },
  target_language_code: "en",
  target_language_name: "Inglés",
  target_language_name_en: "English",
  source_detected_automatically: true,
  detection_confidence: 0.9999,
  is_direct_translation: true,
  is_pivot_translation: false,
  is_identity_translation: false,
  route_type: "direct",
  intermediate_languages: [],
  route_codes: ["es", "en"],
  steps_count: 1,
  engine: "argostranslate",
  warnings: [],
  info: "Translated directly.",
};

const MOCK_TRANSLATE_PIVOT: TranslateResponse = {
  original_text: "Buenos días, mundo.",
  translated_text: "Bonjour le monde.",
  source_language: { code: "es", name: "Español", name_en: "Spanish" },
  source_language_code: "es",
  source_language_name: "Español",
  source_language_name_en: "Spanish",
  target_language: { code: "fr", name: "Francés", name_en: "French" },
  target_language_code: "fr",
  target_language_name: "Francés",
  target_language_name_en: "French",
  source_detected_automatically: true,
  detection_confidence: 0.9999,
  is_direct_translation: false,
  is_pivot_translation: true,
  is_identity_translation: false,
  route_type: "pivot",
  intermediate_languages: [{ code: "en", name: "Inglés", name_en: "English" }],
  route_codes: ["es", "en", "fr"],
  steps_count: 2,
  engine: "argostranslate",
  warnings: [
    {
      code: "PIVOT_TRANSLATION_USED",
      message: "Indirect translation via English.",
    },
  ],
  info: "Translated via intermediate pivot route (es -> en -> fr).",
};

describe("Language Catalog & Route Formatting Utilities", () => {
  it("distinguishes direct, pivot, and disabled detection-only target languages", () => {
    const options = buildTargetLanguageOptions(
      MOCK_DETECTION_LANGUAGES.languages,
      MOCK_TRANSLATION_LANGUAGES,
      "es",
    );
    const byCode = Object.fromEntries(options.map((o) => [o.code, o]));

    expect(byCode.en.availability).toBe("direct");
    expect(byCode.en.disabled).toBe(false);

    expect(byCode.fr.availability).toBe("pivot");
    expect(byCode.fr.disabled).toBe(false);

    expect(byCode.sv.availability).toBe("detection_only");
    expect(byCode.sv.disabled).toBe(true);
  });

  it("formats indirect pivot route strictly from backend fields and returns null for direct", () => {
    expect(formatBackendPivotRoute(MOCK_TRANSLATE_DIRECT)).toBeNull();
    expect(formatBackendPivotRoute(MOCK_TRANSLATE_PIVOT)).toBe(
      "Español → Inglés → Francés",
    );
  });

  it("treats all translatable targets as direct when backend reports all_pairs_direct=true (Cloudflare Workers AI M2M-100)", () => {
    const compactM2mCatalog: TranslationLanguagesResponse = {
      ...MOCK_TRANSLATION_LANGUAGES,
      engine: "@cf/meta/m2m100-1.2b",
      available_engines: ["@cf/meta/m2m100-1.2b"],
      allow_pivot_translation: false,
      all_pairs_direct: true,
      pairs: [],
      direct_pairs: [],
      pivot_pairs: [],
    };
    const options = buildTargetLanguageOptions(
      [
        ...MOCK_DETECTION_LANGUAGES.languages,
        { code: "eu", name: "Euskera", name_en: "Basque" },
      ],
      compactM2mCatalog,
      "es",
    );
    const byCode = Object.fromEntries(options.map((o) => [o.code, o]));

    expect(byCode.en.availability).toBe("direct");
    expect(byCode.en.disabled).toBe(false);
    expect(byCode.fr.availability).toBe("direct");
    expect(byCode.fr.disabled).toBe(false);
    expect(byCode.eu.availability).toBe("detection_only");
    expect(byCode.eu.disabled).toBe(true);
  });
});

describe("queidiomaes Frontend Application Integration", () => {
  let fetchMock: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    vi.stubEnv("VITE_DETECT_DEBOUNCE_MS", "10");
    fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/health")) {
        return new Response(JSON.stringify(MOCK_HEALTH), { status: 200 });
      }
      if (url.endsWith("/languages/detection")) {
        return new Response(JSON.stringify(MOCK_DETECTION_LANGUAGES), {
          status: 200,
        });
      }
      if (url.endsWith("/languages/translation")) {
        return new Response(JSON.stringify(MOCK_TRANSLATION_LANGUAGES), {
          status: 200,
        });
      }
      if (url.endsWith("/detect")) {
        const body = JSON.parse(String(init?.body ?? "{}"));
        if (body.text === "Hello") {
          return new Response(JSON.stringify(MOCK_DETECT_UNDETERMINED), {
            status: 200,
          });
        }
        if (body.text === "Buenos días") {
          return new Response(JSON.stringify(MOCK_DETECT_UNCERTAIN), {
            status: 200,
          });
        }
        return new Response(JSON.stringify(MOCK_DETECT_ES), { status: 200 });
      }
      if (url.endsWith("/translate")) {
        const body = JSON.parse(String(init?.body ?? "{}"));
        if (body.text === "Hello" && body.source_language === "en") {
          return new Response(
            JSON.stringify({
              ...MOCK_TRANSLATE_DIRECT,
              original_text: "Hello",
              translated_text: "Hola",
              source_language: { code: "en", name: "Inglés", name_en: "English" },
              source_language_code: "en",
              source_language_name: "Inglés",
              source_language_name_en: "English",
              target_language: { code: "es", name: "Español", name_en: "Spanish" },
              target_language_code: "es",
              target_language_name: "Español",
              target_language_name_en: "Spanish",
              source_detected_automatically: false,
              detection_confidence: null,
            }),
            { status: 200 },
          );
        }
        if (body.target_language === "fr") {
          return new Response(JSON.stringify(MOCK_TRANSLATE_PIVOT), {
            status: 200,
          });
        }
        if (body.text === "TRIGGER_ERROR") {
          return new Response(
            JSON.stringify({
              error: {
                code: "TRANSLATION_PAIR_NOT_AVAILABLE",
                message: "El par de traducción solicitado no está disponible.",
              },
            }),
            { status: 422 },
          );
        }
        return new Response(JSON.stringify(MOCK_TRANSLATE_DIRECT), {
          status: 200,
        });
      }
      return new Response("Not Found", { status: 404 });
    });

    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.unstubAllEnvs();
  });

  it("renders Header, Hero with multilingual marquee, Workbench, and Example phrases", async () => {
    render(<App />);

    expect(
      screen.getByRole("heading", { name: "Cada idioma abre un mundo." }),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Identifica un idioma y descubre cómo se dice en otro."),
    ).toBeInTheDocument();

    await waitFor(() => {
      expect(
        screen.getByText(/55 detectables · 3 traducibles/i),
      ).toBeInTheDocument();
    });

    // Verify detection-only language (Sueco) is present but disabled in target select
    const targetSelect = screen.getByLabelText("Idioma de destino");
    const swedishOption = targetSelect.querySelector(
      'option[value="sv"]',
    ) as HTMLOptionElement | null;
    expect(swedishOption).not.toBeNull();
    expect(swedishOption?.disabled).toBe(true);
  });

  it("auto-detects full language name and performs direct and indirect pivot translations", async () => {
    render(<App />);

    const textarea = screen.getByLabelText(
      "Texto original para detectar idioma y traducir",
    );
    fireEvent.change(textarea, {
      target: { value: "Buenos días, mundo." },
    });

    // Wait for debounced auto-detection badge with full language name
    await waitFor(() => {
      expect(screen.getByTestId("detected-language-badge")).toHaveTextContent(
        "Idioma detectado: Español (Spanish)",
      );
    });

    // 1. Direct translation (es -> en)
    const translateBtn = screen.getByTestId("translate-submit-button");
    fireEvent.click(translateBtn);

    await waitFor(() => {
      expect(screen.getByTestId("translation-output")).toHaveTextContent(
        "Good morning, world.",
      );
    });
    // Direct translation should NOT display the indirect route indicator
    expect(screen.queryByTestId("pivot-route-indicator")).toBeNull();

    // 2. Indirect pivot translation (es -> en -> fr)
    const targetSelect = screen.getByLabelText("Idioma de destino");
    fireEvent.change(targetSelect, { target: { value: "fr" } });
    fireEvent.click(translateBtn);

    await waitFor(() => {
      expect(screen.getByTestId("translation-output")).toHaveTextContent(
        "Bonjour le monde.",
      );
    });
    expect(screen.getByTestId("pivot-route-indicator")).toHaveTextContent(
      "Español → Inglés → Francés",
    );
  });

  it("displays uncertainty banner for short/ambiguous text and allows manual selection", async () => {
    render(<App />);

    const textarea = screen.getByLabelText(
      "Texto original para detectar idioma y traducir",
    );
    fireEvent.change(textarea, { target: { value: "Buenos días" } });

    await waitFor(() => {
      expect(
        screen.getByTestId("detection-uncertainty-banner"),
      ).toBeInTheDocument();
    });

    const badge = screen.getByTestId("detected-language-badge");
    expect(badge).toHaveAttribute("data-status", "uncertain");
    expect(badge).toHaveTextContent(/Detección probable: Español/i);
    expect(badge).not.toHaveTextContent("100%");

    const manualCandidateBtn = screen.getByRole("button", {
      name: /Usar Español/i,
    });
    fireEvent.click(manualCandidateBtn);

    expect(screen.getByTestId("detected-language-badge")).toHaveTextContent(
      "Idioma seleccionado: Español",
    );
  });

  it("shows undetermined state for single short word 'Hello' and allows manual source selection to translate", async () => {
    render(<App />);

    const textarea = screen.getByLabelText(
      "Texto original para detectar idioma y traducir",
    );
    fireEvent.change(textarea, { target: { value: "Hello" } });

    await waitFor(() => {
      expect(
        screen.getByTestId("detection-undetermined-banner"),
      ).toBeInTheDocument();
    });

    const badge = screen.getByTestId("detected-language-badge");
    expect(badge).toHaveAttribute("data-status", "undetermined");
    expect(badge).toHaveTextContent("No se puede determinar con seguridad");
    expect(badge).not.toHaveTextContent("Italiano");
    expect(badge).not.toHaveTextContent("100%");

    // User manually selects English as source language and Spanish as target
    const sourceSelect = screen.getByLabelText("Idioma de origen");
    fireEvent.change(sourceSelect, { target: { value: "en" } });

    const targetSelect = screen.getByLabelText("Idioma de destino");
    fireEvent.change(targetSelect, { target: { value: "es" } });

    expect(screen.queryByTestId("detection-undetermined-banner")).toBeNull();
    expect(screen.getByTestId("detected-language-badge")).toHaveTextContent(
      "Idioma seleccionado: Inglés",
    );

    fireEvent.click(screen.getByTestId("translate-submit-button"));

    await waitFor(() => {
      expect(screen.getByTestId("translation-output")).toHaveTextContent("Hola");
    });
  });

  it("supports selecting example phrases, swapping languages, clearing, and error display", async () => {
    render(<App />);

    // Click an example phrase card
    const exampleButtons = screen.getAllByRole("listitem");
    fireEvent.click(exampleButtons[0]);

    const textarea = screen.getByLabelText(
      "Texto original para detectar idioma y traducir",
    ) as HTMLTextAreaElement;
    expect(textarea.value.length).toBeGreaterThan(20);

    await waitFor(() => {
      expect(screen.getByTestId("detected-language-badge")).toHaveTextContent(
        "Español",
      );
    });

    // Swap languages
    const swapBtn = screen.getByLabelText(
      "Intercambiar idioma de origen y destino",
    );
    expect(swapBtn).not.toBeDisabled();
    fireEvent.click(swapBtn);

    // Clear fields
    const clearBtn = screen.getByLabelText(
      "Limpiar texto original y traducción",
    );
    fireEvent.click(clearBtn);
    expect(textarea.value).toBe("");

    // Trigger backend translation error
    fireEvent.change(textarea, { target: { value: "TRIGGER_ERROR" } });
    fireEvent.click(screen.getByTestId("translate-submit-button"));

    await waitFor(() => {
      expect(screen.getByTestId("translation-error-banner")).toHaveTextContent(
        "El par de traducción solicitado no está disponible.",
      );
    });
  });
});
