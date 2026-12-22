import { subscriptionPlanName } from '../utils/subscriptions'
import { FormEvent, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarPlus, CreditCard, Save } from 'lucide-react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import type { AdminStudent } from '../types'
import PersianDateInput from '../components/PersianDateInput'
import { formatJalali } from '../utils/jalali'

type Rate={mode:'fixed'|'daily';daily:number;end:string|null}
type Plan={fixed_end_label?:string;annual_rates?:{regular?:Rate;referral?:Rate};id:string;name:string;period:string;price:number;referral_price:number;active:boolean;features:string[];duration_days?:number|null}
type Finance={plans:Plan[];orders:{id:string;user_name:string;amount:number;status:string;created_at:string}[]}

function localDate(iso:string){
  const d=new Date(iso)
  return new Date(Date.UTC(d.getFullYear(),d.getMonth(),d.getDate())).toISOString().slice(0,10)
}

function AnnualEditor({plan,group}:{plan:Plan;group:'regular'|'referral'}){
  const rate=plan.annual_rates?.[group]
  const referred=group==='referral'
  const [mode,setMode]=useState(rate?.mode||'fixed')
  const [daily,setDaily]=useState(String(rate?.daily||''))
  const today=new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Tehran'}).format(new Date())
  const [end,setEnd]=useState((rate?.end||today)+'T12:00:00')
  const days=Math.max(0,1+(Date.parse(localDate(end))-Date.parse(today))/86400000)
  const total=days*Number(daily)
  return <fieldset style={{display:'grid',gap:10,minWidth:0,padding:12,border:'1px solid #ddd8e9',borderRadius:12}}>
    <legend>{referred?'معرفی‌شده توسط مشاور':'ثبت‌نام مستقیم'}</legend>
    <label>روش محاسبه<select name={group+'_mode'} value={mode} onChange={e=>setMode(e.target.value as Rate['mode'])}>
      <option value="fixed">مبلغ کل</option><option value="daily">مبلغ روزانه تا تاریخ مشخص</option>
    </select></label>
    <div hidden={mode!=='fixed'}>{plan.fixed_end_label&&<small>پایان اشتراک ({plan.fixed_end_label})</small>}<label>مبلغ کل (تومان)<input name={referred?'referral_price':'price'} type="number" min="0" max="2000000000" required={mode==='fixed'} defaultValue={referred?plan.referral_price:plan.price}/></label></div>
    <div hidden={mode!=='daily'}>
      <label>هزینه هر روز (تومان)<input name={group+'_daily'} type="number" min={mode==='daily'?1:0} required={mode==='daily'} value={daily} onChange={e=>setDaily(e.target.value)}/></label>
      <PersianDateInput label="تاریخ پایان (شمسی)" value={end} onChange={setEnd}/>
      <input type="hidden" name={group+'_end'} value={localDate(end)}/>
      <output>{days?days.toLocaleString('fa-IR')+' روز با احتساب امروز و روز پایان · '+total.toLocaleString('fa-IR')+' تومان':'تاریخ پایان گذشته است'}</output>
    </div>
  </fieldset>
}

function annualRate(form:FormData,group:string){
  return {mode:form.get(group+'_mode'),daily:Number(form.get(group+'_daily')),end:form.get(group+'_end')}
}

export default function AdminSubscriptionSettingsPage(){
  const qc=useQueryClient()
  const [freeExpiry,setFreeExpiry]=useState<string>(new Date(Date.now()+30*86400000).toISOString())
  const finance=useQuery({queryKey:['admin-finance'],queryFn:()=>api<Finance>('/admin/finance')})
  const students=useQuery({queryKey:['admin-students'],queryFn:()=>api<AdminStudent[]>('/admin/students')})
  const update=useMutation({mutationFn:({id,body}:{id:string;body:object})=>api('/admin/subscription-plans/'+id,{method:'PATCH',body:JSON.stringify(body)}),onSuccess:()=>Promise.all([qc.invalidateQueries({queryKey:['admin-finance']}),qc.invalidateQueries({queryKey:['renewal-plans']}),qc.invalidateQueries({queryKey:['public-pricing']}),qc.invalidateQueries({queryKey:['public-subscription-plans']}),qc.invalidateQueries({queryKey:['registration-options']})])})
  const grant=useMutation({mutationFn:(body:object)=>api('/admin/subscriptions/free',{method:'POST',body:JSON.stringify(body)}),onSuccess:()=>{qc.invalidateQueries({queryKey:['admin-students']});qc.invalidateQueries({queryKey:['admin-financial-ledger']})}})
  function savePlan(event:FormEvent<HTMLFormElement>,id:string){event.preventDefault();const form=new FormData(event.currentTarget);update.mutate({id,body:{price:Number(form.get('price')),referral_price:Number(form.get('referral_price')),active:form.get('active')==='on',...(form.has('regular_mode')?{annual_rates:{regular:annualRate(form,'regular'),referral:annualRate(form,'referral')}}:{}),...(form.has('duration_days')?{duration_days:Number(form.get('duration_days'))}:{})}})}
  function free(event:FormEvent<HTMLFormElement>){event.preventDefault();const form=new FormData(event.currentTarget);if(freeExpiry)grant.mutate({student_id:form.get('student_id'),expires_at:freeExpiry})}
  if(!finance.data)return <div className="page-state">در حال دریافت تعرفه‌ها...</div>
  return <div className="content-page"><div className="section-head"><div><h1>تعرفه‌ها و مدیریت اشتراک</h1><p>مبلغ سه طرح اصلی و تعرفه ویژه معرفی‌شده توسط مشاور را تعیین کنید.</p></div><Link className="btn btn-outline" to="/app/admin/ledger">مشاهده واریزی‌ها و مانده اشتراک‌ها</Link></div>
    <div className="subscription-admin-grid">{finance.data.plans.map(plan=><form className="panel subscription-editor" key={plan.id} onSubmit={event=>savePlan(event,plan.id)}><CreditCard/><h2>{subscriptionPlanName(plan)}</h2>{plan.period==='referral_free'?<><p>ویژه ثبت‌نام دانش‌آموز معرفی‌شده توسط مشاور؛ بدون پرداخت.</p><input type="hidden" name="price" value="0"/><input type="hidden" name="referral_price" value="0"/><label>مدت اشتراک (روز)<input name="duration_days" type="number" min="1" max="3650" required defaultValue={plan.duration_days||7}/></label></>:plan.period==='yearly'?<><AnnualEditor plan={plan} group="regular"/><AnnualEditor plan={plan} group="referral"/></>:<><label>مبلغ عادی (تومان)<input name="price" type="number" min="0" required defaultValue={plan.price}/></label><label>مبلغ معرفی توسط مشاور<input name="referral_price" type="number" min="0" required defaultValue={plan.referral_price||plan.price}/></label></>}<label className="switch-line"><input name="active" type="checkbox" defaultChecked={plan.active}/> {plan.period==='referral_free'?'نمایش و فعال‌سازی طرح رایگان':'قابل خرید'}</label><button className="btn btn-primary" disabled={update.isPending}><Save/> ذخیره تعرفه</button></form>)}</div>
    {update.isSuccess&&<p role="status">تعرفه ذخیره شد.</p>}
    {update.error&&<div className="form-error">{update.error instanceof Error?update.error.message:'ذخیره تعرفه ناموفق بود'}</div>}
    <form className="panel free-subscription" onSubmit={free}><CalendarPlus/><div><h2>اعطای اشتراک رایگان</h2><p>حساب دانش‌آموز تا تاریخ شمسی تعیین‌شده فعال می‌ماند.</p></div><select name="student_id" required defaultValue=""><option value="">انتخاب دانش‌آموز...</option>{students.data?.map(item=><option key={item.id} value={item.id}>{item.full_name} — {item.phone}</option>)}</select><PersianDateInput value={freeExpiry} onChange={setFreeExpiry} label="تاریخ پایان اشتراک"/><button className="btn btn-primary" disabled={grant.isPending}>فعال‌سازی رایگان</button>{grant.isSuccess&&<span className="success-note">اشتراک رایگان تا {formatJalali(freeExpiry)} فعال شد.</span>}</form>
  </div>
}
