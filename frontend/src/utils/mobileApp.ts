export function isStandalone() {
  const ios = navigator as Navigator & { standalone?: boolean }
  return ios.standalone === true || window.matchMedia?.('(display-mode: standalone)')?.matches === true
}

export function isMobileApp() {
  const mode = sessionStorage.getItem('mahyaad-mobile')
  return mode === '1' || (mode !== 'site' && isStandalone())
}

