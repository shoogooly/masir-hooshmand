import {memo} from 'react'
import type {WeeklyPlan} from '../types'
import type {LibraryBook} from './BooksPage'
import type {PlannerTopic} from './PlannerTopics'
import './planner-insights.css'

const fa=(n:number)=>n.toLocaleString('fa-IR',{maximumFractionDigits:1})
const clock=(minutes:number)=>[Math.floor(minutes/60),minutes%60].map(n=>fa(n).padStart(2,'۰')).join(':')

export function latestPublished(plans:WeeklyPlan[],studentId:string){
  return plans.filter(p=>p.student_id===studentId&&p.status==='published')
    .sort((a,b)=>(Date.parse(b.published_at||'')||0)-(Date.parse(a.published_at||'')||0))[0]
}

const grades=['هفتم','هشتم','نهم','دهم','یازدهم','دوازدهم']
function explicitGrade(text:string){
  const match=text.match(/(?:^|[^آ-ی])(هفتم|هشتم|نهم|دهم|یازدهم|دوازدهم)(?![آ-ی])/)
  if(match)return match[1]
  const number=text.replace(/[۰-۹]/g,d=>String('۰۱۲۳۴۵۶۷۸۹'.indexOf(d))).match(/پایه[‌\s]*(12|11|10|9|8|7)(?!\d)/)
  return number?grades[Number(number[1])-7]:undefined
}
type ReportProps={plan?:WeeklyPlan;topics:PlannerTopic[];books:LibraryBook[];grade?:string}
export function reportRows({plan,topics,books,grade}:ReportProps){
  const byTopic=new Map(topics.map(t=>[t.id,t.grade]))
  const byBook=new Map(books.flatMap(b=>b.topics.map(t=>[t.id,byTopic.get(t.calendar_topic_id||'')||(grades.includes(b.grade||"")?b.grade:explicitGrade(b.title))] as const)))
  const totals=new Map<string,{name:string;minutes:number;actual:number;questions:number;reported:number}>()
  for(const a of plan?.activities??[]){
    const linked=[...new Set((a.calendar_topic_ids||[]).map(id=>byTopic.get(id)).filter(Boolean))]
    const level=byBook.get(a.book_topic_id||'')||explicitGrade(a.subject+' '+a.title)||linked.sort().join(' و ')||grade
    const name=[a.subject,level&&!a.subject.includes(level)?level:''].filter(Boolean).join(' ')
    const row=totals.get(name)??{name,minutes:0,actual:0,questions:0,reported:0}
    row.minutes+=a.planned_minutes||0
    row.questions+=a.book_question_count||0
    row.actual+=a.actual_minutes||0
    row.reported+=a.test_count||0
    totals.set(name,row)
  }
  return [...totals.values()].map(row=>{
    const ratios=[]
    if(row.minutes)ratios.push(Math.min(1,row.actual/row.minutes))
    if(row.questions)ratios.push(Math.min(1,row.reported/row.questions))
    const percent=ratios.length?100*ratios.reduce((sum,n)=>sum+n,0)/ratios.length:0
    return {...row,percent,tone:percent>75?'blue':percent>=50?'green':percent>=25?'yellow':'red'}
  })
}

export const LastPlanReport=memo(function LastPlanReport(props:ReportProps){
  const rows=reportRows(props)
  return <section className="last-plan" aria-label="گزارش هفته گذشته">
    <div><b>گزارش هفته گذشته</b><small>{props.plan?.week_label}</small></div>
    {!rows.length?<p>هنوز برنامهٔ ارسال‌شده‌ای برای گزارش وجود ندارد.</p>:
      <div className="last-plan-scroll"><table>
        <thead><tr><th>نام درس</th><th>مجموع ساعت موجود در برنامه</th><th>مجموع ساعت گزارش شده</th>
          <th>تعداد تست‌های موجود در برنامه</th><th>تعداد تست‌های گزارش شده</th>
          <th title="میانگین درصد انجام زمان و تست تا سقف صد درصد برای هر کدام">درصد</th></tr></thead>
        <tbody>{rows.map(r=><tr key={r.name} className={r.tone}>
          <th scope="row">{r.name}</th><td dir="ltr">{clock(r.minutes)}</td><td dir="ltr">{clock(r.actual)}</td>
          <td>{fa(r.questions)}</td><td>{fa(r.reported)}</td><td>{fa(r.percent)}٪</td>
        </tr>)}</tbody>
      </table></div>}
  </section>
})
