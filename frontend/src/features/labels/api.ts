import { useMutation } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { LabelMode } from '@/lib/types'

export type LabelRow = {
  variant: number
  product_name: string
  article_no: string
  size: string
  color: string
  unit: string
  allow_decimal: boolean
  price: string
  sku: string
  barcode: string
  stock: string
  copies: number
}

export type LabelSheet = {
  store_name: string
  label_mode: LabelMode
  show_sku: boolean
  lines: LabelRow[]
}

export type LabelRequest = {
  lines?: Array<{ variant: number; copies?: number | null }>
  products?: number[]
}

/** Label data for variants/products. Copies default to stock (pieces) or 1 (meter/yard). */
export function useLabelSheet() {
  return useMutation({
    mutationFn: (body: LabelRequest) => api.post<LabelSheet>('/catalog/labels/', body),
  })
}

/** Link to the label screen with chosen variants and copies (e.g. after receiving stock). */
export function labelsLink(lines: Array<{ variant: number; copies?: number }>): string {
  const params = new URLSearchParams()
  params.set('variants', lines.map((l) => l.variant).join(','))
  if (lines.some((l) => l.copies !== undefined)) {
    params.set('copies', lines.map((l) => l.copies ?? '').join(','))
  }
  return `/products/labels?${params.toString()}`
}

/** Read `?variants=1,2&copies=3,` or `?product=5` back into a request. */
export function requestFromParams(params: URLSearchParams): LabelRequest | null {
  const product = Number(params.get('product'))
  const ids = (params.get('variants') ?? '')
    .split(',')
    .map(Number)
    .filter((n) => Number.isInteger(n) && n > 0)
  const copies = (params.get('copies') ?? '').split(',')
  if (!ids.length && !(product > 0)) return null
  return {
    lines: ids.map((variant, i) => {
      const raw = copies[i]
      const n = raw === undefined || raw === '' ? null : Number(raw)
      return { variant, copies: n !== null && Number.isInteger(n) && n >= 0 ? Math.min(n, 500) : null }
    }),
    products: product > 0 ? [product] : [],
  }
}
