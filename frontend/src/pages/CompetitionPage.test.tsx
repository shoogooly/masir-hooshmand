// @vitest-environment jsdom
import {QueryClient,QueryClientProvider} from '@tanstack/react-query'
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {afterEach,expect,test,vi} from 'vitest'
import CompetitionPage from './CompetitionPage'
import {api} from '../api'

vi.mock('../api',()=>({api:vi.fn()}))
afterEach(()=>{cleanup();vi.clearAllMocks()})
test('registers a username and switches between start and pause using server time',async()=>{
 let running=false
 let username=''
 vi.mocked(api).mockImplementation(async(path,options)=>{
  if(path.includes('leaderboard'))return {rows:[{username:'anonymous_peer',seconds:3661,is_me:false}]} as never
  if(path.endsWith('/username'))username=JSON.parse(String(options?.body)).username
  if(path.endsWith('/start'))running=true
  if(path.endsWith('/pause'))running=false
  return {username,running,session_seconds:120,server_time:new Date().toISOString()} as never
 })
 const client=new QueryClient({defaultOptions:{queries:{retry:false},mutations:{retry:false}}})
 render(<QueryClientProvider client={client}><CompetitionPage/></QueryClientProvider>)
 expect(await screen.findByText('anonymous_peer')).toBeTruthy()
 fireEvent.change(screen.getByLabelText('نام کاربری رقابت'),{target:{value:'my_username'}})
 fireEvent.click(screen.getByRole('button',{name:'ثبت نام کاربری'}))
 await waitFor(()=>expect(screen.getByRole('button',{name:'شروع'}).hasAttribute('disabled')).toBe(false))
 fireEvent.click(screen.getByRole('button',{name:'شروع'}))
 expect(await screen.findByRole('button',{name:'مکث'})).toBeTruthy()
 fireEvent.click(screen.getByRole('button',{name:'مکث'}))
 expect(await screen.findByRole('button',{name:'شروع'})).toBeTruthy()
 fireEvent.click(screen.getByRole('button',{name:'هفتگی'}))
 await waitFor(()=>expect(vi.mocked(api).mock.calls.some(([path])=>path.endsWith('period=weekly'))).toBe(true))
})
