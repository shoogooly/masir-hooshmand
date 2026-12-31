import {useEffect,useRef} from 'react'

// Snapshots retain the immutable draft rows. Only the live date caches need copying.
export function usePlannerUndo<T>(scope:string, snapshot:()=>T, restore:(state:T)=>void, disabled:boolean){
  const root=useRef<HTMLFieldSetElement>(null)
  const history=useRef<T[]>([])
  const group=useRef({key:'',time:0})
  const endGroup=()=>{group.current.key=''}
  const clear=()=>{history.current=[];endGroup()}
  useEffect(clear,[scope])

  // Several setters (e.g. subject + colour) may run in the same React event.
  const recorded=useRef<(()=>T)|null>(null)
  const remember=(key='')=>{
    if(disabled||recorded.current===snapshot)return
    recorded.current=snapshot
    const now=Date.now()
    if(!key||key!==group.current.key||now-group.current.time>800){
      history.current.push(snapshot())
      if(history.current.length>100)history.current.shift()
    }
    group.current={key,time:now}
  }

  useEffect(()=>{
    if(disabled)return
    const keydown=(event:KeyboardEvent)=>{
      if(!(event.ctrlKey||event.metaKey)||event.altKey||event.shiftKey||event.isComposing||
        event.defaultPrevented||(event.code!=='KeyZ'&&event.key.toLowerCase()!=='z'))return
      const planner=root.current
      if(!planner||planner.closest('[hidden]')||planner.querySelector('.is-dragging'))return
      const target=event.target
      if(target instanceof Element&&target!==document.body){
        if(!planner.contains(target)&&!target.closest('.range-palette'))return
        // Preserve the browser's own undo for fields outside the draft.
        if(target.closest('.ai-builder-disclosure,.compact-add-range,dialog:not(.range-palette)'))return
      }
      event.preventDefault()
      endGroup()
      const previous=history.current.pop()
      if(previous!==undefined)restore(previous)
    }
    window.addEventListener('keydown',keydown,true)
    return ()=>window.removeEventListener('keydown',keydown,true)
  },[disabled,restore])
  return {root,remember,clear,endGroup}
}
