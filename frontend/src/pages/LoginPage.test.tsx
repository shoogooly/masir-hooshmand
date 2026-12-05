// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { afterEach, expect, test, vi } from 'vitest'
import LoginPage from './LoginPage'
import { auth } from '../api'
import { isMobileApp } from '../utils/mobileApp'

afterEach(()=>{cleanup();sessionStorage.clear();vi.unstubAllGlobals()})

test('site login keeps the original panels on mobile and clears a previous web app session',()=>{
 vi.stubGlobal('matchMedia', (query:string)=>({matches:query.includes('max-width'),media:query}))
 sessionStorage.setItem('mahyaad-mobile','1')
 render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={['/login']}><LoginPage/></MemoryRouter></QueryClientProvider>)
 expect(sessionStorage.getItem('mahyaad-mobile')).toBe('site')
 expect(isMobileApp()).toBe(false)
})

test('web app role login enables the mobile panels',()=>{
 render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={['/login?mobile=advisor']}><LoginPage/></MemoryRouter></QueryClientProvider>)
 expect(isMobileApp()).toBe(true)
})

test('ordinary website submit overrides a previous mobile mode',async()=>{
 vi.spyOn(auth,'login').mockResolvedValue({user:{id:'advisor-1',phone:'09120000002',full_name:'مشاور',role:'advisor',status:'active'}} as Awaited<ReturnType<typeof auth.login>>)
 render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={['/login']}><LoginPage/></MemoryRouter></QueryClientProvider>)
 sessionStorage.setItem('mahyaad-mobile','1')
 fireEvent.change(screen.getByPlaceholderText('09123456789'),{target:{value:'09120000002'}})
 fireEvent.change(screen.getByLabelText('رمز عبور'),{target:{value:'TestPass123'}})
 fireEvent.click(screen.getByRole('button',{name:'ورود به حساب'}))
 await waitFor(()=>expect(sessionStorage.getItem('mahyaad-mobile')).toBe('site'))
 expect(isMobileApp()).toBe(false)
})