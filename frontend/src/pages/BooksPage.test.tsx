// @vitest-environment jsdom
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {QueryClient,QueryClientProvider} from '@tanstack/react-query'
import {afterEach,expect,test,vi} from 'vitest'
import BooksPage from './BooksPage'
import {api} from '../api'
vi.mock('../api',()=>({api:vi.fn()}))
let client:QueryClient
const book={id:'b1',title:'فیزیک خیلی سبز',publication_year:1405,active:true,owned:false,topics:[{id:'t1',title:'حرکت‌شناسی',question_type:'test',question_count:100,completed:30,remaining:70,reserved:20,available:50}]}
afterEach(()=>{cleanup();client?.clear();vi.restoreAllMocks();vi.clearAllMocks()})
function show(mode:'admin'|'student'|'advisor',entry=book){
 vi.mocked(api).mockImplementation(async(path)=>path==='/academic-calendar/topics-catalog'?[] as never:[entry] as never)
 client=new QueryClient({defaultOptions:{queries:{retry:false},mutations:{retry:false}}})
 render(<QueryClientProvider client={client}><BooksPage mode={mode} studentId={mode==='advisor'?'s1':undefined}/></QueryClientProvider>)
}
test('student selection persists and topics expand inline',async()=>{
 show('student')
 fireEvent.click(await screen.findByRole('checkbox',{name:/این کتاب را دارم/}))
 await waitFor(()=>expect(api).toHaveBeenCalledWith('/books/b1/ownership',{method:'PUT',body:JSON.stringify({owned:true})}))
 const heading=screen.getByRole('button',{name:/فیزیک خیلی سبز/})
 fireEvent.click(heading);expect(screen.getByText('حرکت‌شناسی')).toBeTruthy();expect(screen.getByText('قابل برنامه‌ریزی')).toBeTruthy()
 fireEvent.click(heading);expect(screen.queryByText('حرکت‌شناسی')).toBeNull()
})
test('advisor can assign a catalog book and create a private book',async()=>{
 show('advisor');await screen.findByRole('button',{name:/فیزیک خیلی سبز/})
 expect(api).toHaveBeenCalledWith('/advisors/students/s1/books');expect(screen.queryByRole('checkbox')).toBeNull()
 fireEvent.click(screen.getByRole('button',{name:'افزودن به دانش‌آموز'}))
 await waitFor(()=>expect(api).toHaveBeenCalledWith('/advisors/students/s1/books/b1/ownership',{method:'PUT',body:JSON.stringify({owned:true})}))
 fireEvent.click(screen.getByRole('button',{name:'افزودن کتاب جدید'}))
 fireEvent.change(screen.getByLabelText('عنوان کتاب'),{target:{value:'کتاب اختصاصی'}})
 fireEvent.change(screen.getByLabelText('درس کتاب'),{target:{value:'فیزیک'}})
 fireEvent.change(screen.getByLabelText('پایه تحصیلی'),{target:{value:'یازدهم'}})
 fireEvent.change(screen.getByLabelText('سال انتشار'),{target:{value:'1405'}})
 fireEvent.click(screen.getByRole('button',{name:'افزودن کتاب'}))
 await waitFor(()=>expect(api).toHaveBeenCalledWith('/advisors/students/s1/books',{method:'POST',body:JSON.stringify({title:'کتاب اختصاصی',subject:'فیزیک',grade:'یازدهم',publication_year:1405,active:true})}))
})
test('admin creates books and topics with numeric inventory',async()=>{
 show('admin');await screen.findByRole('button',{name:/فیزیک خیلی سبز/})
 fireEvent.click(screen.getByRole('button',{name:'افزودن کتاب جدید'}))
 fireEvent.change(screen.getByLabelText('عنوان کتاب'),{target:{value:'زیست'}})
 fireEvent.change(screen.getByLabelText('درس کتاب'),{target:{value:'زیست'}})
 fireEvent.change(screen.getByLabelText('پایه تحصیلی'),{target:{value:'یازدهم'}})
 fireEvent.change(screen.getByLabelText('سال انتشار'),{target:{value:'1405'}})
 fireEvent.click(screen.getByRole('button',{name:'افزودن کتاب'}))
 await waitFor(()=>expect(api).toHaveBeenCalledWith('/books',{method:'POST',body:JSON.stringify({title:'زیست',subject:'زیست',grade:'یازدهم',publication_year:1405,active:true})}))
 fireEvent.click(screen.getByRole('button',{name:/فیزیک خیلی سبز/}))
 fireEvent.click(screen.getByRole('button',{name:'اضافه کردن مبحث'}))
 fireEvent.change(screen.getAllByLabelText('مبحث')[1],{target:{value:'دینامیک'}})
 fireEvent.change(screen.getAllByLabelText('تعداد سؤال')[1],{target:{value:'80'}})
 fireEvent.change(screen.getAllByLabelText('نوع سؤال')[1],{target:{value:'written'}})
 fireEvent.click(screen.getByRole('button',{name:'افزودن مبحث'}))
 await waitFor(()=>expect(api).toHaveBeenCalledWith('/books/b1/topics',{method:'POST',body:JSON.stringify({title:'دینامیک',chapter:'',question_count:80,question_type:'written'})}))
})

test('plus adds only a subtitle and new topics inherit the field without copying its value',async()=>{
 show('admin')
 fireEvent.click(await screen.findByRole('button',{name:/فیزیک خیلی سبز/}))
 expect(screen.queryByText('مبحث مرتبط از تقویم آموزشی')).toBeNull()
 fireEvent.change(screen.getByLabelText('فصل یا درس'),{target:{value:'درس ۱'}})
 fireEvent.click(screen.getByRole('button',{name:'افزودن زیرعنوان مبحث'}))
 expect(screen.getAllByLabelText('مبحث')).toHaveLength(1)
 fireEvent.change(screen.getByLabelText('زیرعنوان مبحث'),{target:{value:'شتاب'}})
 fireEvent.click(screen.getByRole('button',{name:'ذخیره مبحث'}))
 await waitFor(()=>expect(api).toHaveBeenCalledWith('/books/b1/topics/t1',{method:'PUT',body:JSON.stringify({title:'حرکت‌شناسی',chapter:'درس ۱',subtitle:'شتاب',question_count:100,question_type:'test'})}))
 fireEvent.click(screen.getByRole('button',{name:'اضافه کردن مبحث'}))
 expect(screen.getAllByLabelText('زیرعنوان مبحث').map(el=>(el as HTMLInputElement).value)).toEqual(['شتاب',''])
 fireEvent.click(screen.getByRole('button',{name:'انصراف'}))
 const confirm=vi.spyOn(window,'confirm').mockReturnValue(false)
 fireEvent.click(screen.getByRole('button',{name:'حذف کتاب'}))
 expect(api).not.toHaveBeenCalledWith('/books/b1',{method:'DELETE'})
 confirm.mockReturnValue(true)
 fireEvent.click(screen.getByRole('button',{name:'حذف مبحث'}))
 await waitFor(()=>expect(api).toHaveBeenCalledWith('/books/b1/topics/t1',{method:'DELETE'}))
 fireEvent.click(screen.getByRole('button',{name:'حذف کتاب'}))
 await waitFor(()=>expect(api).toHaveBeenCalledWith('/books/b1',{method:'DELETE'}))
})

test('saved subtitles enable the field for that book only',async()=>{
 const saved={...book,topics:[{...book.topics[0],subtitle:'شتاب'}]}
 const other={...book,id:'b2',title:'کتاب دیگر'}
 show('admin')
 await screen.findByRole('button',{name:/فیزیک خیلی سبز/})
 client.setQueryData(['books','admin',undefined],[saved,other])
 await screen.findByRole('button',{name:/کتاب دیگر/})
 fireEvent.click(screen.getByRole('button',{name:/فیزیک خیلی سبز/}))
 fireEvent.click(screen.getByRole('button',{name:'اضافه کردن مبحث'}))
 expect(screen.getAllByLabelText('زیرعنوان مبحث')).toHaveLength(2)
 fireEvent.click(screen.getByRole('button',{name:/کتاب دیگر/}))
 fireEvent.click(screen.getByRole('button',{name:'اضافه کردن مبحث'}))
 expect(screen.queryByLabelText('زیرعنوان مبحث')).toBeNull()
})

test('plus changes only the selected row when several drafts are open',async()=>{
 show('admin')
 fireEvent.click(await screen.findByRole('button',{name:/فیزیک خیلی سبز/}))
 const add=screen.getByRole('button',{name:'اضافه کردن مبحث'})
 fireEvent.click(add)
 fireEvent.click(add)
 fireEvent.click(screen.getAllByRole('button',{name:'افزودن زیرعنوان مبحث'})[1])
 expect(screen.getAllByLabelText('مبحث')).toHaveLength(3)
 expect(screen.getAllByLabelText('زیرعنوان مبحث')).toHaveLength(1)
 fireEvent.click(add)
 expect(screen.getAllByLabelText('زیرعنوان مبحث')).toHaveLength(2)
})

test.each(['admin','advisor','student'] as const)('shows searchable subject, grade and name for %s',async mode=>{
 const entry={...book,subject:'فیزیک',grade:'دهم',title:'فیزیک قلم چی'}
 show(mode,entry)
 expect(await screen.findByText('فیزیک دهم قلم چی')).toBeTruthy()
 fireEvent.change(screen.getByLabelText('جست‌وجوی کتاب'),{target:{value:'فیزیک دهم'}})
 expect(screen.getByText('فیزیک دهم قلم چی')).toBeTruthy()
})
