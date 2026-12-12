import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, GraduationCap, Users } from 'lucide-react'
import { api } from '../api'
import Brand from '../components/Brand'
import '../styles/public-content.css'

const studentServices = `۱. برنامه‌ای متناسب با شرایط خودت: برنامه روزانه و هفتگی بر اساس هدف، پایه، رشته، زمان مدرسه و کلاس‌هایت آماده می‌شود.\n۲. دفتر برنامه و گزارش کار: برای هر بازه، زمان و کاری را که انجام دادی ثبت کن؛ اگر از برنامه عقب افتادی، مشاور می‌تواند برنامه بعدی را واقع‌بینانه‌تر تنظیم کند.\n۳. ارتباط مستقیم با مشاور: پرسش‌ها، توضیحات و پیگیری‌ها را در پیام‌رسان مهیاد یک‌جا نگه دار و درباره برنامه‌ات بازخورد بگیر.\n۴. آزمون و تحلیل نتیجه: آزمون‌ها و پاسخ‌برگ‌ها را دریافت و ارسال کن، نتیجه را ببین و نقاطی را که به تمرین بیشتری نیاز دارند پیدا کن.\n۵. گزارش پیشرفت: زمان مطالعه، فعالیت‌ها و نتیجه آزمون‌ها را دنبال کن تا پیشرفتت را با روند خودت بسنجی و برای قدم بعدی تصمیم روشن‌تری بگیری.\n۶. منابع و ابزارهای کمکی: به تقویم آموزشی، کتاب‌ها، کارنامه‌های آزمون و دستیار هوشمند دسترسی داشته باش.\n۷. برنامه‌ریزی برای رقابت سالم: زمان مطالعه‌ات را ثبت کن و در رتبه‌بندی با نام کاربری، استمرار خودت را پیگیری کن.\n۸. همه چیز در یک حساب: برنامه، پیام‌ها، گزارش‌ها، آزمون‌ها و وضعیت اشتراک را در پنل وب یا اپ موبایل مهیاد ببین.`
const advisorServices = `۱. پرونده تحصیلی یک‌جا: اطلاعات پایه، رشته، مدرسه، برنامه مدرسه، کلاس‌های تقویتی، هدف‌ها و سوابق دانش‌آموز را برای شناخت بهتر شرایط او ببین.\n۲. برنامه‌ساز کامل: برنامه روزانه و چندروزه را با بازه‌های زمانی، درس، مبحث، کتاب، توضیحات و رنگ‌بندی طراحی کن؛ از برنامه قبلی کپی بگیر یا برنامه مدرسه را به برنامه وارد کن.\n۳. انتشار و دریافت برنامه: پیش‌نویس را در حساب مهیاد نگه دار، نسخه را برای دانش‌آموز منتشر کن و خروجی PDF بگیر.\n۴. پیگیری گزارش کار: گزارش‌های روزانه دانش‌آموز را بررسی کن، انجام‌شدن فعالیت‌ها و توضیحاتش را ببین و برای ادامه مسیر بازخورد بده.\n۵. آزمون و پاسخ‌برگ: آزمون تعیین کن، فایل‌ها و پاسخ‌برگ‌ها را دریافت کن و نتیجه و روند عملکرد را بررسی کن.\n۶. پیام‌رسان و اعلان‌ها: گفت‌وگو با دانش‌آموزان و پیگیری پیام‌ها و اعلان‌های مرتبط را از پنل انجام بده.\n۷. نمای کلی دانش‌آموزان: وضعیت برنامه، گزارش‌های ثبت‌شده، زمان باقی‌مانده و نیازهای پیگیری را در یک فهرست مرور کن.\n۸. دسترسی در وب و موبایل: کارهای اصلی مشاوره، برنامه‌ریزی، ارتباط و پیگیری را از وب‌اپ یا اپ اندروید انجام بده.`
const fields = {about:'متن درباره ما', footer:'توضیحات فوتر', address:'نشانی', phone:'شماره تلفن', email:'ایمیل', student_services:'خدمات مهیاد برای دانش‌آموز', advisor_services:'خدمات مهیاد برای مشاور'}
type Info = Record<keyof typeof fields, string>
const defaults:Info={about:'',footer:'',address:'',phone:'',email:'',student_services:studentServices,advisor_services:advisorServices}
const limits = {about:16000, footer:1000, address:500, phone:80, email:200,student_services:16000,advisor_services:16000}
const key = ['public-site-information']
const useInfo = () => useQuery({queryKey:key, queryFn:()=>api<Info>('/public/site-information')})

export function SiteFooterDetails() {
  const {data} = useInfo()
  return <div className="site-contact"><Link className="mh-btn" to="/about">درباره ما</Link>
    {data?.footer && <p>{data.footer}</p>}{data?.address && <p>نشانی · {data.address}</p>}
    {data?.phone && <p>تلفن · <bdi>{data.phone}</bdi></p>}{data?.email && <p><bdi>{data.email}</bdi></p>}
  </div>
}

export function AboutPage() {
  const info = useInfo()
  return <div className="public-content-shell" dir="rtl"><header><Brand light/>
    <nav><Link to="/">صفحه اصلی</Link><Link to="/advisors">معرفی مشاورین</Link></nav></header>
    <main><section className="public-hero"><h1>درباره مهیاد</h1></section>
    <article className="panel" style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{info.isPending?'در حال دریافت…':info.isError?'دریافت اطلاعات ناموفق بود.':info.data.about || 'هنوز معرفی‌نامه‌ای منتشر نشده است.'}</article></main></div>
}

export function WhatIsMahyaadPage() {
  const info=useInfo(),[audience,setAudience]=useState<'student'|'advisor'|null>(null)
  const title=audience==='student'?'مهیاد برای دانش‌آموزان': 'مهیاد برای مشاوران'
  const content=audience==='student'?(info.data?.student_services||studentServices):(info.data?.advisor_services||advisorServices)
  const lines=content.split(/\r?\n/).map(line=>line.trim()).filter(Boolean)
  return <div className="public-content-shell mahyaad-intro" dir="rtl"><header><Brand light/><nav><Link to="/">صفحه اصلی</Link><Link to="/articles">مقالات</Link></nav></header><main><section className="public-hero"><span>آشنایی با مهیاد</span><h1>{audience?title:'مهیاد چیست؟'}</h1><p>{audience?'خدمات و ابزارهایی که برای همراهی بهتر در مسیر یادگیری در اختیارت قرار می‌گیرد.':'ببین مهیاد چطور مسیر دانش‌آموز و مشاور را ساده‌تر و منظم‌تر می‌کند.'}</p></section>{audience?<><button className="mahyaad-intro-back" onClick={()=>setAudience(null)}><ArrowRight size={18}/> برگشت به انتخاب</button><article className="mahyaad-service-copy"><h2>{title}</h2>{info.isPending?<p>در حال دریافت اطلاعات…</p>:<ol>{lines.map((line,index)=><li key={index}>{line.replace(/^\d+[.)]\s*/, '')}</li>)}</ol>}</article></>:<section className="mahyaad-audience-picks"><button onClick={()=>setAudience('student')}><GraduationCap/><strong>دانش‌آموز هستم</strong><span>امکانات مهیاد برای برنامه‌ریزی و پیگیری درس‌ها</span></button><button onClick={()=>setAudience('advisor')}><Users/><strong>مشاور هستم</strong><span>ابزارهای مهیاد برای برنامه‌ریزی و همراهی دانش‌آموزان</span></button></section>}</main></div>
}

export function SiteInformationEditor() {
  const info = useInfo()
  const cache = useQueryClient()
  const [draft,setDraft] = useState<Info>()
  const save = useMutation({mutationFn:(value:Info)=>api<Info>('/admin/site-information',{method:'PUT',body:JSON.stringify(value)}),
    onSuccess:value=>{cache.setQueryData(key,value);setDraft(undefined)}})
  if (!info.data) return <p>{info.isError?'دریافت اطلاعات ناموفق بود.':'در حال دریافت…'}</p>
  const value = draft ?? {...defaults,...info.data,student_services:info.data.student_services||studentServices,advisor_services:info.data.advisor_services||advisorServices}
  return <form className="panel site-editor" onSubmit={event=>{event.preventDefault();save.mutate(value)}}>
    <h1>درباره ما و اطلاعات فوتر</h1>
    {(Object.keys(fields) as (keyof Info)[]).map(name=><label key={name}>{fields[name]}
      <textarea rows={name==='about'?9:name==='footer'?3:name.endsWith('_services')?14:1} maxLength={limits[name]} disabled={save.isPending} value={value[name]} onChange={event=>{save.reset();setDraft({...value,[name]:event.target.value})}}/></label>)}
    <button className="btn btn-primary" disabled={!draft || save.isPending}>ذخیره تغییرات</button>
    <span role="status">{save.isSuccess?'تغییرات ذخیره شد.':save.error?.message}</span></form>
}
