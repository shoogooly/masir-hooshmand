import { subscriptionPlanName, subscriptionTitle } from '../utils/subscriptions'
import { useMemo, useState } from 'react'
import PasswordChange from '../components/PasswordChange'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BookOpen, CheckCircle2, CreditCard, Download, FileQuestion, Search, ShieldCheck, UserCheck, UserRound, Users, XCircle } from 'lucide-react'
import { api } from '../api'
import type { AdminAdvisor, AdminAudit, AdminStudent, AdvisorOption, RegistrationOptions, User } from '../types'
import { photoUrl } from '../utils/profilePhoto'
import '../styles/advisor-detail-photo.css'

const statusLabel:Record<string,string>={active:'فعال',suspended:'غیرفعال',pending_payment:'در انتظار پرداخت',pending_approval:'در انتظار تأیید',pending_assignment:'در انتظار تخصیص',pending:'در انتظار بررسی',approved:'تأییدشده',rejected:'ردشده',paid:'پرداخت‌شده',failed:'ناموفق'}
function Head({title,subtitle}:{title:string;subtitle:string}){return <div className="section-head"><div><h1>{title}</h1><p>{subtitle}</p></div></div>}
function Loading(){return <div className="page-state">در حال دریافت اطلاعات...</div>}
function ErrorBox({error}:{error:unknown}){return <div className="error-box">{error instanceof Error?error.message:'خطایی رخ داد'}</div>}
function Badge({value}:{value:string}){return <span className={`admin-badge ${value}`}>{statusLabel[value]||value}</span>}

export function AdminUsersPage(){
  const qc=useQueryClient(),[search,setSearch]=useState(''),[role,setRole]=useState('all')
  const {data=[],isLoading,error}=useQuery({queryKey:['admin-users'],queryFn:()=>api<(User&{created_at:string})[]>('/admin/users')})
  const update=useMutation({mutationFn:({id,status}:{id:string;status:string})=>api(`/admin/users/${id}/status`,{method:'PATCH',body:JSON.stringify({status})}),onSuccess:()=>qc.invalidateQueries({queryKey:['admin-users']})})
  const rows=useMemo(()=>data.filter(item=>(role==='all'||item.role===role)&&(item.full_name.includes(search)||item.phone.includes(search))),[data,search,role])
  if(isLoading)return <Loading/>;if(error)return <ErrorBox error={error}/>
  return <div className="content-page"><Head title="مدیریت کاربران" subtitle="مشاهده و کنترل وضعیت تمام حساب‌های سامانه"/><div className="admin-toolbar"><div className="list-search"><Search/><input value={search} onChange={e=>setSearch(e.target.value)} placeholder="نام یا شماره موبایل..."/></div><select value={role} onChange={e=>setRole(e.target.value)}><option value="all">همه نقش‌ها</option><option value="student">دانش‌آموزان</option><option value="advisor">مشاوران</option><option value="expert">کارشناسان</option><option value="secretary">منشی‌ها</option><option value="super_admin">مدیران</option></select></div><div className="admin-table"><div className="admin-table-head"><span>کاربر</span><span>نقش</span><span>وضعیت</span><span>شماره</span><span>اقدام</span></div>{rows.map(item=><div className="admin-table-row" key={item.id}><span><i className="avatar">{item.full_name[0]}</i><b>{item.full_name}</b></span><span>{item.role}</span><Badge value={item.status}/><span dir="ltr">{item.phone}</span><select value={item.status} disabled={update.isPending} onChange={e=>update.mutate({id:item.id,status:e.target.value})}><option value="active">فعال</option><option value="suspended">غیرفعال</option><option value="pending_assignment">در انتظار تخصیص</option><option value="pending_approval">در انتظار تأیید</option></select></div>)}</div>{update.error&&<ErrorBox error={update.error}/>}</div>
}

export function AdminStudentsPage(){
  const qc=useQueryClient(),[search,setSearch]=useState(''),[selected,setSelected]=useState<AdminStudent|null>(null)
  const {data=[],isLoading,error}=useQuery({queryKey:['admin-students'],queryFn:()=>api<AdminStudent[]>('/admin/students')})
  const {data:options}=useQuery({queryKey:['registration-options'],queryFn:()=>api<RegistrationOptions>('/registrations/options')})
  const rows=useMemo(()=>data.filter(item=>item.full_name.includes(search)||item.phone.includes(search)),[data,search])
  const assign=useMutation({mutationFn:({studentId,advisorId}:{studentId:string;advisorId:string})=>api(`/admin/students/${studentId}/assign-advisor`,{method:'POST',body:JSON.stringify({advisor_id:advisorId})}),onSuccess:async()=>{await qc.invalidateQueries({queryKey:['admin-students']});setSelected(null)}})
  if(isLoading)return <Loading/>;if(error)return <ErrorBox error={error}/>
  return <div className="content-page"><Head title="پرونده دانش‌آموزان" subtitle="دسترسی مدیریت به اطلاعات ثبت‌نام، تحصیلی، اشتراک و مشاور"/><div className="list-search"><Search/><input value={search} onChange={e=>setSearch(e.target.value)} placeholder="جست‌وجوی دانش‌آموز..."/></div><div className="admin-card-list">{rows.map(item=><button key={item.id} onClick={()=>setSelected(item)}><span className="avatar">{item.full_name[0]}</span><div><b>{item.full_name}</b><small>{item.profile.grade} · {item.profile.major} · {item.profile.school}</small><p>{item.advisor?`مشاور: ${item.advisor.full_name}`:'بدون مشاور'}</p></div><Badge value={item.status}/><strong>{subscriptionTitle(item.subscription?.plan_name||'بدون اشتراک')}</strong></button>)}</div>{selected&&<StudentDetail student={selected} advisors={options?.advisors||[]} onAssign={advisorId=>assign.mutate({studentId:selected.id,advisorId})} close={()=>setSelected(null)} busy={assign.isPending}/>} {assign.error&&<ErrorBox error={assign.error}/>}</div>
}

function StudentDetail({student,advisors,onAssign,close,busy}:{student:AdminStudent;advisors:AdvisorOption[];onAssign:(id:string)=>void;close:()=>void;busy:boolean}){
  const [advisorId,setAdvisorId]=useState(''),p=student.profile,schedule=p.school_schedule||{},extras=p.extra_classes||{}
  const averages=[['هفتم',p.average_grade7],['هشتم',p.average_grade8],['نهم',p.average_grade9],['دهم',p.average_grade10],['یازدهم',p.average_grade11],['دوازدهم',p.average_grade12]].filter(([,value])=>value!==null&&value!==undefined)
  return <div className="admin-detail">
    <button className="detail-close" onClick={close}><XCircle/></button>
    <Head title={student.full_name} subtitle="پرونده کامل دانش‌آموز"/>
    <div className="detail-grid">
      <Info label="شماره موبایل" value={student.phone}/><Info label="کد ملی" value={p.national_code}/>
      <Info label="تاریخ تولد" value={p.birth_date}/><Info label="نام ولی" value={p.parent_name}/>
      <Info label="موبایل ولی" value={p.parent_phone}/><Info label="نشانی" value={p.address}/>
      <Info label="پایه" value={p.grade}/><Info label="رشته" value={p.major||'نیاز ندارد'}/>
      <Info label="مدرسه" value={p.school}/><Info label="هدف" value={p.goal||'ثبت نشده'}/>
      <Info label="معدل‌های ثبت‌شده" value={averages.length?averages.map(([grade,value])=>`${grade}: ${value}`).join(' | '):'بدون معدل موردنیاز'}/>
      <Info label="اشتراک" value={student.subscription?.plan_name||'ثبت نشده'}/>
      <Info label="مشاور فعلی" value={student.advisor?.full_name||'تخصیص داده نشده'}/>
    </div>
    {Object.keys(schedule).length>0&&<SchoolSchedule schedule={schedule} extras={extras}/>} 
    <div className="assign-box"><select value={advisorId} onChange={e=>setAdvisorId(e.target.value)}><option value="">انتخاب مشاور...</option>{advisors.filter(item=>(item.work_levels||[item.education_level]).includes(p.education_level as 'lower_secondary'|'upper_secondary')).map(item=><option key={item.id} value={item.id} disabled={item.is_full}>{item.full_name} — {item.is_full?'تکمیل ظرفیت':`${item.remaining_capacity} جای خالی`}</option>)}</select><button className="btn btn-primary" disabled={!advisorId||busy} onClick={()=>onAssign(advisorId)}>تخصیص یا انتقال مشاور</button></div>
  </div>
}

function SchoolSchedule({schedule,extras}:{schedule:Record<string,string[]>;extras:Record<string,string>}){
  return <section className="school-schedule-view"><h3>برنامه هفتگی مدرسه</h3><div>{Object.entries(schedule).map(([day,periods])=><article key={day}><b>{day}</b>{periods.map((item,index)=><span key={index}>زنگ {index+1}: {item||'—'}</span>)}<small>{extras[day]||'بدون کلاس فوق‌العاده'}</small></article>)}</div></section>
}

export function AdminAdvisorsPage({canReview=true}:{canReview?:boolean}){
  const qc=useQueryClient(),[selectedId,setSelectedId]=useState('')
  const {data=[],isLoading,error}=useQuery({queryKey:['admin-advisors'],queryFn:()=>api<AdminAdvisor[]>('/admin/advisors')})
  const {data:detail}=useQuery({queryKey:['admin-advisor',selectedId],queryFn:()=>api<AdminAdvisor>(`/admin/advisors/${selectedId}`),enabled:Boolean(selectedId)})
  const review=useMutation({mutationFn:({status,note}:{status:string;note:string})=>api(`/admin/advisors/${selectedId}/review`,{method:'PATCH',body:JSON.stringify({status,note})}),onSuccess:()=>{qc.invalidateQueries({queryKey:['admin-advisors']});qc.invalidateQueries({queryKey:['admin-advisor',selectedId]})}})
  const update=useMutation({mutationFn:(body:object)=>api<AdminAdvisor>(`/admin/advisors/${selectedId}/profile`,{method:'PATCH',body:JSON.stringify(body)}),onSuccess:async()=>{await qc.invalidateQueries({queryKey:['admin-advisors']});await qc.invalidateQueries({queryKey:['admin-advisor',selectedId]})}})
  if(isLoading)return <Loading/>;if(error)return <ErrorBox error={error}/>
  return <div className="content-page"><Head title="مشاوران و تأیید مدارک" subtitle="بررسی هویت، سابقه، ظرفیت و وضعیت همکاری همه مشاوران"/><div className="advisor-admin-grid"><aside>{data.map(item=><button className={selectedId===item.id?'active':''} key={item.id} onClick={()=>setSelectedId(item.id)}><span className="avatar">{item.full_name[0]}</span><div><b>{item.full_name}</b><small>{item.profile.education_field||'رشته ثبت نشده'} · {item.profile.experience_years||0} سال سابقه</small></div><Badge value={item.profile.approval_status||item.status}/><strong>{item.profile.assigned_students||0}/{item.profile.support_capacity||0}</strong></button>)}</aside><main>{detail?<AdvisorDetail item={detail} review={(status,note)=>review.mutate({status,note})} busy={review.isPending} canReview={canReview} saving={update.isPending} save={body=>{if(window.confirm('آیا واقعاً می‌خواهید تغییر اطلاعات این مشاور انجام شود؟'))update.mutate(body)}} error={update.error}/>:<div className="page-state">یک مشاور را برای بررسی پرونده انتخاب کنید.</div>}</main></div>{review.error&&<ErrorBox error={review.error}/>}</div>
}

function AdvisorDetail({item,review,busy,canReview,save,saving,error}:{item:AdminAdvisor;review:(status:string,note:string)=>void;busy:boolean;canReview:boolean;save:(body:object)=>void;saving:boolean;error:unknown}){
  const [note,setNote]=useState(''),p=item.profile
  return <section className="advisor-detail"><div className="advisor-detail-heading"><div className="advisor-personnel-photo">{item.profile_photo?<img src={photoUrl(item.profile_photo)} alt={`عکس پرسنلی ${item.full_name}`}/>:<UserRound/>}</div><div><h2>{item.full_name}</h2><p>پرونده کامل مشاور · وضعیت حساب: {item.status} · مقاطع: {(p.work_levels||[]).map(x=>x==='lower_secondary'?'متوسطه اول':'متوسطه دوم').join('، ')||'—'}</p></div></div>
    <form className="admin-profile-edit" onSubmit={event=>{event.preventDefault();const values=Object.fromEntries(new FormData(event.currentTarget).entries()) as Record<string,any>;values.experience_years=Number(values.experience_years||0);values.support_capacity=Number(values.support_capacity||0);values.work_levels=['lower_secondary','upper_secondary'].filter(level=>values[level]==='on');delete values.lower_secondary;delete values.upper_secondary;save(values)}}>
      <h3>اطلاعات هویتی و حرفه‌ای</h3><label>نام و نام خانوادگی<input name="full_name" defaultValue={item.full_name} required/></label><label>شماره موبایل<input name="phone" defaultValue={item.phone} dir="ltr" required/></label><label>وضعیت حساب<select name="status" defaultValue={item.status}><option value="active">فعال</option><option value="suspended">غیرفعال</option><option value="pending_approval">در انتظار تأیید</option><option value="pending_assignment">در انتظار تخصیص</option></select></label><label>وضعیت همکاری<select name="approval_status" defaultValue={p.approval_status||'pending'}><option value="pending">در انتظار بررسی</option><option value="approved">تأییدشده</option><option value="rejected">ردشده</option></select></label><label>تأیید مدیر<select name="admin_approval_status" defaultValue={p.admin_approval_status||'pending'}><option value="pending">در انتظار</option><option value="approved">تأیید</option><option value="rejected">رد</option></select></label><label>تأیید سرپرست<select name="lead_approval_status" defaultValue={p.lead_approval_status||'pending'}><option value="pending">در انتظار</option><option value="approved">تأیید</option><option value="rejected">رد</option></select></label><label>کد ملی<input name="national_code" defaultValue={p.national_code||''}/></label><label>تاریخ تولد<input name="birth_date" defaultValue={p.birth_date||''}/></label><label>مدرک تحصیلی<input name="education_degree" defaultValue={p.education_degree||''}/></label><label>رشته تحصیلی<input name="education_field" defaultValue={p.education_field||''}/></label><label>مقطع تحصیلی<input name="education_level_label" value={(p.work_levels||[]).map(x=>x==='lower_secondary'?'متوسطه اول':'متوسطه دوم').join('، ')} readOnly/></label><label>سابقه (سال)<input name="experience_years" type="number" min="0" defaultValue={p.experience_years||0}/></label><label>ظرفیت دانش‌آموز<input name="support_capacity" type="number" min="0" defaultValue={p.support_capacity||0}/></label><label>سال تحصیلی<input name="academic_year" defaultValue={p.academic_year||''}/></label><label className="wide">نشانی<textarea name="address" defaultValue={p.address||''}/></label><label className="wide">معرفی و توضیحات<textarea name="bio" defaultValue={p.bio||''}/></label><label className="wide">یادداشت بررسی<textarea name="review_note" defaultValue={p.review_note||''}/></label><div className="admin-profile-checks wide"><b>مقاطع قابل پشتیبانی</b><label><input type="checkbox" name="lower_secondary" defaultChecked={p.work_levels?.includes('lower_secondary')}/> متوسطه اول</label><label><input type="checkbox" name="upper_secondary" defaultChecked={p.work_levels?.includes('upper_secondary')}/> متوسطه دوم</label></div><button className="btn btn-primary" disabled={saving}>ذخیره اطلاعات مشاور</button>{error instanceof Error&&<p className="error-box">{error.message}</p>}</form>
    <h3>مدارک بارگذاری‌شده ({p.documents_count||p.documents?.length||0})</h3><div className="advisor-documents">{p.documents?.map(doc=><a key={doc.name} download={doc.name} href={`data:${doc.content_type};base64,${doc.content_base64}`}><Download/>{doc.kind}<small>{doc.name}</small></a>)||<span>مدرکی ثبت نشده است.</span>}</div>{p.profile_changes_pending&&<section className="panel"><h3>تغییرات پروفایل در انتظار بررسی</h3><pre dir="auto">{JSON.stringify(p.pending_changes,null,2)}</pre><small>{p.pending_changes_requested_at?new Date(p.pending_changes_requested_at).toLocaleString('fa-IR'):''}</small></section>}<h3>دانش‌آموزان فعال: {p.assigned_students||0}</h3><div className="assigned-student-list">{item.students?.length?item.students.map(student=><article key={student.id}><b>{student.full_name}</b><span dir="ltr">{student.phone}</span><small>{student.status}</small></article>):<p>دانش‌آموز فعالی به این مشاور تخصیص ندارد.</p>}</div>{canReview&&<><textarea value={note} onChange={e=>setNote(e.target.value)} placeholder="برای رد درخواست، علت دقیق الزامی است"/><div className="review-actions"><button disabled={busy} onClick={()=>review('approved',note)}><CheckCircle2/> تأیید مشاور</button><button disabled={busy||!note.trim()} className="danger" onClick={()=>review('rejected',note)}><XCircle/> رد درخواست</button></div></>}</section>
}

export function AdminFinancePage(){
  const {data,isLoading,error}=useQuery({queryKey:['admin-finance'],queryFn:()=>api<{plans:{id:string;name:string;period:string;price:number;active:boolean;features:string[]}[];orders:{id:string;user_name:string;amount:number;status:string;created_at:string}[]}>('/admin/finance')})
  if(isLoading)return <Loading/>;if(error||!data)return <ErrorBox error={error}/>
  return <div className="content-page"><Head title="اشتراک و امور مالی" subtitle="طرح‌ها و تمام سفارش‌های ثبت‌نام دانش‌آموزان"/><div className="plan-admin-grid">{data.plans.map(plan=><article className="panel" key={plan.id}><CreditCard/><h3>{subscriptionPlanName(plan)}</h3><b>{plan.price.toLocaleString('fa-IR')} تومان</b><p>{plan.features.join(' · ')}</p><Badge value={plan.active?'active':'suspended'}/></article>)}</div><div className="admin-table"><div className="admin-table-head finance"><span>دانش‌آموز</span><span>مبلغ</span><span>وضعیت</span><span>تاریخ</span></div>{data.orders.map(order=><div className="admin-table-row finance" key={order.id}><b>{order.user_name}</b><span>{order.amount.toLocaleString('fa-IR')} تومان</span><Badge value={order.status}/><span>{new Date(order.created_at).toLocaleDateString('fa-IR')}</span></div>)}</div></div>
}

export function AdminAuditsPage(){
  const {data=[],isLoading,error}=useQuery({queryKey:['admin-audits'],queryFn:()=>api<AdminAudit[]>('/admin/audits')})
  if(isLoading)return <Loading/>;if(error)return <ErrorBox error={error}/>
  return <div className="content-page"><Head title="گزارش ممیزی" subtitle="ردیابی عملیات حساس مدیریت و کاربران"/><div className="audit-list">{data.map(item=><article key={item.id}><ShieldCheck/><div><b>{item.action}</b><p>{item.resource_type} · {item.resource_id||'سامانه'}</p><small>{item.reason||'بدون توضیح'} · {new Date(item.created_at).toLocaleString('fa-IR')}</small></div></article>)}</div></div>
}

export function AdminCatalogPage({kind}:{kind:'questions'|'exams'}){
  const endpoint=kind==='questions'?'/questions':'/exams'
  const {data=[],isLoading,error}=useQuery({queryKey:['admin-catalog',kind],queryFn:()=>api<Record<string,unknown>[]>(endpoint)})
  if(isLoading)return <Loading/>;if(error)return <ErrorBox error={error}/>
  const Icon=kind==='questions'?FileQuestion:BookOpen
  return <div className="content-page"><Head title={kind==='questions'?'بانک سؤال':'مدیریت آزمون‌ها'} subtitle="نمای مدیریتی محتوای آموزشی سامانه"/><div className="catalog-grid">{data.map((item,index)=><article className="panel" key={String(item.id||index)}><Icon/><h3>{String(item.title||item.text||'مورد آموزشی')}</h3><p>{String(item.subject||item.status||'فعال')}</p></article>)}</div></div>
}

export function AdminAccessPage(){
  const qc=useQueryClient(),me=useQuery({queryKey:['me'],queryFn:()=>api<User>('/auth/me')}),[name,setName]=useState('')
  const saveName=useMutation({mutationFn:()=>api<User>('/admin/settings/display-name',{method:'PATCH',body:JSON.stringify({full_name:name.trim()})}),onSuccess:async user=>{await qc.setQueryData(['me'],user);await qc.invalidateQueries({queryKey:['me']});setName(user.full_name)}})
  const access=[['مدیر سایت','دسترسی کامل به کاربران، برنامه‌ها، گفت‌وگوها، تخصیص و انتقال، تأیید و امور مالی'],['کارشناس','دسترسی به مشاوران تعیین‌شده و دانش‌آموزان همان مشاوران؛ سطح هر بخش از پنل کارکنان تنظیم می‌شود'],['منشی','سطح مشاهده یا ویرایش هر بخش از پنل کارکنان تنظیم می‌شود'],['مدیر عملیات','کاربران، پرونده‌ها، تخصیص و گزارش‌های عملیاتی'],['مدیر مالی','طرح‌ها، سفارش‌ها و پرداخت‌ها']]
  return <div className="content-page"><Head title="تنظیمات و سطح دسترسی" subtitle="مدیریت نام نمایشی و مسئولیت نقش‌های مدیریتی"/><section className="panel admin-display-name"><h2>نام مدیر در مهیاد</h2><p>این نام در پیام‌رسان و جاهایی که نام مدیر نمایش داده می‌شود استفاده خواهد شد.</p><form onSubmit={event=>{event.preventDefault();if(window.confirm('آیا واقعاً می‌خواهید نام نمایشی مدیر تغییر کند؟'))saveName.mutate()}}><input value={name||me.data?.full_name||''} onChange={event=>setName(event.target.value)} maxLength={120} required/><button className="btn btn-primary" disabled={saveName.isPending}>ذخیره نام مدیر</button></form>{saveName.error instanceof Error&&<p className="error-box">{saveName.error.message}</p>}</section><PasswordChange/><div className="access-grid">{access.map(([role,items])=><article className="panel" key={role}><UserCheck/><h3>{role}</h3><p>{items}</p></article>)}</div><section className="panel security-note"><ShieldCheck/><div><h2>کنترل‌های فعال</h2><p>احراز هویت دومرحله‌ای مدیر، جداسازی نقش‌ها، ممیزی تغییرات، محدودسازی مدارک به مدیریت و جلوگیری از تخصیص بیش از ظرفیت فعال است.</p></div></section></div>
}

function Info({label,value}:{label:string;value:unknown}){return <p><small>{label}</small><b>{label==='اشتراک'?subscriptionTitle(String(value||'—')):String(value||'—')}</b></p>}


