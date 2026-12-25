import {bookTopicLabel} from '../utils/bookTopicLabel'
import { isMobileApp } from '../utils/mobileApp'
import {useState,useRef} from 'react'
import {useMutation,useQuery,useQueryClient} from '@tanstack/react-query'
import {BookOpen,Plus,ChevronDown,Save,Trash2} from 'lucide-react'
import {api} from '../api'
import '../styles/books.css'
export type BookTopic={id:string;chapter?:string;subtitle?:string|null;title:string;calendar_topic_id?:string;question_type:'test'|'written';question_count:number;completed:number;remaining:number;reserved:number;available:number;assigned_count?:number;assigned_questions?:number;reported_questions?:number}
export type LibraryBook={id:string;grade?:string;title:string;subject:string;publication_year:number;active:boolean;owned:boolean;created_for_student_id?:string|null;topics:BookTopic[]}
const send=(body:unknown,method='POST')=>({method,body:JSON.stringify(body)})
const fa=(n:number)=>n.toLocaleString('fa-IR')
function ErrorNote({error}:{error:unknown}){return error?<p role="alert" className="books-error">{error instanceof Error?error.message:'ذخیره ناموفق بود'}</p>:null}
function RemoveButton({path,label,title,onRemoved}:{path:string;label:string;title:string;onRemoved:()=>void}){
 const remove=useMutation({mutationFn:()=>api(path,{method:'DELETE'}),onSuccess:onRemoved})
 return <><button type="button" className="small-secondary book-remove" disabled={remove.isPending}
  onClick={()=>{if(window.confirm(`«${title}» حذف شود؟ برنامه‌های منتشرشده حفظ می‌شوند.`))remove.mutate()}}>
  <Trash2 size={16}/>{label}</button><ErrorNote error={remove.error}/></>
}

type TopicProps={bookId:string;topic?:BookTopic;withSubtitle?:boolean;onSaved:()=>void;onEnable:()=>void;onCancel?:()=>void}
function TopicForm({bookId,topic,withSubtitle,onSaved,onEnable,onCancel}:TopicProps){
 const path='/books/'+bookId+'/topics'+(topic?'/'+topic.id:'')
 const save=useMutation({mutationFn:(body:unknown)=>api(path,send(body,topic?'PUT':'POST')),onSuccess:onSaved})
 const [expanded,setExpanded]=useState(false)
 const showSubtitle=expanded||topic?.subtitle!=null||withSubtitle
 return <form className="book-topic-form" onSubmit={e=>{
  e.preventDefault()
  const data=new FormData(e.currentTarget)
  save.mutate({title:data.get('title'),chapter:data.get('chapter'),...(showSubtitle?{subtitle:String(data.get('subtitle')??'').trim()}:{}),question_count:Number(data.get('count')),question_type:data.get('kind')})
 }}>
 <label>فصل یا درس<input name="chapter" maxLength={80} defaultValue={topic?.chapter} placeholder="مثلاً فصل ۱ یا درس ۱" autoFocus={!topic}/></label>
 <div className="book-topic-names">
  <label>مبحث<input name="title" required maxLength={60} defaultValue={topic?.title} placeholder="مثلاً حرکت‌شناسی"/></label>
  {showSubtitle?<label>زیرعنوان مبحث<input name="subtitle" maxLength={80} defaultValue={topic?.subtitle??''} autoFocus={expanded}/></label>
   :<button type="button" className="small-secondary topic-plus" title="افزودن زیرعنوان مبحث" aria-label="افزودن زیرعنوان مبحث" onClick={()=>{setExpanded(true);onEnable()}}><Plus size={19}/></button>}
 </div>
 <label>تعداد سؤال<input name="count" type="number" min={0} max={100000} required defaultValue={topic?.question_count}/></label>
 <label>نوع سؤال<select name="kind" defaultValue={topic?.question_type||'test'}><option value="test">تستی</option><option value="written">تشریحی</option></select></label>
 <button className="btn btn-primary" disabled={save.isPending}><Save size={16}/>{topic?'ذخیره مبحث':'افزودن مبحث'}</button>
 {topic?<RemoveButton path={path} label="حذف مبحث" title={bookTopicLabel(topic)} onRemoved={onSaved}/>:<button type="button" className="small-secondary" disabled={save.isPending} onClick={onCancel}>انصراف</button>}
 <ErrorNote error={save.error}/>
 </form>
}

function TopicEditor({book,refresh}:{book:LibraryBook;refresh:()=>void}){
 const [drafts,setDrafts]=useState<{id:number;withSubtitle:boolean}[]>([])
 const nextId=useRef(0)
 const [enabled,setEnabled]=useState(false)
 // A saved empty subtitle also means the extra field was enabled for this book.
 const withSubtitle=enabled||book.topics.some(topic=>topic.subtitle!=null)
 const enable=()=>setEnabled(true)
 function add(){
  const id=nextId.current++
  setDrafts(rows=>[...rows,{id,withSubtitle}])
 }
 return <>
  {book.topics.map(topic=><div key={topic.id} className="book-topic-admin">
   <TopicForm bookId={book.id} topic={topic} onEnable={enable} onSaved={refresh}/>
  </div>)}
  {drafts.map(({id,withSubtitle})=>{
   const discard=()=>setDrafts(rows=>rows.filter(row=>row.id!==id))
   return <div key={id} className="book-topic-admin book-draft">
    <TopicForm bookId={book.id} withSubtitle={withSubtitle} onEnable={enable}
     onCancel={discard} onSaved={()=>{discard();refresh()}}/>
   </div>
  })}
  <button type="button" className="btn btn-primary book-add-topic" onClick={add}><Plus size={20}/> اضافه کردن مبحث</button>
 </>
}
function BookMetadata({book,createPath,onSaved}:{book?:LibraryBook;createPath?:string;onSaved:(saved:{id:string})=>void}){
 const save=useMutation({mutationFn:(body:unknown)=>api<{id:string}>(book?'/books/'+book.id:createPath||'/books',send(body,book?'PUT':'POST')),onSuccess:onSaved})
 return <form className="book-meta-form" onSubmit={e=>{e.preventDefault();const data=new FormData(e.currentTarget);save.mutate({title:data.get('title'),subject:data.get('subject'),grade:data.get('grade'),publication_year:Number(data.get('year')),active:book?data.get('active')==='on':true})}}>
 <label>عنوان کتاب<input name="title" required maxLength={60} defaultValue={book?.title} placeholder="مثلاً فیزیک خیلی سبز"/></label>
 <label>درس کتاب<input name="subject" required maxLength={120} defaultValue={book?.subject} placeholder="مثلاً فیزیک"/></label>
 <label>پایه تحصیلی<select name="grade" required defaultValue={book?.grade||''}>
  <option value="">انتخاب پایه</option>
  {['هفتم','هشتم','نهم','دهم','یازدهم','دوازدهم','جامع','پشت کنکوری'].map(g=><option key={g}>{g}</option>)}
 </select></label>
 <label>سال انتشار<input name="year" type="number" min={1300} max={2100} required defaultValue={book?.publication_year} placeholder="۱۴۰۵"/></label>
 {book&&<label className="book-check"><input name="active" type="checkbox" defaultChecked={book.active}/> قابل انتخاب برای دانش‌آموز</label>}
 <button className="btn btn-primary" disabled={save.isPending}>{book?'ذخیره مشخصات':'افزودن کتاب'}</button>
 {book&&<RemoveButton path={'/books/'+book.id} label="حذف کتاب" title={book.title} onRemoved={()=>onSaved(book)}/>}
 <ErrorNote error={save.error}/>
 </form>
}
export default function BooksPage({mode,studentId}:{mode:'admin'|'student'|'advisor';studentId?:string}){
 const qc=useQueryClient(),[open,setOpen]=useState<string|null>(null),[adding,setAdding]=useState(false),[search,setSearch]=useState('')
 const path=mode==='advisor'?'/advisors/students/'+studentId+'/books':'/books'
 const query=useQuery({queryKey:['books',mode,studentId],queryFn:()=>api<LibraryBook[]>(path)})
 const refresh=()=>{void qc.invalidateQueries({queryKey:['books']})}
 const own=useMutation({mutationFn:({id,owned}:{id:string;owned:boolean})=>api(mode==='advisor'?'/advisors/students/'+studentId+'/books/'+id+'/ownership':'/books/'+id+'/ownership',send({owned},'PUT')),onSuccess:refresh})
 const books=(query.data||[]).filter(b=>(mode==='admin'||b.active||b.owned)&&b.title.includes(search)).sort((a,b)=>mode==='advisor'?Number(b.owned)-Number(a.owned):0)
 if(mode==='student' && isMobileApp()) return <section className="phone-plan-list"><p>کتاب‌های درسیت رو اینجا بچین</p>
   <ErrorNote error={query.error||own.error}/>{query.isPending && <p>در حال دریافت کتاب‌ها…</p>}
   {books.map(book=><article key={book.id}><h3>{book.title}</h3><p>{book.grade&&book.grade+' · '}سال چاپ · {fa(book.publication_year)}</p>
     <button aria-expanded={open===book.id} onClick={()=>setOpen(open===book.id?null:book.id)}>توی این کتاب چیه؟</button>
     {open===book.id && <div>{book.topics.map(topic=><p key={topic.id}>{bookTopicLabel(topic)} · {fa(topic.remaining)} سؤال باقی‌مانده</p>)}{!book.topics.length && <p>هنوز مبحثی ثبت نشده است.</p>}</div>}
     <button disabled={own.isPending} onClick={()=>own.mutate({id:book.id,owned:!book.owned})}>{book.owned?'بردار از قفسه‌ام':'بذار توی قفسه‌ام'}</button>
   </article>)}{query.isSuccess&&!books.length&&<article>قفسه‌ات فعلاً خالیه.</article>}</section>
 return <div className="content-page books-page"><header className="books-intro"><BookOpen/><div><h1>{mode==='admin'?'بخش کتاب‌ها':mode==='advisor'?'کتاب‌های دانش‌آموز':'کتاب‌های من'}</h1><p>{mode==='admin'?'کتاب‌ها، سال انتشار و موجودی سؤال هر مبحث را ثبت کنید.':mode==='advisor'?'از فهرست سایت کتاب انتخاب کنید یا کتاب اختصاصی این دانش‌آموز را ثبت کنید.':'کتاب‌هایی را که دارید انتخاب کنید تا برنامهٔ درسی با منابع شما هماهنگ شود.'}</p></div>{mode!=='student'&&<button className="btn btn-primary" onClick={()=>setAdding(!adding)}><Plus/> افزودن کتاب جدید</button>}</header>
 {mode!=='student'&&adding&&<section className="book-card"><BookMetadata createPath={mode==='advisor'?'/advisors/students/'+studentId+'/books':undefined} onSaved={saved=>{setAdding(false);setOpen(saved.id);refresh()}}/></section>}
 <label className="book-search">جست‌وجوی کتاب<input value={search} onChange={e=>setSearch(e.target.value)} placeholder="عنوان کتاب…"/></label>
 {mode!=='admin'&&<p className="books-help">«باقی‌مانده» از گزارش‌های انجام‌شده محاسبه می‌شود. سؤال‌های برنامه‌های در حال اجرا در ستون «در برنامه» قرار می‌گیرند و دوباره پیشنهاد نمی‌شوند.</p>}
 <ErrorNote error={query.error||own.error}/>{query.isLoading&&<p>در حال دریافت کتاب‌ها…</p>}
 {!query.isLoading&&!books.length&&<p className="books-empty">کتابی برای نمایش وجود ندارد.</p>}
 {books.map(book=><article className={'book-card '+(book.owned?'book-owned':'')} key={book.id}>
 <div className="book-heading">{mode==='student'&&<input type="checkbox" aria-label={'این کتاب را دارم: '+book.title} checked={book.owned} disabled={own.isPending} onChange={e=>own.mutate({id:book.id,owned:e.target.checked})}/>}<button className="book-toggle" aria-expanded={open===book.id} onClick={()=>setOpen(open===book.id?null:book.id)}><span><b>{book.title}</b><small>{book.grade&&book.grade+' · '}انتشار {fa(book.publication_year)} · {fa(book.topics.length)} مبحث{!book.active?' · غیرفعال':''}{book.created_for_student_id?' · کتاب اختصاصی':''}</small></span><ChevronDown/></button>{mode==='advisor'&&<button className={'small-secondary book-assignment '+(book.owned?'book-remove':'')} disabled={own.isPending||(!book.active&&!book.owned)} onClick={()=>{if(book.owned&&!window.confirm('این کتاب از فهرست دانش‌آموز حذف شود؟'))return;own.mutate({id:book.id,owned:!book.owned})}}>{book.owned?'حذف از دانش‌آموز':'افزودن به دانش‌آموز'}</button>}</div>
 {open===book.id&&<div className="book-content">{(mode==='admin'||(mode==='advisor'&&book.created_for_student_id===studentId))&&<BookMetadata book={book} onSaved={refresh}/>}
 {!book.topics.length&&<p className="books-empty">هنوز مبحثی برای این کتاب ثبت نشده است.</p>}
 {(mode==='admin'||(mode==='advisor'&&book.created_for_student_id===studentId))?<TopicEditor book={book} refresh={refresh}/>:book.topics.map(topic=><section className="book-topic" key={topic.id}><h3>{topic.chapter&&topic.chapter+' · '}{bookTopicLabel(topic)}<small>{topic.question_type==='test'?'تستی':'تشریحی'}</small></h3><div className="book-counts">{[['کل سؤال',topic.question_count],['انجام‌شده',topic.completed],['باقی‌مانده',topic.remaining],['در برنامه',topic.reserved],['قابل برنامه‌ریزی',topic.available]].map(([label,value])=><span key={label}><b>{fa(Number(value))}</b><small>{label}</small></span>)}</div></section>)}
 </div>}</article>)}
 </div>
}

