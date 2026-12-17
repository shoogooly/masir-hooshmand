// @vitest-environment jsdom
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {QueryClient,QueryClientProvider} from '@tanstack/react-query'
import {afterEach,expect,test,vi} from 'vitest'
import AdminStudentManagementPage from './AdminStudentManagementPage'
import {api} from '../api'

vi.mock('../api',()=>({api:vi.fn()}))
afterEach(()=>{cleanup();vi.restoreAllMocks()})

test('loads the selected student billing mode and only submits changes after confirmation',async()=>{
 const students=['full','site_only'].map((mode,index)=>({
  id:String(index),full_name:'نام '+index,phone:'0912000000'+index,
  status:'active',renewal_billing_mode:mode,profile:{}
 }))
 const requests:Record<string,string>[]=[]
 vi.mocked(api).mockImplementation(async(path,options)=>{
  if(path==='/admin/students')return students
  if(path==='/admin/students/1/profile'){
   const body=JSON.parse(String(options?.body))
   requests.push(body)
   return {...students[1],...body}
  }
  return {advisors:[]}
 })
 const client=new QueryClient()
 render(<QueryClientProvider client={client}><AdminStudentManagementPage/></QueryClientProvider>)
 const mode=()=>screen.getByRole<HTMLSelectElement>('combobox',{name:'نوع محاسبه هزینه'})
 fireEvent.click(await screen.findByText('نام 0'))
 expect(mode().value).toBe('full')
 fireEvent.click(screen.getByText('نام 1'))
 expect(mode().value).toBe('site_only')
 const save=screen.getByRole('button',{name:'ذخیره اطلاعات دانش‌آموز'})
 const confirm=vi.spyOn(window,'confirm').mockReturnValue(false)
 fireEvent.change(mode(),{target:{value:'full'}})
 fireEvent.click(save)
 expect(confirm).toHaveBeenCalledOnce()
 expect(requests).toHaveLength(0)
 confirm.mockReturnValue(true)
 fireEvent.click(save)
 await waitFor(()=>expect(requests[0]?.renewal_billing_mode).toBe('full'))
 client.clear()
})
