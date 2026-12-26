import { BookOpen, BrainCircuit, CalendarDays, ClipboardCheck, CreditCard, FilePenLine, Home, MessageSquare, Settings, TrendingUp, UserPlus, Users } from 'lucide-react'
import { Link, useLocation } from 'react-router-dom'
import type { NotificationSummary } from './NotificationBell'

export function MobileBottomBar({ advisor, alerts }: { advisor: boolean; alerts?: NotificationSummary }) {
  const { pathname } = useLocation()
  const base = advisor ? '/app/advisor' : '/app/student'
  const tabs = [
    { path: base + '/overview', label: 'خانه', icon: Home, current: [base, base + '/overview', '/app'].includes(pathname) },
    advisor
      ? { path: base + '/students', label: 'دانش‌آموزان', icon: Users, current: pathname.startsWith(base + '/students') }
      : { path: base + '/plan', label: 'برنامه', icon: ClipboardCheck, current: pathname === base + '/plan', unread: alerts?.unseen_plans },
    { path: base + (advisor ? '/messages' : '/chat'), label: 'پیامرسان مهیاد', icon: MessageSquare, unread: alerts?.unread_messages },
    { path: base + '/settings', label: 'حساب', icon: Settings, current: pathname === base + '/about' || pathname === base + '/settings' },
  ]
  return <nav className="mobile-app-bar" aria-label="منوی مهیاد">
    {tabs.map(({ path, label, icon: Icon, current, unread }) =>
      <Link key={path} to={path} aria-current={(current ?? pathname === path) ? 'page' : undefined}
        className={unread ? 'is-unread' : undefined} aria-label={unread ? label + '، خوانده‌نشده' : label}>
        <Icon aria-hidden="true" />{label}
      </Link>
    )}
  </nav>
}

const studentLinks = [
  ['plan', 'برنامه من و گزارش کار', ClipboardCheck], ['exams', 'آزمون‌ها', BookOpen],
  ['progress', 'نتیجه آزمون‌هام', TrendingUp], ['ai-chat', 'گپ با هوش مصنوعی مهیاد (مهیار)', BrainCircuit],
  ['external-results', 'دفتر کارنامه‌های آزمون‌های آزمایشی', FilePenLine],
  ['academic-calendar', 'تقویم آموزشی', CalendarDays], ['books', 'قفسهٔ کتاب‌هام', BookOpen],
  ['competition', 'رقابت', TrendingUp], ['school-exams','برنامه امتحانات',CalendarDays], ['subscription', 'اشتراک و پرداخت‌ها', CreditCard],
] as const
const advisorLinks = [
  ['students', 'دانش‌آموزان و برنامه‌ساز', Users], ['add-student', 'معرفی دانش‌آموز', UserPlus],
  ['requests', 'درخواست‌های انتخاب', ClipboardCheck], ['ai', 'پیشنهادات هوش مصنوعی', BrainCircuit],
  ['articles', 'مقالات من', FilePenLine], ['group-exams', 'آزمون گروهی', BookOpen],
] as const

export function MobileDashboardLinks({ advisor = false }: { advisor?: boolean }) {
  return <nav className="mobile-dashboard-links" aria-label="دسترسی سریع مهیاد">
    {(advisor ? advisorLinks : studentLinks).map(([path,label,Icon]) => <Link key={path} to={'/app/' + (advisor ? 'advisor' : 'student') + '/' + path}><Icon aria-hidden="true" />{label}</Link>)}
  </nav>
}

export function MobileDashboardHero({ advisor = false, days }: { advisor?: boolean; days?: number }) {
  return <header className="mobile-dashboard-hero"><BookOpen aria-hidden="true" />
    <h1>{advisor ? 'میز کار مشاور' : 'خانهٔ من'}</h1>
    <p>{advisor ? 'وضعیت دانش‌آموزان در یک نگاه' : days == null ? 'مسیر مطالعهٔ من' : days.toLocaleString('fa-IR') + ' روز تا پایان اشتراکت باقی مانده'}</p>
  </header>
}

export function MobileAbout() {
  return <section className="mobile-entry-card mobile-about">
    <img className="mobile-entry-logo" src="/brand/mahyaad-logo.png" alt="مهیاد" />
    <h1>مسیر هوشمند یادگیری</h1>
    <p>نسخه ۱.۱۰</p>
    <a className="mobile-entry-button" href="/">ورود به سایت مهیاد</a>
  </section>
}
