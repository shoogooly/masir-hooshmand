import SchoolEditor, {validSchool} from '../components/SchoolEditor'
import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Save } from 'lucide-react'
import { api } from '../api'
import type { ExtraClasses, ReportData, SchoolSchedule, User } from '../types'
import '../styles/school-schedule.css'

const weekDays=['شنبه','یکشنبه','دوشنبه','سه‌شنبه','چهارشنبه','پنجشنبه','جمعه']
type StudentFile=ReportData&{student:User;profile:{school_schedule?:SchoolSchedule;extra_classes?:ExtraClasses}}

export default function SchoolSchedulePage({studentId}:{studentId:string}){
  const qc=useQueryClient(),[schedule,setSchedule]=useState<SchoolSchedule>({}),[extras,setExtras]=useState<ExtraClasses>({})
  const {data,isLoading,error}=useQuery({queryKey:['student-file-school',studentId],queryFn:()=>api<StudentFile>(`/advisors/students/${studentId}/report`)})
  useEffect(()=>{if(!data)return;const next=data.profile.school_schedule||{};setSchedule(next);setExtras(data.profile.extra_classes||{})},[data])
  const save=useMutation({mutationFn:()=>{if(!validSchool(extras))throw new Error('ساعت‌ها و عنوان کلاس‌ها را بررسی کنید');return api(`/advisors/students/${studentId}/school-schedule`,{method:'PUT',body:JSON.stringify({school_schedule:Object.fromEntries(weekDays.map(day=>[day,(schedule[day]||[]).map(value=>value.trim())])),extra_classes:extras})})},onSuccess:()=>{qc.invalidateQueries({queryKey:['student-file',studentId]});qc.invalidateQueries({queryKey:['student-file-school',studentId]})}})
  if(isLoading)return <div className="page-state">در حال دریافت برنامه مدرسه...</div>
  if(error||!data)return <div className="error-box">دریافت برنامه مدرسه ناموفق بود.</div>
  return <section className="school-schedule-editor-page"><div className="section-head"><div><h2>برنامه مدرسه</h2><p>برنامه ثبت‌شده دانش‌آموز را ببینید و در صورت نیاز اصلاح کنید.</p></div></div>
<SchoolEditor schedule={schedule} extras={extras} onSchedule={setSchedule} onExtras={setExtras}/>    <div className="planner-actions"><span>{save.isSuccess?'برنامه مدرسه ذخیره شد.':''}</span><button className="btn btn-primary" disabled={save.isPending} onClick={()=>save.mutate()}><Save/> ذخیره برنامه مدرسه</button></div>{save.error&&<div className="error-box">ذخیره برنامه مدرسه ناموفق بود.</div>}</section>
}
