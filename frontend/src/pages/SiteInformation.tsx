import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import Brand from '../components/Brand'
import '../styles/public-content.css'

const fields = {about:'متن درباره ما', footer:'توضیحات فوتر', address:'نشانی', phone:'شماره تلفن', email:'ایمیل'}
type Info = Record<keyof typeof fields, string>
const limits = {about:16000, footer:1000, address:500, phone:80, email:200}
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

export function SiteInformationEditor() {
  const info = useInfo()
  const cache = useQueryClient()
  const [draft,setDraft] = useState<Info>()
  const save = useMutation({mutationFn:(value:Info)=>api<Info>('/admin/site-information',{method:'PUT',body:JSON.stringify(value)}),
    onSuccess:value=>{cache.setQueryData(key,value);setDraft(undefined)}})
  if (!info.data) return <p>{info.isError?'دریافت اطلاعات ناموفق بود.':'در حال دریافت…'}</p>
  const value = draft ?? info.data
  return <form className="panel site-editor" onSubmit={event=>{event.preventDefault();save.mutate(value)}}>
    <h1>درباره ما و اطلاعات فوتر</h1>
    {(Object.keys(fields) as (keyof Info)[]).map(name=><label key={name}>{fields[name]}
      <textarea rows={name==='about'?9:name==='footer'?3:1} maxLength={limits[name]} disabled={save.isPending} value={value[name]} onChange={event=>{save.reset();setDraft({...value,[name]:event.target.value})}}/></label>)}
    <button className="btn btn-primary" disabled={!draft || save.isPending}>ذخیره تغییرات</button>
    <span role="status">{save.isSuccess?'تغییرات ذخیره شد.':save.error?.message}</span></form>
}
