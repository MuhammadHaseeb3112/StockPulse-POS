export type ToastItem = { id: number; message: string; tone: 'success' | 'error' }

let nextId = 1
let listeners: Array<(items: ToastItem[]) => void> = []
let items: ToastItem[] = []

function emit() {
  for (const listener of listeners) listener(items)
}

export function removeToast(id: number) {
  items = items.filter((t) => t.id !== id)
  emit()
}

/** Show a short message at the bottom of the screen. */
export function toast(message: string, tone: ToastItem['tone'] = 'success') {
  const id = nextId++
  items = [...items, { id, message, tone }].slice(-3)
  emit()
  window.setTimeout(() => removeToast(id), tone === 'error' ? 6000 : 3500)
}

export function subscribeToasts(listener: (items: ToastItem[]) => void): () => void {
  listeners.push(listener)
  listener(items)
  return () => {
    listeners = listeners.filter((l) => l !== listener)
  }
}
