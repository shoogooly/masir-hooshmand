// @vitest-environment jsdom
import {test,expect} from 'vitest'
import {schoolDetails,validSchool} from './SchoolEditor'
test('old school information keeps notes and receives defaults',()=>{
 expect(schoolDetails({'شنبه':'توضیح قدیمی'},'شنبه')).toEqual({start:'08:00',end:'14:00',classes:[{title:'',start:'',end:''}]})
})
test('classes require a title and increasing times',()=>{
 const extras={'شنبه:details':JSON.stringify({start:'08:00',end:'14:00',classes:[{title:'ریاضی',start:'16:30',end:'17:45'},{title:'زبان',start:'18:00',end:'19:00'}]})}
 expect(validSchool(extras)).toBe(true)
 expect(validSchool({'شنبه:details':JSON.stringify({start:'08:00',end:'14:00',classes:[{title:'ریاضی',start:'18:00',end:''}]})})).toBe(false)
})
