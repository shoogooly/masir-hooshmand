import { useEffect, useRef, type ReactNode } from 'react'

export default function PlannerDialog({title,children,onClose}:{title:string;children:ReactNode;onClose:()=>void}){
  const ref=useRef<HTMLDialogElement>(null)
  useEffect(()=>{
    const dialog=ref.current
    queueMicrotask(()=>{if(dialog?.isConnected&&!dialog.open)dialog.showModal()})
    return ()=>dialog?.close()
  },[])
  return <dialog ref={ref} className="planner-phone-dialog" aria-label={title} onCancel={event=>{event.preventDefault();onClose()}}>
    <header><strong>{title}</strong><img alt="" src="/mobile/study-cloud.webp"/></header>
    <div className="planner-dialog-fields">{children}</div>
    <button className="planner-dismiss" type="button" onClick={onClose}>بستن</button>
  </dialog>
}
