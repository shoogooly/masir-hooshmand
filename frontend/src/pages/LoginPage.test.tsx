// @vitest-environment jsdom
import { cleanup, render } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { afterEach, expect, test, vi } from 'vitest'
import LoginPage from './LoginPage'
import { isMobileApp } from '../utils/mobileApp'

afterEach(()=>{cleanup();sessionStorage.clear();vi.unstubAllGlobals()})

test('site login keeps the original panels on mobile and clears a previous web app session',()=>{
 vi.stubGlobal('matchMedia', (query:string)=>({matches:query.includes('max-width'),media:query}))
 sessionStorage.setItem('mahyaad-mobile','1')
 render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={['/login']}><LoginPage/></MemoryRouter></QueryClientProvider>)
 expect(sessionStorage.getItem('mahyaad-mobile')).toBeNull()
 expect(isMobileApp()).toBe(false)
})

test('web app role login enables the mobile panels',()=>{
 render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={['/login?mobile=advisor']}><LoginPage/></MemoryRouter></QueryClientProvider>)
 expect(isMobileApp()).toBe(true)
})
