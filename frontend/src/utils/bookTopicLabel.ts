export function bookTopicLabel(topic:{title:string;subtitle?:string|null}){
 return topic.subtitle ? topic.title+' · '+topic.subtitle : topic.title
}

type BookIdentity={subject?:string;grade?:string;title:string}

// Some older entries already start with the subject or the grade.
export function bookName(book:BookIdentity){
 let name=book.title.trim()
 for(const prefix of [book.subject?.trim(),book.grade?.trim()]){
  if(prefix&&name.startsWith(prefix+' '))name=name.slice(prefix.length).trim()
 }
 return name
}

export function bookLabel(book:BookIdentity){
 const parts=[book.subject?.trim(),book.grade?.trim(),bookName(book)]
 return [...new Set(parts.filter(Boolean))].join(' ')
}
