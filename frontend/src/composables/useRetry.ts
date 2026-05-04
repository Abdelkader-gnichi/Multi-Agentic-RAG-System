export interface RetryOptions {
  maxAttempts?: number
  baseDelay?: number
  shouldRetry?: (error: unknown) => boolean
  onRetry?: (attempt: number, error: unknown) => void
}

export async function withRetry<T>(
  fn: () => Promise<T>,
  opts: RetryOptions = {},
): Promise<T> {
  const {
    maxAttempts = 3,
    baseDelay = 1000,
    shouldRetry = isRetryable,
    onRetry,
  } = opts

  let lastError: unknown
  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
      return await fn()
    } catch (err) {
      lastError = err
      if (attempt === maxAttempts || !shouldRetry(err)) throw err
      onRetry?.(attempt, err)
      await delay(baseDelay * 2 ** (attempt - 1))
    }
  }
  throw lastError
}

function isRetryable(error: unknown): boolean {
  if (error instanceof Error) {
    const msg = error.message.toLowerCase()
    // Retry on network errors and 5xx, not on 4xx
    if (msg.includes('network') || msg.includes('timeout') || msg.includes('server')) return true
  }
  return false
}

function delay(ms: number): Promise<void> {
  return new Promise(resolve => setTimeout(resolve, ms))
}
