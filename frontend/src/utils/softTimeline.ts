type Interval={day?:string;id:string;start_time:string;end_time:string}
const minutes=(clock:string)=>{const [h,m]=clock.split(':').map(Number);return h*60+m}
// 120 minutes receives 1.5 times the space of 60 minutes.
const exponent=Math.log(1.5)/Math.log(2)
export const timelineWeight=(duration:number)=>Math.pow(duration,exponent)
type Span={start:number;end:number}

// Give every clock boundary a single grid line across all days. Use the
// shortest covering activity or break to set the local weight per minute.
// A nearby boundary on another day must not turn a long class into tiny breaks.
export function sharedTimeline(spans:Span[]){
 const cuts=[...new Set(spans.flatMap(s=>[s.start,s.end]))].sort((a,b)=>a-b)
 const lines=new Map(cuts.map((minute,i)=>[minute,i+1]))
 const weights=cuts.slice(1).map((end,i)=>{
  const start=cuts[i]
  let shortest=Infinity
  for(const s of spans){
   if(s.start<=start&&s.end>=end)shortest=Math.min(shortest,s.end-s.start)
  }
  if(!Number.isFinite(shortest))shortest=end-start
  return timelineWeight(shortest)*((end-start)/shortest)
 })
 const total=weights.reduce((sum,w)=>sum+w,0)
 const offsets=new Map<number,number>()
 let used=0
 cuts.forEach((cut,i)=>{
  offsets.set(cut,total?used/total*100:0)
  used+=weights[i]??0
 })
 return {weights,lines,offsets}
}

export function softTimelinePositions(items:Interval[],start:string,end:string){
 const base=minutes(start),limit=minutes(end)
 const positions=new Map<string,{right:string;width:string}>()
 if(!(limit>base)||!items.length)return positions
 const sorted=items.map(item=>({...item,day:item.day??'',start:minutes(item.start_time),end:minutes(item.end_time)})).sort((a,b)=>a.start-b.start)
 const segments:Span[]=[]
 const cursors=new Map<string,number>()
 for(const item of sorted){
  const cursor=cursors.get(item.day)??base
  // Fall back to the real clock for the entire grid while fixing overlaps.
  if(!Number.isFinite(item.start+item.end)||item.start<cursor||item.end>limit||item.end<=item.start)return positions
  if(item.start>cursor)segments.push({start:cursor,end:item.start})
  segments.push(item)
  cursors.set(item.day,item.end)
 }
 for(const cursor of cursors.values())if(cursor<limit)segments.push({start:cursor,end:limit})
 const {offsets}=sharedTimeline(segments)
 for(const item of sorted){
  const right=offsets.get(item.start)!
  positions.set(item.id,{right:right+'%',width:(offsets.get(item.end)!-right)+'%'})
 }
 return positions
}
