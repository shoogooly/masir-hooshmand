import {test,expect} from 'vitest'
import {displaySpan,dragPlacement} from './TimelineGestures'

test('duration alone sets width while short and very long blocks stay readable',()=>{
  const width=(start:number,length:number)=>parseFloat(displaySpan(start,start+length,480,1440).width)
  expect(width(480,130)).toBe(width(660,130))
  expect(width(480,130)).toBe(width(1310,130))
  expect(width(480,35)).toBeGreaterThan(35/960*100)
  expect(width(480,300)).toBeLessThan(300/960*100)
  const last=displaySpan(1435,1440,480,1440)
  expect(parseFloat(last.right)+parseFloat(last.width)).toBeCloseTo(100)
})

test.each(['copy','move'] as const)('%s keeps duration, rounds to five minutes and stops at the edges',mode=>{
  expect(dragPlacement(mode,480,610,123,480,1440)).toEqual({start:605,end:735})
  expect(dragPlacement(mode,480,610,1100,480,1440)).toEqual({start:1310,end:1440})
  expect(dragPlacement(mode,540,670,-100,480,1440)).toEqual({start:480,end:610})
})

test('resizing fixes the opposite edge and leaves at least five minutes',()=>{
  expect(dragPlacement('start',600,730,14,480,1440)).toEqual({start:615,end:730})
  expect(dragPlacement('end',600,730,-14,480,1440)).toEqual({start:600,end:715})
  expect(dragPlacement('start',600,730,220,480,1440)).toEqual({start:725,end:730})
  expect(dragPlacement('end',600,730,900,480,1440)).toEqual({start:600,end:1440})
})
