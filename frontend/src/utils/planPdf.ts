import {loadPdfEngine} from './pdfLoader'
import type {jsPDF} from 'jspdf'
import {detectSubjectColor,isDarkSubjectColor,lightSubjectBlockStyle,readableTextColor} from './subjectColors'
import {sharedTimeline} from './softTimeline'
import type { WeeklyPlan } from '../types'
import '../styles/plan-pdf-reference.css'

// Always one A4 landscape page; fit the complete measured sheet in both dimensions.
export function singlePageSize(_width:number,_height:number){
 return {width:841.89,height:595.28,margin:18}
}
function node(tag:string,className:string,text?:string){const el=document.createElement(tag);el.className=className;if(text!==undefined)el.textContent=text.replace(/[0-9٠-٩]/g,d=>'۰۱۲۳۴۵۶۷۸۹'[d>='٠'?d.charCodeAt(0)-1632:Number(d)]);return el}
const minutes=(time:string)=>{const [h,m]=time.split(':').map(Number);return h*60+m}
const clock=(value:number)=>`${String(Math.floor(value/60)).padStart(2,'0')}:${String(value%60).padStart(2,'0')}`
const faClock=(value:number)=>clock(value).replace(/\d/g,d=>'۰۱۲۳۴۵۶۷۸۹'[Number(d)])
const faNumber=(value:number)=>value.toLocaleString('fa-IR')
const jalaliMonths=['فروردین','اردیبهشت','خرداد','تیر','مرداد','شهریور','مهر','آبان','آذر','دی','بهمن','اسفند']
export function shortJalaliDate(value?:string){
 if(!value)return ''
 const normalized=value.replace(/[۰-۹]/g,d=>String('۰۱۲۳۴۵۶۷۸۹'.indexOf(d))).replace(/[٠-٩]/g,d=>String('٠١٢٣٤٥٦٧٨٩'.indexOf(d)))
 const match=normalized.match(/^(?:\d{4}[/-])?(\d{1,2})[/-](\d{1,2})$/)
 if(match){const month=Number(match[1]),day=Number(match[2]);if(month>=1&&month<=12&&day>=1&&day<=31)return `${faNumber(day)} ${jalaliMonths[month-1]}`}
 return value
}
export function restDuration(totalMinutes:number){
 const hours=Math.floor(totalMinutes/60),remaining=totalMinutes%60
 return [hours?`${faNumber(hours)} ساعت`:'',remaining?`${faNumber(remaining)} دقیقه`:''].filter(Boolean).join(' و ')||'۰ دقیقه'
}
export function timelineSegments(plan:WeeklyPlan,day:string){
 const items=plan.activities.filter(item=>item.day===day).sort((a,b)=>minutes(a.start_time)-minutes(b.start_time))
 if(plan.plan_mode==='volume')return items.map(item=>({start:minutes(item.start_time),end:minutes(item.end_time),title:item.title,rest:false,subject:item.subject,color:item.color}))
 // Keep shared time bounds and include older activities outside the configured bounds.
 const start=Math.min(minutes(plan.day_start_time||'08:00'),...plan.activities.map(item=>minutes(item.start_time)))
 const end=Math.max(minutes(plan.day_end_time||'24:00'),...plan.activities.map(item=>minutes(item.end_time)))
 const segments:{start:number;end:number;title:string;rest:boolean;subject?:string;color?:string}[]=[]
 let cursor=start
 for(const item of items){
  const from=minutes(item.start_time),to=minutes(item.end_time)
  if(from>cursor)segments.push({start:cursor,end:from,title:'',rest:true})
  if(to>from)segments.push({start:from,end:to,title:item.title,rest:false,subject:item.subject,color:item.color})
  cursor=Math.max(cursor,to)
 }
 if(cursor<end)segments.push({start:cursor,end,title:'',rest:true})
 return segments
}
const restIcons={
 apple:'<path d="M12 7C6 3 2 8 4 15s5 7 8 5c3 2 6 2 8-5S18 3 12 7Zm0 0c0-3-1-4-3-5m3 4c1-3 3-4 6-4-1 3-3 4-6 4Z"/>',
 tea:'<path d="M3 9h14v5a6 6 0 0 1-6 6H9a6 6 0 0 1-6-6Zm14 1h2a3 3 0 0 1 0 6h-2M6 6V3m4 3V2m4 4V3M2 21h18"/>',
 music:'<path d="M8 17V6l12-3v12M8 10l12-3"/><ellipse cx="5" cy="18" rx="3" ry="2.5"/><ellipse cx="17" cy="16" rx="3" ry="2.5"/>',
 dumbbell:'<g transform="rotate(-35 12 12)"><rect x="4" y="6" width="4" height="12" rx="1"/><rect x="16" y="6" width="4" height="12" rx="1"/><path d="M8 12h8M2 9v6m20-6v6"/></g>',
 meal:'<path d="M5 28Q0 30 3 34Q8 43 24 43Q40 43 45 34Q48 30 36 27M3 33Q24 40 45 33" stroke-width="2.4"/><path d="M5 30Q3 25 7 23Q6 19 11 18Q11 14 16 15Q19 11 23 14Q27 12 30 16M5 30Q10 32 16 31" stroke-width="2.4"/><path d="M10 26L12 25M15 20L17 21M20 17L22 18M15 28L16 26M20 23L21 22" stroke-width="2.1"/><path d="M31 19L37 12Q36 6 40 6Q43 6 43 9Q48 10 46 14Q45 16 41 15L35 22Z" stroke-width="2.3"/><path d="M20 30C16 25 22 19 27 18L32 16Q38 16 38 22L35 29C32 35 23 35 20 30Z" fill="#3e6584" stroke="none"/><path d="M23 26Q24 23 28 22" stroke-width="2.2" stroke="#fff"/>',
 bed:'<path d="M3 18V6m0 10h18v2M6 16v-5a2 2 0 0 1 2-2h1a2 2 0 0 1 2 2v5m0-5h7a3 3 0 0 1 3 3v2"/>'
}
function restIcon(day:string,start:number,end:number){
 const duration=end-start
 const options:(keyof typeof restIcons)[]=duration<30?['apple','tea','music']:duration<=60?['dumbbell','meal']:['meal','bed']
 const seed=[...day].reduce((sum,char)=>(sum*31+char.charCodeAt(0))>>>0,start*17+end)
 const kind=options[seed%options.length]
 const icon=document.createElementNS('http://www.w3.org/2000/svg','svg')
 icon.setAttribute('viewBox',kind==='meal'?'0 0 48 48':'0 0 24 24');icon.setAttribute('aria-hidden','true')
 icon.setAttribute('data-rest-icon',kind)
 icon.innerHTML=restIcons[kind]
 return icon
}

const heroIconPaths={
 week:'<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4m10-4v4M3 10h18m-13 4h2m4 0h2m-8 4h2"/>',
 quote:'<path d="M3 12c0-4 2-7 7-8v3c-2 .8-3 2-3 4h4v9H3v-8Zm11 0c0-4 2-7 7-8v3c-2 .8-3 2-3 4h4v9h-8v-8Z"/>',
 mission:'<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5"/><path d="m12 12 8-9m-2 0h2v2"/>',
 advisor:'<circle cx="9" cy="8" r="3"/><circle cx="17" cy="9" r="2.5"/><path d="M2 20v-2a6 6 0 0 1 12 0v2H2Zm13 0v-2a5 5 0 0 0-1-3 5 5 0 0 1 8 4v1h-7Z"/>',
 student:'<circle cx="12" cy="7" r="4"/><path d="M4 21v-2a8 8 0 0 1 16 0v2H4Z"/>'
} as const
type HeroIcon=keyof typeof heroIconPaths
function heroIcon(kind:HeroIcon){
 const icon=node('span','print-hero-icon')
 icon.setAttribute('aria-hidden','true')
 const svg=document.createElementNS('http://www.w3.org/2000/svg','svg')
 svg.setAttribute('viewBox','0 0 24 24')
 svg.innerHTML=heroIconPaths[kind]
 icon.append(svg)
 return icon
}
export function planSeason(date?:string){
 const normalized=(date||'').replace(/[۰-۹]/g,d=>String('۰۱۲۳۴۵۶۷۸۹'.indexOf(d))).replace(/[٠-٩]/g,d=>String('٠١٢٣٤٥٦٧٨٩'.indexOf(d)))
 const month=Number(normalized.match(/^(?:\d{4}[/-])?(\d{1,2})[/-]\d{1,2}$/)?.[1])
 if(month>=1&&month<=3)return 'spring'
 if(month>=4&&month<=6)return 'summer'
 if(month>=10&&month<=12)return 'winter'
 return 'autumn'
}
function shadeHex(color:string,amount:number){
 const channels=color.slice(1).match(/.{2}/g)!
 return '#'+channels.map(channel=>Math.round(parseInt(channel,16)*amount).toString(16).padStart(2,'0')).join('')
}

const DAYS_PER_PAGE=7

function subjectSummary(plan:WeeklyPlan){
 const totals=new Map<string,{duration:number;tests:number}>()
 for(const activity of plan.activities){
  const title=activity.title||''
  const subject=activity.subject?.trim()||detectSubjectColor(title).label
  const name=subject==='عمومی'&&title.startsWith('مدرسه')?'مدرسه':subject
  const total=totals.get(name)??{duration:0,tests:0}
  const duration=activity.planned_minutes||minutes(activity.end_time)-minutes(activity.start_time)
  if(duration>0)total.duration+=duration
  // Only count planned allocations. Reported tests belong to a different report.
  total.tests+=activity.book_question_count||0
  totals.set(name,total)
 }
 const table=document.createElement('table')
 table.className='print-subject-summary'
 table.setAttribute('aria-label','جمع برنامه به تفکیک درس')
 const body=document.createElement('tbody')
 const rows=['نام درس','تعداد ساعت','تعداد تست'].map(label=>{
  const row=body.insertRow()
  const heading=node('th','',label)
  heading.setAttribute('scope','row')
  row.append(heading)
  return row
 })
 for(const [name,total] of totals){
  const heading=node('th','',name)
  heading.setAttribute('scope','col')
  rows[0].append(heading)
  const time=node('td','',faClock(total.duration))
  time.dir='ltr'
  rows[1].append(time)
  rows[2].append(node('td','',String(total.tests)))
 }
 table.append(body)
 return table
}

export function createPrintSheet(source:HTMLElement,plan:WeeklyPlan,colored=false,pageDays=plan.days.slice(0,DAYS_PER_PAGE)){
 const sheet=node('section','planner-pdf-sheet print-theme-'+(colored?'color':'mono'));sheet.dir='rtl'
 const season=planSeason(pageDays.find(day=>day.date)?.date)
 sheet.classList.add('print-season-'+season)
 const decor=node('div','print-season-decor')
 decor.setAttribute('aria-hidden','true')
 const autumn=season==='autumn'
 const assets=autumn
  ? ['autumn-natural-cluster.png','autumn-branch.png','autumn-maple.png']
  : [1,2,3].map(index=>`${season}-natural-v2-${index}.png`)
 for(const edge of ['top','bottom'] as const){
  const strip=node('div',`print-season-strip print-season-strip-${edge}`)
  for(let index=0;index<13;index++){
   const variant=(index+(edge==='bottom'?1:0))%assets.length
   const size=(autumn?[105,79,60,92,73]:[80,66,88,72,76])[index%5]
   const img=document.createElement('img')
   img.alt=''
   img.className='print-season-ornament'
   img.src='/brand/'+assets[variant]
   img.style.left=(index*8-2)+'%'
   img.style.width=size*(autumn&&variant===2?1:1.65)+'px'
   img.style.height=size*(autumn?[.83,1.1,.9][variant]:.825)+'px'
   img.style.transform=`rotate(${(edge==='bottom'?180:0)+[-18,24,-7,12][index%4]}deg)`
   strip.append(img)
  }
  decor.append(strip)
 }
 sheet.append(decor)
 const reference=source.querySelector<HTMLElement>('.pdf-reference-header')
 const studentName=reference?.dataset.studentName?.trim()||plan.title
 const advisorName=reference?.dataset.advisorName?.trim()||'—'
 const header=node('header','print-hero print-season-'+season)
 const identity=node('div','print-hero-identity')
 const number=node('div','print-hero-number')
 if(plan.status==='published'&&plan.publication_number){number.textContent=faNumber(plan.publication_number);number.setAttribute('aria-label',`برنامه شماره ${plan.publication_number}`)}
 else {number.classList.add('print-hero-draft');number.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 3h10l4 4v14H5zM15 3v5h5M8 13h7M8 17h5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"/><path d="m16 15 3-3 2 2-3 3-3 1z" fill="currentColor"/></svg><span>پیش‌نویس</span>';number.setAttribute('aria-label','پیش‌نویس')}
 identity.append(number)
 const names=node('div','print-hero-names')
 for(const [label,value] of [['دانش‌آموز',studentName],['مشاور',advisorName]]){
  const row=node('div','print-hero-name')
  const name=node('bdi','print-hero-name-value',value)
  name.dir='rtl'
  row.append(node('span','print-hero-name-label',label+': '),name)
  names.append(row)
 }
 identity.append(names)
 const message=node('div','print-hero-message')
 const quote=node('div','print-hero-quote',plan.motivational_quote?.trim()||'با برنامه، هر روز یک قدم جلوتر به رؤیاهایت نزدیک‌تر شو.')
 const mission=node('div','print-hero-mission')
 mission.append(node('span','print-hero-mission-label','مأموریت هفته'),node('strong','',plan.weekly_mission?.trim()||'با پشتکار به هدف این هفته نزدیک شو.'))
 message.append(quote,mission)
 const brand=node('div','print-hero-brand'),logo=document.createElement('img')
 logo.src='/brand/mahyaad-logo.png';logo.alt='لوگوی مهیاد'
 const logoHalo=node('div','print-hero-logo-halo')
 logoHalo.append(logo)
 brand.append(logoHalo,node('strong','','مهیاد'),node('small','','مسیر هوشمند یادگیری'))
 header.append(identity,message)
 if(plan.activities.length){
  const summary=subjectSummary(plan)
  header.classList.add('with-summary')
  if(summary.rows[0].cells.length>10)header.classList.add('many-subjects')
  header.append(summary)
 }
 header.append(brand);sheet.append(header)
 const table=node('main','print-plan-days')
 const rows=new Map(plan.days.map(day=>{
  const key=day.key??day.label
  return [key,timelineSegments(plan,key)] as const
 }))
 // Include days on other pages so the scale never changes at a page break.
 const axis=plan.plan_mode==='volume'?null:sharedTimeline([...rows.values()].flat())
 const columns=(weights:number[])=>weights.map(w=>`minmax(0,${w}fr)`).join(' ')
 const sharedColumns=axis?columns(axis.weights):''
 for(const [dayIndex,day] of pageDays.entries()){
  const row=node('section','print-plan-day');row.dataset.day=String(dayIndex)
  const label=node('header','print-plan-date')
  label.append(node('b','',day.label),node('span','',shortJalaliDate(day.date)));row.append(label)
  const items=rows.get(day.key??day.label)!,cards=node('div','print-plan-cards')
  cards.style.gridTemplateColumns=axis?sharedColumns:columns(items.map(item=>item.end-item.start))
  if(axis)cards.style.columnGap='0px'
  for(const item of items){
   const card=node('article','print-plan-card'+(item.rest?' print-plan-rest':''))
   if(axis){
    card.style.gridColumn=axis.lines.get(item.start)+' / '+axis.lines.get(item.end)
    card.style.marginInline='1.5px'
   }
   card.dataset.minutes=String(item.end-item.start)
   if(colored&&!item.rest){
    const style=lightSubjectBlockStyle(item.title,item.subject,item.color)
    let body=style.background,head=style.borderColor
    if(isDarkSubjectColor(item.color)){
     // Retain the selected hue and ensure both bands can carry white print text.
     if(readableTextColor(body)!=='#ffffff')body=shadeHex(body,.45)
     head=shadeHex(body,.78)
    }
    card.style.background=body
    card.style.borderColor=head
    card.style.color=style.color
    card.style.setProperty('--card-head',head)
    card.style.setProperty('--card-body',body)
   }
   const time=node('small','print-plan-time')
   const timeText=node('span','print-plan-time-text')
   if(item.rest){timeText.dir='rtl';timeText.textContent=restDuration(item.end-item.start)}
   else if(plan.plan_mode==='volume'){
    timeText.dir='rtl'
    timeText.classList.add('print-volume-duration')
    timeText.textContent=restDuration(item.end-item.start)
   }
   else{
    timeText.classList.add('print-plan-range-time')
    timeText.append(node('span','print-plan-time-start',faClock(item.start)),node('span','print-plan-time-separator',' تا '),node('span','print-plan-time-end',faClock(item.end)))
   }
   time.append(timeText)
   card.append(time)
   if(item.rest){const symbol=node('div','print-plan-rest-icon');symbol.setAttribute('aria-label','استراحت');symbol.append(restIcon(day.label,item.start,item.end));card.append(symbol)}
   else{
    const title=node('p','print-plan-card-title')
    const [firstLine,...otherLines]=item.title.split(/\r?\n/)
    title.append(node('span','print-plan-card-first-line',firstLine))
    if(otherLines.length)title.append(node('span','print-plan-card-detail',otherLines.join('\n')))
    card.append(title)
   }
   cards.append(card)
  }
  row.append(cards);table.append(row)
  if(dayIndex<pageDays.length-1)table.append(node('div','print-day-divider'))
 }
 // Preserve the row and divider heights of a complete page.
 for(let index=pageDays.length;index<DAYS_PER_PAGE;index++){
  if(index>0)table.append(node('div','print-day-divider print-plan-spacer'))
  const spacer=node('section','print-plan-day print-plan-spacer')
  spacer.setAttribute('aria-hidden','true')
  table.append(spacer)
 }
 sheet.append(table)
 return sheet
}
function encodePrintImage(canvas:HTMLCanvasElement){
 return new Promise<Blob>((resolve,reject)=>{
  canvas.toBlob(blob=>{
   if(blob?.size)resolve(blob)
   else reject(new Error('ساخت تصویر برنامه ناموفق بود؛ دوباره تلاش کنید.'))
  },'image/jpeg',.92)
 })
}

async function loadPlanPdfFonts(fonts:FontFaceSet){
 const loaded=await Promise.allSettled([
  fonts.load('700 16px PDFTitr','برنامه هفتگی'),
  fonts.load('400 16px PDFIranSans','نام دانش‌آموز و مشاور'),
  fonts.load('600 15px PDFKoodak','مطالعه و تست ۱۲۳')
 ])
 if(loaded.some(result=>result.status==='rejected'||!result.value.some(face=>face.status==='loaded'))){
  throw new Error('فونت‌های PDF بارگذاری نشدند. اتصال اینترنت را بررسی و دوباره تلاش کنید.')
 }
}

const shapedTextSelector='.print-volume-duration,.print-plan-card-first-line,.print-plan-card-detail,.print-hero-quote,.print-hero-mission strong'

function captureShapedText(sheet:HTMLElement){
 const origin=sheet.getBoundingClientRect()
 const view=sheet.ownerDocument.defaultView!
 const range=sheet.ownerDocument.createRange()
 return Array.from(sheet.querySelectorAll<HTMLElement>(shapedTextSelector),element=>{
  const style=view.getComputedStyle(element)
  const bounds=element.getBoundingClientRect()
  const clip=element.closest('.print-plan-card-title,.print-hero-mission')?.getBoundingClientRect()??bounds
  const text=element.firstChild as Text|null
  const lines:{text:string;right:number;top:number;bottom:number;end:number}[]=[]
  if(text){
   for(const word of text.data.matchAll(/\S+/gu)){
    const start=word.index
    const end=start+word[0].length
    range.setStart(text,start)
    range.setEnd(text,end)
    const rect=range.getBoundingClientRect()
    const last=lines.at(-1)
    if(last&&Math.abs(last.top-(rect.top-origin.top))<1){
     last.text+=text.data.slice(last.end,end)
     last.right=Math.max(last.right,rect.right-origin.left)
     last.end=end
    }else lines.push({text:word[0],right:rect.right-origin.left,top:rect.top-origin.top,bottom:rect.bottom-origin.top,end})
   }
  }
  const left=Math.max(bounds.left,clip.left)-origin.left
  const top=Math.max(bounds.top,clip.top)-origin.top
  const right=Math.min(bounds.right,clip.right)-origin.left
  const bottom=Math.min(bounds.bottom,clip.bottom)-origin.top
  element.style.visibility='hidden'
  return {font:`${style.fontWeight} ${style.fontSize} ${style.fontFamily}`,color:style.color,lines,left,top,right,bottom}
 })
}

function drawShapedText(context:CanvasRenderingContext2D,scale:number,blocks:ReturnType<typeof captureShapedText>){
 context.save()
 context.setTransform(scale,0,0,scale,0,0)
 context.direction='rtl'
 context.textAlign='right'
 context.textBaseline='alphabetic'
 for(const block of blocks){
  if(block.right<=block.left||block.bottom<=block.top)continue
  context.save()
  context.beginPath()
  context.rect(block.left,block.top,block.right-block.left,block.bottom-block.top)
  context.clip()
  context.font=block.font
  context.fillStyle=block.color
  for(const line of block.lines){
   const metrics=context.measureText(line.text)
   const baseline=(line.top+line.bottom+metrics.fontBoundingBoxAscent-metrics.fontBoundingBoxDescent)/2
   context.fillText(line.text,line.right,baseline)
  }
  context.restore()
 }
 context.restore()
}

export async function buildPlanPdf(element:HTMLElement,plan:WeeklyPlan,colored=false,appendTo?:jsPDF){
 let pdf=await appendPlanPdfPage(element,plan,colored,plan.days.slice(0,DAYS_PER_PAGE),appendTo)
 for(let offset=DAYS_PER_PAGE;offset<plan.days.length;offset+=DAYS_PER_PAGE){
  pdf=await appendPlanPdfPage(element,plan,colored,plan.days.slice(offset,offset+DAYS_PER_PAGE),pdf)
 }
 return pdf
}
async function appendPlanPdfPage(element:HTMLElement,plan:WeeklyPlan,colored:boolean,pageDays:WeeklyPlan['days'],appendTo?:jsPDF){
 const {html2canvas,jsPDF}=await loadPdfEngine()
 const sheet=createPrintSheet(element,plan,colored,pageDays)
 const host=node('div','print-plan-host')
 host.append(sheet)
 document.body.append(host)
 try{
  await loadPlanPdfFonts(document.fonts)
  fitPrintText(sheet)
  const width=sheet.offsetWidth,height=sheet.offsetHeight
  const sheetTop=sheet.getBoundingClientRect().top
  const header=sheet.querySelector<HTMLElement>('.print-hero')!
  const lastDay=Array.from(sheet.querySelectorAll<HTMLElement>('.print-plan-day[data-day]')).at(-1)
  const requiredRegions=(lastDay?[header,lastDay]:[header]).map(region=>{
   const {top,bottom}=region.getBoundingClientRect()
   return {top:Math.max(0,Math.floor((top-sheetTop)*2)),bottom:Math.min(height*2,Math.ceil((bottom-sheetTop)*2))}
  })
  // Fixed bounds and the canvas renderer avoid capturing a scrolled or clipped viewport.
  let shapedText:ReturnType<typeof captureShapedText>=[]
  const canvas=await html2canvas(sheet,{
   scale:2, width, height, scrollX:0, scrollY:0, windowWidth:Math.max(width,document.documentElement.clientWidth),
   backgroundColor:'#fff',useCORS:true,logging:false,imageTimeout:4000,
   onclone:async(clonedDocument,clonedSheet)=>{
    await loadPlanPdfFonts(clonedDocument.fonts)
    // Canvas shapes a complete Persian line and resolves mixed-direction text together.
    shapedText=captureShapedText(clonedSheet)
   },
   ignoreElements:el=>el.parentElement===document.body&&el!==host&&el.tagName!=='STYLE'&&el.tagName!=='LINK'
  })
  let image:Uint8Array
  try{
   const context=canvas.getContext('2d')
   if(!context||canvas.width!==width*2||canvas.height!==height*2)throw new Error('صفحهٔ برنامه کامل ساخته نشد؛ دوباره تلاش کنید.')
   drawShapedText(context,2,shapedText)
   const preview=document.createElement('canvas')
   preview.width=160
   preview.height=16
   const sample=preview.getContext('2d',{willReadFrequently:true})!
   // A partial page deliberately has empty space below its last scheduled day.
   for(const {top,bottom} of requiredRegions){
    sample.drawImage(canvas,0,top,canvas.width,bottom-top,0,0,preview.width,preview.height)
    const pixels=sample.getImageData(0,0,preview.width,preview.height).data
    if(!pixels.some((value,index)=>index%4!==3&&value<190))throw new Error('صفحهٔ برنامه کامل ساخته نشد؛ دوباره تلاش کنید.')
   }
   if(!colored){
    const pixels=context.getImageData(0,0,canvas.width,canvas.height)
    for(let i=0;i<pixels.data.length;i+=4){
     const gray=Math.round(.2126*pixels.data[i]+.7152*pixels.data[i+1]+.0722*pixels.data[i+2])
     pixels.data[i]=pixels.data[i+1]=pixels.data[i+2]=gray
    }
    context.putImageData(pixels,0,0)
   }
   image=new Uint8Array(await (await encodePrintImage(canvas)).arrayBuffer())
  }finally{canvas.width=canvas.height=0}
  const page=singlePageSize(width,height)
  const pdf=appendTo||new jsPDF({orientation:'landscape',unit:'pt',format:[page.width,page.height],compress:true})
  if(appendTo)pdf.addPage([page.width,page.height],'landscape')
  const pw=pdf.internal.pageSize.getWidth(),ph=pdf.internal.pageSize.getHeight()
  const scale=Math.min((pw-2*page.margin)/width,(ph-2*page.margin)/height)
  pdf.addImage(image,'JPEG',(pw-width*scale)/2,(ph-height*scale)/2,width*scale,height*scale)
  return pdf
 }finally{host.remove()}
}
export function fitPrintText(sheet:HTMLElement){
 for(const card of sheet.querySelectorAll<HTMLElement>('.print-plan-card:not(.print-plan-rest)')){
  const title=card.querySelector<HTMLElement>('.print-plan-card-title')!
  let size=parseFloat(getComputedStyle(title).fontSize)
  while(size>9&&(title.scrollHeight>title.clientHeight+1||title.scrollWidth>title.clientWidth+1)){
   size-=.5;title.style.fontSize=size+'px'
  }
 }
 for(const time of sheet.querySelectorAll<HTMLElement>('.print-plan-time')){
  const label=time.querySelector<HTMLElement>('.print-plan-time-text')!
  const available=Math.max(1,time.clientWidth-2)
  let size=15
  label.style.setProperty('font-size',`${size}px`,'important')
  const measured=label.getBoundingClientRect().width
  if(measured>available){
   size=Math.max(2,Math.min(size,size*available/measured))
   label.style.setProperty('font-size',`${size}px`,'important')
   while(size>2&&label.getBoundingClientRect().width>available){size=Math.max(2,size-.25);label.style.setProperty('font-size',`${size}px`,'important')}
  }
 }
 for(const day of sheet.querySelectorAll<HTMLElement>('.print-plan-date b')){
  const available=(day.parentElement?.clientWidth||0)-20
  day.style.whiteSpace='nowrap'
  day.style.width='max-content'
  let size=parseFloat(getComputedStyle(day).fontSize)
  while(size>14&&day.getBoundingClientRect().width>available){
   size-=.5
   day.style.fontSize=size+'px'
  }
 }
 for(const cell of sheet.querySelectorAll<HTMLElement>('.print-subject-summary :is(th,td)')){
  let size=parseFloat(getComputedStyle(cell).fontSize)
  while(size>6&&cell.scrollWidth>cell.clientWidth+1){
   size-=.5
   cell.style.fontSize=size+'px'
  }
 }
 for(const [selector,initial,minimum] of [['.print-hero-quote',15,10],['.print-hero-mission strong',14,10],['.print-hero-names',16,11]] as const){
  const value=sheet.querySelector<HTMLElement>(selector)
  if(!value)continue
  let size=initial
  value.style.fontSize=size+'px'
  while(size>minimum&&(value.scrollHeight>value.clientHeight+1||value.scrollWidth>value.clientWidth+1)){
   size-=.5;value.style.fontSize=size+'px'
  }
 }
}
export async function exportPlanPdf(element:HTMLElement,plan:WeeklyPlan,colored=false){
 const pdf=await buildPlanPdf(element,plan,colored)
 pdf.save(`برنامه-${colored?'رنگی-':'ساده-'}${plan.week_label.replace(/[\\/:*?"<>|]/g,'-')}.pdf`)
}


export async function exportArchivedPlans(plans:WeeklyPlan[],studentName:string,advisorName:string,colored=true){
 const source=document.createElement('div'),head=node('header','pdf-reference-header')
 head.dataset.studentName=studentName;head.dataset.advisorName=advisorName;source.append(head)
 let pdf:jsPDF|undefined
 for(const plan of plans)pdf=await buildPlanPdf(source,plan,colored,pdf)
 if(pdf){
  const filename=plans.length===1?`mahyaad-plan-${plans[0].id}.pdf`:'mahyaad-plan-history.pdf'
  const blob=pdf.output('blob')
  pdf.save(filename)
  return {blob,filename}
 }
}
