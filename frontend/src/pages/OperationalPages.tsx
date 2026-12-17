import SchoolExams,{useSchoolExams} from './SchoolExams'
import SchoolEditor, { schoolDetails, validSchool } from '../components/SchoolEditor'
import PlannerDialog from '../components/PlannerDialog'
import { isMobileApp } from '../utils/mobileApp'
import ExternalResultsPage from './ExternalResultsPage'
import AcademicCalendarPage from './AcademicCalendarPage'
import '../styles/advisor-enhancements.css'
import '../styles/account-settings.css'
import BooksPage, {type LibraryBook} from './BooksPage'
import { advisorMessengerThread } from '../utils/chatRoutes'
import {softTimelinePositions} from '../utils/softTimeline'
import {subjectColors,detectSubjectColor,detectSubjects,isDarkSubjectColor,lightSubjectBlockStyle,subjectBlockStyle,withSubjectColorMode} from '../utils/subjectColors'
import AdvisorEvaluationPage from './AdvisorEvaluationPage'
import SchoolSchedulePage from './SchoolSchedulePage'
import TimeFields from '../components/TimeFields'
import StudyReportPlan from './StudyReportPlan'
import AdvisorStudentPerformance from './AdvisorStudentPerformance'
import AdvisorRenewalBilling from './AdvisorRenewalBilling'
import { advisorStudentSections, normalizeAdvisorSearch } from '../utils/advisorSections'
import StudentPlanPicker from './StudentPlanPicker'
import AdvisorPlanArchive from './AdvisorPlanArchive'
import AIPlanDesigner from './AIPlanDesigner'
import PasswordChange from '../components/PasswordChange'
import { exportPlanPdf } from '../utils/planPdf'
import '../styles/planner-readable.css'
import { Fragment, useEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowDown, ArrowRight, ArrowUp, BookOpen, BrainCircuit, Camera, CheckCircle2, Clock3, Copy, ClipboardPaste, Download, MessageSquare, Plus, Save, Search, Send, Trash2, TrendingUp, UserRound } from 'lucide-react'
import { Navigate, useNavigate, useSearchParams } from 'react-router-dom'
import { api } from '../api'
import type { ExamListItem, Message, PlanActivity, PlanDay, Profile, ProfilePhoto, ReportData, User, WeeklyPlan } from '../types'
import { photoUrl, prepareProfilePhoto } from '../utils/profilePhoto'

import { jalaaliMonthLength, jalaaliToDateObject, toJalaali } from 'jalaali-js'
import StudentAssignedExamsPage from './StudentAssignedExamsPage'
import AdvisorAssignedExamsPage from './AdvisorAssignedExamsPage'
import {formatIranDateTime} from '../utils/jalali'
const days=['شنبه','یکشنبه','دوشنبه','سه‌شنبه','چهارشنبه','پنجشنبه','جمعه']
const readableProfileText=(value?:string)=>{if(!value)return '';try{const parsed=JSON.parse(value);return Array.isArray(parsed)?parsed.join('، '):value}catch{return value}}
const fmt=(date?:string)=>date?formatIranDateTime(date):''
function PageHead({title,subtitle,back,backLabel='بازگشت'}:{title:string;subtitle:string;back?:()=>void;backLabel?:string}){return <div className="section-head">{back&&<button type="button" className="icon-btn" aria-label={backLabel} onClick={back}><ArrowRight aria-hidden="true"/></button>}<div><h1>{title}</h1><p>{subtitle}</p></div></div>}
function State({text='در حال دریافت اطلاعات...'}:{text?:string}){return <div className="page-state">{text}</div>}
function ErrorBox({error}:{error:unknown}){return <div className="error-box">{error instanceof Error?error.message:'خطایی رخ داد'}</div>}

function LegacyStudentPlanPage(){
  const qc=useQueryClient();const {data,isLoading,error}=useQuery({queryKey:['plans'],queryFn:()=>api<WeeklyPlan[]>('/plans')})
  const update=useMutation({mutationFn:({item,form}:{item:PlanActivity;form:FormData})=>api(`/activities/${item.id}`,{method:'PATCH',body:JSON.stringify({status:form.get('status'),actual_minutes:Number(form.get('actual_minutes')),test_count:Number(form.get('test_count')),note:form.get('note'),idempotency_key:crypto.randomUUID()})}),onSuccess:()=>qc.invalidateQueries({queryKey:['plans']})})
  if(isLoading)return <State/>;if(error)return <ErrorBox error={error}/>;const plan=data?.[0]
  return <div className="content-page"><PageHead title="برنامه من" subtitle="برنامه منتشرشده مشاور و ثبت عملکرد واقعی"/>{!plan?<State text="هنوز برنامه‌ای برای شما منتشر نشده است."/>:<><div className="plan-banner"><div><b>{plan.title}</b><span>{plan.week_label} · نسخه {plan.version}</span></div><CheckCircle2/> منتشرشده</div><div className="week-board">{days.map(day=><section key={day}><h3>{day}</h3>{plan.activities.filter(a=>a.day===day).map(item=><form key={item.id} className="schedule-card" onSubmit={e=>{e.preventDefault();update.mutate({item,form:new FormData(e.currentTarget)})}}><div className="schedule-time"><Clock3/>{item.start_time} تا {item.end_time}</div><b>{item.title}</b><small>{item.subject} · {item.planned_minutes} دقیقه</small><div className="inline-fields"><select name="status" defaultValue={item.status}><option value="pending">انجام نشده</option><option value="in_progress">در حال انجام</option><option value="completed">انجام شد</option></select><input name="actual_minutes" type="number" min="0" defaultValue={item.actual_minutes} aria-label="زمان واقعی"/><input name="test_count" type="number" min="0" defaultValue={item.test_count} aria-label="تعداد تست"/></div><input name="note" defaultValue={item.note} placeholder="یادداشت عملکرد..."/><button className="small-primary" disabled={update.isPending}><Save/> ثبت عملکرد</button></form>)}</section>)}</div></>}</div>
}

export function ProgressPage({studentId}:{studentId?:string}){
  const path=studentId?`/advisors/students/${studentId}/report`:'/students/report';const {data,isLoading,error}=useQuery({queryKey:['report',studentId],queryFn:()=>api<ReportData&{student?:User;profile?:Record<string,string>}>(path)})
  if(isLoading)return <State/>;if(error)return <ErrorBox error={error}/>;if(!data)return null
  if(!studentId && isMobileApp()) return <section className="phone-plan-list">{data.results.length ? data.results.map(result=><article key={result.id}><h3>{result.title}</h3><p>نمره · {result.score.toLocaleString('fa-IR')}</p><p>درست · {result.correct}　غلط · {result.wrong}　بی‌پاسخ · {result.unanswered}</p></article>) : <article>فعلاً چیزی برای نمایش نیست. به‌زودی اینجا پر می‌شه.</article>}</section>
  return <div className="content-page"><PageHead title={data.student?`گزارش ${data.student.full_name}`:'گزارش پیشرفت'} subtitle="مقایسه برنامه‌ریزی و عملکرد واقعی"/><div className="summary-cards"><article><TrendingUp/><span>اجرای برنامه</span><b>{data.summary.progress}٪</b></article><article><Clock3/><span>مطالعه واقعی</span><b>{data.summary.actual_minutes} دقیقه</b></article><article><BookOpen/><span>تعداد تست</span><b>{data.summary.test_count}</b></article><article><CheckCircle2/><span>فعالیت کامل</span><b>{data.summary.completed} از {data.summary.total}</b></article></div><div className="two-col"><section className="panel"><h2>عملکرد درسی</h2><div className="subject-bars">{data.subjects.map(s=><div key={s.subject}><p><b>{s.subject}</b><span>{s.actual_minutes} از {s.planned_minutes} دقیقه · {s.tests} تست</span></p><i><b style={{width:`${Math.min(100,s.planned_minutes?s.actual_minutes/s.planned_minutes*100:0)}%`}}/></i></div>)}</div></section><section className="panel"><h2>نتایج آزمون‌ها</h2>{data.results.length?data.results.map(r=><div className="result-row" key={r.id}><div><b>{r.title}</b><small>{r.correct} درست · {r.wrong} غلط</small></div><strong>{r.score}٪</strong></div>):<State text="نتیجه آزمونی ثبت نشده است."/>}</section><section className="panel span-2"><h2>فعالیت‌های اخیر</h2><div className="report-table">{data.activities.slice(-12).reverse().map(a=><div key={a.id}><span>{a.day_label??a.day}، {a.start_time}</span><b>{a.title}</b><span>{a.actual_minutes}/{a.planned_minutes} دقیقه</span><em className={a.status}>{a.status==='completed'?'انجام شد':a.status==='in_progress'?'در حال انجام':'انجام نشده'}</em></div>)}</div></section></div></div>
}

export function SettingsPageLegacy(){
  const qc=useQueryClient();const {data,isLoading,error}=useQuery({queryKey:['profile'],queryFn:()=>api<Profile>('/profile')});const save=useMutation({mutationFn:(form:FormData)=>api('/profile',{method:'PATCH',body:JSON.stringify(Object.fromEntries(form))}),onSuccess:()=>{qc.invalidateQueries({queryKey:['profile']});qc.invalidateQueries({queryKey:['me']})}})
  if(isLoading)return <State/>;if(error||!data)return <ErrorBox error={error}/>
  return <div className="content-page narrow"><PageHead title="تنظیمات" subtitle="اطلاعات حساب و پروفایل تحصیلی"/><form className="settings-form panel" onSubmit={e=>{e.preventDefault();save.mutate(new FormData(e.currentTarget))}}><label>نام و نام خانوادگی<input name="full_name" defaultValue={data.full_name} required/></label><label>شماره ورود<input value={data.phone} disabled/></label>{data.role==='student'&&<><label>پایه<input name="grade" defaultValue={data.grade}/></label><label>رشته<input name="major" defaultValue={data.major}/></label><label>مدرسه<input name="school" defaultValue={data.school}/></label><label className="full">هدف تحصیلی<textarea name="goal" defaultValue={data.goal}/></label></>}<button className="btn btn-primary" disabled={save.isPending}><Save/> ذخیره تغییرات</button>{save.isSuccess&&<span className="success-note">تغییرات ذخیره شد.</span>}</form></div>
}

export function SettingsPage({user:_user}:{user?:User}={}){
  const [accountView,setAccountView]=useState<'summary'|'edit'|'password'>('summary')

  const qc=useQueryClient(),[schedule,setSchedule]=useState<Record<string,string[]>>({}),[extras,setExtras]=useState<Record<string,string>>({}),[advisorLevels,setAdvisorLevels]=useState<string[]>([]),[newPhoto,setNewPhoto]=useState<ProfilePhoto>(),[photoError,setPhotoError]=useState('')
  const {data,isLoading,error}=useQuery({queryKey:['profile'],queryFn:()=>api<Profile>('/profile')})
  useEffect(()=>{if(data?.role==='student'){setSchedule(data.school_schedule||{});setExtras(data.extra_classes||{})}if(data?.role==='advisor')setAdvisorLevels(data.work_levels||[data.education_level||'upper_secondary'])},[data])
  const save=useMutation({mutationFn:(body:Record<string,unknown>)=>{if(body.extra_classes&&!validSchool(body.extra_classes as Record<string,string>))throw new Error('ساعت‌ها و عنوان کلاس‌ها را بررسی کنید');return api('/profile',{method:'PATCH',body:JSON.stringify(body)})},onSuccess:()=>{setNewPhoto(undefined);qc.invalidateQueries({queryKey:['profile']});qc.invalidateQueries({queryKey:['me']})}})
  if(isLoading)return <State/>;if(error||!data)return <ErrorBox error={error}/>
  const submit=(event:React.FormEvent<HTMLFormElement>)=>{event.preventDefault();const form=new FormData(event.currentTarget),body:Record<string,unknown>={full_name:form.get('full_name'),profile_photo:newPhoto}
    if(data.role==='student')Object.assign(body,{grade:form.get('grade'),major:form.get('major'),school:form.get('school'),goal:form.get('goal'),national_code:form.get('national_code'),birth_date:form.get('birth_date')||undefined,parent_name:form.get('parent_name'),parent_phone:form.get('parent_phone'),address:form.get('address'),strengths:form.get('strengths'),weaknesses:form.get('weaknesses'),average_grade7:form.get('average_grade7')?Number(form.get('average_grade7')):null,average_grade8:form.get('average_grade8')?Number(form.get('average_grade8')):null,average_grade9:form.get('average_grade9')?Number(form.get('average_grade9')):null,average_grade10:form.get('average_grade10')?Number(form.get('average_grade10')):null,average_grade11:form.get('average_grade11')?Number(form.get('average_grade11')):null,average_grade12:form.get('average_grade12')?Number(form.get('average_grade12')):null,school_schedule:schedule,extra_classes:extras})
    if(data.role==='advisor')Object.assign(body,{national_code:form.get('national_code'),birth_date:form.get('birth_date'),address:form.get('address'),work_levels:advisorLevels,education_degree:form.get('education_degree'),education_field:form.get('education_field'),experience_years:Number(form.get('experience_years')),support_capacity:Number(form.get('support_capacity')),academic_year:form.get('academic_year'),bio:form.get('bio')})
    save.mutate(body)}
  if (isMobileApp() && ['student','advisor'].includes(data.role) && accountView !== 'edit') {
    if(accountView === 'password') return <div className="phone-plan-list"><button onClick={()=>setAccountView('summary')}>بازگشت به حساب</button><PasswordChange student={data.role==='student'}/></div>
    const fields = [['نام',data.full_name],['شماره موبایل',data.phone],['پایه',data.grade],['رشته',data.major || data.education_field],['مدرسه',data.school],['هدف',data.goal],['مدرک',data.education_degree],['معرفی',data.bio]]
    return <section className="phone-plan-list"><article>{fields.filter(([,value])=>value).map(([label,value])=><p key={label}>{label} · {value}</p>)}<button onClick={()=>setAccountView('edit')}>{data.role==='student'?'مشخصات و برنامهٔ مدرسه‌ام':'ویرایش مشخصات'}</button></article><button onClick={()=>setAccountView('password')}>عوض کردن رمز عبور</button></section>
  }
  const displayedPhoto=newPhoto||data.pending_profile_photo||data.profile_photo
  return <div className="content-page">{isMobileApp()&&<button className="phone-back" onClick={()=>setAccountView('summary')}>بازگشت به حساب</button>}<PageHead title="تنظیمات" subtitle={data.role==='advisor'?'اطلاعات حرفه‌ای و ظرفیت پذیرش سال تحصیلی':'اطلاعات حساب، سوابق و برنامه مدرسه'}/><form className="settings-form panel expanded" onSubmit={submit}><div className="settings-photo full"><div className={'profile-photo-preview '+(data.profile_photo_pending&&!newPhoto?'pending':'')}>{displayedPhoto?<img src={photoUrl(displayedPhoto)} alt="عکس پرسنلی"/>:<UserRound/>}</div><div><b>عکس پرسنلی</b><p>عکس جدید پس از تأیید مدیر جایگزین عکس فعلی می‌شود.</p>{data.profile_photo_pending&&!newPhoto&&<small>این عکس در انتظار بررسی مدیر است و پس از تأیید در پروفایل نمایش داده می‌شود.</small>}<label className="btn btn-outline"><Camera/> {newPhoto||data.profile_photo_pending?'انتخاب عکس دیگر':'تغییر عکس'}<input type="file" accept="image/jpeg,image/png,image/webp" onChange={async e=>{const file=e.target.files?.[0];if(!file)return;setPhotoError('');try{setNewPhoto(await prepareProfilePhoto(file))}catch(error){setPhotoError(error instanceof Error?error.message:'عکس معتبر نیست')}e.target.value=''}}/></label>{photoError&&<em>{photoError}</em>}</div></div><label>نام و نام خانوادگی<input name="full_name" defaultValue={data.full_name} required/></label><label>شماره ورود<input value={data.phone} disabled/></label>
    {data.role==='student'&&<><label>کد ملی<input name="national_code" inputMode="numeric" maxLength={10} defaultValue={data.national_code}/></label><label>تاریخ تولد<input name="birth_date" placeholder="۱۴۰۰/۰۱/۰۱" defaultValue={data.birth_date}/></label><label>نام والد<input name="parent_name" defaultValue={data.parent_name}/></label><label>شماره موبایل والد<input name="parent_phone" inputMode="tel" maxLength={11} defaultValue={data.parent_phone}/></label><label className="full">نشانی<textarea name="address" defaultValue={data.address}/></label><label>پایه<select name="grade" defaultValue={data.grade}>{['هفتم','هشتم','نهم','دهم','یازدهم','دوازدهم','پشت کنکوری'].map(value=><option key={value}>{value}</option>)}</select></label><label>رشته<input name="major" defaultValue={data.major}/></label><label>مدرسه<input name="school" defaultValue={data.school}/></label><label className="full">هدف تحصیلی<textarea name="goal" defaultValue={data.goal}/></label><label className="full">نقاط قوت<textarea name="strengths" defaultValue={readableProfileText(data.strengths)}/></label><label className="full">نقاط قابل بهبود<textarea name="weaknesses" defaultValue={readableProfileText(data.weaknesses)}/></label><div className="settings-averages full">{[['average_grade7','معدل هفتم'],['average_grade8','معدل هشتم'],['average_grade9','معدل نهم'],['average_grade10','معدل دهم'],['average_grade11','معدل یازدهم'],['average_grade12','معدل دوازدهم']].map(([name,label])=><label key={name}>{label}<input name={name} type="number" min="0" max="20" step=".01" defaultValue={String(data[name as keyof Profile]??'')}/></label>)}</div><SchoolEditor schedule={schedule} extras={extras} onSchedule={setSchedule} onExtras={setExtras}/></>}
    {data.role==='advisor'&&<><label>کد ملی<input name="national_code" inputMode="numeric" maxLength={10} defaultValue={data.national_code}/></label><label>تاریخ تولد<input name="birth_date" placeholder="۱۴۰۰/۰۱/۰۱" defaultValue={data.birth_date}/></label><label className="full">نشانی<textarea name="address" defaultValue={data.address}/></label><div className="work-levels full"><span>مقطع کاری</span><label><input type="checkbox" checked={advisorLevels.includes('lower_secondary')} onChange={e=>setAdvisorLevels(e.target.checked?[...advisorLevels,'lower_secondary']:advisorLevels.filter(level=>level!=='lower_secondary'))}/> متوسطه اول <small>پایه‌های هفتم، هشتم و نهم</small></label><label><input type="checkbox" checked={advisorLevels.includes('upper_secondary')} onChange={e=>setAdvisorLevels(e.target.checked?[...advisorLevels,'upper_secondary']:advisorLevels.filter(level=>level!=='upper_secondary'))}/> متوسطه دوم <small>پایه‌های دهم، یازدهم و دوازدهم</small></label>{advisorLevels.length===0&&<small>حداقل یک مقطع را انتخاب کنید.</small>}</div><label>مدرک تحصیلی<input name="education_degree" defaultValue={data.education_degree}/></label><label>رشته تحصیلی<input name="education_field" defaultValue={data.education_field}/></label><label>سابقه کاری (سال)<input name="experience_years" type="number" min="0" defaultValue={data.experience_years}/></label><label>ظرفیت سال تحصیلی<input name="support_capacity" type="number" min={data.assigned_students||1} max="500" defaultValue={data.support_capacity}/><small>{data.assigned_students||0} دانش‌آموز فعال؛ {data.remaining_capacity||0} ظرفیت باقی‌مانده</small></label><label>سال تحصیلی<input name="academic_year" defaultValue={data.academic_year}/></label><label className="full">معرفی مشاور، سوابق و توضیحات پروفایل<textarea name="bio" defaultValue={data.bio}/></label>{data.profile_changes_pending&&<div className="success-note full">تغییرات قبلی شما در انتظار تأیید مدیر است. ثبت دوباره، همان درخواست را به‌روزرسانی می‌کند.</div>}</>}
    <button className="btn btn-primary" disabled={save.isPending||(data.role==='advisor'&&advisorLevels.length===0)}><Save/> ذخیره تغییرات</button>{save.isSuccess&&<span className="success-note">{data.role==='advisor'?'تغییرات برای تأیید مدیر ارسال شد.':'تغییرات ذخیره شد.'}</span>}{save.error&&<ErrorBox error={save.error}/>}</form><PasswordChange student={data.role==='student'}/></div>
}

export function ChatPanel({counterpart,currentUser}:{counterpart:User;currentUser:User}){
  const qc=useQueryClient();const {data=[],isLoading,error}=useQuery({queryKey:['messages',counterpart.id],queryFn:()=>api<Message[]>(`/messages?counterpart_id=${counterpart.id}`),refetchInterval:5000})
  const newestUnread=data.filter(message=>message.sender_id===counterpart.id&&!message.read_at).at(-1)?.id
  useEffect(()=>{if(newestUnread)api(`/messages/${counterpart.id}/read`,{method:'POST'}).then(()=>{qc.invalidateQueries({queryKey:['messages',counterpart.id]});qc.invalidateQueries({queryKey:['notification-summary']});qc.invalidateQueries({queryKey:['notifications']})}).catch(()=>{})},[newestUnread,counterpart.id,qc])
  const send=useMutation({mutationFn:(body:string)=>api('/messages',{method:'POST',body:JSON.stringify({recipient_id:counterpart.id,body})}),onSuccess:()=>qc.invalidateQueries({queryKey:['messages',counterpart.id]})})
  if(isLoading)return <State/>;if(error)return <ErrorBox error={error}/>
  return <div className="chat-shell"><header><span className="avatar">{counterpart.full_name[0]}</span><div><b>{counterpart.full_name}</b><small>{counterpart.role==='advisor'?'مشاور شما':'دانش‌آموز'}</small></div><i>به‌روزرسانی خودکار</i></header><div className="message-list">{!data.length&&<State text="هنوز پیامی ردوبدل نشده است."/>}{data.map(m=><article key={m.id} className={m.sender_id===currentUser.id?'mine':''}><p>{m.body}</p><small>{fmt(m.created_at)} {m.sender_id===currentUser.id&&(m.read_at?'· خوانده شد':'· ارسال شد')}</small></article>)}</div><form onSubmit={e=>{e.preventDefault();const input=e.currentTarget.elements.namedItem('message') as HTMLInputElement;if(input.value.trim()){send.mutate(input.value.trim());input.value=''}}}><input name="message" maxLength={3000} autoComplete="off" placeholder="پیام خود را بنویسید..."/><button disabled={send.isPending}><Send/></button></form></div>
}

export function StudentChatPage({user}:{user:User}){const {data,isLoading,error}=useQuery({queryKey:['my-advisor'],queryFn:()=>api<User|null>('/students/advisor')});if(isLoading)return <State/>;if(error)return <ErrorBox error={error}/>;return <div className="content-page narrow"><PageHead title="گفت‌وگو با مشاور" subtitle="ارتباط مستقیم با مشاور اختصاصی"/>{data?<ChatPanel counterpart={data} currentUser={user}/>:<State text="هنوز مشاوری به شما تخصیص داده نشده است."/>}</div>}

type ExamRun={session_id:string;duration_minutes:number;questions:{id:string;text:string;options:string[]}[]}
export function ExamsPage(){
  const qc=useQueryClient();const [run,setRun]=useState<ExamRun>();const [answers,setAnswers]=useState<Record<string,number>>({});const [left,setLeft]=useState(0);const {data,isLoading,error}=useQuery({queryKey:['exams'],queryFn:()=>api<ExamListItem[]>('/exams')})
  useEffect(()=>{if(!run)return;setLeft(run.duration_minutes*60);const timer=setInterval(()=>setLeft(v=>Math.max(0,v-1)),1000);return()=>clearInterval(timer)},[run])
  const start=useMutation({mutationFn:(id:string)=>api<ExamRun>(`/exam-sessions/${id}/start`,{method:'POST'}),onSuccess:r=>setRun(r)})
  const submit=useMutation({mutationFn:async()=>{if(!run)return;for(const [question_id,selected_index] of Object.entries(answers))await api(`/exam-sessions/${run.session_id}/answers`,{method:'PUT',body:JSON.stringify({question_id,selected_index,elapsed_seconds:0,client_version:1,idempotency_key:crypto.randomUUID()})});return api(`/exam-sessions/${run.session_id}/submit`,{method:'POST'})},onSuccess:()=>{setRun(undefined);setAnswers({});qc.invalidateQueries({queryKey:['exams']})}})
  if(isLoading)return <State/>;if(error)return <ErrorBox error={error}/>
  if(run)return <div className="content-page exam-run"><div className="exam-top"><PageHead title="در حال برگزاری آزمون" subtitle={`${run.questions.length} سؤال`}/><b><Clock3/>{Math.floor(left/60).toString().padStart(2,'0')}:{(left%60).toString().padStart(2,'0')}</b></div>{run.questions.map((q,i)=><section className="question-card" key={q.id}><h3>{i+1}. {q.text}</h3>{q.options.map((o,j)=><label key={j} className={answers[q.id]===j?'chosen':''}><input type="radio" name={q.id} onChange={()=>setAnswers(a=>({...a,[q.id]:j}))}/>{o}</label>)}</section>)}<button className="btn btn-primary" disabled={submit.isPending} onClick={()=>submit.mutate()}>ثبت و پایان آزمون</button></div>
  return <div className="content-page"><StudentAssignedExamsPage/>{(!isMobileApp()||Boolean(data?.length))&&<PageHead title="آزمون‌های آنلاین" subtitle="آزمون‌های فعال و نتایج ثبت‌شده"/>}<div className="exam-grid">{data?.map(exam=><article className="panel" key={exam.id}><BookOpen/><div><h2>{exam.title}</h2><p>{exam.question_count} سؤال · {exam.duration_minutes} دقیقه</p></div>{exam.session?.status==='submitted'?<strong className="exam-score">{exam.session.score}٪</strong>:<button className="small-primary" onClick={()=>start.mutate(exam.id)}>شروع آزمون</button>}</article>)}</div></div>
}

type AdvisorStudent=User&{plan_days_remaining?:number|null;yesterday_report_submitted?:boolean;risk:string;progress:number;last_activity?:string;last_message?:string;last_message_at?:string}
export function AdvisorStudentsPage() {
 const nav = useNavigate()
 const [params] = useSearchParams()
 const [search, setSearch] = useState('')
 const section = advisorStudentSections.find(item => item.key === params.get('section'))
 const {data,isLoading,error}=useQuery({queryKey:['advisor-dashboard'],queryFn:()=>api<{students:AdvisorStudent[]}>('/advisors/dashboard')})
 const {data:alerts}=useQuery({queryKey:['notification-summary'],queryFn:()=>api<{expired_student_ids:string[]}>('/notifications/summary'),refetchInterval:15000})
 const rows = data?.students?.filter(student => normalizeAdvisorSearch(student.full_name).includes(normalizeAdvisorSearch(search))).sort((a,b)=>(a.plan_days_remaining??Infinity)-(b.plan_days_remaining??Infinity)) ?? []
 if(isLoading)return <State/>
 if(error)return <ErrorBox error={error}/>
 if(isMobileApp()) return <section className="phone-plan-list"><p>برنامه‌ریزی و پیگیری</p>
  <input type="search" className="queue-search" placeholder="جست‌وجوی نام دانش‌آموز" aria-label="نام دانش‌آموز" value={search} onChange={event=>setSearch(event.target.value)}/>
  {rows.map(student=><article className="phone-queue-row" key={student.id}>
    <button className="queue-chat" aria-label={'گفتگو با '+student.full_name} onClick={()=>nav(advisorMessengerThread(student.id))}><MessageSquare/></button>
    <button className="queue-file" onClick={()=>nav(section?.key==='chat'?advisorMessengerThread(student.id):'/app/advisor/students/'+student.id+'/'+(section?.key||'file'))}>
      <strong>{student.full_name}</strong><small>{student.plan_days_remaining==null?'بدون برنامه':student.plan_days_remaining.toLocaleString('fa-IR')+' روز باقی‌مانده'} · {student.progress.toLocaleString('fa-IR')}٪ پیشرفت</small>
      <progress max={100} value={student.progress}/><small><span aria-hidden="true">{student.yesterday_report_submitted?'✅':'❌'}</span> {student.yesterday_report_submitted?'گزارش دیروز ثبت شده':'گزارش دیروز ثبت نشده'}</small>
    </button></article>)}
  {!rows.length&&<article>دانش‌آموزی پیدا نشد.</article>}</section>
 return <div className="content-page">
  <PageHead title="دانش‌آموزان" subtitle={section ? `برای باز کردن «${section.label}» یک دانش‌آموز انتخاب کنید.` : 'پرونده، عملکرد، برنامه و پیام‌های دانش‌آموزان شما'}/>
  <div className="list-search"><Search/><input value={search} onChange={e=>setSearch(e.target.value)} placeholder="جست‌وجوی نام دانش‌آموز..." aria-label="جست‌وجوی نام دانش‌آموز"/></div>
  <div className="student-cards">{rows.map(s=><button key={s.id} onClick={()=>nav(section?.key === 'chat' ? advisorMessengerThread(s.id) : `/app/advisor/students/${s.id}/${section?.key ?? (isMobileApp()?'file':'report')}`)}>
   <span className="avatar">{s.full_name[0]}</span><div><b>{s.full_name}{alerts?.expired_student_ids?.includes(s.id)&&<i className="inline-alert-dot"/>}</b><small>{alerts?.expired_student_ids?.includes(s.id)?'برنامه تمام شده؛ نیازمند برنامه جدید':s.last_activity||'بدون فعالیت اخیر'}</small><p>{s.last_message||'بدون پیام اخیر'}</p></div>
   <em className={s.risk==='بالا'?'high':''}>{s.risk}</em><strong>{s.progress}٪</strong>
  </button>)}</div>
  {!rows.length&&<p className="empty-state">دانش‌آموزی پیدا نشد.</p>}
 </div>
}

type DraftActivity={day:string;subject:string;title:string;start_time:string;end_time:string}
function LegacyPlanBuilder({studentId}:{studentId:string}){const qc=useQueryClient();const [title,setTitle]=useState('برنامه هفتگی');const [week,setWeek]=useState('هفته جاری');const [items,setItems]=useState<DraftActivity[]>([{day:'شنبه',subject:'',title:'',start_time:'08:00',end_time:'09:00'}]);const {data}=useQuery({queryKey:['plans','advisor'],queryFn:()=>api<WeeklyPlan[]>('/plans')});const create=useMutation({mutationFn:async()=>{const plan=await api<{id:string}>('/plans',{method:'POST',body:JSON.stringify({student_id:studentId,title,week_label:week,activities:items})});await api(`/plans/${plan.id}/publish`,{method:'POST'});return plan},onSuccess:()=>qc.invalidateQueries({queryKey:['plans','advisor']})});const update=(i:number,key:keyof DraftActivity,value:string)=>setItems(all=>all.map((x,n)=>n===i?{...x,[key]:value}:x));return <div className="planner"><div className="planner-meta"><input value={title} onChange={e=>setTitle(e.target.value)} placeholder="عنوان برنامه"/><input value={week} onChange={e=>setWeek(e.target.value)} placeholder="بازه هفته"/></div>{items.map((item,i)=><div className="planner-row" key={i}><select value={item.day} onChange={e=>update(i,'day',e.target.value)}>{days.map(d=><option key={d}>{d}</option>)}</select><input type="time" step="900" value={item.start_time} onChange={e=>update(i,'start_time',e.target.value)}/><input type="time" step="900" value={item.end_time} onChange={e=>update(i,'end_time',e.target.value)}/><input value={item.subject} onChange={e=>update(i,'subject',e.target.value)} placeholder="درس"/><input value={item.title} onChange={e=>update(i,'title',e.target.value)} placeholder="عنوان فعالیت"/><button onClick={()=>setItems(a=>a.filter((_,n)=>n!==i))}><Trash2/></button></div>)}<div className="planner-actions"><button className="small-secondary" onClick={()=>setItems(a=>[...a,{day:'شنبه',subject:'',title:'',start_time:'08:00',end_time:'09:00'}])}><Plus/> افزودن بازه</button><button className="btn btn-primary" disabled={create.isPending||items.some(x=>!x.subject||!x.title)} onClick={()=>create.mutate()}><Save/> ذخیره و انتشار</button></div>{create.error&&<ErrorBox error={create.error}/>}<h2>نسخه‌های قبلی</h2>{data?.filter(p=>p.student_id===studentId).map(p=><div className="version-row" key={p.id}><b>{p.title}</b><span>{p.week_label} · نسخه {p.version}</span><em>{p.status==='published'?'منتشرشده':'پیش‌نویس'}</em></div>)}</div>}

type AdvisorStudentProfile=Omit<Profile,keyof User>
const previousGradeAverage:Record<string,keyof Pick<AdvisorStudentProfile,
 'average_grade7'|'average_grade8'|'average_grade9'|'average_grade10'|'average_grade11'|'average_grade12'>>={
 هشتم:'average_grade7',
 نهم:'average_grade8',
 دهم:'average_grade9',
 یازدهم:'average_grade10',
 دوازدهم:'average_grade11',
 'پشت کنکوری':'average_grade12',
}

function AdvisorStudentProfileSummary({student,profile}:{student:User;profile?:AdvisorStudentProfile}){
 const averageField=previousGradeAverage[profile?.grade??'']
 const average=averageField?profile?.[averageField]:undefined
 const fields:{label:string;value?:string;phone?:boolean}[][]=[
  [{label:'رشته',value:profile?.major},{label:'پایه',value:profile?.grade}],
  [{label:'مدرسه',value:profile?.school},{label:'معدل سال قبل',value:average?.toLocaleString('fa-IR',{maximumFractionDigits:2})}],
  [{label:'موبایل دانش‌آموز',value:student.phone,phone:true},{label:'موبایل ولی',value:profile?.parent_phone,phone:true}],
  [{label:'نام ولی',value:profile?.parent_name},{label:'هدف تحصیلی',value:profile?.goal}],
 ]
 return <table className="advisor-student-profile-table" aria-label="مشخصات دانش‌آموز">
  <tbody>{fields.map(row=><tr key={row[0].label}>{row.map(({label,value,phone})=>
   <Fragment key={label}>
    <th scope="row">{label}:</th>
    <td>{value?.trim()?(phone?<bdi dir="ltr">{value}</bdi>:value):<span className="advisor-profile-empty">ثبت نشده</span>}</td>
   </Fragment>
  )}</tr>)}</tbody>
 </table>
}

export function StudentFilePage({user,studentId,tab}:{user:User;studentId:string;tab:string}){
 const [fileParams]=useSearchParams()
 const nav=useNavigate()
 const {data,isLoading,error}=useQuery({queryKey:['student-file',studentId],queryFn:()=>api<ReportData&{student:User;profile?:AdvisorStudentProfile}>(`/advisors/students/${studentId}/report`)})
 if(isLoading)return <State/>
 if(error||!data)return <ErrorBox error={error}/>
 if (tab === 'study-reports') return <Navigate to={`/app/advisor/students/${studentId}/report`} replace/>
 if(tab==='file' && isMobileApp()){
   const base='/app/advisor/students/'+encodeURIComponent(studentId)+'/'
   const sections=[['plan?view=new','نوشتن برنامه جدید'],['plan?view=published','برنامه‌های ارسال‌شده'],['plan?view=draft','پیش‌نویس برنامه‌ها'],['report','گزارش کار'],['school-exams','برنامه امتحانات'],['exams','آزمون‌های دانش‌آموز'],['chat','گفتگو'],...advisorStudentSections.filter(item=>!['plan','report','school-exams','exams','chat'].includes(item.key)).map(item=>[item.key,item.label])]
   const link = ([key,label]:string[]) => <button key={key} onClick={()=>nav(key==='chat'?advisorMessengerThread(studentId):base+key)}>{label}</button>
   return <section className="phone-plan-list student-file-menu"><h2>{data.student.full_name}</h2>{sections.slice(0,7).map(link)}<AdvisorStudentProfileSummary student={data.student} profile={data.profile}/><details><summary>سایر بخش‌های پرونده</summary>{sections.slice(7).map(link)}</details></section>

 }
 return <div className="content-page">
  {isMobileApp()?<p className="phone-file-name">{data.student.full_name}</p>:<><header className="advisor-student-file-heading">
   <PageHead back={()=>nav('/app/advisor/overview')} backLabel="بازگشت به صفحه اصلی" title={data.student.full_name} subtitle="پرونده اختصاصی دانش‌آموز"/>
   <AdvisorStudentProfileSummary student={data.student} profile={data.profile}/>
  </header>
  <div className="file-tabs">{advisorStudentSections.map(({key,label})=><button key={key} className={tab===key?'active':''} onClick={()=>nav(key==='chat'?advisorMessengerThread(studentId):`/app/advisor/students/${studentId}/${key}`)}>{label}</button>)}</div></>}
  {tab==='school-exams'?<SchoolExams key={studentId} studentId={studentId}/>:tab==='academic-calendar'?<AcademicCalendarPage mode="advisor" user={user} studentId={studentId}/>:tab==='external-results'?<ExternalResultsPage studentId={studentId}/>:tab==='school-schedule'?<SchoolSchedulePage studentId={studentId}/>:tab==='report'?<><AdvisorStudentPerformance key={studentId} studentId={studentId} studentName={data.student.full_name}/><details className="advisor-performance-totals"><summary>نمایش آمار کلی و نمودارهای پیشرفت</summary><ProgressPage studentId={studentId}/></details></>:tab==='plan'?<AdvisorPlanWorkspace view={isMobileApp()?fileParams.get("view"):null} key={studentId} studentId={studentId} studentName={data.student.full_name} advisorName={user.full_name}/>:tab==='renewal-billing'?<AdvisorRenewalBilling key={studentId} studentId={studentId} mode={data.student.renewal_billing_mode ?? (data.student.referred_by_advisor_id ? 'site_only' : 'full')}/>:tab==='books'?<BooksPage mode="advisor" studentId={studentId}/>:tab==='evaluation'?<AdvisorEvaluationPage key={studentId} studentId={studentId}/>:tab==='exams'?<AdvisorAssignedExamsPage studentId={studentId}/>:<ChatPanel counterpart={data.student} currentUser={user}/>}
 </div>
}

export function AdvisorPlanWorkspace({studentId,studentName,advisorName,view=null}:{studentId:string;studentName:string;advisorName:string;view?:string|null}){
 const [section,setSection]=useState<'new'|'history'|null>(view==='new'?'new':view==='draft'||view==='published'?'history':null)
 const [started,setStarted]=useState(view==='new')
 const [editing,setEditing]=useState<WeeklyPlan|undefined>(),[editorKey,setEditorKey]=useState(0)
 const [currentDraftId,setCurrentDraftId]=useState<string|undefined>()
 const editDraft=(plan:WeeklyPlan)=>{setEditing(plan);setEditorKey(k=>k+1);setStarted(true);setSection('new')}
 const draftDeleted=(id:string)=>{if(currentDraftId===id||editing?.id===id){setEditing(undefined);setCurrentDraftId(undefined);setStarted(false);setEditorKey(k=>k+1)}}
 return <div className="advisor-plan-workspace">
  {(!isMobileApp()||!view)&&<div className="advisor-plan-choices">
   <button className="advisor-plan-choice" aria-expanded={section==='new'} aria-controls="advisor-new-plan" onClick={()=>{if(editing){setEditing(undefined);setEditorKey(k=>k+1)}setStarted(true);setSection(section==='new'&&!editing?null:'new')}}><Plus/><span>نوشتن برنامه جدید</span></button>
   <button className="advisor-plan-choice" aria-expanded={section==='history'} aria-controls="advisor-plan-history" onClick={()=>setSection(section==='history'?null:'history')}><BookOpen/><span>نسخه‌های قبلی برنامه</span></button>
  </div>}
  <div className="advisor-plan-section" id="advisor-new-plan" hidden={section!=='new'}>{started&&<PlanBuilder key={studentId+":"+editorKey} initialPlan={editing} studentId={studentId} studentName={studentName} advisorName={advisorName} onDraftIdChange={setCurrentDraftId}/>}</div>
  {section==='history'&&<div className="advisor-plan-section" id="advisor-plan-history"><AdvisorPlanArchive initialCategory={view==='draft'?'draft':'published'} studentId={studentId} studentName={studentName} advisorName={advisorName} onEditDraft={editDraft} onDraftDeleted={draftDeleted} renderPlan={plan=><ReadOnlyPlanTable plan={plan} studentName={studentName} advisorName={advisorName}/>}/></div>}
 </div>
}

export function AdvisorMessagesPage({user}:{user:User}){const [selected,setSelected]=useState<User>();const {data,isLoading,error}=useQuery({queryKey:['advisor-dashboard'],queryFn:()=>api<{students:AdvisorStudent[]}>('/advisors/dashboard')});const {data:alerts}=useQuery({queryKey:['notification-summary'],queryFn:()=>api<{unread_by_sender:Record<string,number>}>('/notifications/summary'),refetchInterval:15000});if(isLoading)return <State/>;if(error)return <ErrorBox error={error}/>;return <div className="content-page"><PageHead title="پیام‌ها" subtitle="گفت‌وگوهای شما با دانش‌آموزان"/><div className="messages-layout"><aside>{data?.students.map(s=><button className={selected?.id===s.id?'active':''} onClick={()=>setSelected(s)} key={s.id}><span className="avatar">{s.full_name[0]}</span><div><b>{s.full_name}</b><small>{s.last_message||'شروع گفت‌وگو'}</small></div>{!!alerts?.unread_by_sender[s.id]&&<i className="conversation-alert-dot"/>}</button>)}</aside><main>{selected?<ChatPanel counterpart={selected} currentUser={user}/>:<State text="یک دانش‌آموز را برای گفت‌وگو انتخاب کنید."/>}</main></div></div>}

type TableDay={id:string;label:string;date:string}
type TableSlot={id:string;start:string;end:string}

const defaultTableDays=()=>days.map(label=>({id:crypto.randomUUID(),label,date:''}))
const defaultTableSlots=()=>[['08:00','10:00'],['10:00','12:00'],['12:00','14:00'],['14:00','16:00'],['16:00','18:00'],['18:00','20:00']].map(([start,end])=>({id:crypto.randomUUID(),start,end}))
const cellKey=(dayId:string,slotId:string)=>`${dayId}|${slotId}`
const activityAt=(plan:WeeklyPlan,day:string,start:string,end:string)=>plan.activities.find(item=>item.day===day&&item.start_time===start&&item.end_time===end)

function LegacyReadOnlyPlanTable({plan,onUpdate,updating=false,tableRef}:{plan:WeeklyPlan;onUpdate?:(item:PlanActivity,form:FormData)=>void;updating?:boolean;tableRef?:{current:HTMLDivElement|null}}){
  return <div className="plan-table-document" ref={tableRef} dir="rtl">
    <div className="plan-document-head"><div><h2>{plan.title}</h2><p>{plan.week_label} · نسخه {plan.version}</p></div><span>مهیاد</span></div>
    <div className="schedule-table-scroll"><table className="schedule-grid readonly-grid"><thead><tr><th className="day-column">روز و تاریخ</th>{plan.time_slots.map(slot=><th key={`${slot.start}-${slot.end}`}><b>{slot.start}</b><span>تا {slot.end}</span></th>)}</tr></thead><tbody>{plan.days.map(day=><tr key={day.key??day.label}><th className="day-column"><b>{day.label}</b><span>{day.date||'بدون تاریخ'}</span></th>{plan.time_slots.map(slot=>{const item=activityAt(plan,day.key??day.label,slot.start,slot.end);return <td key={`${day.label}-${slot.start}`} className={item?'filled':''}>{item?<><p>{item.title}</p>{onUpdate&&<details data-html2canvas-ignore="true"><summary>{item.status==='completed'?'انجام شد':'ثبت عملکرد'}</summary><form onSubmit={event=>{event.preventDefault();onUpdate(item,new FormData(event.currentTarget))}}><select name="status" defaultValue={item.status}><option value="pending">انجام نشده</option><option value="in_progress">در حال انجام</option><option value="completed">انجام شد</option></select><input name="actual_minutes" type="number" min="0" defaultValue={item.actual_minutes} placeholder="دقیقه واقعی"/><input name="test_count" type="number" min="0" defaultValue={item.test_count} placeholder="تعداد تست"/><input name="note" defaultValue={item.note} placeholder="یادداشت"/><button disabled={updating}><Save/> ذخیره</button></form></details>}</>:<span className="empty-cell">—</span>}</td>})}</tr>)}</tbody></table></div>
  </div>
}

export function StudentPlanPage({mobileApp=false}:{mobileApp?:boolean}={}){
  const [params,setParams]=useSearchParams()
  const qc=useQueryClient(),tableRef=useRef<HTMLDivElement|null>(null)
  const [selectedId,setSelectedId]=useState(''),[exporting,setExporting]=useState(false)
  const {data=[],isLoading,error}=useQuery({queryKey:['plans'],queryFn:()=>api<WeeklyPlan[]>('/plans')})
  useEffect(()=>{if(data.length&&!selectedId)setSelectedId(data[0].id)},[data,selectedId])
  const {data:studentProfile,isPending:studentProfilePending}=useQuery({queryKey:['profile'],queryFn:()=>api<Profile>('/profile')})
  const {data:advisor,isPending:advisorPending}=useQuery({queryKey:['my-advisor'],queryFn:()=>api<User|null>('/students/advisor')})
  const selected=mobileApp ? data.find(plan=>plan.status==='published' && plan.id===params.get("plan")) : data.find(plan=>plan.id===selectedId)||data[0]
  useEffect(()=>{if(selected)api(`/plans/${selected.id}/view`,{method:'POST'}).then(()=>{qc.invalidateQueries({queryKey:['notification-summary']});qc.invalidateQueries({queryKey:['notifications']})}).catch(()=>{})},[selected?.id,qc])
  const [downloadError,setDownloadError]=useState('')
  const downloadPending=exporting||studentProfilePending||advisorPending
  const download=async(colored=false)=>{if(downloadPending||!selected||!tableRef.current)return;setExporting(true);setDownloadError('');try{await exportPlanPdf(tableRef.current,selected,colored)}catch(e){setDownloadError(e instanceof Error?e.message:'دانلود ناموفق بود؛ دوباره تلاش کنید.')}finally{setExporting(false)}}
  if(isLoading)return <State/>;if(error)return <ErrorBox error={error}/>
  if(mobileApp && !selected) return <section className="phone-plan-list"><p>ببین برنامهٔ این هفته چه خبر است.</p>{data.some(plan=>plan.status==='published') ? data.filter(plan=>plan.status==='published').map(plan=><article key={plan.id}><h3>{plan.title}</h3><p>{plan.week_label}</p><button onClick={()=>setParams({plan:plan.id})}>باز کردن برنامه</button></article>) : <State text="هنوز برنامه‌ای برای شما منتشر نشده است."/>}</section>
  return <div className="content-page student-plan-page"><PageHead title="برنامه من/گزارش عملکرد" subtitle="برنامه‌ات را دنبال کن و گزارش واقعیِ پیشرفتت را ثبت کن."/>{!selected?<State text="هنوز برنامه‌ای برای شما منتشر نشده است."/>:<>{mobileApp ? <button className="phone-back" onClick={()=>setParams({})}>بازگشت به دفتر برنامه‌ام</button> : <StudentPlanPicker plans={data} selected={selected} onChange={setSelectedId}/>}<div className="student-plan-downloads"><button className="btn download-color" disabled={downloadPending} onClick={()=>void download(true)}><Download/>دانلود رنگی برنامه</button><button className="btn download-mono" disabled={downloadPending} onClick={()=>void download()}><Download/>دانلود سیاه و سفید</button></div>{exporting&&<p role="status" className="download-status">در حال ساخت PDF…</p>}{downloadError&&<p role="alert">{downloadError}</p>}<StudyReportPlan key={selected.id} plan={selected} student studentName={studentProfile?.full_name||'—'} advisorName={advisor?.full_name||'—'} tableRef={tableRef}/></>}</div>
}

function addMinutes(time:string,minutes:number){const [hour,minute]=time.split(':').map(Number);const total=Math.min(23*60+45,hour*60+minute+minutes);return `${String(Math.floor(total/60)).padStart(2,'0')}:${String(total%60).padStart(2,'0')}`}

function LegacyDatedPlanBuilder({studentId}:{studentId:string}){
  const qc=useQueryClient();const [title,setTitle]=useState('برنامه هفتگی'),[week,setWeek]=useState('هفته جاری')
  const [tableDays,setTableDays]=useState<TableDay[]>(defaultTableDays),[slots,setSlots]=useState<TableSlot[]>(defaultTableSlots),[cells,setCells]=useState<Record<string,string>>({}),[dragged,setDragged]=useState<number|null>(null)
  const {data=[]}=useQuery({queryKey:['plans','advisor'],queryFn:()=>api<WeeklyPlan[]>('/plans')})
  const moveDay=(from:number,to:number)=>{if(to<0||to>=tableDays.length)return;setTableDays(current=>{const next=[...current];const [row]=next.splice(from,1);next.splice(to,0,row);return next})}
  const updateSlot=(id:string,key:'start'|'end',value:string)=>setSlots(current=>current.map(slot=>slot.id===id?{...slot,[key]:value}:slot))
  const addSlot=()=>setSlots(current=>{const start=current.at(-1)?.end||'08:00';return [...current,{id:crypto.randomUUID(),start,end:addMinutes(start,60)}]})
  const create=useMutation({mutationFn:async()=>{
    const activities=tableDays.flatMap(day=>slots.flatMap(slot=>{const text=cells[cellKey(day.id,slot.id)]?.trim();return text?[{day:day.label,subject:'برنامه',title:text,start_time:slot.start,end_time:slot.end}]:[]}))
    const plan=await api<{id:string}>('/plans',{method:'POST',body:JSON.stringify({student_id:studentId,title,week_label:week,days:tableDays.map(({label,date})=>({label,date})),time_slots:slots.map(({start,end})=>({start,end})),activities})})
    await api(`/plans/${plan.id}/publish`,{method:'POST'});return plan
  },onSuccess:()=>qc.invalidateQueries({queryKey:['plans','advisor']})})
  return <div className="table-planner"><div className="planner-meta"><label>عنوان برنامه<input value={title} onChange={event=>setTitle(event.target.value)}/></label><label>عنوان یا بازه هفته<input value={week} onChange={event=>setWeek(event.target.value)}/></label></div><div className="table-planner-hint"><p>روزها را با کشیدن ردیف یا فلش‌ها جابه‌جا کنید و داخل هر خانه توضیحات برنامه را بنویسید.</p><button className="small-secondary" onClick={addSlot}><Plus/> افزودن بازه زمانی</button></div><div className="schedule-table-scroll"><table className="schedule-grid editor-grid"><thead><tr><th className="day-column">روز و تاریخ</th>{slots.map(slot=><th key={slot.id}><input type="time" step="900" value={slot.start} onChange={event=>updateSlot(slot.id,'start',event.target.value)}/><span>تا</span><input type="time" step="900" value={slot.end} onChange={event=>updateSlot(slot.id,'end',event.target.value)}/><button aria-label="حذف بازه" disabled={slots.length===1} onClick={()=>setSlots(current=>current.filter(item=>item.id!==slot.id))}><Trash2/></button></th>)}</tr></thead><tbody>{tableDays.map((day,index)=><tr key={day.id} draggable onDragStart={()=>setDragged(index)} onDragOver={event=>event.preventDefault()} onDrop={()=>{if(dragged!==null)moveDay(dragged,index);setDragged(null)}}><th className="day-column"><div className="day-order"><button onClick={()=>moveDay(index,index-1)} disabled={index===0}><ArrowUp/></button><button onClick={()=>moveDay(index,index+1)} disabled={index===tableDays.length-1}><ArrowDown/></button></div><b>{day.label}</b><input type="date" value={day.date} onChange={event=>setTableDays(current=>current.map(item=>item.id===day.id?{...item,date:event.target.value}:item))}/></th>{slots.map(slot=><td key={slot.id}><textarea value={cells[cellKey(day.id,slot.id)]||''} onChange={event=>setCells(current=>({...current,[cellKey(day.id,slot.id)]:event.target.value}))} placeholder="توضیحات برنامه..."/></td>)}</tr>)}</tbody></table></div><div className="planner-actions"><span>{slots.length} بازه زمانی · {tableDays.length} روز</span><button className="btn btn-primary" disabled={create.isPending||!Object.values(cells).some(value=>value.trim())} onClick={()=>create.mutate()}><Save/> ذخیره و انتشار جدول</button></div>{create.isSuccess&&<div className="success-note">جدول برنامه با موفقیت منتشر شد.</div>}{create.error&&<ErrorBox error={create.error}/>}<h2>نسخه‌های قبلی</h2>{data.filter(plan=>plan.student_id===studentId).map(plan=><div className="version-row" key={plan.id}><b>{plan.title}</b><span>{plan.week_label} · نسخه {plan.version}</span><em>{plan.status==='published'?'منتشرشده':'پیش‌نویس'}</em></div>)}</div>
}

type JalaliSelection={year:number;month:number;day:number}
const persianMonths=['فروردین','اردیبهشت','خرداد','تیر','مرداد','شهریور','مهر','آبان','آذر','دی','بهمن','اسفند']
const jsWeekdays=['یکشنبه','دوشنبه','سه‌شنبه','چهارشنبه','پنجشنبه','جمعه','شنبه']
const faDigits=(value:string|number)=>String(value).replace(/\d/g,digit=>'۰۱۲۳۴۵۶۷۸۹'[Number(digit)])
const padDate=(value:number)=>String(value).padStart(2,'0')
const initialJalali=():JalaliSelection=>{const tomorrow=new Date();tomorrow.setDate(tomorrow.getDate()+1);const value=toJalaali(tomorrow);return {year:value.jy,month:value.jm,day:value.jd}}
export const buildJalaliWeek=(start:JalaliSelection,count=7):TableDay[]=>{const first=jalaaliToDateObject(start.year,start.month,start.day);return Array.from({length:count},(_,index)=>{const date=new Date(first);date.setDate(first.getDate()+index);const jalali=toJalaali(date);return {id:`day-${index}`,label:jsWeekdays[date.getDay()],date:faDigits(`${jalali.jy}/${padDate(jalali.jm)}/${padDate(jalali.jd)}`)}})}

function PersianDateSelector({value,onChange}:{value:JalaliSelection;onChange:(value:JalaliSelection)=>void}){
  const update=(key:keyof JalaliSelection,nextValue:number)=>{const next={...value,[key]:nextValue};next.day=Math.min(next.day,jalaaliMonthLength(next.year,next.month));onChange(next)}
  return <div className="persian-date-selector" aria-label="تاریخ شمسی شروع برنامه"><label>سال<select value={value.year} onChange={event=>update('year',Number(event.target.value))}>{Array.from({length:31},(_,index)=>1395+index).map(year=><option value={year} key={year}>{faDigits(year)}</option>)}</select></label><label>ماه<select value={value.month} onChange={event=>update('month',Number(event.target.value))}>{persianMonths.map((month,index)=><option value={index+1} key={month}>{month}</option>)}</select></label><label>روز<select value={value.day} onChange={event=>update('day',Number(event.target.value))}>{Array.from({length:jalaaliMonthLength(value.year,value.month)},(_,index)=>index+1).map(day=><option value={day} key={day}>{faDigits(day)}</option>)}</select></label></div>
}

function LegacyGridPlanBuilder({studentId}:{studentId:string}){
  const qc=useQueryClient();const [title,setTitle]=useState('برنامه هفتگی'),[week,setWeek]=useState('')
  const [startDate,setStartDate]=useState<JalaliSelection>(initialJalali),[slots,setSlots]=useState<TableSlot[]>(defaultTableSlots),[cells,setCells]=useState<Record<string,string>>({})
  const tableDays=useMemo(()=>buildJalaliWeek(startDate),[startDate])
  useEffect(()=>setWeek(`از ${tableDays[0].date} تا ${tableDays[6].date}`),[tableDays])
  const {data=[]}=useQuery({queryKey:['plans','advisor'],queryFn:()=>api<WeeklyPlan[]>('/plans')})
  const updateSlot=(id:string,key:'start'|'end',value:string)=>setSlots(current=>current.map(slot=>slot.id===id?{...slot,[key]:value}:slot))
  const addSlot=()=>setSlots(current=>{const start=current.at(-1)?.end||'08:00';return [...current,{id:crypto.randomUUID(),start,end:addMinutes(start,60)}]})
  const create=useMutation({mutationFn:async()=>{
    const activities=tableDays.flatMap(day=>slots.flatMap(slot=>{const text=cells[cellKey(day.id,slot.id)]?.trim();return text?[{day:day.label,subject:'برنامه',title:text,start_time:slot.start,end_time:slot.end}]:[]}))
    const plan=await api<{id:string}>('/plans',{method:'POST',body:JSON.stringify({student_id:studentId,title,week_label:week,days:tableDays.map(({label,date})=>({label,date})),time_slots:slots.map(({start,end})=>({start,end})),activities})})
    await api(`/plans/${plan.id}/publish`,{method:'POST'});return plan
  },onSuccess:()=>qc.invalidateQueries({queryKey:['plans','advisor']})})
  return <div className="table-planner"><div className="planner-meta"><label>عنوان برنامه<input value={title} onChange={event=>setTitle(event.target.value)}/></label><label>عنوان یا بازه هفته<input value={week} onChange={event=>setWeek(event.target.value)}/></label></div><div className="planner-calendar-row"><div><b>تاریخ شمسی شروع برنامه</b><p>هفت روز جدول بر اساس این تاریخ به‌صورت خودکار تنظیم می‌شوند.</p><PersianDateSelector value={startDate} onChange={setStartDate}/></div><button className="small-secondary" onClick={addSlot}><Plus/> افزودن بازه زمانی</button></div><div className="schedule-table-scroll"><table className="schedule-grid editor-grid"><thead><tr><th className="day-column">روز و تاریخ</th>{slots.map(slot=><th key={slot.id}><input type="time" step="900" value={slot.start} onChange={event=>updateSlot(slot.id,'start',event.target.value)}/><span>تا</span><input type="time" step="900" value={slot.end} onChange={event=>updateSlot(slot.id,'end',event.target.value)}/><button aria-label="حذف بازه" disabled={slots.length===1} onClick={()=>setSlots(current=>current.filter(item=>item.id!==slot.id))}><Trash2/></button></th>)}</tr></thead><tbody>{tableDays.map(day=><tr key={day.id}><th className="day-column"><b>{day.label}</b><span>{day.date}</span></th>{slots.map(slot=><td key={slot.id}><textarea value={cells[cellKey(day.id,slot.id)]||''} onChange={event=>setCells(current=>({...current,[cellKey(day.id,slot.id)]:event.target.value}))} placeholder="توضیحات برنامه..."/></td>)}</tr>)}</tbody></table></div><div className="planner-actions"><span>{slots.length} بازه زمانی · از {tableDays[0].label} تا {tableDays[6].label}</span><button className="btn btn-primary" disabled={create.isPending||!Object.values(cells).some(value=>value.trim())} onClick={()=>create.mutate()}><Save/> ذخیره و انتشار جدول</button></div>{create.isSuccess&&<div className="success-note">جدول برنامه با موفقیت منتشر شد.</div>}{create.error&&<ErrorBox error={create.error}/>}<h2>نسخه‌های قبلی</h2>{data.filter(plan=>plan.student_id===studentId).map(plan=><div className="version-row" key={plan.id}><b>{plan.title}</b><span>{plan.week_label} · نسخه {plan.version}</span><em>{plan.status==='published'?'منتشرشده':'پیش‌نویس'}</em></div>)}</div>
}

type TimelineDraft={id:string;dayId:string;start:string;end:string;title:string;subject?:string;color?:string;book_topic_id?:string;book_question_count?:number;calendar_topic_ids?:string[];duration?:number}
type PlannerTopic={id:string;subject:string;title:string;path:string;grade:string;major:string;calendar_title:string;used_count:number;depth:number;is_leaf:boolean}
const normalizeClock=(value:string)=>value.replace(/[۰-۹]/g,digit=>String('۰۱۲۳۴۵۶۷۸۹'.indexOf(digit))).replace(/[٠-٩]/g,digit=>String('٠١٢٣٤٥٦٧٨٩'.indexOf(digit)))
const timeToMinutes=(value:string)=>{const normalized=normalizeClock(value);if(!/^\d{2}:\d{2}$/.test(normalized))return Number.NaN;const [hour,minute]=normalized.split(':').map(Number);if(hour===24&&minute===0)return 1440;if(hour>23||minute>59)return Number.NaN;return hour*60+minute}
const minutesToTime=(value:number)=>`${String(Math.floor(value/60)).padStart(2,'0')}:${String(value%60).padStart(2,'0')}`
export const timelinePosition=(start:string,end:string,rangeStart:string,rangeEnd:string)=>{const base=timeToMinutes(rangeStart),itemStart=timeToMinutes(start),itemEnd=timeToMinutes(end),total=timeToMinutes(rangeEnd)-base;if(![base,itemStart,itemEnd,total].every(Number.isFinite)||total<=0)return {right:'0%',width:'0%'};return {right:`${(itemStart-base)/total*100}%`,width:`${(itemEnd-itemStart)/total*100}%`}}

function TimeSelect({value,onChange,min=0,max=1440,label,onComplete,hourInputRef}:{value:string;onChange:(value:string)=>void;min?:number;max?:number;label:string;onComplete?:()=>void;hourInputRef?:React.Ref<HTMLInputElement>}){
  return <TimeFields value={value} onChange={onChange} label={label} onComplete={onComplete} hourInputRef={hourInputRef}/>
}

const persianDescription = (text: string) => faDigits(normalizeClock(text))

function FittedDescriptionLine({text,label,onChange,onEnter,onBackspace,register,onPaste}:{text:string;label?:string;onChange?:(value:string)=>void;onEnter?:()=>void;onBackspace?:()=>void;register?:(node:HTMLInputElement|null)=>void;onPaste?:(event:React.ClipboardEvent<HTMLInputElement>)=>void}){
  const displayText = persianDescription(text)
  const element=useRef<HTMLElement|null>(null)
  useEffect(()=>{
    const node=element.current;if(!node)return
    const fit=()=>{
      const parent=node.parentElement;if(!parent)return
      const width=node.clientWidth-4,style=getComputedStyle(parent),base=parseFloat(style.fontSize)
      if(width<=0||!Number.isFinite(base))return
      const probe=document.createElement('span')
      probe.style.cssText='position:absolute;visibility:hidden;white-space:nowrap;pointer-events:none'
      probe.style.fontFamily=style.fontFamily;probe.style.fontWeight=style.fontWeight;probe.style.fontSize=`${base}px`
      probe.textContent=displayText||' '
      parent.appendChild(probe)
      const measured=probe.getBoundingClientRect().width
      probe.remove()
      node.style.fontSize=`${Math.max(6,Math.min(base,base*width/Math.max(measured,1)))}px`
    }
    fit()
    void document.fonts?.ready.then(fit)
    if(typeof ResizeObserver==='undefined')return
    const observer=new ResizeObserver(fit);observer.observe(node.parentElement!);return()=>observer.disconnect()
  },[displayText])
  const ref=(node:HTMLElement|null)=>{element.current=node;register?.(node as HTMLInputElement|null)}
  function change(event: React.ChangeEvent<HTMLInputElement>) {
    const input = event.currentTarget
    const value = persianDescription(input.value)
    if (input.value !== value) {
      const { selectionStart, selectionEnd, selectionDirection } = input
      input.value = value
      input.setSelectionRange(selectionStart, selectionEnd, selectionDirection ?? undefined)
    }
    onChange?.(value)
  }
  return onChange?<input ref={ref} className="timeline-description-line" aria-label={label} value={displayText} onClick={event=>event.stopPropagation()} onChange={change} onPaste={onPaste} onKeyDown={event=>{event.stopPropagation();if(event.key==='Enter'){event.preventDefault();onEnter?.()}else if(event.key==='Backspace'&&event.currentTarget.selectionStart===0&&event.currentTarget.selectionEnd===0&&text===''){event.preventDefault();onBackspace?.()}}}/>:<span ref={ref} className="timeline-description-line" title={displayText}>{displayText||'\u00a0'}</span>
}

function InlineDescriptionEditor({item,onChange,style}:{item:{id:string;title:string};onChange:(id:string,value:string)=>void;style?:CSSProperties}){
  const value=item.title==='برنامه جدید'?'':item.title
  const lines=value.split('\n').slice(0,3)
  const editors=useRef<Array<HTMLInputElement|null>>([])
  const pendingFocus=useRef<number|null>(null)
  const normalize=(text:string)=>persianDescription(text.replace(/\r\n?/g,'\n').split('\n').slice(0,3).join('\n').slice(0,180))
  const focusLine=(index:number)=>{const element=editors.current[index];element?.focus();element?.setSelectionRange(element.value.length,element.value.length)}
  useEffect(()=>{if(!document.activeElement?.closest('.range-popover'))focusLine(lines.length-1)},[])
  useEffect(()=>{if(pendingFocus.current===null)return;focusLine(pendingFocus.current);pendingFocus.current=null},[value])
  const update=(index:number,next:string)=>{const updated=[...lines];updated[index]=next.replace(/\r?\n/g,' ');onChange(item.id,normalize(updated.join('\n')))}
  const enter=(index:number)=>{if(index>=2)return;if(lines[index+1]!==undefined){focusLine(index+1);return}pendingFocus.current=index+1;onChange(item.id,normalize([...lines,''].join('\n')))}
  const backspace=(index:number)=>{if(index===0)return;const updated=lines.filter((_,position)=>position!==index);pendingFocus.current=index-1;onChange(item.id,normalize(updated.join('\n')))}
  const paste=(index:number,event:React.ClipboardEvent<HTMLInputElement>)=>{
    const pasted=event.clipboardData.getData('text/plain').replace(/\r\n?/g,'\n')
    if(!pasted.includes('\n'))return
    event.preventDefault()
    const input=event.currentTarget,parts=pasted.split('\n'),updated=[...lines]
    const before=lines[index].slice(0,input.selectionStart??0),after=lines[index].slice(input.selectionEnd??0)
    updated[index]=before+parts[0]
    for(let part=1;part<parts.length&&index+part<3;part++)updated[index+part]=parts[part]
    const last=Math.min(2,index+parts.length-1)
    updated[last]=(updated[last]||'')+after
    pendingFocus.current=last
    onChange(item.id,normalize(updated.join('\n')))
  }
  return <b className="timeline-inline-description timeline-description-lines" style={style} onClick={event=>event.stopPropagation()}>{lines.map((line,index)=><FittedDescriptionLine key={index} text={line} label={index===0?'توضیحات بازه':`توضیحات بازه، خط ${index+1}`} register={node=>{editors.current[index]=node}} onChange={next=>update(index,next)} onEnter={()=>enter(index)} onBackspace={()=>backspace(index)} onPaste={event=>paste(index,event)}/>)}</b>
}

function TimelineTrack({issues,items,rangeStart,rangeEnd,fit=false,volume=false,onSelect,editingId,onTitleChange,renderActions,onTimeSelect}:{issues?:Map<string,string>;items:{id:string;start_time:string;end_time:string;title:string;subject?:string;color?:string;book_topic_id?:string;book_question_count?:number}[];rangeStart:string;rangeEnd:string;fit?:boolean;volume?:boolean;onSelect?:(id:string)=>void;editingId?:string|null;onTitleChange?:(id:string,value:string)=>void;renderActions?:(id:string)=>ReactNode;onTimeSelect?:(id:string)=>void}){
  const track=useRef<HTMLDivElement>(null)
  const rangeMinutes=timeToMinutes(rangeEnd)-timeToMinutes(rangeStart)
  const valid=items.filter(item=>Number.isFinite(timeToMinutes(item.start_time))&&Number.isFinite(timeToMinutes(item.end_time))&&timeToMinutes(item.end_time)>timeToMinutes(item.start_time))
  const shortest=Math.min(...valid.map(item=>timeToMinutes(item.end_time)-timeToMinutes(item.start_time)))
  const minWidth=Number.isFinite(shortest)&&rangeMinutes>0?Math.max(850,Math.ceil(rangeMinutes/shortest*150)):850
  const hourWidth=rangeMinutes>0?100/(rangeMinutes/60):100
  const softPositions=fit&&!volume?softTimelinePositions(valid,rangeStart,rangeEnd):null
  // Overlaps use real clock positions. Only unplaceable drafts need fallback slots.
  const shown=issues?items:valid
  function position(item:typeof items[number],index:number){
    const from=timeToMinutes(item.start_time),to=timeToMinutes(item.end_time)
    if(issues&&(!(from<to)||!(rangeMinutes>0)||from<timeToMinutes(rangeStart)||to>timeToMinutes(rangeEnd))){
      return {right:index*100/items.length+"%",width:100/items.length+"%"}
    }
    return softPositions?.get(item.id)??timelinePosition(item.start_time,item.end_time,rangeStart,rangeEnd)
  }
  useEffect(()=>{
    const element=track.current;if(!element)return
    if(fit){
      let frame=0
      const resize=()=>{
        cancelAnimationFrame(frame)
        frame=requestAnimationFrame(()=>element.querySelectorAll<HTMLElement>('.timeline-block').forEach(block=>{
          const description=block.querySelector<HTMLElement>('b'),time=block.querySelector<HTMLElement>('small')
          const shrink=(node:HTMLElement|null,minimum:number)=>{
            if(!node)return
            node.style.fontSize=''
            let size=parseFloat(getComputedStyle(node).fontSize),attempts=0
            while(size>minimum&&attempts++<40&&(node.scrollHeight>node.clientHeight+1||node.scrollWidth>node.clientWidth+1)){
              size=Math.max(minimum,size-.5)
              node.style.fontSize=size+'px'
            }
          }
          shrink(time,2)
          if(!description?.classList.contains('timeline-description-lines'))shrink(description,4)
        }))
      }
      resize()
      void document.fonts?.ready.then(resize)
      if(typeof ResizeObserver==='undefined')return ()=>cancelAnimationFrame(frame)
      const observer=new ResizeObserver(resize)
      observer.observe(element)
      element.querySelectorAll('.timeline-block').forEach(block=>observer.observe(block))
      return ()=>{cancelAnimationFrame(frame);observer.disconnect()}
    }
    const resize=()=>{const height=Math.max(130,...Array.from(element.querySelectorAll<HTMLElement>('.timeline-block'),block=>block.offsetHeight+40));element.style.height=height+'px'}
    resize();if(typeof ResizeObserver==='undefined')return
    const observer=new ResizeObserver(resize)
    element.querySelectorAll('.timeline-block').forEach(block=>observer.observe(block))
    return ()=>observer.disconnect()
  },[items,rangeStart,rangeEnd,fit])
  return <div className={fit?"timeline-scroll timeline-fit":"timeline-scroll"}><div ref={track} className="timeline-track inline-timeline" dir="rtl" style={{minWidth:fit?0:minWidth,backgroundSize:`${hourWidth}% 100%`}}>{!volume&&<><span className="timeline-edge start">{faDigits(rangeStart)}</span><span className="timeline-edge end">{faDigits(rangeEnd)}</span></>}{shown.map((item,index)=><article className="timeline-block" aria-invalid={issues?.has(item.id)||undefined} aria-description={issues?.get(item.id)} key={item.id} role={onSelect?"button":undefined} tabIndex={onSelect?0:undefined} aria-label={onSelect?"ویرایش بازه "+item.title:undefined} onClick={()=>onSelect?.(item.id)} onKeyDown={event=>{if(onSelect&&(event.key==="Enter"||event.key===" ")){event.preventDefault();onSelect(item.id)}}} title={issues?.get(item.id)||item.title+" · "+(volume?`${timeToMinutes(item.end_time)-timeToMinutes(item.start_time)} دقیقه`:faDigits(item.start_time)+" تا "+faDigits(item.end_time))} style={{...position(item,index),zIndex:editingId===item.id?2:1}}>{editingId===item.id&&onTitleChange?<InlineDescriptionEditor item={item} onChange={onTitleChange} style={fit?{...lightSubjectBlockStyle(item.title,item.subject,item.color),borderColor:'rgba(45,35,55,.35)'}:undefined}/>:fit?<b className="timeline-description-lines" style={{...lightSubjectBlockStyle(item.title,item.subject,item.color),borderColor:'rgba(45,35,55,.35)'}}>{item.title.split('\n').slice(0,3).map((line,index)=><FittedDescriptionLine key={index} text={line}/>)}</b>:<b>{item.title}</b>}<small onClick={event=>{if(onTimeSelect){event.stopPropagation();onTimeSelect(item.id)}}}>{volume?`${faDigits(String(timeToMinutes(item.end_time)-timeToMinutes(item.start_time)))} دقیقه`: <><span>{faDigits(item.start_time)}</span><span>تا</span><span>{faDigits(item.end_time)}</span></>}</small>{renderActions?.(item.id)}</article>)}</div></div>
}


function OldEditableDayTimeline({items,rangeStart,rangeEnd,day,books,volume=false,onAdd,onChange,onDelete}:{items:TimelineDraft[];rangeStart:string;rangeEnd:string;day:string;books:LibraryBook[];volume?:boolean;onAdd:()=>string;onChange:(id:string,key:'start'|'end'|'title'|'subject'|'color'|'book_topic_id'|'book_question_count'|'duration',value:string)=>void;onDelete:(id:string)=>void}){
 const [selectedId,setSelectedId]=useState<string|null>(null)
 const selected=items.find(item=>item.id===selectedId)
 const [chooseColor,setChooseColor]=useState(false)
 const candidates=selected?detectSubjects(selected.title):[]
 const host=useRef<HTMLDivElement>(null)
 useEffect(()=>{setChooseColor(false);if(selectedId)host.current?.querySelector<HTMLInputElement>('.on-chart-editor input')?.focus()},[selectedId])
 const incomplete=items.filter(item=>!Number.isFinite(timeToMinutes(item.start))||!Number.isFinite(timeToMinutes(item.end))||timeToMinutes(item.end)<=timeToMinutes(item.start))
 const issue=selected?validateTimeline(items,rangeStart,rangeEnd):null
 return <div ref={host} className="editable-day-chart">
  <div className="editable-chart-surface">
   <TimelineTrack fit volume={volume} items={items.map(item=>({id:item.id,start_time:item.start,end_time:item.end,title:item.title||'برنامه جدید',subject:item.subject,color:item.color}))} rangeStart={rangeStart} rangeEnd={rangeEnd} onSelect={setSelectedId}/>
   {!items.length&&<span className="chart-empty-hint">برای شروع، دکمهٔ افزودن بازه را بزنید.</span>}
   {incomplete.length>0&&<div className="chart-unscheduled">{incomplete.map((item,i)=><button key={item.id} type="button" onClick={()=>setSelectedId(item.id)}>بازهٔ بدون زمان {faDigits(String(i+1))}</button>)}</div>}
   {selected&&<div className="on-chart-editor" role="dialog" aria-label={'ویرایش بازه '+day} onKeyDown={event=>{if(event.key==='Escape'){event.stopPropagation();setSelectedId(null)}}}>
    <header><b>ویرایش بازه · {day}</b><button type="button" aria-label="بستن ویرایش بازه" onClick={()=>setSelectedId(null)}>×</button></header>
    <div className="on-chart-times">{volume?<label>مدت بازه (دقیقه)<input aria-label="مدت بازه (دقیقه)" type="number" min="1" max="1440" value={selected.duration??60} onChange={event=>onChange(selected.id,'duration',event.target.value)}/></label>:<><TimeSelect key={selected.id+'-start'} label="از" value={selected.start} onChange={value=>onChange(selected.id,'start',value)}/><TimeSelect key={selected.id+'-end'} label="تا" value={selected.end} onChange={value=>onChange(selected.id,'end',value)}/></>}</div>
    <label className="timeline-description">توضیحات (تا ۳ خط)<textarea rows={3} maxLength={180} value={selected.title} onChange={event=>onChange(selected.id,'title',event.target.value.replace(/\r/g,'').split('\n').slice(0,3).join('\n'))} placeholder="درس، فعالیت و هدف این بازه را بنویسید."/></label>
    <small className="detected-subject"><span style={{background:subjectBlockStyle(selected.title,selected.subject,selected.color).background}}/> رنگ بازه: {detectSubjectColor(selected.title,selected.subject).label}</small>
    {issue&&<small className="timeline-error">{issue}</small>}
    <div className="activity-book-fields"><label>منبع سؤال (اختیاری)<select aria-label="منبع سؤال" value={selected.book_topic_id||''} onChange={event=>{onChange(selected.id,'book_topic_id',event.target.value);onChange(selected.id,'book_question_count','0')}}><option value="">بدون اتصال به کتاب</option>{(Array.isArray(books)?books:[]).filter(b=>b.active).map(book=><optgroup key={book.id} label={book.title+' · '+book.publication_year}>{book.topics.map(topic=><option value={topic.id} key={topic.id}>{topic.title} · {topic.question_type==='test'?'تستی':'تشریحی'} · {topic.available} سؤال قابل برنامه‌ریزی</option>)}</optgroup>)}</select></label>{selected.book_topic_id&&<label>تعداد سؤال این بازه<input aria-label="تعداد سؤال این بازه" type="number" min={1} max={10000} value={selected.book_question_count||''} onChange={event=>onChange(selected.id,'book_question_count',event.target.value)}/></label>}</div>
    <div className="manual-color"><label>رنگ دلخواه بازه<input type="color" aria-label="رنگ دلخواه بازه" value={subjectBlockStyle(selected.title,selected.subject,selected.color).background} onChange={event=>{onChange(selected.id,'color',event.target.value);setChooseColor(false)}}/></label>{selected.color&&<button type="button" className="small-secondary" onClick={()=>onChange(selected.id,'color','')}>بازگشت به رنگ خودکار</button>}</div>
    {chooseColor&&<div className="subject-color-choice" role="group" aria-label="انتخاب رنگ درس"><b>رنگ این بازه برای کدام درس باشد؟</b><div>{candidates.map(subject=><button type="button" key={subject.id} style={subjectBlockStyle(subject.label)} onClick={()=>{onChange(selected.id,'subject',subject.label);onChange(selected.id,'color','');setChooseColor(false);setSelectedId(null)}}>{subject.label}</button>)}</div></div>}
    <div className="on-chart-actions"><button type="button" className="small-secondary" onClick={()=>{onDelete(selected.id);setSelectedId(null)}}><Trash2 size={16}/> حذف بازه</button><button type="button" className="btn btn-primary" onClick={()=>{if(candidates.length>1&&!selected.color){setChooseColor(true)}else{onChange(selected.id,'subject',detectSubjectColor(selected.title,selected.subject).label);setSelectedId(null)}}}>ثبت بازه</button></div>
   </div>}
  </div>
  <button type="button" className="add-chart-range" aria-label={'افزودن بازه برای '+day} onClick={()=>setSelectedId(onAdd())}><Plus/><span>افزودن بازه</span></button>
 </div>
}

const lowerTopicGrades=['هفتم','هشتم','نهم']
const upperTopicGrades=['دهم','یازدهم','دوازدهم']

function EditableDayTimeline({issues,items,rangeStart,rangeEnd,day,books,topics,studentGrade,dayDate,dayActions,volume=false,onAdd,onChange,onTopicsChange,onDelete,onCopy}:{issues:Map<string,string>;items:TimelineDraft[];rangeStart:string;rangeEnd:string;day:string;books:LibraryBook[];topics:PlannerTopic[];studentGrade?:string;dayDate:string;dayActions:ReactNode;volume?:boolean;onAdd:(start:string,end:string,duration?:number)=>string|null;onChange:(id:string,key:'start'|'end'|'title'|'subject'|'color'|'book_topic_id'|'book_question_count'|'duration',value:string)=>void;onTopicsChange:(id:string,ids:string[],title:string)=>void;onDelete:(id:string)=>void;onCopy:(item:TimelineDraft)=>void}){
 const [selectedId,setSelectedId]=useState<string|null>(null),[panel,setPanel]=useState<'time'|'color'|'book'|'topics'|null>(null)
 const endHourInput=useRef<HTMLInputElement>(null)
 const [newStart,setNewStart]=useState('08:00'),[newEnd,setNewEnd]=useState('09:00'),[newDuration,setNewDuration]=useState(60)
 const [addError,setAddError]=useState('')
 const selected=items.find(item=>item.id===selectedId)
 const subject=selected?detectSubjectColor(selected.title,selected.subject).label:''
 const bookOptions=books.filter(book=>book.active&&book.owned&&(book.subject===subject||(!book.subject&&book.title.includes(subject))))
 const availableTopics=Array.isArray(topics)?topics:[]
 const grade=studentGrade||availableTopics[0]?.grade||''
 const topicGrades=lowerTopicGrades.includes(grade)?lowerTopicGrades:upperTopicGrades
 const topicOptions=availableTopics.filter(topic=>topic.subject===subject&&topic.is_leaf)
 const selectedLeafTitles=(ids:string[])=>ids.map(id=>availableTopics.find(node=>node.id===id)).filter((node):node is PlannerTopic=>Boolean(node?.is_leaf)).map(node=>node.title).join('، ')
 const add=()=>{
  const start=volume?'00:00':newStart,end=volume?minutesToTime(Math.min(1440,newDuration)):newEnd
  if(!volume&&(!Number.isFinite(timeToMinutes(start))||!Number.isFinite(timeToMinutes(end))||timeToMinutes(start)>=timeToMinutes(end)||timeToMinutes(start)<timeToMinutes(rangeStart)||timeToMinutes(end)>timeToMinutes(rangeEnd))){setAddError('ساعت شروع و پایان را داخل محدوده روز وارد کنید.');return}
  if(volume&&(!Number.isInteger(newDuration)||newDuration<1||newDuration>1440)){setAddError('مدت بازه باید بین ۱ تا ۱۴۴۰ دقیقه باشد.');return}
  const id=onAdd(start,end,volume?newDuration:undefined)
  if(id){setSelectedId(id);setPanel(null);setAddError('');if(!volume){setNewStart(end);setNewEnd(minutesToTime(Math.min(1440,timeToMinutes(end)+60)))}}
 }
 const toggleTopic=(topic:PlannerTopic)=>{
  if(!selected)return
  const previous=selected.calendar_topic_ids||[]
  const ids=previous.includes(topic.id)?previous.filter(id=>id!==topic.id):[...previous,topic.id]
  const lines=selected.title.split('\n').slice(0,2)
  while(lines.length<2)lines.push('')
  const description=selectedLeafTitles(ids)
  onTopicsChange(selected.id,ids,[...lines,description].join('\n').slice(0,180))
 }
 const chooseBookTopic=(id:string)=>{
  if(!selected)return
  onChange(selected.id,'book_topic_id',id)
  onChange(selected.id,'book_question_count','0')
  const linked=bookOptions.flatMap(book=>book.topics).find(topic=>topic.id===id)?.calendar_topic_id
  if(!linked||!availableTopics.some(topic=>topic.id===linked)||(selected.calendar_topic_ids||[]).includes(linked))return
  const ids=[...(selected.calendar_topic_ids||[]),linked]
  const lines=selected.title.split('\n').slice(0,2)
  while(lines.length<2)lines.push('')
  const description=selectedLeafTitles(ids)
  onTopicsChange(selected.id,ids,[...lines,description].join('\n').slice(0,180))
 }
 const [quick,setQuick]=useState(false)
 const [choosingSubject,setChoosingSubject]=useState(false)
 const mobileEditor=isMobileApp()
 const overlaps=mobileEditor||volume?[]:overlappingRanges(items)
 const editorDialog=useRef<HTMLDialogElement>(null)
 useEffect(()=>{
   if(mobileEditor && selectedId && editorDialog.current && !editorDialog.current.open) editorDialog.current.showModal()
 },[mobileEditor,selectedId])
 const compactClock=panel==='time'&&!mobileEditor
 const settingsPanel=selected&&panel&&<div className={compactClock?'range-popover compact-clock-panel':'range-popover'} role="dialog" aria-label={`تنظیمات بازه ${day}`}><div className="range-inline-content"><div className="range-inline-head"><b>{day} · {subject}</b><button type="button" className={compactClock?'clock-close':'small-secondary'} aria-label={compactClock?'بستن پنجره ساعت':undefined} onClick={()=>setPanel(null)}>{compactClock?'×':'بستن'}</button></div>
   {panel==='time'&&<div className="range-inline-times">{volume?<label>مدت بازه (دقیقه)<input type="number" min="1" max="1440" value={selected.duration??60} onChange={e=>onChange(selected.id,'duration',e.target.value)}/></label>:<><TimeSelect label="شروع بازه" value={selected.start} onChange={value=>onChange(selected.id,'start',value)} onComplete={()=>{endHourInput.current?.focus();endHourInput.current?.select()}}/><TimeSelect label="پایان بازه" value={selected.end} onChange={value=>onChange(selected.id,'end',value)} hourInputRef={endHourInput}/></>}</div>}
   {panel==='color'&&<div className="range-panel"><label>رنگ دلخواه<input type="color" aria-label="رنگ دلخواه بازه" value={subjectBlockStyle(selected.title,selected.subject,selected.color).background} onChange={e=>onChange(selected.id,'color',withSubjectColorMode(e.target.value,isDarkSubjectColor(selected.color)))}/></label><button type="button" className="small-secondary" aria-pressed={isDarkSubjectColor(selected.color)} onClick={()=>onChange(selected.id,'color',withSubjectColorMode(subjectBlockStyle(selected.title,selected.subject,selected.color).background,!isDarkSubjectColor(selected.color)))}>{isDarkSubjectColor(selected.color)?'حالت روشن':'حالت تیره · نوشته سفید'}</button><button type="button" className="small-secondary" onClick={()=>onChange(selected.id,'color','')}>رنگ خودکار درس</button>{detectSubjects(selected.title).length>1&&<div>{detectSubjects(selected.title).map(choice=><button type="button" className="small-secondary" key={choice.id} onClick={()=>{onChange(selected.id,'subject',choice.label);onChange(selected.id,'color',isDarkSubjectColor(selected.color)?withSubjectColorMode(subjectBlockStyle(choice.label).background,true):'')}}>{choice.label}</button>)}</div>}</div>}
   {panel==='book'&&<div className="range-panel"><label>کتاب و مبحث همین درس<select aria-label="منبع سؤال" value={selected.book_topic_id||''} onChange={e=>chooseBookTopic(e.target.value)}><option value="">بدون اتصال به کتاب</option>{bookOptions.map(book=><optgroup key={book.id} label={book.title}>{book.topics.filter(topic=>!topic.calendar_topic_id||availableTopics.some(node=>node.id===topic.calendar_topic_id)).map(topic=><option key={topic.id} value={topic.id}>{topic.title} · {topic.available.toLocaleString('fa-IR')} سؤال قابل برنامه‌ریزی · {(topic.assigned_count||0).toLocaleString('fa-IR')} بار داده شده</option>)}</optgroup>)}</select></label>{selected.book_topic_id&&<label>تعداد سؤال این بازه<input type="number" min="1" max="10000" value={selected.book_question_count||''} onChange={e=>onChange(selected.id,'book_question_count',e.target.value)}/></label>}{!bookOptions.length&&<small>برای این درس، کتابی در فهرست دانش‌آموز پیدا نشد.</small>}</div>}
   {panel==='topics'&&<div className="range-panel range-topic-list" dir="rtl">
    {topicGrades.map(grade=>{
     const gradeTopics=topicOptions.filter(topic=>topic.grade===grade)
     return <section key={grade} className="range-topic-grade" role="group" aria-label={grade}>
      <h3>{grade}</h3>
      {gradeTopics.length?gradeTopics.map(topic=>{
       const path=topic.path.split(' ← ').slice(1).join('، ')||topic.title
       return <label key={topic.id} title={path}>
        <input type="checkbox" checked={Boolean(selected.calendar_topic_ids?.includes(topic.id))} onChange={()=>toggleTopic(topic)}/>
        <span>{path}</span>
        {topic.used_count>0&&<small>{topic.used_count.toLocaleString('fa-IR')} بار</small>}
       </label>
      }):<small className="range-topic-empty">مبحثی ثبت نشده است.</small>}
     </section>
    })}
   </div>}
   {!mobileEditor&&<small>توضیحات را با کلیک روی خود بازه در جدول ویرایش کنید؛ انتخاب مباحث حتی پس از ویرایش متن باقی می‌ماند.</small>}
  </div></div>
 const panelTitle=panel?{time:'زمان بازه',topics:'انتخاب مبحث',book:'انتخاب کتاب',color:'رنگ بازه'}[panel]:''
 const addMobile=()=>{
  let cursor=timeToMinutes(rangeStart)
  let limit=timeToMinutes(rangeEnd)
  if(!volume){
   for(const item of [...items].sort((a,b)=>a.start.localeCompare(b.start))){
    const start=timeToMinutes(item.start)
    if(start>cursor){limit=Math.min(limit,start);break}
    cursor=Math.max(cursor,timeToMinutes(item.end))
   }
   if(cursor>=limit){setAddError('ظرفیت این روز تکمیل شده است.');return}
  }
  const id=onAdd(volume?'00:00':minutesToTime(cursor),volume?'01:00':minutesToTime(Math.min(limit,cursor+60)),volume?60:undefined)
  if(id){setAddError('');setQuick(false);setSelectedId(id);setPanel(null)}
 }
 return <div className="editable-day-chart compact-day-chart">
  {mobileEditor&&<><header className="phone-day-heading"><strong>{day}　{dayDate}</strong><button type="button" onClick={addMobile}>+ افزودن بازه</button></header>{dayActions}{addError&&<small role="alert">{addError}</small>}</>}
  <div className="editable-chart-surface">
   {mobileEditor ? items.map(item=><div className="phone-range" key={item.id} aria-invalid={issues.has(item.id)||undefined} title={issues.get(item.id)} style={lightSubjectBlockStyle(item.title,item.subject,item.color)}>
      <small>{volume?faDigits(item.duration??60)+' دقیقه':faDigits(item.start)+' تا '+faDigits(item.end)}</small>
      <strong className="phone-description">{item.title||'بازه جدید'}</strong>
      <div className="phone-range-actions">
       {([['ویرایش',null],['مبحث','topics'],['کتاب','book'],['رنگ','color']] as const).map(([label,next])=><button type="button" key={label} onClick={()=>{setQuick(next!==null);setSelectedId(item.id);setPanel(next)}}>{label}</button>)}
       <button type="button" onClick={()=>onCopy(item)}>کپی</button><button type="button" onClick={()=>{if(window.confirm('این بازه حذف شود؟'))onDelete(item.id)}}>حذف</button>
      </div>
      {quick&&selected?.id===item.id&&panel&&<PlannerDialog title={panelTitle} onClose={()=>{setPanel(null);setSelectedId(null);setQuick(false)}}>{settingsPanel}</PlannerDialog>}
      {mobileEditor && !quick && selected?.id===item.id && <dialog className="phone-range-dialog" ref={editorDialog} onCancel={event=>{if(choosingSubject){event.preventDefault();setChoosingSubject(false)}else setSelectedId(null)}} aria-label="ویرایش بازه">
        <button className="phone-editor-back" type="button" onClick={()=>setSelectedId(null)}>بازگشت</button>
        <h2>ویرایش بازه</h2><p>{day}</p>
          <button type="button" aria-expanded={choosingSubject} onClick={()=>setChoosingSubject(true)}>درس · {selected.subject || 'انتخاب درس'}</button>
          {choosingSubject && <PlannerDialog title="انتخاب درس" onClose={()=>setChoosingSubject(false)}>
            {subjectColors.map(lesson=><button type="button" key={lesson.id} style={{background:lesson.color+'18'}} onClick={()=>{onChange(selected.id,'subject',lesson.label);setChoosingSubject(false)}}>{lesson.label}</button>)}
          </PlannerDialog>}
          <label>توضیحات بازه<textarea style={lightSubjectBlockStyle(selected.title,selected.subject,selected.color)} rows={3} value={selected.title} maxLength={180} onChange={event=>onChange(selected.id,'title',event.target.value.split('\n').slice(0,3).join('\n'))}/></label>
        <button type="button" onClick={()=>setPanel('time')}>زمان بازه · {volume?faDigits(selected.duration??60)+' دقیقه':faDigits(selected.start)+' تا '+faDigits(selected.end)}</button>
        <button type="button" onClick={()=>setPanel('topics')}>انتخاب مبحث درسی</button>
        <button type="button" onClick={()=>setPanel('book')}>انتخاب کتاب و مبحث کتاب</button>
        <button type="button" onClick={()=>setPanel('color')}>رنگ بازه</button>
        <button type="button" onClick={()=>onCopy(item)}>کپی بازه</button>
        <button type="button" onClick={()=>{onDelete(selected.id);setSelectedId(null)}}>حذف بازه</button>{panel&&<PlannerDialog title={panelTitle} onClose={()=>setPanel(null)}>{settingsPanel}</PlannerDialog>}
        <button type="button" className="phone-action" onClick={()=>setSelectedId(null)}>ثبت بازه</button>
      </dialog>}
    </div>) : <TimelineTrack issues={issues} fit volume={volume} items={items.map(item=>({id:item.id,start_time:item.start,end_time:item.end,title:item.title||'برنامه جدید',subject:item.subject,color:item.color}))} rangeStart={rangeStart} rangeEnd={rangeEnd} onSelect={id=>{setSelectedId(id);setPanel(null)}} editingId={selectedId} onTitleChange={(id,value)=>onChange(id,'title',value)} onTimeSelect={id=>{setSelectedId(id);setPanel('time')}} renderActions={id=>{const item=items.find(entry=>entry.id===id);if(!item)return null;const open=(next:'color'|'book'|'topics')=>{setSelectedId(id);setPanel(current=>selectedId===id&&current===next?null:next)};return <div className="timeline-block-actions" onClick={event=>event.stopPropagation()} onKeyDown={event=>event.stopPropagation()}>
    <button type="button" aria-label="حذف بازه" title="حذف بازه" onClick={()=>{onDelete(id);setSelectedId(null);setPanel(null)}}>×</button>
    <button type="button" aria-label="کپی بازه" title="کپی بازه" onClick={()=>onCopy(item)}><Copy size={12}/></button>
    <button type="button" aria-label="رنگ بازه" title="رنگ بازه" onClick={()=>open('color')}><span className="range-color-dot" style={{background:subjectBlockStyle(item.title,item.subject,item.color).background}}/></button>
    <button type="button" aria-label="کتاب بازه" title="کتاب بازه" onClick={()=>open('book')}><BookOpen size={12}/></button>
    <button type="button" aria-label="مباحث بازه" title="مباحث بازه" onClick={()=>open('topics')}>مبحث</button>
   </div>}}/>}
   {overlaps.length>0&&<div className="range-layers" role="group" aria-label="انتخاب بازه‌های روی هم">
    {overlaps.map((item,index)=><button type="button" key={item.id} aria-pressed={selectedId===item.id}
      aria-invalid={issues.has(item.id)||undefined} title={issues.get(item.id)}
      onClick={()=>{setSelectedId(item.id);setPanel('time')}}>
      {faDigits(index+1)} · {faDigits(item.start)} تا {faDigits(item.end)} {item.title.split('\n')[0]}
    </button>)}
   </div>}
   {!mobileEditor&&!items.length&&<span className="chart-empty-hint">برای شروع ساعت‌ها را وارد کنید و + را بزنید.</span>}
   {items.some(item=>!Number.isFinite(timeToMinutes(item.start))||!Number.isFinite(timeToMinutes(item.end)))&&<div className="chart-unscheduled">{items.filter(item=>!Number.isFinite(timeToMinutes(item.start))||!Number.isFinite(timeToMinutes(item.end))).map(item=><button key={item.id} type="button" onClick={()=>setSelectedId(item.id)}>بازه بدون ساعت</button>)}</div>}
  </div>
  {!mobileEditor&&<div className="compact-add-range">{volume?<label>دقیقه<input type="number" aria-label={`مدت بازه جدید ${day}`} min="1" max="1440" value={newDuration} onChange={e=>setNewDuration(Number(e.target.value))}/></label>:<><TimeSelect label="شروع" value={newStart} onChange={setNewStart}/><TimeSelect label="پایان" value={newEnd} onChange={setNewEnd}/></>}
   <button type="button" className="add-chart-range" aria-label={'افزودن بازه برای '+day} onClick={add}><Plus size={18}/><span>افزودن</span></button>{addError&&<small role="alert">{addError}</small>}</div>
  }{!mobileEditor && settingsPanel}
 </div>
}

function ReadOnlyPlanTable({plan,studentName='—',advisorName='—',onUpdate,updating=false,tableRef}:{plan:WeeklyPlan;studentName?:string;advisorName?:string;onUpdate?:(item:PlanActivity,form:FormData)=>void;updating?:boolean;tableRef?:{current:HTMLDivElement|null}}){
  const rangeStart=plan.day_start_time||'08:00',rangeEnd=plan.day_end_time||'24:00'
  return <div className="plan-table-document" ref={tableRef} dir="rtl"><div className="pdf-reference-header" data-student-name={studentName} data-advisor-name={advisorName}><strong className="pdf-site-name">مهیاد</strong><blockquote className="pdf-green-quote">«{plan.motivational_quote?.trim()||'با برنامه، هر روز یک قدم جلوتر!'}»</blockquote><div><h1>مباحث هفتگی (آقا/خانم «{studentName}»)</h1><p>مشاور: «{advisorName}»</p></div></div><div className="plan-document-head"><div><h2>{plan.title}</h2><p>{plan.week_label} · نسخه {plan.version}</p></div><span>{plan.plan_mode==='volume'?'برنامه حجمی':`بازه روزانه ${faDigits(rangeStart)} تا ${faDigits(rangeEnd)}`}</span></div><section className="student-mission-card"><b>ماموریت هفته</b><p>{plan.weekly_mission?.trim()||'برای این هفته ماموریتی ثبت نشده است.'}</p></section><div className="pdf-main-layout"><aside className="pdf-weekly-mission"><h3>ماموریت هفته</h3><p>{plan.weekly_mission?.trim()||'ماموریتی برای این هفته ثبت نشده است.'}</p></aside><div className="daily-timeline-table">{plan.days.map(day=>{const items=plan.activities.filter(item=>item.day===(day.key??day.label)).sort((a,b)=>a.start_time.localeCompare(b.start_time));return <section className="daily-timeline-row" key={day.key??day.label}><header><b>{day.label}</b><span>{day.date||'بدون تاریخ'}</span></header><div className="daily-timeline-content"><TimelineTrack volume={plan.plan_mode==='volume'} items={items} rangeStart={plan.plan_mode==='volume'?'00:00':rangeStart} rangeEnd={plan.plan_mode==='volume'?minutesToTime(Math.max(60,...plan.activities.map(a=>timeToMinutes(a.end_time)))):rangeEnd}/>{onUpdate&&items.length>0&&<div className="timeline-performance" data-html2canvas-ignore="true">{items.map(item=><details key={item.id}><summary>{item.title} · ثبت عملکرد</summary><form onSubmit={event=>{event.preventDefault();onUpdate(item,new FormData(event.currentTarget))}}><select name="status" defaultValue={item.status}><option value="pending">انجام نشده</option><option value="in_progress">در حال انجام</option><option value="completed">انجام شد</option></select><input name="actual_minutes" type="number" min="0" defaultValue={item.actual_minutes} placeholder="دقیقه واقعی"/><input name="test_count" type="number" min="0" defaultValue={item.test_count} placeholder="تعداد تست"/><input name="note" defaultValue={item.note} placeholder="یادداشت"/><button disabled={updating}><Save/> ذخیره</button></form></details>)}</div>}</div></section>})}</div></div><footer className="pdf-site-footer">مهیاد</footer></div>
}

// Keep the furthest end to catch nested ranges as well as adjacent conflicts.
function overlappingRanges(day:TimelineDraft[]){
  const conflicts=new Set<TimelineDraft>()
  let latest:TimelineDraft|undefined
  const valid=day.filter(item=>timeToMinutes(item.start)<timeToMinutes(item.end))
  for(const item of valid.sort((a,b)=>timeToMinutes(a.start)-timeToMinutes(b.start))){
    if(latest&&timeToMinutes(item.start)<timeToMinutes(latest.end)){
      conflicts.add(latest)
      conflicts.add(item)
    }
    if(!latest||timeToMinutes(item.end)>timeToMinutes(latest.end))latest=item
  }
  return [...conflicts]
}

type RangeFailure={message:string;details?:{loc?:(string|number)[];msg?:string}[]}

export function timelineIssues(items:TimelineDraft[],rangeStart:string,rangeEnd:string,volume=false,failure?:RangeFailure|null){
  const start=timeToMinutes(rangeStart),end=timeToMinutes(rangeEnd)
  const issues=new Map<string,string>()
  const badTime='ساعت‌ها را با قالب درست، مانند 08:00 یا 09:06 وارد کنید.'
  const globalError=start>=end?'ساعت پایان بازه کلی باید بعد از ساعت شروع باشد.':
    !Number.isFinite(start+end)?badTime:!items.length?'حداقل یک برنامه برای هفته وارد کنید.':''
  function mark(item:TimelineDraft,message:string){
    if(!issues.has(item.id))issues.set(item.id,message)
  }
  const days=new Map<string,TimelineDraft[]>()
  for(const item of items){
    const from=timeToMinutes(item.start),to=timeToMinutes(item.end)
    const count=item.book_question_count??0
    if(volume&&item.duration!==undefined&&(!Number.isInteger(item.duration)||item.duration<1||item.duration>1440))mark(item,'مدت هر بازه باید بین ۱ تا ۱۴۴۰ دقیقه باشد.')
    if(!Number.isFinite(from+to))mark(item,badTime)
    if(item.title.split('\n').length>3)mark(item,'توضیحات هر بازه حداکثر سه خط است.')
    if(item.book_topic_id&&count<1)mark(item,'تعداد سؤال مبحث انتخاب‌شده را وارد کنید.')
    if(!Number.isInteger(count)||count<0||count>10000||(!item.book_topic_id&&count))mark(item,'تعداد سؤال یا مبحث کتاب را اصلاح کنید.')
    if((item.book_topic_id?.length??0)>36||(item.calendar_topic_ids?.length??0)>20)mark(item,'مباحث بازه را بررسی کنید.')
    if(!item.title.trim())mark(item,'توضیحات همه بازه‌ها را کامل کنید.')
    const lessons=detectSubjects(item.title)
    if(lessons.length>1&&!item.color&&!lessons.some(lesson=>lesson.label===item.subject))mark(item,'برای بازه‌های چنددرسی، رنگ درس را با زدن «ثبت بازه» انتخاب کنید.')
    if(item.color&&!/^[@#][0-9a-f]{6}$/i.test(item.color))mark(item,'رنگ بازه معتبر نیست.')
    if(from>=to)mark(item,'ساعت پایان هر برنامه باید بعد از ساعت شروع آن باشد.')
    if(!globalError&&(from<start||to>end))mark(item,'همه برنامه‌ها باید داخل بازه کلی روز باشند.')
    if(!days.has(item.dayId))days.set(item.dayId,[])
    days.get(item.dayId)!.push(item)
  }
  for(const day of days.values()){
    if(volume){
      if(day.reduce((sum,item)=>sum+(item.duration??0),0)>1440)
        day.forEach(item=>mark(item,'مجموع برنامه هر روز نباید از ۱۴۴۰ دقیقه بیشتر شود.'))
      continue
    }
    for(const item of overlappingRanges(day)){
      issues.set(item.id,'بازه‌های یک روز نباید هم‌پوشانی داشته باشند.')
    }
  }
  // Server errors annotate the submitted draft without blocking a retry.
  const error=globalError||issues.values().next().value||''
  for(const detail of failure?.details??[]){
    const loc=detail.loc??[]
    const index=loc.indexOf('activities')
    const row=loc[index+1]
    if(index>=0&&typeof row==='number'&&items[row])mark(items[row],detail.msg||failure!.message)
    if(loc[0]==='book_topic_id')for(const item of items){
      if(item.book_topic_id===loc[1])mark(item,detail.msg||failure!.message)
    }
  }
  return {issues,error}
}

export function validateTimeline(items:TimelineDraft[],rangeStart:string,rangeEnd:string){
  return timelineIssues(items,rangeStart,rangeEnd).error
}

type AdvisorSchoolProfile={grade?:string;major?:string;school?:string;goal?:string;average_grade9?:number|null;average_grade10?:number|null;average_grade11?:number|null;average_grade12?:number|null;school_schedule?:Record<string,string[]>;extra_classes?:Record<string,string>}

function AdvisorSchoolReference({profile}:{profile:AdvisorSchoolProfile}){
  const schedule=profile.school_schedule||{},extras=profile.extra_classes||{}
  return <section className="advisor-school-reference"><div><h3>برنامه مدرسه دانش‌آموز</h3><p>{profile.grade||'—'} · {profile.major||'—'} · {profile.school||'مدرسه ثبت نشده'}</p><small>معدل‌ها — نهم: {profile.average_grade9??'—'} | دهم: {profile.average_grade10??'—'} | یازدهم: {profile.average_grade11??'—'} | دوازدهم: {profile.average_grade12??'—'}</small></div>{Object.keys(schedule).length?<div className="advisor-school-days">{Object.entries(schedule).map(([day,periods])=><article key={day}><b>{day}</b>{periods.map((item,index)=><span key={index}>{index+1}. {item||'خالی'}</span>)}<small>{extras[day]||'بدون کلاس فوق‌العاده'}</small></article>)}</div>:<p className="empty-school-plan">برنامه مدرسه‌ای ثبت نشده است.</p>}</section>
}
function packedVolume(items:TimelineDraft[]):TimelineDraft[]{
 const cursors:Record<string,number>={}
 return items.map(item=>{const start=cursors[item.dayId]||0;const duration=item.duration??Math.max(1,timeToMinutes(item.end)-timeToMinutes(item.start)||60);const end=start+duration;cursors[item.dayId]=end;return {...item,duration,start:minutesToTime(start),end:minutesToTime(end)}})
}
const toPlanDays=(days:TableDay[]):PlanDay[]=>days.map(({id,label,date},index)=>index<7?{label,date}:{label,date,key:id})
const draftDayId=(key:string,days:TableDay[])=>days.find((day,index)=>(index<7?day.label:day.id)===key)?.id??'day-0'

function plannerDateKey(date:string){
 return normalizeClock(date).trim().split(/[/-]/).map(Number).join('/')
}

function publishedSchedule(plans:WeeklyPlan[],studentId:string){
 const schedule=new Map<string,PlanActivity[]>()
 const published=plans.filter(plan=>plan.student_id===studentId&&plan.status==='published')
 published.sort((a,b)=>(Date.parse(b.published_at||'')||0)-(Date.parse(a.published_at||'')||0)
  || (b.publication_number??b.version)-(a.publication_number??a.version))
 for(const plan of published){
  for(const day of plan.days){
   if(!day.date)continue
   const date=plannerDateKey(day.date)
   if(schedule.has(date))continue
   schedule.set(date,plan.activities.filter(activity=>activity.day===(day.key||day.label)))
  }
 }
 return schedule
}

function copyPublishedRange(activity:PlanActivity,dayId:string):TimelineDraft{
 return {
  id:crypto.randomUUID(),dayId,start:activity.start_time,end:activity.end_time,
  title:activity.title,subject:activity.subject,color:activity.color,duration:activity.planned_minutes,
  book_topic_id:activity.book_topic_id,book_question_count:activity.book_question_count,
  calendar_topic_ids:[...(activity.calendar_topic_ids||[])]
 }
}

type PlannerState={manualNumber?:string;datedDayIds?:string[];dayCount:number;title:string;week:string;mission:string;startDate:JalaliSelection;rangeStart:string;rangeEnd:string;items:TimelineDraft[];mode:'timed'|'volume'}
function restorePlanner(plan?:WeeklyPlan):PlannerState{
 const snapshot=(plan?.status==='published'?undefined:plan?.draft_state) as Partial<PlannerState>|undefined
 let date=initialJalali()
 if(plan?.days?.[0]?.date){const [year,month,day]=normalizeClock(plan.days[0].date).split('/').map(Number);if(year&&month&&day)date={year,month,day}}
 const storedCount=snapshot?.dayCount??plan?.days?.length
 const dayCount=storedCount&&Number.isInteger(storedCount)&&storedCount<=14&&storedCount>0?storedCount:7
 const tableDays=buildJalaliWeek(date,14)
 return {title:plan?.title||'برنامه هفتگی',week:plan?.week_label||'',mission:plan?.weekly_mission||'',startDate:date,rangeStart:plan?.day_start_time||'08:00',rangeEnd:plan?.day_end_time||'24:00',mode:plan?.plan_mode||'timed',items:(plan?.activities||[]).map(a=>({id:a.id,dayId:draftDayId(a.day,tableDays),start:a.start_time,end:a.end_time,title:a.title,subject:a.subject,color:a.color,duration:a.planned_minutes,book_topic_id:a.book_topic_id,book_question_count:a.book_question_count,calendar_topic_ids:a.calendar_topic_ids||[]})),...snapshot,dayCount}
}
export function PlanBuilder({studentId,studentName,advisorName,initialPlan,onDraftIdChange}:{studentId:string;studentName?:string;advisorName?:string;initialPlan?:WeeklyPlan;onDraftIdChange?:(id:string|undefined)=>void}){
 const mobile=isMobileApp()
 const localKey='mahyaad:planner:'+studentId+':'+(initialPlan?.id??'new')
 const qc=useQueryClient(),[initial]=useState(()=>{
  if(mobile){try{const stored=localStorage.getItem(localKey);if(stored)return restorePlanner({draft_state:JSON.parse(stored)} as WeeklyPlan)}catch{/* Use the account plan when device storage is unavailable. */}}
  return restorePlanner(initialPlan)
 })
 const [title,setTitle]=useState(initial.title),[startDate,setStartDate]=useState(initial.startDate)
 const [dayCount,setDayCount]=useState(initial.dayCount)
 const [rangeStart,setRangeStart]=useState(initial.rangeStart),[rangeEnd,setRangeEnd]=useState(initial.rangeEnd),[items,setItems]=useState(initial.items)
 const [mode,setMode]=useState(initial.mode),[mission,setMission]=useState(initial.mission),[draftEpoch,setDraftEpoch]=useState(0),[activeId,setActiveId]=useState(initialPlan?.id)
 useEffect(()=>onDraftIdChange?.(activeId),[activeId,onDraftIdChange])
 const [clipboard,setClipboard]=useState<{day:string;items:TimelineDraft[];kind:'day'|'range'}|null>(null),[notice,setNotice]=useState('')
 const tableDays=useMemo(()=>buildJalaliWeek(startDate,dayCount),[startDate,dayCount])
 const week=`از ${tableDays[0].date} تا ${tableDays[tableDays.length-1].date}`
 const {data:exams=[]}=useSchoolExams(studentId)
 const [manualNumber,setManualNumber]=useState<string|undefined>(initial.manualNumber||undefined)
 const numberKey=['next-plan-number',studentId]
 const {data:suggestion}=useQuery({queryKey:numberKey,queryFn:()=>api<{number:number}>(`/advisors/students/${studentId}/next-plan-number`)})
 const editingPublished=initialPlan?.status==='published'&&activeId===initialPlan.id
 const previousRange=useRef({startDate,dayCount})
 const datedDays=useRef(new Set<string>(initial.datedDayIds??[]))
 const allowOverlap=useRef(!initialPlan)
 const savedDays=useRef(new Map<string,TimelineDraft[]>())
 const importedItems=useRef(new WeakSet<TimelineDraft>())
 const {data:plans}=useQuery({queryKey:['plans','advisor'],queryFn:()=>api<WeeklyPlan[]>('/plans')})
 const schedule=useMemo(()=>publishedSchedule(plans??[],studentId),[plans,studentId])
 useEffect(()=>{
  const previous=previousRange.current
  const moved=previous.startDate!==startDate
  const resized=previous.dayCount!==dayCount
  previousRange.current={startDate,dayCount}
  const oldDays=buildJalaliWeek(previous.startDate,14)
  const newDays=buildJalaliWeek(startDate,14)
  let next=items
  if(moved||resized){
   // Keep edits and intentional deletions on imported dates, including days temporarily outside the window.
   for(const day of oldDays){
    if(datedDays.current.has(day.id))savedDays.current.set(day.date,items.filter(item=>item.dayId===day.id))
   }
   next=items.filter(item=>!datedDays.current.has(item.dayId))
   datedDays.current.clear()
  }
  if(moved){
   // Explicitly composed ranges retain the existing weekday-based copy behavior.
   const fullWeeksEnd=Math.floor(dayCount/7)*7
   next=next.map(item=>{
    const index=oldDays.findIndex(day=>day.id===item.dayId)
    if(index<0||index>=fullWeeksEnd)return item
    const weekStart=Math.floor(index/7)*7
    const match=newDays.slice(weekStart,weekStart+7).find(day=>day.label===oldDays[index].label)!
    return {...item,dayId:match.id}
   })
  }
  const additions:TimelineDraft[]=[]
  if(moved||resized)allowOverlap.current=true
  if(!editingPublished && allowOverlap.current){
   for(const day of tableDays){
    if(datedDays.current.has(day.id)||next.some(item=>item.dayId===day.id))continue
    const saved=savedDays.current.get(day.date)
    const source=schedule.get(plannerDateKey(day.date))
    if(!saved&&!source?.length)continue
    datedDays.current.add(day.id)
    if(saved){
     for(const item of saved){
      const restored={...item,dayId:day.id}
      if(importedItems.current.has(item))importedItems.current.add(restored)
      additions.push(restored)
     }
    }else{
     for(const activity of source!){
      const copy=copyPublishedRange(activity,day.id)
      importedItems.current.add(copy)
      additions.push(copy)
     }
    }
   }
  }
  if(additions.length){
   next=[...next,...additions]
   const timed=additions.filter(item=>timeToMinutes(item.start)<timeToMinutes(item.end))
   if(mode==='timed'){
    setRangeStart(current=>[current,...timed.map(item=>item.start)].sort()[0])
    setRangeEnd(current=>[current,...timed.map(item=>item.end)].sort().at(-1)!)
   }
  }
  if(next!==items)setItems(next)
 },[startDate,dayCount,tableDays,schedule,editingPublished,initialPlan])
 const {data:studentFile}=useQuery({queryKey:['student-file-school',studentId],queryFn:()=>api<ReportData&{student:User;profile:AdvisorSchoolProfile}>(`/advisors/students/${studentId}/report`)})
 const {data:library=[]}=useQuery({queryKey:['books','advisor',studentId],queryFn:()=>api<LibraryBook[]>('/advisors/students/'+studentId+'/books')})
 const {data:plannerTopics=[]}=useQuery({queryKey:['planner-topics',studentId],queryFn:()=>api<PlannerTopic[]>(`/students/${studentId}/planner-topics`)})
 const previousPlan=plans?.find(plan=>plan.student_id===studentId&&plan.status==='published')
 const shownNumber=manualNumber??String((editingPublished?initialPlan?.publication_number:suggestion?.number)??1)
 const volume=mode==='volume'
 const planDays=toPlanDays(tableDays)
 const dayKeys=new Map(tableDays.map((day,index)=>[day.id,planDays[index].key??day.label]))
 const visibleItems=items.filter(item=>dayKeys.has(item.dayId))
 const displayItems=volume?packedVolume(visibleItems):visibleItems
 const [failedIds,setFailedIds]=useState<Set<string>|null>(null)
 const volumeEnd=minutesToTime(Math.min(1440,Math.max(60,...displayItems.map(a=>timeToMinutes(a.end)||0))))
 const clearImportedDays=()=>{
  datedDays.current.clear()
  savedDays.current.clear()
 }
 const resetDraft=()=>{setFailedIds(null);clearImportedDays();setTitle('برنامه هفتگی');setManualNumber(undefined);setMission('');setItems([]);setStartDate(initialJalali());setDayCount(7);setRangeStart('08:00');setRangeEnd('24:00');setMode('timed');setActiveId(undefined);setClipboard(null);setDraftEpoch(e=>e+1)}
 const refresh=()=>{void qc.invalidateQueries({queryKey:['plans']});void qc.invalidateQueries({queryKey:['books']});void qc.invalidateQueries({queryKey:['planner-topics',studentId]})}
 const lastAutosave=useRef('')
 const saveDraft=useMutation({mutationFn:()=>api<{id:string}>(activeId?`/plan-drafts/${activeId}`:'/plan-drafts',{method:activeId?'PUT':'POST',body:JSON.stringify({student_id:studentId,title:title.trim()||'پیش‌نویس برنامه',week_label:week,plan_mode:mode,draft_state:{title,week,manualNumber,mission,startDate,dayCount,rangeStart,rangeEnd,items,mode,datedDayIds:[...datedDays.current]}})}),onSuccess:plan=>{setActiveId(plan.id);setNotice(mobile?'پیش‌نویس در حساب مهیاد ذخیره شد.':'پیش‌نویس به‌صورت خودکار ذخیره شد و برای دانش‌آموز ارسال نشده است.');refresh()},onError:()=>{lastAutosave.current=''}})
 const create=useMutation({mutationFn:async()=>{
  if(error)throw new Error(error)
  const activities=displayItems.map(item=>({id:item.id,day:dayKeys.get(item.dayId)!,subject:detectSubjectColor(item.title,item.subject).label,color:item.color||'',book_topic_id:item.book_topic_id||'',book_question_count:item.book_question_count||0,calendar_topic_ids:item.calendar_topic_ids||[],title:item.title.trim(),start_time:item.start,end_time:item.end,...(volume?{planned_minutes:item.duration}: {})}))
  if(manualNumber&&(!/^[0-9]+$/.test(manualNumber)||Number(manualNumber)<1||Number(manualNumber)>2147483647))throw new Error('شماره برنامه باید عدد صحیح مثبت باشد.')
  const body={student_id:studentId,title,week_label:week,...(editingPublished&&manualNumber?{publication_number:Number(manualNumber)}:{}),weekly_mission:mission,plan_mode:mode,day_start_time:volume?'00:00':rangeStart,day_end_time:volume?'24:00':rangeEnd,days:planDays,time_slots:[],activities}
  const plan=await api<{id:string}>(activeId?`/plans/${activeId}`:'/plans',{method:activeId?'PUT':'POST',body:JSON.stringify(body)})
  setActiveId(plan.id)
  const suffix=manualNumber&&!editingPublished?'?publication_number='+Number(manualNumber):''
  await api(`/plans/${plan.id}/publish`+suffix,{method:'POST'})
  await qc.invalidateQueries({queryKey:numberKey})
  return plan
 },onSuccess:()=>{if(mobile){try{localStorage.removeItem(localKey)}catch{/* Storage may be disabled. */}}resetDraft();setNotice('برنامه برای دانش‌آموز ارسال شد و در برنامه‌های ارسال‌شده قرار گرفت.');refresh()},onError:refresh})
 const {error,issues:detected}=timelineIssues(displayItems,volume?'00:00':rangeStart,volume?'24:00':rangeEnd,volume,create.error)
 const issues=create.isError?detected:new Map([...detected].filter(([id])=>failedIds?.has(id)))
 const message=failedIds?(issues.values().next().value||(!detected.size?error:'')):''
 useEffect(()=>{if(!message)setFailedIds(null)},[message])
 const publish=()=>{
  setNotice('')
  create.reset()
  setFailedIds(error?new Set(detected.keys()):null)
  if(!error)create.mutate()
 }
 useEffect(()=>{setFailedIds(null)},[startDate,dayCount,mode,draftEpoch])
 useEffect(()=>{if(create.isError)create.reset()},[items,rangeStart,rangeEnd,mode,startDate,dayCount])
 const autosaveReady=useRef(false)
 useEffect(()=>{if(!autosaveReady.current){autosaveReady.current=true;return}if(mobile||editingPublished)return;if(create.isPending||saveDraft.isPending)return;if(!activeId&&!manualNumber&&dayCount===7&&items.every(item=>importedItems.current.has(item))&&!mission.trim()&&title==='برنامه هفتگی')return;const fingerprint=JSON.stringify({title,week,manualNumber,mission,startDate,dayCount,rangeStart,rangeEnd,items,mode});if(lastAutosave.current===fingerprint)return;const timer=window.setTimeout(()=>{lastAutosave.current=fingerprint;saveDraft.mutate()},900);return()=>window.clearTimeout(timer)},[title,week,manualNumber,mission,startDate,dayCount,rangeStart,rangeEnd,items,mode,create.isPending,saveDraft.isPending])
 const pending=create.isPending
 const addItem=(dayId:string,start:string,end:string,duration?:number)=>{const id=crypto.randomUUID();setItems(current=>[...current,{id,dayId,start,end,title:'',calendar_topic_ids:[],...(volume?{duration:duration||60}:{})}]);setNotice('');return id}
 const updateItem=(id:string,key:'start'|'end'|'title'|'subject'|'color'|'book_topic_id'|'book_question_count'|'duration',value:string)=>{setNotice('');setItems(current=>current.map(item=>item.id===id?{...item,[key]:['book_question_count','duration'].includes(key)?Number(value):value,...(key==='title'&&!isMobileApp()&&!detectSubjects(value).some(lesson=>lesson.label===item.subject)?{subject:undefined}:{})}:item))}
 const updateTopics=(id:string,ids:string[],nextTitle:string)=>setItems(current=>current.map(item=>item.id===id?{...item,calendar_topic_ids:ids,title:nextTitle}:item))
 const changeMode=(next:'timed'|'volume')=>{if(next===mode)return;setItems(current=>next==='volume'?current.slice().sort((a,b)=>a.start.localeCompare(b.start)).map(a=>({...a,duration:Math.max(1,timeToMinutes(a.end)-timeToMinutes(a.start)||60)})):packedVolume(current));if(next==='timed'&&items.length)setRangeStart('00:00');setMode(next);setDraftEpoch(v=>v+1);setNotice('')}
 const paste=(day:TableDay)=>{if(!clipboard)return;if(clipboard.kind==='day'&&items.some(i=>i.dayId===day.id)&&!window.confirm(`برنامه فعلی ${day.label} با برنامه کپی‌شده جایگزین شود؟`))return;const copies=clipboard.items.map(i=>({...i,id:crypto.randomUUID(),dayId:day.id,calendar_topic_ids:[...(i.calendar_topic_ids||[])]}));setItems(current=>clipboard.kind==='day'?[...current.filter(i=>i.dayId!==day.id),...copies]:[...current,...copies]);setDraftEpoch(e=>e+1);setNotice(`${clipboard.kind==='range'?'بازه':'برنامه'} ${clipboard.day} در ${day.label} جایگذاری شد.`)}
 const importSchool=()=>{
  const additions:typeof items=[]
  for(const day of tableDays){
   const profile=studentFile?.profile, details=schoolDetails(profile?.extra_classes||{},day.label)
   const lessons=profile?.school_schedule?.[day.label]?.filter(Boolean)||[]
   const ranges=[...(lessons.length?[{title:['مدرسه',lessons.join('، '),(profile?.extra_classes?.[day.label]||'').replace(/\r?\n/g,' ')].filter(Boolean).join('\n'),start:details.start,end:details.end}]:[]),...details.classes.filter(c=>c.title.trim())]
   for(const range of ranges){
    if(!range.start||!range.end||range.end<=range.start){setNotice('ساعت مدرسه یا کلاس تقویتی را اصلاح کنید.');return}
    if([...items,...additions].some(item=>item.dayId===day.id&&range.start<item.end&&range.end>item.start)){setNotice('بازه‌های مدرسه با برنامه هم‌پوشانی دارند؛ ابتدا بازه‌های همان ساعت را اصلاح کنید.');return}
    additions.push({id:crypto.randomUUID(),dayId:day.id,title:range.title,start:range.start,end:range.end,calendar_topic_ids:[]})
   }
  }
  if(additions.length){setRangeStart([rangeStart,...additions.map(a=>a.start)].sort()[0]);setRangeEnd([rangeEnd,...additions.map(a=>a.end)].sort().at(-1)!)}setItems(current=>[...current,...additions]);setNotice(additions.length?'بازه‌های مدرسه و کلاس تقویتی اضافه شدند.':'برنامه مدرسه یا کلاس تقویتی ثبت نشده است.')
 }
 const copyPreviousWeek=()=>{
  if(!previousPlan)return
  clearImportedDays()
  const count=previousPlan.days.length||7
  const copiedDays=buildJalaliWeek(startDate,count)
  const fullWeeksEnd=Math.floor(count/7)*7
  setActiveId(undefined)
  setTitle(previousPlan.title)
  setMission(previousPlan.weekly_mission||'')
  setRangeStart(previousPlan.day_start_time||'08:00')
  setRangeEnd(previousPlan.day_end_time||'24:00')
  setMode(previousPlan.plan_mode||'timed')
  setDayCount(count)
  setItems(previousPlan.activities.map(activity=>{
   const index=previousPlan.days.findIndex(day=>(day.key??day.label)===activity.day)
   const weekStart=Math.floor(index/7)*7
   const target=index<0?undefined:index>=fullWeeksEnd?copiedDays[index]:
    copiedDays.slice(weekStart,weekStart+7).find(day=>day.label===previousPlan.days[index].label)
   return {id:crypto.randomUUID(),dayId:target?.id??draftDayId(activity.day,copiedDays),start:activity.start_time,end:activity.end_time,title:activity.title,subject:activity.subject,color:activity.color,duration:activity.planned_minutes,book_topic_id:activity.book_topic_id,book_question_count:activity.book_question_count,calendar_topic_ids:activity.calendar_topic_ids||[]}
  }))
  setDraftEpoch(value=>value+1)
  setNotice('برنامه هفته قبل کپی شد؛ می‌توانید آن را برای هفته جدید ویرایش کنید.')
 }
 const downloadDraft=useMutation({mutationFn:async()=>{if(error){setNotice(error);return}const plan:WeeklyPlan={id:'preview',student_id:studentId,title,week_label:week,version:0,status:'draft',plan_mode:mode,weekly_mission:mission,day_start_time:volume?'00:00':rangeStart,day_end_time:volume?'24:00':rangeEnd,days:planDays,time_slots:[],activities:displayItems.map(item=>({id:item.id,day:dayKeys.get(item.dayId)!,subject:detectSubjectColor(item.title,item.subject).label,title:item.title,color:item.color,start_time:item.start,end_time:item.end,planned_minutes:timeToMinutes(item.end)-timeToMinutes(item.start),actual_minutes:0,status:'pending',test_count:0,note:''}))};const source=document.createElement('div');source.innerHTML='<div class="pdf-reference-header"><h1></h1><p></p></div>';const reference=source.querySelector<HTMLElement>('.pdf-reference-header')!;reference.dataset.studentName=studentName||studentFile?.student?.full_name||'';reference.dataset.advisorName=advisorName||'—';source.querySelector('h1')!.textContent=`مباحث هفتگی ${reference.dataset.studentName}`;source.querySelector('p')!.textContent='پیش‌نمایش برنامه پیش از ارسال';await exportPlanPdf(source,plan,true)}})
 const aiDesigner=<AIPlanDesigner volume={volume} key={draftEpoch} studentId={studentId} startDate={`${startDate.year}/${String(startDate.month).padStart(2,'0')}/${String(startDate.day).padStart(2,'0')}`} rangeStart={rangeStart} rangeEnd={rangeEnd} hasDraft={items.length>0||Boolean(mission)} onApply={draft=>{clearImportedDays();setSetting('');setTitle(draft.title);setMission(draft.weekly_mission);setItems(draft.activities.filter(a=>tableDays.some(d=>d.label===a.day)).map(a=>({id:crypto.randomUUID(),dayId:draftDayId(a.day,tableDays),start:a.start_time,end:a.end_time,title:a.title,duration:timeToMinutes(a.end_time)-timeToMinutes(a.start_time),book_topic_id:a.book_topic_id,book_question_count:a.book_question_count,calendar_topic_ids:a.calendar_topic_ids||[]})));create.reset();setNotice('')}}/>
 const [setting,setSetting]=useState('')
 const [dateDraft,setDateDraft]=useState(startDate)
 const validDate=dateDraft.year>=1395&&dateDraft.year<=1425&&dateDraft.month>=1&&dateDraft.month<=12&&dateDraft.day>=1&&dateDraft.day<=jalaaliMonthLength(dateDraft.year,dateDraft.month)
 const closeSetting=()=>setSetting('')
 const choose=(action:()=>void)=>{action();closeSetting()}
 const settingButton=(label:string,value:string)=> <button type="button" onClick={()=>{setDateDraft(startDate);setSetting(label)}}>{label} · {value}</button>
 return <fieldset disabled={pending} style={{border:0,padding:0,margin:0,minWidth:0}}><div className="table-planner timeline-planner">
  {!mobile&&<><div className="planner-mode-switch" role="group" aria-label="نوع برنامه"><button type="button" className={mode==='timed'?'btn btn-primary':'btn btn-outline'} aria-pressed={mode==='timed'} onClick={()=>changeMode('timed')}>برنامه زمانی</button><button type="button" className={volume?'btn btn-primary':'btn btn-outline'} aria-pressed={volume} onClick={()=>changeMode('volume')}>برنامه حجمی</button><button type="button" className="btn btn-outline copy-previous-plan" disabled={!previousPlan} onClick={copyPreviousWeek}><Copy/> کپی برنامه هفته قبل</button></div>
  {volume&&<small className="volume-guidance">برنامه حجمی انتخاب شده است. برای ایجاد نظم روزانه و پیگیری دقیق‌تر، در صورت امکان استفاده از برنامه زمانی پیشنهاد می‌شود.</small>}
  {activeId&&<p className="draft-badge">{editingPublished?'در حال ویرایش برنامه ارسال‌شده؛ با ذخیره و ارسال، جایگزین می‌شود.':'در حال ویرایش پیش‌نویس ذخیره‌شده'}</p>}
  <details className="ai-builder-disclosure"><summary><BrainCircuit size={18}/> طراحی با هوش مصنوعی <span>راهنمای مشاور و پیشنهاد برنامه</span></summary>{aiDesigner}</details></>}
  <div className="planner-setup">
  <div className="planner-meta numbered-meta">
   <label>عنوان برنامه<input maxLength={160} value={title} onChange={e=>setTitle(e.target.value)}/></label>
   <label>بازه هفته<input readOnly value={week}/></label>
   <label>شماره برنامه<input inputMode="numeric" dir="ltr" maxLength={10} value={shownNumber} onFocus={e=>e.target.select()} onBlur={()=>{if(!manualNumber)setManualNumber(undefined)}} onChange={e=>setManualNumber(normalizeClock(e.target.value).replace(/[^0-9]/g,''))}/></label><label className="mission-field">ماموریت هفته<textarea value={mission} maxLength={2000} onChange={e=>setMission(e.target.value)} placeholder="ماموریت و هدف اصلی این هفته را بنویسید..."/></label></div>
  {mobile?<div className="phone-planner-settings">
   {settingButton('تاریخ شروع',tableDays[0].date)}
   {settingButton('تعداد روزها',faDigits(dayCount))}
   {settingButton('نوع برنامه',volume?'حجمی':'زمانی')}
   {!volume&&<>{settingButton('شروع کل روز',faDigits(rangeStart))}{settingButton('پایان کل روز',faDigits(rangeEnd))}</>}
   <button type="button" onClick={()=>setSetting('طراحی برنامه با هوش مصنوعی')}>✦ طراحی برنامه با هوش مصنوعی</button>
   <button type="button" disabled={!previousPlan} onClick={copyPreviousWeek}>کپی برنامه هفته قبل</button>
   {setting&&<PlannerDialog title={setting==='تاریخ شروع'?'تاریخ شروع شمسی':setting} onClose={closeSetting}>
    {setting==='تاریخ شروع'&&<><div className="planner-date-inputs">{([['year','سال شمسی'],['month','ماه'],['day','روز']] as const).map(([field,label])=><label key={field}>{label}<input inputMode="numeric" value={dateDraft[field]||''} onChange={event=>{const value=normalizeClock(event.target.value);if(/^\d{0,4}$/.test(value))setDateDraft({...dateDraft,[field]:Number(value)})}}/></label>)}</div><button disabled={!validDate} type="button" onClick={()=>choose(()=>setStartDate(dateDraft))}>اعمال</button></>}
    {setting==='تعداد روزها'&&Array.from({length:14},(_,i)=><button type="button" key={i} onClick={()=>choose(()=>setDayCount(i+1))}>{faDigits(i+1)} روز</button>)}
    {setting==='نوع برنامه'&&(['timed','volume'] as const).map(value=><button type="button" key={value} onClick={()=>choose(()=>changeMode(value))}>{value==='timed'?'زمانی':'حجمی'}</button>)}
    {setting==='شروع کل روز'&&<TimeSelect label={setting} value={rangeStart} onChange={setRangeStart}/>}
    {setting==='پایان کل روز'&&<TimeSelect label={setting} value={rangeEnd} onChange={setRangeEnd}/>}
    {setting==='طراحی برنامه با هوش مصنوعی'&&aiDesigner}
   </PlannerDialog>}
  </div>:  <div className="planner-calendar-row"><div><b>تاریخ شمسی شروع برنامه</b><PersianDateSelector value={startDate} onChange={setStartDate}/></div>
   <div className="daily-range-fields">
    {!volume&&<><TimeSelect label="شروع کل روز" value={rangeStart} onChange={setRangeStart}/><TimeSelect label="پایان کل روز" value={rangeEnd} onChange={setRangeEnd}/></>}
    <label className="plan-day-count">تعداد روزهای برنامه
     <select value={dayCount} onChange={event=>setDayCount(Number(event.target.value))}>
      {Array.from({length:14},(_,index)=>index+1).map(count=><option key={count} value={count}>{faDigits(String(count))} روز</option>)}
     </select>
    </label>
   </div>
  </div>}
  </div>
  <button type="button" className="btn btn-outline" disabled={volume||!studentFile} onClick={importSchool}>وارد کردن مدرسه و کلاس تقویتی</button><div className="timeline-editor-list">{tableDays.map(day=>{const dayItems=displayItems.filter(i=>i.dayId===day.id);if(mobile&&!volume)dayItems.sort((a,b)=>a.start.localeCompare(b.start));const profile=studentFile?.profile;const dayActions=<><div className="day-copy-actions"><button type="button" aria-label={'کپی برنامه '+day.label} disabled={!dayItems.length} onClick={()=>{setClipboard({day:day.label,items:dayItems.map(i=>({...i})),kind:'day'});setNotice(`برنامه ${day.label} کپی شد.`)}}><Copy size={14}/> کپی روز</button><button type="button" aria-label={'جایگذاری برنامه '+day.label} disabled={!clipboard} onClick={()=>paste(day)}><ClipboardPaste size={14}/> جایگذاری</button></div>
   {exams.filter(exam=>plannerDateKey(exam.exam_date)===plannerDateKey(day.date)).map(exam=><span className="planner-exam" key={exam.id}>امتحان {exam.subject}</span>)}</>;return <section className="timeline-editor-day" key={day.id}>
   {!mobile&&<header><b>{day.label}</b><span>{day.date}</span>{dayActions}</header>}
   <div className="timeline-editor-body">{(!mobile||profile?.school_schedule?.[day.label]?.some(Boolean)||profile?.extra_classes?.[day.label])&&<div className="day-school-schedule"><strong>مدرسه</strong>{profile?.school_schedule?.[day.label]?.filter(Boolean).length?profile.school_schedule[day.label].filter(Boolean).map((lesson,i)=><small key={i} title={`زنگ ${i+1}: ${lesson}`}>زنگ {(i+1).toLocaleString('fa-IR')}: {lesson}</small>):<small>ثبت نشده</small>}{profile?.extra_classes?.[day.label]&&<small title={profile.extra_classes[day.label]}>کلاس: {profile.extra_classes[day.label]}</small>}</div>}<EditableDayTimeline issues={issues} dayDate={day.date} dayActions={dayActions} key={draftEpoch} volume={volume} items={dayItems} books={library||[]} topics={plannerTopics} studentGrade={profile?.grade} day={day.label} rangeStart={volume?'00:00':rangeStart} rangeEnd={volume?volumeEnd:rangeEnd} onAdd={(start,end,duration)=>addItem(day.id,start,end,duration)} onChange={updateItem} onTopicsChange={updateTopics} onCopy={item=>{setClipboard({day:day.label,items:[{...item}],kind:'range'});setNotice(`بازه ${day.label} کپی شد.`)}} onDelete={id=>setItems(current=>current.filter(i=>i.id!==id))}/></div>
  </section>})}</div>
  {mobile?<div className="phone-planner-settings phone-planner-save">
   <button type="button" onClick={()=>{try{localStorage.setItem(localKey,JSON.stringify({title,week,manualNumber,mission,startDate,dayCount,rangeStart,rangeEnd,items,mode,datedDayIds:[...datedDays.current]}));setNotice('پیش‌نویس روی این گوشی ذخیره شد.')}catch{setNotice('ذخیره روی گوشی امکان‌پذیر نیست.')}}}>ذخیره روی گوشی</button>
   {!editingPublished&&<button type="button" disabled={saveDraft.isPending} onClick={()=>saveDraft.mutate()}>ذخیره در حساب مهیاد</button>}
   <button type="button" className="publish-plan" disabled={pending||saveDraft.isPending} onClick={publish}>انتشار برای دانش‌آموز</button>
   {message&&<small role="alert">{message}</small>}
  </div>:  <div className="planner-actions"><span role={message?'alert':undefined} className={message?'timeline-error':''}>{message||`${visibleItems.length} بازه ${volume?'حجمی':'زمانی'} · ${saveDraft.isPending?'در حال ذخیره خودکار':'ذخیره خودکار فعال است'}`}</span><button type="button" className="small-secondary" onClick={()=>{if(items.length&&!window.confirm('فرم فعلی پاک شود؟ پیش‌نویس ذخیره‌شده در تاریخچه باقی می‌ماند.'))return;resetDraft();create.reset();saveDraft.reset();downloadDraft.reset();setNotice('')}}><Trash2/> پاک کردن فرم</button><button type="button" className="btn btn-outline" disabled={Boolean(error)||downloadDraft.isPending} onClick={()=>downloadDraft.mutate()}><Download/> {downloadDraft.isPending?'در حال ساخت PDF…':'دانلود PDF پیش‌نمایش'}</button><button type="button" className="btn btn-primary" disabled={pending||saveDraft.isPending} onClick={publish}><Send/> ذخیره و انتشار برنامه</button></div>}
  {downloadDraft.isError&&<p className="timeline-error" role="alert">ساخت PDF پیش‌نمایش ناموفق بود. دوباره تلاش کنید. {downloadDraft.error.message}</p>}
  {notice&&<div className="success-note" role="status">{notice}</div>}{create.error&&<ErrorBox error={create.error}/>} {saveDraft.error&&<ErrorBox error={saveDraft.error}/>}
 </div></fieldset>
}
