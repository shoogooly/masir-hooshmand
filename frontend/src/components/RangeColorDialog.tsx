import {useEffect, useRef} from 'react'
import {createPortal} from 'react-dom'
import {Check, Palette, Pipette, RotateCcw, X} from 'lucide-react'
import {detectSubjects, detectSubjectColor, isDarkSubjectColor, lightSubjectBlockStyle, subjectBlockStyle, withSubjectColorMode} from '../utils/subjectColors'
import '../styles/range-color.css'

const tones = [
  ['سرخ','مرجانی','نارنجی','طلایی','سبز','فیروزه‌ای','آبی','بنفش'],
  ['#fb7185','#fb9278','#fdb45b','#eac342','#70cc91','#4dc8c0','#78aff6','#b095f3'],
  ['#df3856','#e56342','#e88821','#cb9b0a','#209e60','#07998f','#3674db','#8454dd'],
  ['#9f2340','#aa4024','#aa580f','#926909','#12633f','#106460','#214d99','#543499']
]

type Props = {
  item:{id:string;title:string;subject?:string;color?:string}
  day:string
  onChange:(id:string,key:'subject'|'color',value:string)=>void
  onClose:()=>void
}

export default function RangeColorDialog({item,day,onChange,onClose}:Props){
  const dialog=useRef<HTMLDialogElement>(null)
  useEffect(()=>{
    const el=dialog.current!
    if(el.showModal) el.showModal()
    else el.open=true
    return ()=>el.close?.()
  },[])
  const choices=detectSubjects(item.title)
  const lesson=detectSubjectColor(item.title,item.subject)
  const dark=isDarkSubjectColor(item.color)
  const color=subjectBlockStyle(item.title,item.subject,item.color).background.toLowerCase()
  const apply=(hex:string,solid=dark)=>onChange(item.id,'color',withSubjectColorMode(hex,solid))
  const reset=()=>{
    if(choices.length>1) onChange(item.id,'subject','')
    onChange(item.id,'color','')
  }
  return createPortal(<dialog className="range-palette" dir="rtl" aria-label="رنگ بازه" ref={dialog}
    onCancel={e=>{e.preventDefault();onClose()}} onClick={e=>{if(e.target===e.currentTarget)onClose()}}>
    <div>
      <header><Palette size={21}/><strong>رنگ بازه</strong><button type="button" aria-label="بستن پنجره رنگ" onClick={onClose}><X size={18}/></button></header>
      <section>
        <div className="rp-preview" style={lightSubjectBlockStyle(item.title,item.subject,item.color)}>
          <span>{day} · {lesson.label}</span><b>{item.title || 'پیش‌نمایش بازه'}</b>
        </div>
        {choices.length>1&&<div className="rp-lessons" role="group" aria-label="انتخاب رنگ درس">
          {choices.map(c=><button type="button" key={c.id} aria-pressed={lesson.id===c.id&&color===c.color}
            onClick={()=>{onChange(item.id,'subject',c.label);onChange(item.id,'color',dark?withSubjectColorMode(c.color,true):'')}}>
            <i style={{background:c.color}}/>{c.label}</button>)}
        </div>}
        <div className="rp-modes" role="group" aria-label="نمایش رنگ">
          <button type="button" aria-pressed={!dark} onClick={()=>apply(color,false)}>ملایم</button>
          <button type="button" aria-pressed={dark} onClick={()=>apply(color,true)}>پررنگ</button>
        </div>
        <div className="rp-swatches" role="group" aria-label="طیف رنگ">
          {tones.slice(1).map((row,r)=>row.map((hex,i)=><button type="button" key={hex}
            aria-label={tones[0][i]+' '+['روشن','متوسط','تیره'][r]} aria-pressed={color===hex}
            style={{background:hex}} onClick={()=>apply(hex)}>{color===hex&&<Check size={17}/>}</button>))}
        </div>
        <label className="rp-custom"><Pipette size={17}/>رنگ دلخواه
          <bdi>{color.toUpperCase()}</bdi><i style={{background:color}}/>
          <input type="color" aria-label="رنگ دلخواه بازه" value={color} onChange={e=>apply(e.target.value)}/>
        </label>
        <footer><button type="button" onClick={reset}><RotateCcw size={15}/>رنگ خودکار درس</button>
          <button type="button" onClick={onClose}>انجام شد</button></footer>
      </section>
    </div>
  </dialog>,document.body)
}
