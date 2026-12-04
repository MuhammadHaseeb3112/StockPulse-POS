/**
 * Money and quantity display helpers.
 *
 * The API sends money and quantities as strings ("3700.00", "2.500"). We never turn them into
 * floats for saving; these helpers only format strings for the screen.
 */

const NUMBER_RE = /^-?\d+(\.\d+)?$/

function groupThousands(intPart: string): string {
  return intPart.replace(/\B(?=(\d{3})+(?!\d))/g, ',')
}

function splitDecimal(value: string, places: number): [string, string, boolean] {
  const trimmed = value.trim()
  const negative = trimmed.startsWith('-')
  const unsigned = negative ? trimmed.slice(1) : trimmed
  const [intPart, decPart = ''] = unsigned.split('.')
  return [intPart.replace(/^0+(?=\d)/, ''), decPart.padEnd(places, '0').slice(0, places), negative]
}

/** "3700.5" → "Rs 3,700.50". Invalid input → "—". */
export function formatMoney(value: string | null | undefined, { currency = 'Rs' } = {}): string {
  if (value === null || value === undefined || !NUMBER_RE.test(value.trim())) return '—'
  const [intPart, decPart, negative] = splitDecimal(value, 2)
  const isZero = /^0*$/.test(intPart + decPart)
  const sign = negative && !isZero ? '-' : ''
  return `${sign}${currency} ${groupThousands(intPart)}.${decPart}`
}

/**
 * "2.500" → "2.5", "3.000" → "3". Adds the unit short name when given: "2.5 m".
 */
export function formatQty(value: string | null | undefined, unit?: string): string {
  if (value === null || value === undefined || !NUMBER_RE.test(value.trim())) return '—'
  const [intPart, decPart, negative] = splitDecimal(value, 3)
  const dec = decPart.replace(/0+$/, '')
  const isZero = /^0*$/.test(intPart + decPart)
  const text = `${negative && !isZero ? '-' : ''}${groupThousands(intPart)}${dec ? `.${dec}` : ''}`
  return unit ? `${text} ${unit}` : text
}

/** Clean user typing into a valid decimal string with at most `places` decimals (or null). */
export function normalizeDecimalInput(raw: string, places: number): string | null {
  const cleaned = raw.replace(/,/g, '').trim()
  if (cleaned === '') return null
  const re = places > 0 ? new RegExp(`^\\d+(\\.\\d{0,${places}})?$`) : /^\d+$/
  if (!re.test(cleaned)) return null
  return cleaned.endsWith('.') ? cleaned.slice(0, -1) : cleaned
}
