export interface ValidationFieldError {
  path: string;
  message: string;
}

export interface ApiErrorBody {
  code?: string;
  message?: string;
  details?: {
    fields?: ValidationFieldError[];
    [key: string]: unknown;
  };
}

export class ApiError extends Error {
  code: string;
  status: number;
  details: ApiErrorBody["details"];

  constructor(code: string, message: string, status: number, details?: ApiErrorBody["details"]) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
    this.details = details;
  }
}

export const FRIENDLY_ERROR_MESSAGES: Record<string, string> = {
  NO_CURRENT_ACADEMIC_YEAR: "Please create and mark a current academic year in Academic Years first.",
  ENROLLMENT_NOT_ACTIVE: "This student's enrollment is not active for this operation.",
  STUDENT_NOT_ACTIVE: "This student is not active.",
  MONTHLY_INVOICE_EXISTS: "A non-cancelled monthly invoice already exists for this student and month.",
  ADMISSION_INVOICE_EXISTS: "An admission invoice already exists for this enrollment.",
  BOOK_NOT_IN_PACKAGE: "One or more excluded books do not belong to the selected package.",
  BOOK_WRONG_CLASS: "Selected book or package does not match the student's class.",
  BOOK_DEDUCTION_EXCEEDS_PACKAGE: "Excluded books exceed the package price. Uncheck fewer books or switch to Individual books.",
  INVOICE_TOTAL_NOT_POSITIVE: "Add at least one positive charge line before saving or issuing.",
  INVOICE_NOT_PAYABLE: "Only issued invoices can be paid.",
  INVOICE_ALREADY_PAID: "This invoice has already been paid.",
  PAYMENT_AMOUNT_MISMATCH: "Payment amount does not match the current invoice total. Refresh and try again.",
  INVOICE_IMMUTABLE: "Issued, paid, or cancelled invoices cannot be edited or deleted.",
  PROMOTION_TARGET_EXISTS: "Student already has an enrollment in the target academic year.",
  INVALID_STATUS_TRANSITION: "That status change is not allowed from the current state.",
  NOT_FOUND: "The requested record was not found.",
  CONFLICT: "This change conflicts with an existing record.",
  FUTURE_DATE_NOT_ALLOWED: "Attendance cannot be marked for future dates (see Settings).",
  VOICE_DISABLED: "Voice assistant is disabled. Enable it in Settings or use mouse and keyboard.",
  LOW_CONFIDENCE: "Speech recognition confidence was too low. Please repeat.",
  STALE_CONFIRMATION: "Form data changed after confirmation was requested. Please submit again.",
  NETWORK_ERROR: "Unable to reach the local backend service.",
};

export function getFriendlyErrorMessage(err: unknown): string {
  if (err instanceof ApiError) {
    return err.message || FRIENDLY_ERROR_MESSAGES[err.code] || "Request failed.";
  }
  if (err instanceof Error) {
    return err.message;
  }
  return "An unexpected error occurred.";
}

export function extractFieldErrors(err: unknown): ValidationFieldError[] {
  if (err instanceof ApiError && err.code === "VALIDATION_ERROR" && Array.isArray(err.details?.fields)) {
    return err.details.fields;
  }
  return [];
}
