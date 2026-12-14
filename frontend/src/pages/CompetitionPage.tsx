import {useEffect, useState, useRef, createElement} from 'react'
import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query'
import {Link} from 'react-router-dom'
import {api} from '../api'
import '../styles/competition.css'
import '../components/study-orbit.js'

type State = {username:string;running:boolean;session_seconds:number;server_time:string}
type Board = {active_usernames?:string[];rows:{username:string;seconds:number;is_me:boolean}[]}
export function competitionTime(seconds:number){
  const n=Math.max(0,Math.floor(seconds))
  return [Math.floor(n/3600),Math.floor(n/60)%60,n%60].map(v=>String(v).padStart(2,'0')).join(':')
}
export default function CompetitionPage(){
  const cache=useQueryClient()
  const [period,setPeriod]=useState('daily')
  const [username,setUsername]=useState('')
  const [edited,setEdited]=useState(false)
  const [tick,setTick]=useState(Date.now())
  const state=useQuery({queryKey:['competition-state'],queryFn:()=>api<State>('/students/competition'),refetchInterval:15000})
  const board=useQuery({queryKey:['competition-board',period],queryFn:()=>api<Board>('/students/competition/leaderboard?period='+period),refetchInterval:15000})
  useEffect(()=>{const timer=window.setInterval(()=>setTick(Date.now()),1000);return()=>window.clearInterval(timer)},[])
  useEffect(()=>{if(!edited&&state.data)setUsername(state.data.username)},[state.data,edited])
  const action=useMutation({
    mutationFn:(kind:'username'|'start'|'pause')=>api<State>('/students/competition/'+kind,{
      method:kind==='username'?'PUT':'POST',...(kind==='username'?{body:JSON.stringify({username})}:{})}),
    onMutate:async()=>{await cache.cancelQueries({queryKey:['competition-state']})},
    onSuccess:data=>{cache.setQueryData(['competition-state'],data);setEdited(false);void cache.invalidateQueries({queryKey:['competition-board']})},
    onError:()=>{void cache.invalidateQueries({queryKey:['competition-state']})}
  })
  const orbit=useRef<HTMLElement & {usernames:string[]}>(null)
  const names=board.data?.active_usernames
  useEffect(()=>{
    if(orbit.current && names) orbit.current.usernames=names
  },[names])
  const seconds=(state.data?.session_seconds||0)+(state.data?.running?Math.max(0,(tick-state.dataUpdatedAt)/1000):0)
  return <section className="competition-page" dir="rtl">
    <h1>رقابتی درس بخون!</h1>
    <form className="competition-card" onSubmit={e=>{e.preventDefault();action.mutate('username')}}>
      <label htmlFor="competition-username">نام کاربری رقابت</label>
      <div className="competition-identity"><input id="competition-username" autoComplete="off" minLength={3} maxLength={32} required value={username}
        onChange={e=>{setEdited(true);setUsername(e.target.value);action.reset()}}/>
        <button className="btn btn-outline" disabled={action.isPending||!state.data}>ثبت نام کاربری</button></div>
      <small>در رتبه‌بندی فقط نام کاربری تو نمایش داده می‌شود. از نام و نام خانوادگی خود استفاده نکن.</small>
    </form>
    <div className="competition-card competition-timer">
      <button type="button" className={'competition-toggle '+(state.data?.running?'is-running':'')} disabled={action.isPending||!state.data?.username||state.isError}
        onClick={()=>action.mutate(state.data?.running?'pause':'start')}>{state.data?.running?'مکث':'شروع'}</button>
      <small>وقتی مطالعه‌ت تمام شد مکث رو بزن</small>
      <output aria-label="زمان مطالعه" dir="ltr">{competitionTime(seconds)}</output>
      <small>{state.data?.running?'در حال مطالعه':'آمادهٔ شروع مطالعه'}</small>
    </div>
    {(state.error||action.error)&&<p role="alert">{(action.error||state.error)?.message}</p>}
    {createElement('study-orbit',{ref:orbit,role:'img','aria-label':names
      ? names.length.toLocaleString('fa-IR')+' نفر در حال مطالعه'
      : 'دانش‌آموزان در حال مطالعه'})}
    <section className="competition-card"><h2>رتبه‌بندی مطالعه</h2>
      <div className="competition-periods" role="group" aria-label="بازه رتبه‌بندی">{[['daily','روزانه'],['weekly','هفتگی'],['monthly','ماهانه']].map(([value,label])=><button type="button" key={value} aria-pressed={period===value} onClick={()=>setPeriod(value)}>{label}</button>)}</div>
      <Link className="competition-history-link" to="/app/student/competition/history">تاریخچه</Link><p className="competition-reset">شروع روز ساعت ۳ صبح، هفته جمعه ساعت ۳ و ماه شمسی روز اول ساعت ۳ صبح، به وقت تهران</p>
      {board.isPending?<p role="status">در حال دریافت رتبه‌بندی…</p>:board.isError?<p role="alert">دریافت رتبه‌بندی ناموفق بود. <button onClick={()=>void board.refetch()}>تلاش دوباره</button></p>:<ol className="competition-board">{board.data.rows.map(row=><li key={row.username} className={row.is_me?'is-me':''}><b dir="auto">{row.username}{row.is_me?' (شما)':''}</b><span dir="ltr">{competitionTime(row.seconds)}</span></li>)}</ol>}
      {board.data?.rows.length===0&&<p>با ثبت نام کاربری، اولین نفر رقابت باش!</p>}
    </section>
  </section>
}

type HistoryRow = {username:string;seconds:number;is_me:boolean;label?:string}
type History = {academic_year:string;records:HistoryRow[];periods:{label:string;rows:HistoryRow[]}[]}
const medals = ['🥇','🥈','🥉','🏅','🏅']
function HistoryRanking({rows}:{rows:HistoryRow[]}) {
  if (!rows.length) return <p>هنوز رکوردی برای این بازه ثبت نشده است.</p>
  return <ol className="competition-board competition-medals">{rows.map((row,index)=><li key={row.username+'-'+index} className={row.is_me?'is-me':''}>
    <b dir="auto"><span aria-hidden="true">{medals[index]}</span> {row.username}{row.is_me?' (شما)':''}</b>
    <time dir="ltr">{competitionTime(row.seconds)}</time>
    {row.label&&<small className="competition-record-date">{row.label}</small>}
  </li>)}</ol>
}
export function CompetitionHistoryPage() {
  const [period,setPeriod]=useState('weekly')
  const history=useQuery({queryKey:['competition-history',period],queryFn:()=>api<History>('/students/competition/history?period='+period)})
  return <section className="competition-page" dir="rtl">
    <Link className="competition-history-link" to="/app/student/competition">بازگشت به رقابت</Link>
    <h1>تاریخچهٔ رقابت</h1>
    <div className="competition-periods" role="group" aria-label="بازه تاریخچه">{[['weekly','هفتگی'],['monthly','ماهانه']].map(([value,label])=><button type="button" key={value} aria-pressed={period===value} onClick={()=>setPeriod(value)}>{label}</button>)}</div>
    {history.isPending?<p role="status">در حال دریافت تاریخچه…</p>:history.isError?<p role="alert">دریافت تاریخچه ناموفق بود. <button onClick={()=>void history.refetch()}>تلاش دوباره</button></p>:<>
      <section className="competition-card"><h2>بالاترین رکوردهای {period==='weekly'?'هفتگی':'ماهانه'} سال تحصیلی <bdi>{history.data.academic_year}</bdi></h2>
        <HistoryRanking rows={history.data.records}/></section>
      {history.data.periods.map(entry=><section className="competition-card" key={entry.label}><h2>{entry.label}</h2><HistoryRanking rows={entry.rows}/></section>)}
    </>}
  </section>
}