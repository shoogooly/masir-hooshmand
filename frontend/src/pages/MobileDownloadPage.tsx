import { ArrowRight, Cloud, Download, GraduationCap, Smartphone, UserRound } from 'lucide-react'
import { useEffect } from 'react'
import { Link, Navigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { auth } from '../api'
import '../styles/mobile-app.css'

function isStandalone() {
  const ios = navigator as Navigator & { standalone?: boolean }
  return ios.standalone === true || window.matchMedia?.('(display-mode: standalone)')?.matches === true
}

export function isMobileApp() {
  return isStandalone() || sessionStorage.getItem('mahyaad-mobile') === '1'
}

export function MobileWelcome() {
  useEffect(() => sessionStorage.setItem('mahyaad-mobile', '1'), [])
  const session = useQuery({ queryKey: ['me'], queryFn: auth.me, retry: false })
  if (session.data) return <Navigate to="/app" replace />
  if (session.isPending) return <div className="screen-loader">در حال باز کردن مهیاد…</div>
  return <main className="mobile-entry" dir="rtl">
    <section className="mobile-entry-card">
      <img className="mobile-entry-logo" src="/brand/mahyaad-logo.png" alt="" />
      <h1>به مهیاد خوش آمدید</h1>
      <p>برای ادامه، نوع حساب خود را انتخاب کنید.</p>
      <Link className="mobile-entry-button is-primary" to="/login?mobile=advisor"><UserRound />ورود مشاور</Link>
      <Link className="mobile-entry-button" to="/login?mobile=student"><GraduationCap />ورود دانش‌آموز</Link>
      <Link className="mobile-entry-button register-link" to="/register">ثبت‌نام دانش‌آموز و مشاور</Link>
    </section>
  </main>
}

export default function MobileDownloadPage({ iphone = false }: { iphone?: boolean }) {
  if (iphone && isStandalone()) return <Navigate to="/mobile/start" replace />
  return <main className="mobile-entry" dir="rtl">
    <section className="mobile-entry-card">
      <Link className="mobile-entry-back" to={iphone ? '/mobile' : '/'}><ArrowRight size={17} /> بازگشت</Link>
      <img className="mobile-entry-logo" src="/brand/mahyaad-logo.png" alt="" />
      <h1>{iphone ? 'دانلود نسخه آیفون (وب‌اپ)' : 'دانلود نسخه موبایل مهیاد'}</h1>
      {iphone ? <>
        <p className="iphone-install-guide">
          از منوی <strong lang="en" dir="ltr">Share</strong> گزینهٔ <strong lang="en" dir="ltr">Add to Home Screen</strong> را بزن،
          <strong lang="en" dir="ltr"> Open as Web App</strong> را روشن کن و <strong lang="en" dir="ltr">Add</strong> را بزن.
          بعد از آیکون مهیاد روی صفحهٔ اصلی، با همان حساب دانش‌آموز یا مشاور وارد شو.
        </p>
        <Link className="mobile-entry-button is-primary" to="/mobile/start"><Cloud /> باز کردن وب‌اپ مهیاد</Link>
      </> : <>
        <a className="mobile-entry-button is-primary" href="/downloads/Mahyaad-1.1.apk" download><Download /><span>دانلود نسخه آندروید<small>نسخه ۱.۱</small></span></a>
        <Link className="mobile-entry-button" to="/mobile/iphone"><Smartphone />دانلود نسخه آیفون (وب‌اپ)</Link>
      </>}
    </section>
  </main>
}
