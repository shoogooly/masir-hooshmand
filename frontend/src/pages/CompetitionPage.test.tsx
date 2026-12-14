import {MemoryRouter} from 'react-router-dom'
// @vitest-environment jsdom
import {QueryClient,QueryClientProvider} from '@tanstack/react-query'
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {afterEach,expect,test,vi} from 'vitest'
import CompetitionPage, {CompetitionHistoryPage} from './CompetitionPage'
import {api} from '../api'

vi.mock('../api',()=>({api:vi.fn()}))
afterEach(()=>{cleanup();vi.clearAllMocks()})
test('registers a username and switches between start and pause using server time',async()=>{
 // jsdom does not implement SVG path geometry.
 const createElementNS=document.createElementNS.bind(document)
 const svgFactory=vi.spyOn(document,'createElementNS').mockImplementation((namespace,tag)=>{
  const element=createElementNS(namespace,tag)
  if(tag==='path')Object.assign(element,{getTotalLength:()=>600,getPointAtLength:()=>({x:0,y:0})})
  return element
 })
 let running=false
 let username=''
 vi.mocked(api).mockImplementation(async(path,options)=>{
  if(path.includes('leaderboard'))return {active_usernames:['reader_one','reader_two'],rows:[{username:'anonymous_peer',seconds:3661,is_me:false}]} as never
  if(path.endsWith('/username'))username=JSON.parse(String(options?.body)).username
  if(path.endsWith('/start'))running=true
  if(path.endsWith('/pause'))running=false
  return {username,running,session_seconds:120,server_time:new Date().toISOString()} as never
 })
 const client=new QueryClient({defaultOptions:{queries:{retry:false},mutations:{retry:false}}})
 render(<QueryClientProvider client={client}><MemoryRouter><CompetitionPage/></MemoryRouter></QueryClientProvider>)
 expect(await screen.findByText('anonymous_peer')).toBeTruthy()
 const orbit=await screen.findByRole('img',{name:'۲ نفر در حال مطالعه'})
 expect(document.querySelector('iframe')).toBeNull()
 const tracks=orbit.shadowRoot!.querySelectorAll('path')
 svgFactory.mockRestore()
 expect(tracks).toHaveLength(4)
 for(const track of tracks) expect(track.getAttribute('d')?.match(/Q/g)).toHaveLength(6)
 await waitFor(()=>expect(orbit.shadowRoot?.querySelector('strong')?.textContent).toBe('۲'))
 expect(orbit.shadowRoot?.textContent).toContain('reader_one')
 expect(orbit.shadowRoot?.textContent).toContain('reader_two')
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

test('history shows school-year records, past winners and monthly selection',async()=>{
 vi.mocked(api).mockResolvedValue({
  academic_year:'1405–1406',records:[{username:'record_holder',seconds:36000,is_me:false,label:'هفتهٔ رکورد'}],
  periods:[{label:'هفتهٔ گذشته',rows:[{username:'weekly_winner',seconds:7200,is_me:false}]}]
 } as never)
 const client=new QueryClient({defaultOptions:{queries:{retry:false}}})
 render(<QueryClientProvider client={client}><MemoryRouter><CompetitionHistoryPage/></MemoryRouter></QueryClientProvider>)
 expect(await screen.findByText('record_holder')).toBeTruthy()
 expect(screen.getByText('weekly_winner')).toBeTruthy()
 expect(screen.getAllByText('🥇')).toHaveLength(2)
 fireEvent.click(screen.getByRole('button',{name:'ماهانه'}))
 await waitFor(()=>expect(vi.mocked(api).mock.calls.some(([path])=>path.endsWith('history?period=monthly'))).toBe(true))
 expect(screen.getByRole('link',{name:'بازگشت به رقابت'}).getAttribute('href')).toBe('/app/student/competition')
})
