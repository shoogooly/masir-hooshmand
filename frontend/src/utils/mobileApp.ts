export function isStandalone() {
  const ios = navigator as Navigator & { standalone?: boolean }
  return ios.standalone === true || window.matchMedia?.('(display-mode: standalone)')?.matches === true
}

export function isMobileApp() {
  return isStandalone() || sessionStorage.getItem('mahyaad-mobile') === '1' ||
    window.matchMedia?.('(max-width: 760px) and (pointer: coarse)')?.matches === true
}

