import { useState } from 'react'
import '../styles/school-schedule.css'
export type SchoolDayDetails = {start:string;end:string;classes:{title:string;start:string;end:string}[]}
export function schoolDetails(extras:Record<string,string>,day:string):SchoolDayDetails {
  try { const data=JSON.parse(extras[day+':details']||'null'); if(data)return data } catch {}
  return {start:'08:00',end:'14:00',classes:[{title:'',start:'',end:''}]}
}
export default function SchoolEditor({schedule,extras,onSchedule,onExtras}:{schedule:Record<string,string[]>;extras:Record<string,string>;onSchedule:(v:Record<string,string[]>)=>void;onExtras:(v:Record<string,string>)=>void}) {
  const days=['شنبه','یکشنبه','دوشنبه','سه‌شنبه','چهارشنبه','پنجشنبه','جمعه']
  const [count,setCount]=useState(Math.max(4,...Object.values(schedule).map(v=>v.length)))
  const resize=(n:number)=>{setCount(n);onSchedule(Object.fromEntries(days.map(day=>[day,Array.from({length:n},(_,i)=>schedule[day]?.[i]||'')])) )}
  return <div className="school-settings full"><div><button type="button" disabled={count===10} onClick={()=>resize(count+1)}>افزودن زنگ</button><button type="button" disabled={count===1} onClick={()=>{if(days.some(d=>schedule[d]?.[count-1]?.trim())&&!window.confirm('زنگ آخر و اطلاعات آن حذف شود؟'))return;resize(count-1)}}>کاهش زنگ</button></div>{days.map(day=>{
    const details=schoolDetails(extras,day)
    const update=(value:SchoolDayDetails)=>onExtras({...extras,[day+':details']:JSON.stringify(value)})
    return <section key={day}><h3>{day}</h3>
      <label>شروع مدرسه<input type="time" required value={details.start} onChange={e=>update({...details,start:e.target.value})}/></label>
      <label>پایان مدرسه<input type="time" required min={details.start} value={details.end} onChange={e=>update({...details,end:e.target.value})}/></label>
      {Array.from({length:count},(_,i)=><label key={i}>زنگ {i+1}<input maxLength={120} value={schedule[day]?.[i]||''} onChange={e=>onSchedule({...schedule,[day]:Array.from({length:count},(_,j)=>j===i?e.target.value:schedule[day]?.[j]||'')})}/></label>)}
      <h4>کلاس تقویتی</h4>{details.classes.map((c,i)=><div key={i}><label>عنوان کلاس<input maxLength={120} value={c.title} onChange={e=>update({...details,classes:details.classes.map((x,j)=>j===i?{...x,title:e.target.value}:x)})}/></label>{(['start','end'] as const).map(field=><label key={field}>{field==='start'?'شروع کلاس':'پایان کلاس'}<input type="time" required={Boolean(c.title||c.start||c.end)} min={field==='end'?c.start:undefined} value={c[field]} onChange={e=>update({...details,classes:details.classes.map((x,j)=>j===i?{...x,[field]:e.target.value}:x)})}/></label>)}<button type="button" disabled={details.classes.length===1} onClick={()=>update({...details,classes:details.classes.filter((_,j)=>j!==i)})}>حذف کلاس</button></div>)}
      <button type="button" disabled={details.classes.length>=10} onClick={()=>update({...details,classes:[...details.classes,{title:'',start:'',end:''}]})}>افزودن کلاس تقویتی</button>
      <label>توضیحات<textarea maxLength={1000} value={extras[day]||''} onChange={e=>onExtras({...extras,[day]:e.target.value})}/></label>
    </section>
  })}</div>
}

export function validSchool(extras:Record<string,string>){return ['شنبه','یکشنبه','دوشنبه','سه‌شنبه','چهارشنبه','پنجشنبه','جمعه'].every(day=>{const d=schoolDetails(extras,day);return d.start<d.end&&d.classes.every(c=>!(c.title||c.start||c.end)||(Boolean(c.title.trim()&&c.start&&c.end)&&c.start<c.end))})}
