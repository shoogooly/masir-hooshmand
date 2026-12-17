import {loadPdfEngine} from './pdfLoader'
import {dateTime,type AssignedExam} from '../pages/examFiles'
import type {OnlineResult,SectionStats} from '../pages/onlineExamTypes'

export type ExamSummary=Pick<AssignedExam,'id'|'title'|'created_at'|'answer_uploaded_at'|'answer_filename'|'student_notes'|'analysis_text'|'has_online_sheet'> & {
  student:{full_name:string};advisor:{full_name:string}
}

export async function downloadExamReport(exam:ExamSummary,result?:OnlineResult){
  const {jsPDF}=await loadPdfEngine()
  const pdf=new jsPDF({unit:'pt',format:'a4'})
  const canvas=document.createElement('canvas')
  canvas.width=1190
  canvas.height=1684
  const context=canvas.getContext('2d')
  if(!context)throw new Error('ساخت فایل نتیجه ممکن نیست.')
  const ctx=context
  await document.fonts.ready
  const family=getComputedStyle(document.body).fontFamily
  const flush=()=>pdf.addImage(canvas,'PNG',0,0,595,842,undefined,'FAST')
  let y=0
  function page(){
    ctx.fillStyle='#fff'
    ctx.fillRect(0,0,1190,1684)
    ctx.direction='rtl'
    ctx.textAlign='right'
    ctx.fillStyle='#433694'
    ctx.font='bold 34px '+family
    ctx.fillText('مهیاد  |  نتیجه آزمون  ·  '+exam.title,1120,85,1050)
    ctx.font='26px '+family
    ctx.fillText('دانش‌آموز '+exam.student?.full_name+'    ·    مشاور '+exam.advisor?.full_name,1120,145,1050)
    y=215
  }
  function line(text:string,bold=false){
    for(const paragraph of text.split('\n')){
      let row=''
      function draw(){
        if(y>1600){flush();pdf.addPage();page()}
        ctx.font=(bold?'bold ':'')+'26px '+family
        ctx.fillStyle=bold?'#433694':'#202943'
        ctx.fillText(row,1120,y,1050)
        y+=47
      }
      ctx.font=(bold?'bold ':'')+'26px '+family
      for(const word of paragraph.split(' ')){
        if(row&&ctx.measureText(row+' '+word).width>1050){draw();row=''}
        row+=(row?' ':'')+word
      }
      draw()
    }
  }
  page()
  line('زمان تحویل  ·  '+dateTime(exam.answer_uploaded_at))
  const fa=(n:number)=>n.toLocaleString('fa-IR')
  if(result){
    const stats=(s:Omit<SectionStats,'title'>)=>'درست '+fa(s.correct)+'   غلط '+fa(s.wrong)+'   بی‌پاسخ '+fa(s.unanswered)+'   درصد '+fa(s.percentage)+'٪   دقت '+fa(s.accuracy)+'٪'
    line('کل آزمون  ·  '+stats(result),true)
    line('زمان اجرا '+fa(result.elapsed_seconds)+' ثانیه  ·  '+(result.negative_marking?'با نمره منفی':'بدون نمره منفی'))
    for(const s of result.sections)line(s.title+'  ·  '+stats(s))
  }
  if(exam.student_notes)line('یادداشت دانش‌آموز  ·  '+exam.student_notes)
  line('تحلیل مشاور  ·  '+(exam.analysis_text||'هنوز ثبت نشده است.'))
  if(result){
    line('جزئیات پاسخ‌ها',true)
    for(const q of result.questions){
      line('سؤال '+fa(q.number)+'  ·  '+q.subject+'  ·  پاسخ دانش‌آموز '+(q.answer===null?'—':fa(q.answer))+'  ·  پاسخ صحیح '+fa(q.correct_answer)+'  ·  '+({correct:'درست',wrong:'غلط',unanswered:'بی‌پاسخ'})[q.status])
    }
  }
  flush()
  pdf.save('mahyaad-result-'+exam.id+'.pdf')
}
