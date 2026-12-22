// @vitest-environment jsdom
import {cleanup,fireEvent,render,screen,within,waitFor} from '@testing-library/react'
import {QueryClient,QueryClientProvider} from '@tanstack/react-query'
import {MemoryRouter} from 'react-router-dom'
import {afterEach,expect,test,vi} from 'vitest'
import {api} from '../api'
import AdminSubscriptionSettingsPage from './AdminSubscriptionSettingsPage'
import RenewalPage from './RenewalPage'

vi.mock('../api',()=>({api:vi.fn(),auth:{}}))
afterEach(()=>{cleanup();vi.clearAllMocks()})
const plan={id:'one',name:'اشتراک از الان تا پایان سال تحصیلی',period:'yearly',price:8000,referral_price:4000,active:true,features:[]}
function show(page:React.ReactNode){
  render(<MemoryRouter><QueryClientProvider client={new QueryClient()}>{page}</QueryClientProvider></MemoryRouter>)
}

test('annual settings submit independent daily and fixed prices',async()=>{
  vi.mocked(api).mockImplementation(async path=>path==='/admin/finance'?{plans:[plan]} as never:[] as never)
  show(<AdminSubscriptionSettingsPage/>)
  const group=within(await screen.findByRole('group',{name:'معرفی‌شده توسط مشاور'}))
  fireEvent.change(group.getByLabelText('روش محاسبه'),{target:{value:'daily'}})
  fireEvent.change(group.getByLabelText('هزینه هر روز (تومان)'),{target:{value:'1200'}})
  expect(group.getByText(/۱٬۲۰۰ تومان/)).toBeTruthy()
  fireEvent.click(screen.getByText('ذخیره تعرفه'))
  await waitFor(()=>expect(api).toHaveBeenCalledWith('/admin/subscription-plans/one',expect.anything()))
  const body=vi.mocked(api).mock.calls.find(([url])=>url==='/admin/subscription-plans/one')?.[1]?.body
  expect(JSON.parse(String(body))).toMatchObject({price:8000,annual_rates:{regular:{mode:'fixed'},referral:{mode:'daily',daily:1200}}})
})

test('referral renewal uses the referral date and availability',async()=>{
  const name='اشتراک از الان تا تاریخ (۱۵ تیر ۱۴۰۶)'
  vi.mocked(api).mockResolvedValue([{...plan,active:false,referral_name:name,referral_active:true}])
  show(<RenewalPage user={{id:'student',role:'student',status:'active',phone:'',full_name:'نمونه',renewal_billing_mode:'site_only'}}/>)
  expect((await screen.findByText('(۱۵ تیر ۱۴۰۶)')).tagName).toBe('SMALL')
  expect(screen.getByText(/۴٬۰۰۰ تومان/)).toBeTruthy()
  expect(screen.queryByText(plan.name)).toBeNull()
})

test('regular renewal shows the fixed cutoff in small type',async()=>{
  vi.mocked(api).mockResolvedValue([{...plan,name:plan.name+' (۳۱ خرداد ۱۴۰۶)'}])
  show(<RenewalPage user={{id:'student',role:'student',status:'active',phone:'',full_name:'نمونه'}}/>)
  const title=await screen.findByRole('heading',{name:/پایان سال تحصیلی/})
  expect(within(title).getByText('(۳۱ خرداد ۱۴۰۶)').tagName).toBe('SMALL')
})
