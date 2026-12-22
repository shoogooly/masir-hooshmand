import {createElement, Fragment} from 'react'

export function subscriptionTitle(name:string) {
  const boundary = name.lastIndexOf(' (')
  if (boundary < 0 || !name.endsWith(')')) return name
  return createElement(Fragment, null, name.slice(0,boundary)+' ',
    createElement('small', {style:{fontSize:'0.78em',display:'inline-block',whiteSpace:'nowrap',color:'inherit'}}, name.slice(boundary+1)))
}

export function subscriptionPlanName(plan:{name:string;period?:string}) {
  const legacy = plan.name==='اشتراک سالانه'||plan.name==='اشتراک از اکنون تا پایان سال تحصیلی'
  return subscriptionTitle(legacy?'اشتراک از الان تا پایان سال تحصیلی':plan.name)
}
