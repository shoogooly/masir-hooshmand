import {useState} from 'react'
import {useMutation,useQuery,useQueryClient} from '@tanstack/react-query'
import PersianDateInput from '../components/PersianDateInput'
import {api} from '../api'
import {faNumber,isoToJalali} from '../utils/jalali'
import '../styles/school-exams.css'

type SchoolExam={id:string;exam_date:string;subject:string}
const path=(studentId:string)=>'/students/'+encodeURIComponent(studentId)+'/school-exams'

export function useSchoolExams(studentId:string){
  return useQuery({queryKey:['school-exams',studentId],queryFn:async()=>{
    const result=await api<SchoolExam[]>(path(studentId))
    return Array.isArray(result)?result:[]
  },refetchInterval:60000})
}

export default function SchoolExams({studentId}:{studentId:string}){
  const [date,setDate]=useState('')
  const [subject,setSubject]=useState('')
  const {year,month,day}=isoToJalali(date)
  const selected=[year,String(month).padStart(2,'0'),String(day).padStart(2,'0')].join('/')
  const client=useQueryClient()
  const exams=useSchoolExams(studentId)
  const change=useMutation({
    mutationFn:(id?:string)=>id
      ?api(path(studentId)+'/'+id,{method:'DELETE'})
      :api(path(studentId),{method:'POST',body:JSON.stringify({exam_date:selected,subject:subject.trim()})}),
    onSuccess:async(_,id)=>{
      if(!id)setSubject('')
      await client.invalidateQueries({queryKey:['school-exams',studentId]})
    }
  })
  return <section className="school-exams">
    <form className="panel" onSubmit={event=>{event.preventDefault();if(subject.trim())change.mutate(undefined)}}>
      <h2>برنامه امتحانات</h2>
      <PersianDateInput value={date} onChange={setDate} label="تاریخ امتحان"/>
      <label>نام درس<input placeholder="مثلاً دینی" required maxLength={100} value={subject} onChange={e=>setSubject(e.target.value)}/></label>
      <button className="btn btn-primary" disabled={change.isPending||!subject.trim()}>ثبت امتحان</button>
    </form>
    {change.error&&<p role="alert">{change.error.message}</p>}
    {exams.isLoading?<p>در حال دریافت امتحانات…</p>:exams.isError?<button onClick={()=>exams.refetch()}>دریافت دوبارهٔ امتحانات</button>:
      [true,false].map(current=>{
        const entries=exams.data?.filter(item=>(item.exam_date===selected)===current)??[]
        if(!current&&!entries.length)return null
        return <section className="panel" key={String(current)}>
          <h3>{current?'امتحانات '+faNumber(selected):'سایر امتحانات'}</h3>
          {!entries.length&&<p>برای این روز امتحانی ثبت نشده است.</p>}
          {entries.map(item=><div className="school-exam-row" key={item.id}>
            <strong>امتحان {item.subject}</strong><bdi>{faNumber(item.exam_date)}</bdi>
            <button type="button" className="btn btn-outline danger" disabled={change.isPending}
              onClick={()=>{if(window.confirm('امتحان '+item.subject+' در تاریخ '+faNumber(item.exam_date)+' حذف شود؟'))change.mutate(item.id)}}>حذف</button>
          </div>)}
        </section>
      })}
  </section>
}
