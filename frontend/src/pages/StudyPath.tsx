import {useQuery} from '@tanstack/react-query'
import {api} from '../api'

type Stats = {assigned:number;done:number;minutes:number;questions:number;correct_pct:number|null;signal:string}
type Topic = {topic:string;due:string|null;dated:boolean;reported:boolean;signal:string}
type Path = {
  start:string;as_of:string;grade:string;major:string;goal:string
  year:{totals:Stats;subjects:Record<string,Stats>;months:Record<string,Stats>;days_until_end_of_khordad:number
    exam_results:{site:number;external:number;subjects:Record<string,{correct_pct:number}>}}
  priorities:{subject:string;focus:string[];exam:string|null;needs_practice:boolean;suggested_minutes:number|null;suggested_questions:number|null}[]
  schedule:Record<string,Record<string,Topic[]>>
  days:{day:string;capacity:{minutes:number|null;samples:number}}[]
  exams:{subject:string;exam_date:string;suggested_sessions:{date:string;minutes:number;questions:number|null}[]}[]
}
const fa=(n:number)=>n.toLocaleString('fa-IR')
const date=(s:string)=>s.replace(/\d/g,d=>fa(Number(d)))
const signals:Record<string,string>={strong:'عملکرد قوی',developing:'در حال پیشرفت',needs_practice:'نیازمند تمرین',unknown:'شواهد ناکافی'}
const months=['فروردین','اردیبهشت','خرداد','تیر','مرداد','شهریور','مهر','آبان','آذر','دی','بهمن','اسفند']
const monthName=(s:string)=>months[Number(s.slice(5,7))-1]+' '+date(s.slice(0,4))
function StatsList({rows,monthly=false}:{rows:Record<string,Stats>;monthly?:boolean}){
 return <div className="path-cards">{Object.entries(rows).map(([name,s])=><article key={name}>
  <strong>{monthly?monthName(name):name}</strong> · {signals[s.signal]}
  <div>{fa(s.done)} بازه انجام‌شده از {fa(s.assigned)} بازه</div>
  <div>{fa(s.minutes)} دقیقه · {fa(s.questions)} سؤال {s.correct_pct!=null&&' · '+fa(s.correct_pct)+'٪ درست'}</div>
 </article>)}</div>
}
export function StudyPath({id}:{id:string}){
 const {data:p,isLoading,error,refetch}=useQuery({queryKey:['study-path',id],queryFn:()=>api<Path>('/ai/students/'+id+'/study-path'),staleTime:60000})
 if(isLoading)return <p>در حال بررسی مسیر سال تحصیلی…</p>
 if(error)return <button className="ai-secondary" onClick={()=>void refetch()}>دریافت دوبارهٔ مسیر سال تحصیلی</button>
 if(!p?.year)return null
 const t=p.year.totals
 return <section className="study-path">
  <h3>مسیر سال تحصیلی</h3>
  <small>{[p.grade,p.major].filter(Boolean).join(' · ')} · از {date(p.start)} تا {date(p.as_of)}</small>
  {p.goal&&<p>هدف دانش‌آموز · {p.goal}</p>}
  <div className="path-cards">{[[t.minutes,'دقیقه مطالعه'],[t.questions,'سؤال گزارش‌شده'],[p.year.days_until_end_of_khordad,'روز تا پایان خرداد']].map(([n,label])=><article key={label}><strong>{fa(Number(n))}</strong> {label}</article>)}</div>
  {p.priorities.length>0&&<details open><summary>اولویت‌های این هفته</summary><div className="path-cards">
   {p.priorities.map(row=><article key={row.subject}><strong>{row.subject}</strong>
    {row.suggested_minutes!=null&&' · حدود '+fa(row.suggested_minutes)+' دقیقه در هفته'}
    {row.suggested_questions!=null&&<div>حدود {fa(row.suggested_questions)} سؤال در هفته</div>}
    {row.exam&&<div>امتحان {date(row.exam)}</div>}
    {row.needs_practice&&<div>نیازمند تمرین بیشتر</div>}
    <div>{row.focus.join('، ')}</div>
   </article>)}
  </div></details>}
  <details><summary>عملکرد درس‌ها و روند ماهانه</summary>
   {!t.assigned&&<p>هنوز برنامهٔ تاریخ‌داری برای امسال ثبت نشده است.</p>}
   <StatsList rows={p.year.subjects}/><StatsList rows={p.year.months} monthly/>
   <p>وضعیت هر درس برآوردی از دقت تمرین‌هاست. برای ارزیابی، حداقل ۱۰ سؤال با نتیجه در دو روز جدا لازم است.</p>
  </details>
  <details><summary>تقویم مسیر و مباحث باقی‌مانده</summary>
   {!Object.keys(p.schedule).length&&<p>هنوز مبحثی در تقویم یا کتاب‌های این دانش‌آموز پیدا نشد.</p>}
   {Object.entries(p.schedule).map(([month,subjects])=><details key={month}><summary>{monthName(month)}</summary>
    {Object.entries(subjects).map(([name,topics])=><article key={name}><strong>{name} · {fa(topics.filter(t=>!t.reported).length)} مبحث بدون گزارش از {fa(topics.length)}</strong>
     {topics.map((t,i)=><div key={i}>{t.topic} · {t.reported?'مطالعه شده':'بدون گزارش مطالعه'} {t.due&&' · '+(t.dated?'مهلت ':'هدف پیشنهادی ')+date(t.due)} {t.signal==='needs_practice'&&' · نیازمند تمرین'}</div>)}
    </article>)}
   </details>)}
  </details>
  <details><summary>توان روزانه و آمادگی امتحان‌ها</summary>
   <div className="path-cards">{p.days.map(d=><article key={d.day}><strong>{d.day}</strong> · {d.capacity.minutes==null?'زمان نامشخص':fa(d.capacity.minutes)+' دقیقه'}<div>{fa(d.capacity.samples)} روز نمونه</div></article>)}</div>
   <p>{fa(p.year.exam_results.site)} آزمون مهیاد · {fa(p.year.exam_results.external)} کارنامهٔ آزمایشی</p>
   {Object.entries(p.year.exam_results.subjects).map(([s,r])=><div key={s}>{s} · {fa(r.correct_pct)}٪ پاسخ درست</div>)}
   {p.exams.map((e,i)=><article key={i}><strong>{e.subject} · {date(e.exam_date)}</strong>
    {e.suggested_sessions.map(s=><div key={s.date}>پیشنهاد {date(s.date)} · {fa(s.minutes)} دقیقه {s.questions!=null&&' · '+fa(s.questions)+' سؤال'}</div>)}
   </article>)}
  </details>
 </section>
}
