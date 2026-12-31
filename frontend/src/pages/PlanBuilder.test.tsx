// @vitest-environment jsdom
import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {QueryClient,QueryClientProvider} from '@tanstack/react-query'
import {afterEach,expect,test,vi} from 'vitest'
import {latestPublished,reportRows} from './PlannerInsights'
import type {WeeklyPlan} from '../types'

import {PlanBuilder,timelineIssues} from './OperationalPages'
import {api} from '../api'
import {exportPlanPdf} from '../utils/planPdf'
vi.mock('../utils/planPdf',()=>({exportPlanPdf:vi.fn()}))
vi.mock('../api',()=>({api:vi.fn(async(path:string)=>path==='/plans'?[]:null)}))
let client:QueryClient
afterEach(()=>{cleanup();client?.clear()})
function setup(){client=new QueryClient({defaultOptions:{queries:{retry:false}}});return render(<QueryClientProvider client={client}><PlanBuilder studentId="student"/></QueryClientProvider>)}
test('plan length defaults to seven and supports the full one to fourteen day range',()=>{
 const {container}=setup()
 const count=screen.getByRole<HTMLSelectElement>('combobox',{name:'تعداد روزهای برنامه'})
 const days=()=>Array.from(container.querySelectorAll('.timeline-editor-day header > span'),day=>day.textContent)
 expect(count.options).toHaveLength(14)
 expect(count.value).toBe('7')
 expect(days()).toHaveLength(7)
 fireEvent.change(count,{target:{value:'14'}})
 expect(new Set(days()).size).toBe(14)
 fireEvent.change(count,{target:{value:'1'}})
 expect(days()).toHaveLength(1)
})
function descriptionField(){return screen.getByRole('textbox',{name:'توضیحات بازه'})}
function descriptionText(){return descriptionField().textContent}
function editDescription(value:string){fireEvent.input(descriptionField(),{target:{textContent:value}})}

test('three description lines stay editable in the range and its actions stay beside it',()=>{
 const {container}=setup()
 fireEvent.click(screen.getAllByRole('button',{name:/افزودن بازه برای/})[0])
 editDescription('مطالعه\nتمرین\nمرور')
 expect(descriptionText()).toBe('مطالعه\nتمرین\nمرور')
 expect(screen.queryByRole('dialog')).toBeNull()
 const block=screen.getByRole('button',{name:/ویرایش بازه مطالعه/})
 expect(within(block).getByRole('button',{name:'حذف بازه'})).toBeTruthy()
 expect(within(block).getByRole('button',{name:'کپی بازه'})).toBeTruthy()
 expect(within(block).getByRole('button',{name:'رنگ بازه'})).toBeTruthy()
 expect(within(block).getByRole('button',{name:'کتاب بازه'})).toBeTruthy()
 expect(within(block).queryByRole('button',{name:'مباحث بازه'})).toBeNull()
 fireEvent.click(within(block).getByRole('button',{name:'حذف بازه'}))
 expect(screen.queryByRole('button',{name:/ویرایش بازه مطالعه/})).toBeNull()
 expect(container.querySelector('.range-inline-tools')).toBeNull()
})

test('range descriptions convert typed digits to Persian',()=>{
 const {container}=setup()
 fireEvent.click(screen.getAllByRole('button',{name:/افزودن بازه برای/})[0])
 editDescription('فصل 2\nتمرین ٣ و ۴')
 expect(descriptionText()).toBe('فصل ۲\nتمرین ۳ و ۴')
 expect(container.querySelector('.timeline-block')?.getAttribute('aria-label')).toBe('ویرایش بازه فصل ۲\nتمرین ۳ و ۴')
})

test('typing after Enter fills the third line and a fourth line is rejected',()=>{
 setup()
 fireEvent.click(screen.getAllByRole('button',{name:/افزودن بازه برای/})[0])
 editDescription('مطالعه\nتمرین')
 const field=descriptionField()
 window.getSelection()!.collapse(field,field.childNodes.length)
 fireEvent.keyDown(field,{key:'Enter'})
 expect(descriptionText()).toBe('مطالعه\nتمرین\n')
 fireEvent(field,new InputEvent('beforeinput',{inputType:'insertText',data:'مرور',cancelable:true}))
 expect(fireEvent.keyDown(field,{key:'Enter'})).toBe(false)
 window.getSelection()!.selectAllChildren(field)
 expect(window.getSelection()!.toString()).toBe('مطالعه\nتمرین\nمرور')
 expect(field.querySelectorAll('span')).toHaveLength(3)
 fireEvent.paste(field,{clipboardData:{getData:()=> 'فیزیک\nمرور\n۱۰ تست\nاضافی'}})
 expect(descriptionText()).toBe('فیزیک\nمرور\n۱۰ تست')
 window.getSelection()!.selectAllChildren(field)
 editDescription('')
 expect(descriptionText()).toBe('')
})

test('a manual range color can override and then restore its subject color',()=>{
 setup()
 fireEvent.click(screen.getAllByRole('button',{name:/افزودن بازه برای/})[0])
 editDescription('فیزیک و ریاضی')
 const block=screen.getByRole('button',{name:'ویرایش بازه فیزیک و ریاضی'})
 fireEvent.click(within(block).getByRole('button',{name:'رنگ بازه'}))
 const color=screen.getByLabelText('رنگ دلخواه بازه')
 fireEvent.change(color,{target:{value:'#ffff00'}})
 expect((block.querySelector('.timeline-inline-description') as HTMLElement).style.background).toBe('rgb(255, 255, 184)')
 fireEvent.click(screen.getByRole('button',{name:'رنگ خودکار درس'}))
 expect((block.querySelector('.timeline-inline-description') as HTMLElement).style.background).not.toBe('rgb(255, 255, 184)')
})

test.each([
 ['یازدهم',['دهم','یازدهم','دوازدهم']],
 ['هشتم',['هفتم','هشتم','نهم']]
])('topic picker groups final branches by grade for %s',async(studentGrade,grades)=>{
 const grade=grades[2]
 vi.mocked(api).mockImplementation(async(path)=>path.endsWith('/planner-topics')?[
  {id:'root',subject:'فیزیک',title:'فیزیک',path:'فیزیک',grade,major:'تجربی',calendar_title:'تقویم',used_count:0,depth:1,is_leaf:false},
  {id:'chapter',subject:'فیزیک',title:'فصل ۱',path:'فیزیک ← فصل ۱',grade,major:'تجربی',calendar_title:'تقویم',used_count:0,depth:2,is_leaf:false},
  {id:'leaf',subject:'فیزیک',title:'حرکت',path:'فیزیک ← فصل ۱ ← درس ۱ ← حرکت',grade,major:'تجربی',calendar_title:'تقویم',used_count:2,depth:4,is_leaf:true}
 ] as never:path.endsWith('/report')?{profile:{grade:studentGrade}} as never:path==='/plans'?[] as never:null as never)
 setup()
 fireEvent.click(screen.getAllByRole('button',{name:/افزودن بازه برای/})[0])
 editDescription('فیزیک')
 const block=screen.getByRole('button',{name:/ویرایش بازه فیزیک/})
 editDescription('فیزیک\nمرور')
 const open=()=>fireEvent.click(within(block).getByRole('button',{name:'کتاب بازه'}))
 open()
 const modal=within(screen.getByRole('dialog',{name:'انتخاب کتاب'}))
 await modal.findByRole('button',{name:grade})
 grades.forEach(g=>expect(modal.getByRole('button',{name:g})).toBeTruthy())
 fireEvent.click(modal.getByRole('button',{name:grade}))
 expect(await modal.findByText('فصل ۱، درس ۱، حرکت')).toBeTruthy()
 expect(modal.getByText('۲ بار')).toBeTruthy()
 expect(modal.queryByText('فصل ۱')).toBeNull()
 fireEvent.click(modal.getByRole('checkbox'))
 expect(descriptionText()).toBe('فیزیک\nمرور')
 fireEvent.click(modal.getByRole('button',{name:'ثبت در بازه'}))
 expect(descriptionText()).toBe('فیزیک\nمرور\nحرکت')
 editDescription('فیزیک\nمرور\nحرکت و تست')
 open()
 fireEvent.click(screen.getByRole('button',{name:grade}))
 expect(screen.getByRole('checkbox',{checked:true})).toBeTruthy()
 fireEvent.click(screen.getByRole('button',{name:'ثبت در بازه'}))
 expect(descriptionText()).toBe('فیزیک\nمرور\nحرکت و تست')
})

test.each([
 ['ریاضی یازدهم','ریاضی'],
 ['مرور فیزیک','فیزیک'],
 ['زیست',''],
 ['','ریاضی،فیزیک'],
 ['مرور مطالب','ریاضی،فیزیک'],
 ['ریاضی و فیزیک','ریاضی،فیزیک']
])('book list follows the current interval text "%s"',async(text,names)=>{
 const books=['ریاضی','فیزیک','شیمی'].map((subject,i)=>({id:String(i),subject,title:'قلم چی',grade:'دهم',active:true,owned:i!==2,topics:[]}))
 vi.mocked(api).mockImplementation(async path=>(path.endsWith('/books')?books:[]) as never)
 setup()
 fireEvent.click(screen.getAllByRole('button',{name:/افزودن بازه برای/})[0])
 if(text)editDescription(text)
 fireEvent.click(screen.getByRole('button',{name:'کتاب بازه'}))
 const modal=within(screen.getByRole('dialog',{name:'انتخاب کتاب'}))
 await waitFor(()=>expect(modal.queryAllByRole('button',{name:/قلم چی/}).map(b=>b.textContent)).toEqual(
  names?names.split('،').map(name=>name+' دهم قلم چی'):[]))
 if(!names)expect(modal.getByText('برای این درس کتابی ثبت نشده است.')).toBeTruthy()
})

test('combines owned book topics with calendar selections across back navigation',async()=>{
 const books=['تست','تمرین','متفرقه','مهمان'].map((title,i)=>({title,id:String(i),grade:i===2?'دهم':'',subject:i===2?'شیمی':'فیزیک',active:true,owned:i!==3,topics:[{title:'درس '+i,id:'t'+i}]}))
 vi.mocked(api).mockImplementation(async path=>path.endsWith('/books')?books as never:path.endsWith('/planner-topics')?[{id:'one',grade:'یازدهم',is_leaf:true,title:'حرکت',path:'حرکت',subject:'فیزیک'}] as never:path==='/plans'?[] as never:null as never)
 setup()
 fireEvent.click(screen.getAllByRole('button',{name:/افزودن بازه برای/})[0])
 editDescription('فیزیک')
 fireEvent.click(screen.getByRole('button',{name:'کتاب بازه'}))
 const modal=within(screen.getByRole('dialog',{name:'انتخاب کتاب'}))
 const click=async(name:string)=>fireEvent.click(await modal.findByRole('button',{name}))
 await click('یازدهم')
 fireEvent.click(await modal.findByRole('checkbox'))
 await click('بازگشت')
 expect(modal.queryByText('فیزیک مهمان')).toBeNull()
 expect(modal.queryByRole('button',{name:'شیمی دهم متفرقه'})).toBeNull()
 expect(modal.getByRole('button',{name:'فیزیک تمرین'})).toBeTruthy()
 await click('فیزیک تست')
 await click('سایر مباحث')
 fireEvent.click(modal.getByRole('checkbox'))
 fireEvent.change(modal.getByLabelText('تعداد سؤال درس 0'),{target:{value:'۱۰'}})
 await click('ثبت در بازه')
 expect(descriptionText()).toBe('فیزیک\nحرکت، درس ۰\n۱۰ تست، تست')
})

test('copy previous week keeps weekday assignments after changing the start date',async()=>{
 const plan={id:'previous',student_id:'student',title:'week',week_label:'week',status:'published',days:[],activities:[{id:'old',day:'شنبه',title:'Saturday lesson',subject:'ریاضی',start_time:'08:00',end_time:'09:00'}]}
 vi.mocked(api).mockImplementation(async(path:string)=>path==='/plans'?[plan]:null)
 const {container}=setup()
 await waitFor(()=>expect((screen.getByRole('button',{name:/کپی برنامه هفته قبل/}) as HTMLButtonElement).disabled).toBe(false))
 fireEvent.click(screen.getByRole('button',{name:/کپی برنامه هفته قبل/}))
 fireEvent.change(screen.getByRole('combobox',{name:'سال'}),{target:{value:'1405'}})
 fireEvent.change(screen.getByRole('combobox',{name:'ماه'}),{target:{value:'7'}})
 fireEvent.change(screen.getByRole('combobox',{name:'روز'}),{target:{value:'21'}})
 const rows=container.querySelectorAll('.timeline-editor-day')
 expect(rows[0].querySelector('header b')?.textContent).toBe('سه‌شنبه')
 const row=Array.from(rows).find(row=>row.querySelector('header b')?.textContent==='شنبه')!
 expect(within(row as HTMLElement).getByRole('button',{name:'ویرایش بازه Saturday lesson'})).toBeTruthy()
 expect(within(rows[0] as HTMLElement).queryByRole('button',{name:'ویرایش بازه Saturday lesson'})).toBeNull()
})
test('published ranges follow exact dates across weeks and preserve local deletions',async()=>{
 const plan=(student_id:string,status:string,published_at:string,title:string)=>({
  student_id,status,published_at,
  days:[{label:'سه‌شنبه',date:'۱۴۰۵/۰۷/۲۱'},{label:'سه‌شنبه',date:'1405/7/28',key:'day-7'}],
  activities:[{day:'سه‌شنبه',title,start_time:'07:00',end_time:'08:00'},
   {day:'day-7',title:'هفته دوم',start_time:'10:00',end_time:'09:00'}]
 })
 vi.mocked(api).mockImplementation(async(path:string)=>path==='/plans'?[
  plan('other','published','2026-10-04','دانش‌آموز دیگر'),
  plan('student','draft','2026-10-03','پیش‌نویس'),
  plan('student','published','2026-10-01','قدیمی'),
  plan('student','published','2026-10-02','جدید')
 ]:null)
 const {container}=setup()
 const change=(name:string,value:string)=>fireEvent.change(screen.getByRole('combobox',{name}),{target:{value}})
 change('سال','1405')
 change('ماه','7')
 change('روز','20')
 change('تعداد روزهای برنامه','10')
 const titles=()=>Array.from(container.querySelectorAll('.timeline-editor-day'),row=>
  row.querySelector('.timeline-block')?.getAttribute('aria-label')||'')
 await waitFor(()=>expect(titles()[1]).toBe('ویرایش بازه جدید'))
 expect(titles()[8]).toBe('ویرایش بازه هفته دوم')
 expect(titles().filter(Boolean)).toHaveLength(2)
 change('روز','21')
 expect(titles()[0]).toBe('ویرایش بازه جدید')
 expect(titles()[7]).toBe('ویرایش بازه هفته دوم')
 fireEvent.click(screen.getByRole('button',{name:'ذخیره و انتشار برنامه'}))
 expect(container.querySelectorAll('.timeline-block[aria-invalid="true"]')).toHaveLength(1)
 expect(container.querySelector('.timeline-block[aria-invalid="true"]')?.getAttribute('aria-label')).toBe('ویرایش بازه هفته دوم')
 const block=screen.getByRole('button',{name:'ویرایش بازه جدید'})
 fireEvent.click(within(block).getByRole('button',{name:'حذف بازه'}))
 change('تعداد روزهای برنامه','5')
 change('تعداد روزهای برنامه','10')
 expect(titles().filter(Boolean)).toEqual(['ویرایش بازه هفته دوم'])
})

test('only a failed publish marks an empty range and editing clears it',()=>{
 const {container}=setup()
 fireEvent.click(screen.getAllByRole('button',{name:/افزودن بازه برای/})[0])
 const invalid=()=>container.querySelectorAll('.timeline-block[aria-invalid="true"]')
 expect(invalid()).toHaveLength(0)
 const publish=screen.getByRole('button',{name:'ذخیره و انتشار برنامه'}) as HTMLButtonElement
 expect(publish.disabled).toBe(false)
 fireEvent.click(publish)
 expect(screen.getByRole('alert').textContent).toContain('توضیحات')
 expect(invalid()).toHaveLength(1)
 editDescription('تمرین')
 expect(invalid()).toHaveLength(0)
})

test('marks nested conflicts, unrelated errors and all allocations rejected by the server',()=>{
 const range={dayId:'sat',title:'تمرین',start:'08:00',end:'11:00'}
 const items=[
  {...range,id:'a'}, {...range,id:'b',end:'09:00'}, {...range,id:'c',start:'10:00'},
  {...range,id:'d',start:'11:00',end:'12:00'}, {...range,id:'e',dayId:'sun',title:''},
  {...range,id:'f',dayId:'mon',book_topic_id:'topic',book_question_count:20},
  {...range,id:'g',dayId:'tue',book_topic_id:'topic',book_question_count:30},
 ]
 const {issues}=timelineIssues(items,'08:00','24:00',false,{message:'موجودی کافی نیست',details:[{loc:['book_topic_id','topic']}]})
 expect([...issues.keys()].sort()).toEqual(['a','b','c','e','f','g'])
 expect(issues.get('f')).toContain('موجودی')
})

test('clock popover keeps both time fields and closes with the corner button',()=>{
 const {container}=setup()
 fireEvent.click(screen.getAllByRole('button',{name:/افزودن بازه برای/})[0])
 fireEvent.click(container.querySelector('.timeline-block small')!)
 const dialog=screen.getByRole('dialog')
 expect(dialog.classList.contains('compact-clock-panel')).toBe(true)
 expect(dialog.querySelectorAll('input')).toHaveLength(4)
 expect(within(dialog).queryByRole('button',{name:'بستن'})).toBeNull()
 fireEvent.click(within(dialog).getByRole('button',{name:'بستن پنجره ساعت'}))
 expect(screen.queryByRole('dialog')).toBeNull()
})

test('includes previously sent ranges in the visible table and ignores hidden days',async()=>{
 const posted=vi.fn()
 vi.mocked(api).mockImplementation(async(path,options)=>{
  if(path==='/plans'&&options?.method==='POST'){
   posted(JSON.parse(String(options.body)))
   return {id:'plan'}
  }
  return path==='/plans'?[]:null
 })
 client=new QueryClient({defaultOptions:{queries:{retry:false}}})
 const draft={status:'draft',draft_state:{dayCount:1,items:[
  {id:'a',dayId:'day-0',start:'08:00',end:'09:00',title:'قبلی'},
  {id:'b',dayId:'day-0',start:'09:00',end:'10:00',title:'تمرین'},
  {id:'c',dayId:'day-1',start:'08:00',end:'09:00',title:''},
 ]}}
 render(<QueryClientProvider client={client}><PlanBuilder studentId="student" initialPlan={draft as any}/></QueryClientProvider>)
 fireEvent.click(screen.getByRole('button',{name:'ذخیره و انتشار برنامه'}))
 await waitFor(()=>expect(posted).toHaveBeenCalledTimes(1))
 expect(posted.mock.calls[0][0].activities.map((a:{id:string})=>a.id)).toEqual(['a','b'])
})

test('failed preview notifies the advisor and permits retry without losing the draft',async()=>{
 setup()
 fireEvent.click(screen.getAllByRole('button',{name:/افزودن بازه برای/})[0])
 editDescription('تمرین')
 vi.mocked(exportPlanPdf).mockRejectedValueOnce(new Error('خطای آزمایشی'))
 const preview=screen.getByRole('button',{name:/دانلود PDF پیش‌نمایش/})
 fireEvent.click(preview)
 await waitFor(()=>expect(screen.getByRole('alert').textContent).toContain('خطای آزمایشی'))
 expect(descriptionText()).toBe('تمرین')
 fireEvent.click(preview)
 await waitFor(()=>expect(exportPlanPdf).toHaveBeenCalledTimes(2))
 expect(screen.queryByRole('alert')).toBeNull()
})

test('overlaps keep clock positions, can be selected and only block publication',()=>{
 const {container}=setup()
 const day=container.querySelector<HTMLElement>('.timeline-editor-day')!
 const add=within(day).getByRole('button',{name:/افزودن بازه برای/})
 fireEvent.click(add)
 editDescription('شیمی')
 const change=(name:string,value:string)=>fireEvent.change(within(day).getByLabelText(name),{target:{value}})
 change('شروع ساعت','08')
 change('شروع دقیقه','45')
 change('پایان ساعت','11')
 fireEvent.click(add)
 editDescription('ریاضی')
 const blocks=day.querySelectorAll<HTMLElement>('.timeline-block')
 expect(blocks).toHaveLength(2)
 expect(blocks[0].style.right).toBe('0%')
 expect(blocks[0].style.width).toBe('6.25%')
 expect(parseFloat(blocks[1].style.right)).toBeCloseTo(4.6875)
 expect(parseFloat(blocks[1].style.width)).toBeCloseTo(14.0625)
 expect(day.querySelectorAll('[aria-invalid=true]')).toHaveLength(0)
 fireEvent.click(screen.getByRole('button',{name:'ذخیره و انتشار برنامه'}))
 expect(screen.getByRole('alert').textContent).toContain('هم‌پوشانی')
 expect(day.querySelectorAll('.timeline-block[aria-invalid=true]')).toHaveLength(2)
 fireEvent.click(day.querySelector('.range-layers button')!)
 expect(blocks[0].style.zIndex).toBe('2')
 change('پایان بازه ساعت','08')
 change('پایان بازه دقیقه','45')
 expect(day.querySelectorAll('.timeline-block[aria-invalid=true]')).toHaveLength(0)
})

test('week follows dates and manual numbers and school exams belong to the selected student',async()=>{
 vi.mocked(api).mockImplementation(async(path,options)=>{
  if(path.endsWith('/next-plan-number'))return {number:8}
  if(path.endsWith('/school-exams'))return [{id:'exam',subject:'دینی',exam_date:'1405/09/26'}]
  if(path==='/plans')return options?.method==='POST'?{id:'p'}:[]
  return null
 })
 const {container}=setup()
 const change=(name:string,value:string)=>fireEvent.change(screen.getByLabelText(name),{target:{value}})
 change('سال','1405')
 change('ماه','9')
 change('روز','26')
 change('تعداد روزهای برنامه','2')
 const week=screen.getByLabelText<HTMLInputElement>('بازه هفته')
 expect(week.readOnly).toBe(true)
 expect(week.value).toBe('از ۱۴۰۵/۰۹/۲۶ تا ۱۴۰۵/۰۹/۲۷')
 await waitFor(()=>expect(container.querySelector('.timeline-editor-day .planner-exam')?.textContent).toBe('امتحان دینی'))
 expect(screen.getByLabelText<HTMLInputElement>('شماره برنامه').value).toBe('8')
 change('شماره برنامه','۱۰۰abc')
 expect(screen.getByLabelText<HTMLInputElement>('شماره برنامه').value).toBe('100')
 fireEvent.click(screen.getAllByRole('button',{name:/افزودن بازه برای/})[0])
 editDescription('تمرین')
 fireEvent.click(screen.getByRole('button',{name:'ذخیره و انتشار برنامه'}))
 await waitFor(()=>expect(api).toHaveBeenCalledWith('/plans/p/publish?publication_number=100',{method:'POST'}))
})

test('latest publication groups subjects by grade and colors completion at boundaries',()=>{
 const plan:WeeklyPlan={id:'p',title:'هفته',week_label:'',version:1,days:[],time_slots:[],student_id:'s',status:'published',published_at:'2026-03-01',activities:[
  {subject:'فیزیک',calendar_topic_ids:['a'],planned_minutes:30,actual_minutes:30,book_question_count:10,test_count:5},
  {subject:'فیزیک',calendar_topic_ids:['a'],planned_minutes:30,actual_minutes:30,book_question_count:10,test_count:5},
  {subject:'فیزیک',title:'فیزیک دوازدهم',planned_minutes:60,actual_minutes:46},
  {subject:'زیست',planned_minutes:60,actual_minutes:15},
  {subject:'شیمی',planned_minutes:60,actual_minutes:14},
  {subject:'ریاضی',planned_minutes:60,actual_minutes:120,book_question_count:10,test_count:0}
 ].map((row,i)=>({id:String(i),day:'شنبه',status:'completed',start_time:'08:00',end_time:'09:00',note:'',test_count:0,title:'',...row}))}
 expect(latestPublished([{...plan,published_at:'2026-01-01'},plan,{...plan,status:'draft',published_at:'2027-01-01'}],'s')).toBe(plan)
 const rows=reportRows({plan,grade:'دوازدهم',topics:[{id:'a',grade:'یازدهم'} as never],books:[]})
 expect(rows[0]).toMatchObject({name:'فیزیک یازدهم',minutes:60,actual:60,questions:20,reported:10,percent:75})
 expect(rows[1].name).toBe('فیزیک دوازدهم')
 expect(rows.map(r=>r.tone)).toEqual(['green','blue','yellow','red','green'])
})

test('chapter quantities survive back navigation and are sent individually',async()=>{
 const books=[{id:'b',active:true,owned:true,subject:'فیزیک',title:'جامع',topics:[
  {id:'a',chapter:'فصل ۱',title:'حرکت',question_count:120,assigned_questions:52,reported_questions:37,available:68},
  {id:'b',chapter:'گفتار ۲',title:'تکانه',question_count:60,available:60}
 ]}]
 vi.mocked(api).mockImplementation(async path=>(path.endsWith('/books')?books:[]) as never)
 setup()
 fireEvent.click(screen.getAllByRole('button',{name:/افزودن بازه برای/})[0])
 editDescription('فیزیک')
 fireEvent.click(screen.getByRole('button',{name:'کتاب بازه'}))
 const dialog=within(screen.getByRole('dialog',{name:'انتخاب کتاب'}))
 const click=async(name:string)=>fireEvent.click(await dialog.findByRole('button',{name}))
 await click('فیزیک جامع')
 await click('فصل ۱')
 expect(dialog.getAllByRole('cell').slice(0,3).map(cell=>cell.textContent)).toEqual(['۱۲۰','۵۲','۳۷'])
 fireEvent.click(dialog.getByRole('checkbox'))
 await click('ثبت در بازه')
 expect(dialog.getByRole('alert')).toBeTruthy()
 fireEvent.change(dialog.getByLabelText('تعداد سؤال حرکت'),{target:{value:'12'}})
 await click('بازگشت')
 await click('گفتار ۲')
 fireEvent.change(dialog.getByLabelText('تعداد سؤال تکانه'),{target:{value:'۸'}})
 await click('ثبت در بازه')
 expect(descriptionText()).toBe('فیزیک\nحرکت، تکانه\n۲۰ تست، جامع')
 fireEvent.click(screen.getByRole('button',{name:'ذخیره و انتشار برنامه'}))
 await waitFor(()=>expect(vi.mocked(api).mock.calls.some(([url,opts])=>url==='/plans'&&opts?.body&&
   JSON.stringify(JSON.parse(String(opts.body)).activities[0].book_allocations)===JSON.stringify([{topic_id:'a',count:12},{topic_id:'b',count:8}]))).toBe(true))
})

test('saving a book fills editable lines two and three even when only the count changes',async()=>{
 const books=[{id:'b',active:true,owned:true,subject:'فیزیک',grade:'یازدهم',title:'خیلی سبز',topics:[{id:'t',title:'تکانه',subtitle:'ضربه',question_type:'test',question_count:45,available:45}]}]
 vi.mocked(api).mockImplementation(async path=>(path.endsWith('/books')?books:[]) as never)
 setup()
 fireEvent.click(screen.getAllByRole('button',{name:/افزودن بازه برای/})[0])
 editDescription('فیزیک یازدهم')
 for(const count of ['10','15']){
  fireEvent.click(screen.getByRole('button',{name:'کتاب بازه'}))
  const dialog=within(screen.getByRole('dialog',{name:'انتخاب کتاب'}))
  fireEvent.click(await dialog.findByText('فیزیک یازدهم خیلی سبز'))
  fireEvent.click(dialog.getByText('سایر مباحث'))
  const checkbox=dialog.getByRole<HTMLInputElement>('checkbox')
  if(!checkbox.checked)fireEvent.click(checkbox)
  fireEvent.change(dialog.getByLabelText('تعداد سؤال تکانه · ضربه'),{target:{value:count}})
  fireEvent.click(dialog.getByText('ثبت در بازه'))
  expect(descriptionText()).toBe('فیزیک یازدهم\nتکانه · ضربه\n'+Number(count).toLocaleString('fa-IR')+' تست، خیلی سبز')
 }
 editDescription('فیزیک\nمرور تکانه\n۱۵ تست منتخب')
 expect(descriptionText()).toBe('فیزیک\nمرور تکانه\n۱۵ تست منتخب')
})


test('multi-subject blocks use the first lesson without requiring a manual choice',()=>{
 const title='فصل منطق ریاضی'
 const item={id:'a',dayId:'sat',title,start:'08:00',end:'09:00'}
 expect(timelineIssues([item],'08:00','24:00',false).issues.size).toBe(0)
 setup()
 fireEvent.click(screen.getAllByRole('button',{name:/افزودن بازه برای/})[0])
 editDescription(title)
 const block=screen.getByRole('button',{name:'ویرایش بازه '+title})
 const dot=block.querySelector('.range-color-dot') as HTMLElement
 expect(dot.style.background).toBe('rgb(101, 84, 154)')
 fireEvent.click(within(block).getByRole('button',{name:'رنگ بازه'}))
 const palette=within(screen.getByRole('dialog',{name:'رنگ بازه'}))
 fireEvent.click(palette.getByRole('button',{name:'ریاضی'}))
 expect(dot.style.background).toBe('rgb(181, 45, 64)')
 fireEvent.click(palette.getByRole('button',{name:'فیروزه‌ای متوسط'}))
 expect(dot.style.background).toBe('rgb(7, 153, 143)')
 fireEvent.click(palette.getByRole('button',{name:'رنگ خودکار درس'}))
 expect(dot.style.background).toBe('rgb(101, 84, 154)')
 fireEvent.click(palette.getByRole('button',{name:'انجام شد'}))
 expect(screen.queryByRole('dialog',{name:'رنگ بازه'})).toBeNull()
})

function undoEdit(target:HTMLElement|Window=window){
 fireEvent.keyDown(target,{key:'z',code:'KeyZ',ctrlKey:true})
}

test('undo restores deleted blocks, typing groups and addition in reverse order',()=>{
 const {container}=setup()
 fireEvent.click(screen.getAllByRole('button',{name:/افزودن بازه برای/})[0])
 editDescription('فی')
 editDescription('فیزیک')
 fireEvent.click(screen.getByRole('button',{name:'حذف بازه'}))
 expect(container.querySelector('.timeline-block')).toBeNull()
 undoEdit()
 expect(screen.getByRole('button',{name:'ویرایش بازه فیزیک'})).toBeTruthy()
 undoEdit()
 expect(container.querySelector('.timeline-block')?.getAttribute('data-label')).toBe('برنامه جدید')
 undoEdit()
 expect(container.querySelector('.timeline-block')).toBeNull()
})

test('undo works inside the description and restores the previous day count',()=>{
 setup()
 const count=screen.getByRole<HTMLSelectElement>('combobox',{name:'تعداد روزهای برنامه'})
 fireEvent.change(count,{target:{value:'2'}})
 fireEvent.click(screen.getAllByRole('button',{name:/افزودن بازه برای/})[0])
 editDescription('سلام')
 fireEvent.keyDown(descriptionField(),{key:'ظ',code:'KeyZ',ctrlKey:true})
 expect(descriptionText()).toBe('')
 undoEdit()
 undoEdit()
 expect(count.value).toBe('7')
})
