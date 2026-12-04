/**
 * Code 128 barcode encoder (no library): text → bar/space module pattern.
 * Digits-only text uses Code C (two digits per symbol, shorter label); anything else uses Code B.
 * The scanner reads it back as the same text (docs/ARCHITECTURE.md: labels).
 */

// Symbol patterns 0..105 ("1" = bar module, "0" = space module), 11 modules each.
const PATTERNS = [
  '11011001100',
  '11001101100',
  '11001100110',
  '10010011000',
  '10010001100',
  '10001001100',
  '10011001000',
  '10011000100',
  '10001100100',
  '11001001000',
  '11001000100',
  '11000100100',
  '10110011100',
  '10011011100',
  '10011001110',
  '10111001100',
  '10011101100',
  '10011100110',
  '11001110010',
  '11001011100',
  '11001001110',
  '11011100100',
  '11001110100',
  '11101101110',
  '11101001100',
  '11100101100',
  '11100100110',
  '11101100100',
  '11100110100',
  '11100110010',
  '11011011000',
  '11011000110',
  '11000110110',
  '10100011000',
  '10001011000',
  '10001000110',
  '10110001000',
  '10001101000',
  '10001100010',
  '11010001000',
  '11000101000',
  '11000100010',
  '10110111000',
  '10110001110',
  '10001101110',
  '10111011000',
  '10111000110',
  '10001110110',
  '11101110110',
  '11010001110',
  '11000101110',
  '11011101000',
  '11011100010',
  '11011101110',
  '11101011000',
  '11101000110',
  '11100010110',
  '11101101000',
  '11101100010',
  '11100011010',
  '11101111010',
  '11001000010',
  '11110001010',
  '10100110000',
  '10100001100',
  '10010110000',
  '10010000110',
  '10000101100',
  '10000100110',
  '10110010000',
  '10110000100',
  '10011010000',
  '10011000010',
  '10000110100',
  '10000110010',
  '11000010010',
  '11001010000',
  '11110111010',
  '11000010100',
  '10001111010',
  '10100111100',
  '10010111100',
  '10010011110',
  '10111100100',
  '10011110100',
  '10011110010',
  '11110100100',
  '11110010100',
  '11110010010',
  '11011011110',
  '11011110110',
  '11110110110',
  '10101111000',
  '10100011110',
  '10001011110',
  '10111101000',
  '10111100010',
  '11110101000',
  '11110100010',
  '10111011110',
  '10111101110',
  '11101011110',
  '11110101110',
  '11010000100',
  '11010010000',
  '11010011100',
]
const STOP = '1100011101011'
const START_B = 104
const START_C = 105
const CODE_B = 100

/** Code B covers printable ASCII 32..126. */
export function canEncode(text: string): boolean {
  return text.length > 0 && /^[\x20-\x7e]+$/.test(text)
}

/** Symbol values (start, data, checksum not included). */
export function code128Values(text: string): number[] {
  if (!canEncode(text)) throw new Error('This code cannot be printed as a barcode.')
  const digitsOnly = /^\d+$/.test(text)
  if (digitsOnly && text.length >= 4) {
    const even = text.length - (text.length % 2)
    const values = [START_C]
    for (let i = 0; i < even; i += 2) values.push(Number(text.slice(i, i + 2)))
    if (even < text.length) values.push(CODE_B, text.charCodeAt(even) - 32)
    return values
  }
  return [START_B, ...[...text].map((ch) => ch.charCodeAt(0) - 32)]
}

/** Full module pattern: start + data + checksum + stop (with final bar). */
export function code128Pattern(text: string): string {
  const values = code128Values(text)
  const check = values.reduce((sum, v, i) => sum + v * (i === 0 ? 1 : i), 0) % 103
  return [...values, check].map((v) => PATTERNS[v]).join('') + STOP
}

/** Bars as [x, width] in modules, for drawing with SVG rects. */
export function barRects(pattern: string): Array<[number, number]> {
  const rects: Array<[number, number]> = []
  let i = 0
  while (i < pattern.length) {
    if (pattern[i] === '1') {
      let j = i
      while (pattern[j] === '1') j++
      rects.push([i, j - i])
      i = j
    } else i++
  }
  return rects
}
