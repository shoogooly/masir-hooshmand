import {detectSubjects} from '../utils/subjectColors'
import {bookTopicLabel,bookLabel,bookName} from '../utils/bookTopicLabel'
import {useEffect,useRef,useState} from 'react'
import {createPortal} from 'react-dom'
import {ArrowRight,BookOpen,Check,ChevronLeft,GraduationCap,Search,X} from 'lucide-react'
import type {BookTopic,LibraryBook} from './BooksPage'
import './planner-topics.css'

export type PlannerTopic={id:string;subject:string;title:string;path:string;grade:string;major:string;calendar_title:string;used_count:number;depth:number;is_leaf:boolean}

type Allocation={topic_id:string;count:number}
export type RangeSelection={
  title:string;calendar_topic_ids?:string[];book_topic_id?:string;book_question_count?:number;book_allocations?:Allocation[]
}
type Props={
  grades:string[];subject:string;explicitSubject?:string;books:LibraryBook[];topics:PlannerTopic[]
  item:RangeSelection;onSave:(selection:RangeSelection)=>void;onClose:()=>void
}
const fa=(n:number)=>n.toLocaleString('fa-IR')
const clean=(s:string)=>s.replace(/[\r\n]+/g,' ').trim()
const digits=(s:string)=>s.replace(/[۰-۹٠-٩]/g,d=>String(d.charCodeAt(0)%16))
const chapterOf=(t:BookTopic,calendar:PlannerTopic[])=>{
  const path=calendar.find(c=>c.id===t.calendar_topic_id)?.path?.split(' ← ')||[]
  return t.chapter?.trim()||(path.length>2?path[1]:'')||'سایر مباحث'
}

// Use the current text rather than a previous color choice. Android also has a separate lesson input.
function rangeBooks(books:LibraryBook[],title:string,explicitSubject=''){
  const firstLine=title.split('\n')[0]
  const matches=detectSubjects(firstLine)
  const subjects=matches.length?matches:detectSubjects(title+' '+explicitSubject)
  if(subjects.length>1)return books
  if(subjects.length===1){
    const id=subjects[0].id
    return books.filter(b=>detectSubjects(b.subject?.trim()||b.title).some(s=>s.id===id))
  }
  const words=(text:string)=>' '+text.replace(/[يك]/g,c=>c==='ي'?'ی':'ک').replace(/[^\p{L}]+/gu,' ').trim()+' '
  const input=words(firstLine+' '+explicitSubject)
  const custom=[...new Set(books.map(b=>b.subject?.trim()).filter(name=>name&&name!=='عمومی'&&input.includes(words(name))))]
  return custom.length===1?books.filter(b=>b.subject?.trim()===custom[0]):books
}

export default function PlannerBooks({grades,subject,explicitSubject,books,topics,item,onSave,onClose}:Props){
  const visibleBooks=rangeBooks(books,item.title,explicitSubject)
  const dialog=useRef<HTMLDialogElement>(null)
  const [grade,setGrade]=useState('')
  const [bookId,setBook]=useState('')
  const [chapter,setChapter]=useState('')
  const [query,setQuery]=useState('')
  const [warning,setWarning]=useState('')
  const original=item.book_allocations?.length?item.book_allocations:item.book_topic_id?
    [{topic_id:item.book_topic_id,count:item.book_question_count||0}]:[]
  const [counts,setCounts]=useState<Record<string,string>>(()=>Object.fromEntries(original.map(a=>[a.topic_id,String(a.count)])))
  const leaves=topics.filter(t=>t.is_leaf&&t.subject===subject)
  const allTopics=books.flatMap(b=>b.topics)
  const linked=(id:string)=>allTopics.find(t=>t.id===id)?.calendar_topic_id
  const oldLinks=original.map(a=>linked(a.topic_id))
  const initial=(item.calendar_topic_ids||[]).filter(id=>!oldLinks.includes(id))
  const [edited,setEdited]=useState<string[]|null>(null)
  const ids=edited??initial
  const book=books.find(b=>b.id===bookId)
  const chosen=Object.keys(counts)
  const selection=books.find(b=>b.topics.some(t=>chosen.includes(t.id)))
  const groups=new Map<string,BookTopic[]>()
  for(const t of book?.topics||[]){
    const key=chapterOf(t,topics)
    if(!groups.has(key))groups.set(key,[])
    groups.get(key)!.push(t)
  }
  function changeCount(id:string,value?:string){
    const next={...counts}
    if(value===undefined)delete next[id]
    else{
      if(selection&&book!==selection)return setWarning('برای تغییر کتاب، اول انتخاب‌های کتاب قبلی را پاک کنید.')
      next[id]=digits(value).replace(/[^0-9]/g,'').slice(0,5)
    }
    setCounts(next);setWarning('')
  }
  const lines=item.title.split('\n')
  const calendarTitles=(keys:string[])=>keys.map(id=>leaves.find(c=>c.id===id)?.title).filter((title):title is string=>!!title).map(clean)
  function save(){
    const parts=chosen.map(topic_id=>({topic_id,count:Number(counts[topic_id])}))
    const total=parts.reduce((sum,p)=>sum+p.count,0)
    if(parts.some(p=>!p.count)||total>10000)return setWarning('برای هر مبحث تعداد سؤال وارد کنید. مجموع باید بین ۱ تا ۱۰٬۰۰۰ باشد.')
    const selected=chosen.map(id=>allTopics.find(t=>t.id===id)).filter((t):t is BookTopic=>!!t)
    if(selected.length!==chosen.length)return setWarning('کتاب انتخابی در دسترس نیست. انتخاب قبلی را پاک کنید.')
    const links=selected.map(t=>t.calendar_topic_id).filter((id):id is string=>!!id&&topics.some(t=>t.id===id))
    const calendar_topic_ids=[...new Set([...ids,...links])]
    if(parts.length>20||calendar_topic_ids.length>20)return setWarning('حداکثر ۲۰ مبحث برای هر بازه مجاز است.')
    let title=item.title
    if(selection&&parts.length){
      const names=[...new Set([...calendarTitles(ids),...selected.map(t=>clean(bookTopicLabel(t)))])]
      const written=selected.reduce((sum,t)=>sum+(t.question_type==='written'?Number(counts[t.id]):0),0)
      const quantities=[total>written?fa(total-written)+' تست':'',written?fa(written)+' سؤال تشریحی':''].filter(Boolean).join(' و ')
      title=[lines[0]||selection.subject||subject,names.join('، '),quantities+'، '+clean(bookName(selection))].join('\n')
    }else if(edited||original.length){
      const old=calendarTitles(initial).join('، ')
      const last=lines[2]||''
      const manual=original.length?'':old&&digits(last).endsWith(digits(old))?last.slice(0,-old.length).replace(/، $/,''):last
      title=[lines[0]||subject,original.length?'':lines[1]||'',[manual,...calendarTitles(ids)].filter(Boolean).join('، ')].join('\n').trimEnd()
    }
    if(title.length>180)return setWarning('متن بازه از ۱۸۰ نویسه بیشتر می‌شود. تعداد مباحث یا طول متن را کم کنید.')
    onSave({title,calendar_topic_ids,book_topic_id:chosen[0]||'',book_question_count:total,book_allocations:parts})
    onClose()
  }
  function back(){
    setWarning('');setQuery('')
    if(chapter)setChapter('')
    else if(bookId)setBook('')
    else if(grade)setGrade('')
    else onClose()
  }
  useEffect(()=>{
    const el=dialog.current!
    el.showModal?.()
    if(!el.open)el.setAttribute('open','')
    return ()=>el.close?.()
  },[])
  const calendar=leaves.filter(c=>c.grade===grade&&(c.path.includes(query.trim())||c.title.includes(query.trim())))
  const visible=(groups.get(chapter)||[]).filter(t=>bookTopicLabel(t).includes(query.trim()))
  const heading=grade?'تقویم آموزشی · '+grade:chapter||(book?bookLabel(book):'تقویم آموزشی')
  return createPortal(<dialog dir="rtl" aria-label="انتخاب کتاب" className="planner-topics planner-books" ref={dialog}
    onCancel={event=>{event.preventDefault();back()}}>
    <div className="pt-shell">
      <header>
        <button type="button" onClick={back}><ArrowRight size={17}/>بازگشت</button>
        <b>کتاب و تقویم آموزشی</b>
        <button type="button" aria-label="بستن انتخاب کتاب" onClick={edited&&!chosen.length&&!original.length?save:onClose}><X size={20}/></button>
      </header>
      <div className="pt-heading">
        {(!book||chapter)&&<small>{book?bookLabel(book):subject}</small>}
        <h2>{heading}</h2>
      </div>
      {(grade||chapter)&&<label className="pt-search"><Search size={17}/><input aria-label="جست‌وجوی مبحث" placeholder="جست‌وجو در مباحث…" value={query} onChange={e=>setQuery(e.target.value)}/></label>}
      <div className="pt-scroll" key={grade+bookId+chapter}>
        {grade?calendar.length?calendar.map(c=><label key={c.id} className="pt-option">
          <input type="checkbox" checked={ids.includes(c.id)} onChange={()=>{setWarning('');setEdited(ids.includes(c.id)?ids.filter(id=>id!==c.id):[...ids,c.id])}}/>
          <span>{c.path.split(' ← ').slice(1).join('، ')||c.title}</span>{!!c.used_count&&<small>{fa(c.used_count)} بار</small>}
        </label>):<p>مبحثی پیدا نشد.</p>:!book?<><div className="pt-grades">{grades.map(g=><button type="button" key={g} onClick={()=>setGrade(g)}>
          <GraduationCap size={24}/>{g}
        </button>)}</div>
        <h3>کتاب‌های دانش‌آموز</h3>
        <div className="pt-sources">{visibleBooks.map(b=><button type="button" key={b.id} aria-label={bookLabel(b)} onClick={()=>setBook(b.id)}>
          <BookOpen/><span>{bookLabel(b)}</span><ChevronLeft/>
        </button>)}{!visibleBooks.length&&<p>برای این درس کتابی ثبت نشده است.</p>}</div></>:
        !chapter?<div className="pt-sources">{[...groups.keys()].sort((a,b)=>a.localeCompare(b,'fa',{numeric:true})).map(name=>
          <button type="button" key={name} onClick={()=>setChapter(name)}><BookOpen/>{name}<ChevronLeft/></button>)}
          {!groups.size&&<p>هنوز مبحثی برای این کتاب ثبت نشده است.</p>}</div>:
        visible.length?<table className="book-totals">
          <thead><tr><th>مبحث</th><th>کل سؤال</th><th>داده‌شده</th><th>گزارش‌شده</th><th>تعداد این بازه</th></tr></thead>
          <tbody>{visible.map(t=><tr key={t.id} aria-selected={t.id in counts}>
            <th scope="row"><label><input type="checkbox" checked={t.id in counts} onChange={e=>changeCount(t.id,e.target.checked?'':undefined)}/>{bookTopicLabel(t)}</label>
              <small>باقی‌مانده {fa(t.available||0)} · تکرار مجاز</small></th>
            <td>{fa(t.question_count||0)}</td><td>{fa(t.assigned_questions??0)}</td><td>{fa(t.reported_questions??0)}</td>
            <td><input aria-label={'تعداد سؤال '+bookTopicLabel(t)} inputMode="numeric" dir="ltr" value={counts[t.id]??''} onChange={e=>changeCount(t.id,e.target.value)}/></td>
          </tr>)}</tbody>
        </table>:<p>مبحثی پیدا نشد.</p>}
      </div>
      <footer>
        {warning&&<p role="alert">{warning}</p>}
        <div className="book-confirm">
          <b aria-live="polite">{fa(chosen.length+ids.length)} مبحث · {fa(Object.values(counts).reduce((n,c)=>n+Number(c),0))} سؤال</b>
          {!!chosen.length&&<button type="button" onClick={()=>{setCounts({});setWarning('')}}>پاک کردن انتخاب کتاب</button>}
          <button type="button" onClick={save}><Check size={16}/>ثبت در بازه</button>
        </div>
      </footer>
    </div>
  </dialog>,document.body)
}
