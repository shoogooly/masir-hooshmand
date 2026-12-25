import {createRoot} from 'react-dom/client'
import PlannerBooks from './pages/PlannerTopics'
import './pages/planner-insights.css'
import {detectSubjectColor} from './utils/subjectColors'

declare global {
  const BooksHost:{ready():void;complete(data:string):void;cancel():void}
}
const root=createRoot(document.getElementById('root')!)
type Props=Omit<React.ComponentProps<typeof PlannerBooks>,'onSave'|'onClose'>
let saving=false
Object.assign(window,{
  bookBack(){
    const back=document.querySelector<HTMLButtonElement>('.planner-books header button')
    back?.click()
    return !!back
  },
  showPlannerBooks({grades,subject,books,topics,item}:Props){
    root.render(<PlannerBooks grades={grades} explicitSubject={subject} subject={detectSubjectColor(item.title,subject).label}
      books={books.filter(b=>b.active&&b.owned)} topics={topics} item={item}
      onSave={choice=>{
        saving=true
        BooksHost.complete(JSON.stringify({...choice,title:choice.title.replace(/[0-9]/g,d=>'۰۱۲۳۴۵۶۷۸۹'[Number(d)])}))
      }}
      onClose={()=>{if(!saving)BooksHost.cancel()}}/>)
  }
})
BooksHost.ready()
