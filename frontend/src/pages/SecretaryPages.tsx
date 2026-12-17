import {useState, type ReactNode} from 'react'
import {useQuery, useMutation} from '@tanstack/react-query'
import {api} from '../api'
import type {WeeklyPlan} from '../types'
import {exportArchivedPlans} from '../utils/planPdf'
import {dateTime, saveFile, type FileResult} from './examFiles'
import {ExamResult} from './OnlineExamSheet'
import type {OnlineResult} from './onlineExamTypes'
import {downloadExamReport,type ExamSummary} from '../utils/examReport'
import './secretary.css'

type Person = {id:string; full_name:string}
type Summary = Pick<WeeklyPlan,'id'|'title'|'week_label'> & {student_name:string; advisor_name:string; publication_number?:number}

function useList<T>(id:string,path:string,enabled=true){
  return useQuery({queryKey:['secretary',id,path],queryFn:()=>api<T[]>(path),enabled})
}

function Directory<T extends {id:string}>({title,query,label,children}:{
  title:string; query:ReturnType<typeof useList<T>>; label:(row:T)=>string; children:(row:T)=>ReactNode
}){
  const [search,setSearch]=useState('')
  const rows=query.data?.filter(item=>label(item).includes(search.trim()))
  return <section className="content-page secretary">
    <h1>{title}</h1>
    <input type="search" placeholder="جست‌وجو…" aria-label={'جست‌وجو در '+title} value={search} onChange={event=>setSearch(event.target.value)}/>
    {query.isError?<p role="alert">{query.error.message}</p>:!rows?<p>در حال دریافت…</p>:
      rows.length?rows.map(row=><article className="panel" key={row.id}>{children(row)}</article>):<p>موردی پیدا نشد.</p>}
  </section>
}

function Download({label,run}:{label:string;run:()=>Promise<unknown>}){
  const task=useMutation({mutationFn:run})
  return <div><button className="btn btn-soft" disabled={task.isPending} onClick={()=>task.mutate()}>{task.isPending?'در حال آماده‌سازی…':label}</button>
    {task.error&&<p role="alert">{task.error.message}</p>}</div>
}

export function SecretaryAdvisors({id,showStudents}:{id:string;showStudents:boolean}){
  const [selected,setSelected]=useState('')
  const advisors=useList<Person>(id,'/management/advisors')
  const students=useList<Person & {advisor_id:string}>(id,'/management/students',showStudents&&!!selected)
  const list=students.data?.filter(student=>student.advisor_id===selected)
  return <Directory<Person> title="مشاوران تحت نظر" query={advisors} label={a=>a.full_name}>{a=>
    !showStudents?<b>{a.full_name}</b>:<>
      <button className="secretary-toggle" aria-expanded={selected===a.id} onClick={()=>setSelected(selected===a.id?'':a.id)}>{a.full_name}</button>
      {selected===a.id&&(students.isError?<p role="alert">{students.error.message}</p>:!list?<p>در حال دریافت…</p>:list.length?
        <ul>{list.map(student=><li key={student.id}>{student.full_name}</li>)}</ul>:<p>دانش‌آموزی تحت نظر این مشاور نیست.</p>)}
    </>}
  </Directory>
}

export function SecretaryPlans({id}:{id:string}){
  const plans=useList<Summary>(id,'/plans')
  return <Directory<Summary> title="برنامه‌های دانش‌آموزان" query={plans} label={p=>[p.student_name,p.advisor_name,p.title,p.week_label].join(' ')}>{p=><>
    <h3>{p.student_name} · {p.title} {p.publication_number?.toLocaleString('fa-IR')}</h3>
    <p>مشاور {p.advisor_name} · {p.week_label}</p>
    <div className="secretary-actions">{[true,false].map(color=>
      <Download key={String(color)} label={color?'دانلود PDF رنگی':'دانلود PDF سیاه و سفید'} run={async()=>{
        const plan=await api<WeeklyPlan>('/plans/'+p.id)
        return exportArchivedPlans([plan],p.student_name,p.advisor_name,color)
      }}/>
    )}</div>
  </>}</Directory>
}

function Result({exam,id}:{exam:ExamSummary;id:string}){
  const url='/assigned-exams/'+exam.id
  const sheet=useQuery({queryKey:['secretary',id,url],queryFn:()=>api<{result:OnlineResult}>(url+'/online-sheet'),enabled:!!exam.has_online_sheet})
  const result=sheet.data?.result
  if(exam.has_online_sheet&&!result)return <p>{sheet.error?.message||(sheet.isPending?'در حال دریافت نتیجه…':'نتیجه موجود نیست.')}</p>
  return <section>
    <p>زمان تحویل {dateTime(exam.answer_uploaded_at)}</p>
    {result&&<ExamResult result={result}/>}
    {exam.student_notes&&<p>یادداشت دانش‌آموز‌ · {exam.student_notes}</p>}
    <p>تحلیل مشاور · {exam.analysis_text||'هنوز ثبت نشده است.'}</p>
    <div className="secretary-actions">
      {exam.answer_filename&&<Download label="دانلود پاسخ‌نامه" run={async()=>saveFile(await api<FileResult>(url+'/answer-file'))}/>}
      <Download label="دانلود PDF نتیجه" run={()=>downloadExamReport(exam,result)}/>
    </div>
  </section>
}

export function SecretaryExams({id}:{id:string}){
  const exams=useList<ExamSummary>(id,'/assigned-exams')
  const [selected,setSelected]=useState('')
  return <Directory<ExamSummary> title="آزمون‌ها" query={exams} label={e=>[e.student?.full_name,e.advisor?.full_name,e.title].join(' ')}>{e=><>
    <button className="secretary-toggle" aria-expanded={selected===e.id} onClick={()=>setSelected(selected===e.id?'':e.id)}>{e.title} · {e.student?.full_name}</button>
    <p>مشاور {e.advisor?.full_name} · {dateTime(e.created_at)} · {e.answer_uploaded_at?'انجام شده':'در انتظار پاسخ'}</p>
    <Download label="دانلود آزمون" run={async()=>saveFile(await api<FileResult>('/assigned-exams/'+e.id+'/question-file'))}/>
    {selected===e.id&&(e.answer_uploaded_at?<Result exam={e} id={id}/>:<p>دانش‌آموز هنوز پاسخ‌نامه را تحویل نداده است.</p>)}
  </>}</Directory>
}
