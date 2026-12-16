let pending: Promise<typeof import('./pdfEngine')> | undefined

// Background preparation and a click during loading share the same request.
export function loadPdfEngine() {
  pending ??= import('./pdfEngine').catch(() => {
    pending = undefined
    throw new Error('ابزار ساخت PDF بارگیری نشد. اتصال اینترنت را بررسی کنید و دوباره دانلود را بزنید. اگر مشکل ادامه داشت، پس از ذخیرهٔ تغییرات صفحه را تازه کنید.')
  })
  return pending
}

export function schedulePdfLoad() {
  const prepare = () => { void loadPdfEngine().catch(() => { /* Retry on demand. */ }) }
  if (typeof window.requestIdleCallback === 'function') {
    const id = window.requestIdleCallback(prepare, { timeout: 4000 })
    return () => window.cancelIdleCallback(id)
  }
  const id = window.setTimeout(prepare, 1200)
  return () => window.clearTimeout(id)
}
