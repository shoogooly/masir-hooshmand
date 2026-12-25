export function bookTopicLabel(topic:{title:string;subtitle?:string|null}){
 return topic.subtitle ? topic.title+' · '+topic.subtitle : topic.title
}
