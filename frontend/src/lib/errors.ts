import { ApiError, type FieldErrors } from './api'

/** First error message for a form field from an ApiError (or undefined). */
export function fieldError(error: unknown, field: string): string | undefined {
  if (!(error instanceof ApiError)) return undefined
  const value = (error.fields as FieldErrors)[field]
  if (Array.isArray(value)) return value[0]
  return undefined
}

/** Message to show in a toast or alert. */
export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message
  return 'Something went wrong. Please try again.'
}
