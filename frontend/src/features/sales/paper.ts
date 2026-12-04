import type { PaperSize } from './components/BillDocument'

const KEY = 'stockpulse.billPaper'

/** Remembered bill paper size on this computer (A4 or A5). */
export function getPaper(): PaperSize {
  try {
    return localStorage.getItem(KEY) === 'a4' ? 'a4' : 'a5'
  } catch {
    return 'a5'
  }
}

export function setPaper(paper: PaperSize) {
  try {
    localStorage.setItem(KEY, paper)
  } catch {
    // storage blocked: keep the choice for this page only
  }
}
