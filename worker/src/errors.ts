/**
 * Structured API error hierarchy matching the queidiomaes JSON error envelope:
 * { "error": { "code": "...", "message": "...", "details": {} } }
 */

import type { ApiErrorResponse } from "./types";

export class ApiError extends Error {
  public readonly statusCode: number;
  public readonly code: string;
  public readonly details: Record<string, unknown>;

  constructor(
    statusCode: number,
    code: string,
    message: string,
    details: Record<string, unknown> = {},
  ) {
    super(message);
    this.name = "ApiError";
    this.statusCode = statusCode;
    this.code = code;
    this.details = details;
  }

  public toJSON(): ApiErrorResponse {
    return {
      error: {
        code: this.code,
        message: this.message,
        details: this.details,
      },
    };
  }
}

export class InvalidInputError extends ApiError {
  constructor(message: string, details: Record<string, unknown> = {}) {
    super(422, "VALIDATION_ERROR", message, details);
    this.name = "InvalidInputError";
  }
}

export class EmptyTextError extends ApiError {
  constructor(
    message = "El texto no puede estar vacío ni contener solo espacios en blanco.",
  ) {
    super(422, "EMPTY_TEXT", message);
    this.name = "EmptyTextError";
  }
}

export class TextTooLongError extends ApiError {
  constructor(maxLength: number, actualLength: number) {
    super(
      422,
      "TEXT_TOO_LONG",
      `El texto supera el límite permitido de ${maxLength} caracteres (recibidos: ${actualLength}).`,
      { max_length: maxLength, actual_length: actualLength },
    );
    this.name = "TextTooLongError";
  }
}

export class PayloadTooLargeError extends ApiError {
  constructor(maxBytes: number) {
    super(
      413,
      "PAYLOAD_TOO_LARGE",
      `La petición supera el tamaño máximo permitido (${maxBytes} bytes).`,
      { max_request_body_bytes: maxBytes },
    );
    this.name = "PayloadTooLargeError";
  }
}

export class InsufficientTextForDetectionError extends ApiError {
  constructor(
    message = "El texto no contiene suficientes letras o palabras para identificar un idioma.",
  ) {
    super(422, "INSUFFICIENT_TEXT_FOR_DETECTION", message);
    this.name = "InsufficientTextForDetectionError";
  }
}

export class UndeterminedLanguageError extends ApiError {
  constructor(
    message = "No se puede determinar con seguridad el idioma del texto porque es demasiado corto o ambiguo. Escribe más contexto o selecciona manualmente el idioma de origen para traducir.",
    details: Record<string, unknown> = {},
  ) {
    super(422, "UNDETERMINED_SOURCE_LANGUAGE", message, details);
    this.name = "UndeterminedLanguageError";
  }
}

export class UnsupportedLanguagePairError extends ApiError {
  constructor(
    sourceCode: string,
    targetCode: string,
    message?: string,
    details: Record<string, unknown> = {},
  ) {
    super(
      422,
      "UNSUPPORTED_LANGUAGE_PAIR",
      message ??
        `La traducción de '${sourceCode}' a '${targetCode}' no está disponible en el motor actual.`,
      { source_language: sourceCode, target_language: targetCode, ...details },
    );
    this.name = "UnsupportedLanguagePairError";
  }
}

export class TranslationQuotaExceededError extends ApiError {
  constructor(
    message = "Se ha alcanzado el límite diario gratuito de Cloudflare Workers AI (10.000 Neurons/día). El cupo se restablece automáticamente a las 00:00 UTC.",
  ) {
    super(429, "TRANSLATION_QUOTA_EXCEEDED", message, {
      provider: "cloudflare-workers-ai",
      daily_reset_utc: "00:00 UTC",
    });
    this.name = "TranslationQuotaExceededError";
  }
}

export class TranslationEngineUnavailableError extends ApiError {
  constructor(
    message = "El motor de traducción neuronal de Cloudflare Workers AI no está disponible en este entorno.",
  ) {
    super(503, "TRANSLATION_ENGINE_UNAVAILABLE", message);
    this.name = "TranslationEngineUnavailableError";
  }
}

export class TranslationServiceError extends ApiError {
  constructor(
    message = "No se pudo completar la traducción debido a un error interno del motor neuronal.",
  ) {
    super(502, "TRANSLATION_SERVICE_ERROR", message);
    this.name = "TranslationServiceError";
  }
}

export class InvalidJsonError extends ApiError {
  constructor(message = "El cuerpo de la petición debe ser un objeto JSON válido.") {
    super(400, "INVALID_JSON", message);
    this.name = "InvalidJsonError";
  }
}

export class MethodNotAllowedError extends ApiError {
  constructor(method: string, allowed: readonly string[]) {
    super(
      405,
      "METHOD_NOT_ALLOWED",
      `El método HTTP '${method}' no está permitido para esta ruta.`,
      { allowed_methods: allowed },
    );
    this.name = "MethodNotAllowedError";
  }
}

export class NotFoundError extends ApiError {
  constructor(path: string) {
    super(404, "NOT_FOUND", `La ruta '${path}' no existe.`);
    this.name = "NotFoundError";
  }
}
