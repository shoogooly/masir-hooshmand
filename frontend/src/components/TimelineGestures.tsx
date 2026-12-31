import {useEffect,useRef,useState,type PointerEvent,type ReactNode} from 'react'
import {createPortal} from 'react-dom'
import '../styles/timeline-gestures.css'

type Mode='copy'|'move'|'start'|'end'
type Placement={start:number;end:number}
type Change=Placement & {id:string;dayId:string;copy:boolean}
type Preview=Placement & {track:HTMLElement;label:string;background:string;ink:string}
type Props={children:ReactNode;renderLines:(title:string)=>ReactNode;disabled:boolean;lower:number;upper:number;onDrop:(change:Change)=>void}

const clamp=(n:number,min:number,max:number)=>Math.max(min,Math.min(n,max))
const snap=(n:number)=>Math.round(n/5)*5
const clock=(m:number)=>[Math.floor(m/60),m%60].map(n=>n.toString().padStart(2,'0')).join(':').replace(/\d/g,n=>'۰۱۲۳۴۵۶۷۸۹'[+n])

// Keep the clock linear for gestures. Only the displayed duration is softened,
// with identical widths for identical durations anywhere in the week.
export function displaySpan(start:number,end:number,lower:number,upper:number){
  const length=end-start,total=upper-lower
  const visual=Math.min(total,length+Math.max(0,60-length)*0.55-Math.max(0,length-180)*0.22)
  const offset=clamp(start-lower,0,total-visual)
  return {right:offset/total*100+'%',width:visual/total*100+'%'}
}

export function dragPlacement(mode:Mode,start:number,end:number,delta:number,lower:number,upper:number):Placement{
  if(mode==='start')return {start:clamp(snap(start+delta),lower,end-5),end}
  if(mode==='end')return {start,end:clamp(snap(end+delta),start+5,upper)}
  const next=clamp(snap(start+delta),lower,upper-(end-start))
  return {start:next,end:next+(end-start)}
}

export default function TimelineGestures({children,renderLines,disabled,lower,upper,onDrop}:Props){
  const [preview,setPreview]=useState<Preview|null>(null)
  const cancel=useRef<(()=>void)|null>(null)
  const suppressClick=useRef(false)
  useEffect(()=>()=>cancel.current?.(),[disabled,lower,upper])
  const begin=(event:PointerEvent<HTMLDivElement>)=>{
    suppressClick.current=false
    if(disabled||event.button!==0||event.isPrimary===false||cancel.current)return
    const handle=(event.target as Element).closest<HTMLElement>('[data-gesture]')
    const block=handle?.closest<HTMLElement>('[data-range-id]')
    const source=block?.closest<HTMLElement>('.timeline-track')
    if(!handle||!block||!source)return
    const mode=handle.dataset.gesture as Mode
    const resize=mode==='start'||mode==='end'
    const start=Number(block.dataset.start),end=Number(block.dataset.end)
    if(!(start>=lower&&end>start&&end<=upper)||resize&&end-start<5)return
    const list=event.currentTarget
    const {pointerId,clientX:x,clientY:y}=event
    const origin=source.getBoundingClientRect()
    if(!origin.width)return
    const anchor=(origin.right-x)/origin.width
    const body=block.querySelector('b')!
    const paint={label:block.dataset.label||'',background:body.style.background,ink:body.style.color}
    let dragging=false,frame=0,latest:Change|null=null
    let px=x,py=y
    const update=()=>{
      const target=resize?source:Array.from(list.querySelectorAll<HTMLElement>('.timeline-track')).find(track=>{
        const rect=track.closest('.timeline-editor-day')!.getBoundingClientRect()
        return py>=rect.top&&py<=rect.bottom
      })
      const dayId=target?.closest<HTMLElement>('[data-day-id]')?.dataset.dayId
      if(!target||!dayId){latest=null;setPreview(null);return}
      const rect=target.getBoundingClientRect()
      const delta=((rect.right-px)/rect.width-anchor)*(upper-lower)
      const placement=dragPlacement(mode,start,end,delta,lower,upper)
      if(latest?.dayId===dayId&&latest.start===placement.start&&latest.end===placement.end)return
      latest={...placement,id:block.dataset.rangeId!,dayId,copy:mode==='copy'}
      setPreview({...paint,...placement,track:target})
    }
    const scroll=()=>{
      frame=0
      const speed=py<55?-14:py>window.innerHeight-55?14:0
      if(!speed||resize)return
      const before=window.scrollY
      window.scrollBy({top:speed,behavior:'instant'})
      if(window.scrollY!==before){update();frame=requestAnimationFrame(scroll)}
    }
    const move=(e:globalThis.PointerEvent)=>{
      if(e.pointerId!==pointerId)return
      px=e.clientX;py=e.clientY
      if(!dragging){
        if((resize?Math.abs(px-x):Math.hypot(px-x,py-y))<4)return
        dragging=true
        suppressClick.current=true
        handle.setPointerCapture?.(pointerId)
        if(mode==='move')block.classList.add('is-moving')
        list.classList.add('is-dragging')
      }
      update()
      if(!frame)frame=requestAnimationFrame(scroll)
    }
    const stop=()=>{
      cancelAnimationFrame(frame)
      window.removeEventListener('pointermove',move)
      window.removeEventListener('pointerup',up)
      window.removeEventListener('pointercancel',stop)
      window.removeEventListener('keydown',key)
      window.removeEventListener('blur',stop)
      list.classList.remove('is-dragging')
      block.classList.remove('is-moving')
      if(handle.hasPointerCapture?.(pointerId))handle.releasePointerCapture(pointerId)
      cancel.current=null
      setPreview(null)
    }
    const key=(e:KeyboardEvent)=>{if(e.key==='Escape')stop()}
    const up=(e:globalThis.PointerEvent)=>{
      if(e.pointerId!==pointerId)return
      if(dragging){px=e.clientX;py=e.clientY;update()}
      stop()
      if(latest)onDrop(latest)
    }
    cancel.current=stop
    window.addEventListener('pointermove',move)
    window.addEventListener('pointerup',up)
    window.addEventListener('pointercancel',stop)
    window.addEventListener('keydown',key)
    window.addEventListener('blur',stop)
  }
  return <div className="timeline-editor-list" onPointerDown={begin} onClickCapture={e=>{
    if(suppressClick.current&&e.detail!==0){e.preventDefault();e.stopPropagation();suppressClick.current=false}
  }}>
    {children}
    {preview&&createPortal(<div aria-hidden className="timeline-block range-ghost"
      style={displaySpan(preview.start,preview.end,lower,upper)}>
      <small dir="rtl">
        <bdi dir="ltr">{clock(preview.start)}</bdi> تا <bdi dir="ltr">{clock(preview.end)}</bdi>
      </small>
      <b className="timeline-description-lines" style={{background:preview.background,color:preview.ink}}>
        {renderLines(preview.label)}
      </b>
    </div>,preview.track)}
  </div>
}
