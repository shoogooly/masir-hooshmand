import {useEffect,useRef,useState} from 'react'
import {createPortal} from 'react-dom'
import {ArrowRight,BookOpen,CalendarDays,Check,ChevronLeft,GraduationCap,Search,X} from 'lucide-react'
import type {LibraryBook} from './BooksPage'
import './planner-topics.css'

export type PlannerTopic={id:string;subject:string;title:string;path:string;grade:string;major:string;calendar_title:string;used_count:number;depth:number;is_leaf:boolean}
type Choice={key:string;title:string;path:string;calendarId?:string;count?:number}
type Props={
  grades:string[];subject:string;books:LibraryBook[];topics:PlannerTopic[]
  item:{title:string;calendar_topic_ids?:string[];topicKeys?:string[]}
  onSave:(ids:string[],title:string,keys:string[])=>void
  onClose:()=>void
}
const fa=(n:number)=>n.toLocaleString('fa-IR')
const clean=(s:string)=>s.replace(/[\r\n]+/g,' ').trim()
const digits=(s:string)=>s.replace(/[۰-۹]/g,d=>String('۰۱۲۳۴۵۶۷۸۹'.indexOf(d)))

export default function PlannerTopics({grades,subject,books,topics,item,onSave,onClose}:Props){
  const dialog=useRef<HTMLDialogElement>(null)
  const [grade,setGrade]=useState('')
  const [source,setSource]=useState('')
  const [query,setQuery]=useState('')
  const [warning,setWarning]=useState('')
  const leaves=topics.filter(t=>t.is_leaf&&t.subject===subject)
  const calendar=leaves.map(t=>({key:'c:'+t.id,title:clean(t.title),calendarId:t.id,count:t.used_count,
    path:t.path.split(' ← ').slice(1).join('، ')||t.title,grade:t.grade}))
  const library=books.map(book=>({...book,choices:book.topics.map(t=>({
    key:'b:'+t.id,title:clean(t.title),path:t.title,
    calendarId:leaves.find(c=>c.id===t.calendar_topic_id)?.id
  }))}))
  const choices=new Map<string,Choice>([...calendar,...library.flatMap(b=>b.choices)].map(t=>[t.key,t]))
  const ids=item.calendar_topic_ids||[]
  const lines=item.title.split('\n')
  const last=lines[2]||''
  const initial=item.topicKeys??[
    ...calendar.filter(t=>ids.includes(t.calendarId)).map(t=>t.key),
    ...library.flatMap(b=>b.choices.filter(t=>digits(last).split('، ').includes(digits(t.title))&&!t.calendarId).map(t=>t.key))
  ].sort((a,b)=>digits(last).indexOf(digits(choices.get(a)!.title))-digits(last).indexOf(digits(choices.get(b)!.title)))
  const [edited,setKeys]=useState<string[]|null>(null)
  const keys=edited??initial
  const selected=(list:string[])=>list.map(key=>choices.get(key)).filter((c):c is Choice=>!!c)
  const titles=(list:string[])=>[...new Set(selected(list).map(c=>c.title))].join('، ')
  const previous=titles(initial)
  const manual=previous&&digits(last).endsWith(digits(previous))?last.slice(0,-previous.length).replace(/، $/,''):last
  const description=(list:string[])=>{
    const third=[manual,titles(list)].filter(Boolean).join('، ')
    return third?[lines[0],lines[1]||'',third].join('\n'):lines.slice(0,2).join('\n')
  }
  const calendarIds=(list:string[])=>{
    const original=new Set(selected(initial).map(c=>c.calendarId))
    return [...new Set([...ids.filter(id=>!original.has(id)),...selected(list).flatMap(c=>c.calendarId?[c.calendarId]:[])])]
  }
  const toggle=(key:string)=>{
    const next=keys.includes(key)?keys.filter(k=>k!==key):[...keys,key]
    if(next.length>keys.length){
      if(next.length>20||calendarIds(next).length>20)return setWarning('حداکثر ۲۰ مبحث برای هر بازه مجاز است.')
      if(description(next).length>180)return setWarning('توضیحات بازه بیشتر از ۱۸۰ نویسه می‌شود. یک مبحث را بردارید یا متن بازه را کوتاه کنید.')
    }
    setWarning('')
    setKeys(next)
  }
  const close=()=>{
    if(keys.join()!==initial.join())onSave(calendarIds(keys),description(keys),keys)
    onClose()
  }
  const back=()=>{
    setQuery('');setWarning('')
    if(source)setSource('')
    else if(grade)setGrade('')
    else close()
  }
  useEffect(()=>{
    const el=dialog.current!
    el.showModal?.()
    if(!el.open)el.setAttribute('open','')
    return ()=>el.close?.()
  },[])
  const book=library.find(b=>b.id===source)
  const rows:Choice[]=book?book.choices:calendar.filter(c=>c.grade===grade)
  const visible=rows.filter(t=>t.path.includes(query.trim())||t.title.includes(query.trim()))
  const heading=source?book?.title||'تقویم آموزشی':grade?'انتخاب منبع':'انتخاب پایه'
  return createPortal(<dialog dir="rtl" aria-label="انتخاب مبحث" ref={dialog} className="planner-topics"
    onCancel={e=>{e.preventDefault();back()}}>
    <div className="pt-shell">
      <header>
        <button type="button" onClick={back} aria-label="بازگشت"><ArrowRight size={17}/>بازگشت</button>
        <b>انتخاب مبحث</b>
        <button type="button" aria-label="بستن و ثبت مباحث" onClick={close}><X size={20}/></button>
      </header>
      <div className="pt-heading">
        <small>{[subject,grade].filter(Boolean).join('  /  ')}</small>
        <h2>{heading}</h2>
      </div>
      {source&&<label className="pt-search"><Search size={17}/><input aria-label="جست‌وجوی مبحث" placeholder="جست‌وجو در مباحث…" value={query} onChange={e=>setQuery(e.target.value)}/></label>}
      <div className="pt-scroll" key={grade+source}>
        {!grade?<div className="pt-grades">{grades.map(g=><button type="button" key={g} onClick={()=>setGrade(g)}>
          <GraduationCap size={29}/>{g}
        </button>)}</div>:!source?<div className="pt-sources">
          <button type="button" onClick={()=>setSource('calendar')}><CalendarDays/>تقویم آموزشی<ChevronLeft/></button>
          {library.map(b=><button type="button" key={b.id} onClick={()=>setSource(b.id)}><BookOpen/>{b.title}<ChevronLeft/></button>)}
        </div>:visible.length?visible.map(t=><label key={t.key} className="pt-option">
          <input type="checkbox" checked={keys.includes(t.key)} onChange={()=>toggle(t.key)}/>
          <span>{t.path}</span>{!!t.count&&<small>{fa(t.count)} بار</small>}
        </label>):<p>{query?'مبحثی با این نام پیدا نشد.':'مبحثی ثبت نشده است.'}</p>}
      </div>
      <footer>
        {warning&&<p role="alert">{warning}</p>}
        <div><Check size={16}/><b aria-live="polite">{fa(keys.length)} مبحث</b><span>با بستن پنجره در توضیحات ثبت می‌شود.</span></div>
        {!!keys.length&&<div className="pt-picks">{selected(keys).map(t=><button type="button" key={t.key} onClick={()=>toggle(t.key)} aria-label={'حذف '+t.title}>{t.title}<X size={13}/></button>)}</div>}
      </footer>
    </div>
  </dialog>,document.body)
}
