// Rehberin sayfadaki öğeleri bulmak için kullandığı küçük yardımcılar

export const visible = (el: Element | null | undefined): el is HTMLElement =>
  !!el && el.getClientRects().length > 0 && getComputedStyle(el).visibility !== 'hidden'

/** Seçiciye uyan ve yazısı ifadeye uyan ilk görünür öğe */
export function byText(selector: string, text: RegExp): HTMLElement | null {
  for (const el of document.querySelectorAll(selector)) {
    if (visible(el) && text.test((el.textContent ?? '').trim())) return el as HTMLElement
  }
  return null
}

/** Yazısı ifadeye uyan en içteki görünür öğe (ör. bir başlık ya da durum yazısı) */
export function findText(text: RegExp): HTMLElement | null {
  if (!text.test(document.body.textContent ?? '')) return null
  let el: HTMLElement = document.body
  for (;;) {
    const child = Array.from(el.children).find(c => visible(c) && text.test(c.textContent ?? ''))
    if (!child) return el === document.body ? null : el
    el = child as HTMLElement
  }
}

/** Seçiciye uyan ilk görünür öğe */
export function first(selector: string): HTMLElement | null {
  for (const el of document.querySelectorAll(selector)) if (visible(el)) return el as HTMLElement
  return null
}

/** Öğeden yukarı çıkıp en az bu genişlikteki ilk kapsayıcıyı döndürür (ör. bir başlığın kartı) */
export function widen(el: Element | null, minWidth: number): HTMLElement | null {
  let cur = el as HTMLElement | null
  while (cur && cur !== document.body) {
    if (cur.getBoundingClientRect().width >= minWidth) return cur
    cur = cur.parentElement
  }
  return null
}

export const path = () => (typeof location === 'undefined' ? '' : location.pathname)
export const onPage = (p: string) => path() === p
