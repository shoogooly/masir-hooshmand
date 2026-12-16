// @vitest-environment jsdom
import {afterEach,expect,test,vi} from 'vitest'
import {loadPdfEngine,schedulePdfLoad} from './pdfLoader'

afterEach(()=>{vi.unstubAllGlobals();vi.useRealTimers()})

test('background work is cancellable and an immediate click shares the import',async()=>{
 vi.useFakeTimers()
 vi.stubGlobal('requestIdleCallback',undefined)
 const stop=schedulePdfLoad()
 expect(vi.getTimerCount()).toBe(1)
 stop()
 expect(vi.getTimerCount()).toBe(0)
 schedulePdfLoad()
 const download=loadPdfEngine()
 vi.advanceTimersByTime(1500)
 expect(loadPdfEngine()).toBe(download)
 vi.useRealTimers()
 const engine=await download
 expect(typeof engine.jsPDF).toBe('function')
 expect(typeof engine.html2canvas).toBe('function')
})

test('a failed download can be retried without reopening the panel',async()=>{
 vi.resetModules()
 vi.doMock('./pdfEngine',()=>{throw new Error('offline')})
 const loader=await import('./pdfLoader')
 try{
  await expect(loader.loadPdfEngine()).rejects.toThrow('ابزار ساخت PDF')
 }finally{
  vi.doUnmock('./pdfEngine')
 }
 const engine=await loader.loadPdfEngine()
 expect(typeof engine.jsPDF).toBe('function')
})
