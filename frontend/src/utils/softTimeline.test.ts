import {expect,test} from 'vitest'
import {softTimelinePositions} from './softTimeline'
test('two hours receive 1.5 times one hour, with gaps and no overlap',()=>{
 const rows=[{id:'long',start_time:'10:00',end_time:'12:00'},{id:'short',start_time:'08:00',end_time:'09:00'},{id:'tiny',start_time:'12:00',end_time:'12:15'}]
 const result=softTimelinePositions(rows,'07:00','14:00')
 const one=result.get('short')!,two=result.get('long')!,tiny=result.get('tiny')!
 expect(parseFloat(two.width)/parseFloat(one.width)).toBeCloseTo(1.5)
 expect(parseFloat(tiny.width)/parseFloat(one.width)).toBeGreaterThan(.25)
 expect(parseFloat(two.right)).toBeGreaterThan(parseFloat(one.right)+parseFloat(one.width))
 expect(parseFloat(tiny.right)).toBeCloseTo(parseFloat(two.right)+parseFloat(two.width))
 expect(parseFloat(tiny.right)+parseFloat(tiny.width)).toBeLessThan(100)
})
test('full day stays within bounds and invalid overlaps fall back',()=>{
 expect(softTimelinePositions([{id:'all',start_time:'00:00',end_time:'24:00'}],'00:00','24:00').get('all')).toEqual({right:'0%',width:'100%'})
 expect(softTimelinePositions([{id:'a',start_time:'08:00',end_time:'10:00'},{id:'b',start_time:'09:00',end_time:'11:00'}],'07:00','24:00').size).toBe(0)
})

test('different daily patterns share one softened clock',()=>{
 const rows=[
  {id:'a',day:'sun',start_time:'08:00',end_time:'14:00'},
  {id:'b',day:'mon',start_time:'08:00',end_time:'14:00'},
  {id:'history',day:'sun',start_time:'15:50',end_time:'18:00'},
  {id:'biology',day:'mon',start_time:'16:00',end_time:'17:30'},
  {id:'short',day:'mon',start_time:'17:30',end_time:'17:45'}
 ]
 const positions=softTimelinePositions(rows,'08:00','24:00')
 expect(positions.get('a')).toEqual(positions.get('b'))
 expect(parseFloat(positions.get('history')!.right)).toBeLessThan(parseFloat(positions.get('biology')!.right))
 expect(parseFloat(positions.get('short')!.width)).toBeGreaterThan(100*15/960)
 expect(parseFloat(positions.get('a')!.width)).toBeLessThan(100*360/960)
})
