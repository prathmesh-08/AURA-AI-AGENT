export type ApiErrorPayload = {
  detail?: unknown;
  message?: unknown;
  error?: {
    message?: unknown;
  };
};

export function getApiErrorMessage(
  payload: ApiErrorPayload,
  fallback = "Request failed.",
): string {
  if (
    typeof payload.error?.message === "string" &&
    payload.error.message.trim()
  ) {
    return payload.error.message;
  }
  if (typeof payload.detail === "string" && payload.detail.trim()) {
    return payload.detail;
  }
  if (typeof payload.message === "string" && payload.message.trim()) {
    return payload.message;
  }
  return fallback;
}
