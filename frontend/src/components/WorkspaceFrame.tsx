import {Layers, Moon, PanelRight, Sun} from 'lucide-react'
import '../styles/advisor-night.css'
import {createContext,useContext,useState, type ReactNode, type MouseEvent} from 'react'

function usePreference(key:string,initial:boolean){
  const [value,setValue]=useState(()=>{
    try{return (localStorage.getItem(key)??String(initial))==='true'}
    catch{return initial}
  })
  function toggle(){
    setValue(!value)
    try{localStorage.setItem(key,String(!value))}catch{/* Private browsing */}
  }
  return [value,toggle] as const
}

function pulse(event:MouseEvent){
  if(!(event.target instanceof Element)||event.target.closest('[contenteditable],input,textarea,select,[data-gesture]:not(button)'))return
  const el=event.target.closest<HTMLElement>('button,a.btn,.app-sidebar nav a,[role="tab"]')
  if(!el?.animate||el.matches(':disabled,.timeline-block,.advisor-light-switch')||window.matchMedia?.('(prefers-reduced-motion: reduce)').matches)return
  const amount=el.matches('.student-cards>button,.advisor-plan-toggle,.advisor-plan-choice') ? .035 : .08
  el.animate([
    {scale:'1'},
    {scale:String(1-amount),offset:.32},
    {scale:String(1+amount*.4),offset:.68},
    {scale:'1'},
  ],{duration:440,easing:'ease-in-out'})
}

function useAppearance(theme:string|undefined){
  const prefix=`mahyaad.${theme}.`
  const enabled=Boolean(theme)
  const [glass,toggleGlass]=usePreference(prefix+'glass',true)
  const [compact,toggleCompact]=usePreference(prefix+'compact',false)
  const [dark,toggleDark]=usePreference(prefix+'dark',false)
  return {glass:enabled&&glass,dark:enabled&&glass&&dark,toggleDark,compact:enabled&&compact,toggleGlass,toggleCompact}
}

const Appearance=createContext<ReturnType<typeof useAppearance>|null>(null)

// Keep the page tree stable when the sidebar changes.
export function WorkspaceFrame({mobile,campus,theme,children}:{mobile:boolean;campus:string;theme?:string;children:ReactNode}){
  const appearance=useAppearance(mobile?undefined:theme)
  return <Appearance.Provider value={appearance}>
    <div data-themed={mobile?undefined:theme} data-glass={appearance.glass||undefined} data-dark={appearance.dark||undefined} data-compact={appearance.compact||undefined}
      onClickCapture={appearance.glass?pulse:undefined} data-campus={campus}
      className={mobile?'workspace mobile-workspace':'workspace'}>{children}</div>
  </Appearance.Provider>
}

export function WorkspaceCollapse(){
  const appearance=useContext(Appearance)!
  return <button type="button" className="advisor-collapse" aria-expanded={!appearance.compact}
      aria-label={appearance.compact?'باز کردن منو':'جمع کردن منو'} title={appearance.compact?'باز کردن منو':'جمع کردن منو'}
      onClick={appearance.toggleCompact}><PanelRight size={18}/></button>
}

export function WorkspaceTheme(){
  const appearance=useContext(Appearance)!
  return <>
    {appearance.glass&&<button type="button" className="advisor-light-switch" role="switch"
      aria-label="حالت تیره" aria-checked={appearance.dark} onClick={appearance.toggleDark}
      title={appearance.dark?'انتخاب حالت روشن':'انتخاب حالت تیره'}>
      <Sun size={18}/><Moon size={18}/>
    </button>}
    <button type="button" className="advisor-theme" title={appearance.glass?'ظاهر قبلی':'ظاهر شیشه‌ای'}
      onClick={appearance.toggleGlass}><Layers size={18}/>{appearance.glass?'ظاهر قبلی':'ظاهر شیشه‌ای'}</button>
  </>
}
