// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, expect, test, vi } from 'vitest'
import MobileDownloadPage, { MobileWelcome } from './MobileDownloadPage'
import { auth } from '../api'

vi.mock('../api', () => ({ auth: { me: vi.fn() } }))

afterEach(() => {
  cleanup()
  sessionStorage.clear()
  vi.unstubAllGlobals()
  vi.clearAllMocks()
  Reflect.deleteProperty(navigator, 'standalone')
})

function openAt(path: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(<QueryClientProvider client={client}><MemoryRouter initialEntries={[path]}><Routes>
    <Route path="/mobile" element={<MobileDownloadPage />} />
    <Route path="/mobile/iphone" element={<MobileDownloadPage iphone />} />
    <Route path="/mobile/start" element={<MobileWelcome />} />
    <Route path="/app" element={<h1>پنل مهیاد</h1>} />
  </Routes></MemoryRouter></QueryClientProvider>)
}

test('offers the signed Android release and the iPhone installation guide', () => {
  openAt('/mobile')
  const download=screen.getByRole('link', { name: /دانلود نسخه آندروید/ })
  expect(download.getAttribute('href')).toBe('/downloads/Mahyaad-1.10.apk?build=44&asset=755ce45d')
  expect(download.hasAttribute('download')).toBe(true)
  fireEvent.click(screen.getByRole('link', { name: 'دانلود نسخه آیفون (وب‌اپ)' }))
  for (const instruction of ['Share', 'Add to Home Screen', 'Open as Web App', 'Add']) {
    expect(screen.getByText(instruction)).toBeTruthy()
  }
})

test('opening from the iPhone home screen shows both login roles when signed out', async () => {
  Object.defineProperty(navigator, 'standalone', { value: true, configurable: true })
  vi.mocked(auth.me).mockRejectedValue(new Error('ابتدا وارد شوید'))
  openAt('/mobile/iphone')
  expect((await screen.findByRole('link', { name: 'ورود دانش‌آموز' })).getAttribute('href')).toBe('/login?mobile=student')
  expect(screen.getByRole('link', { name: 'ورود مشاور' }).getAttribute('href')).toBe('/login?mobile=advisor')
})
