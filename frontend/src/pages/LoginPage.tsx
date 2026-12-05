import { ArrowRight, KeyRound, Phone, ShieldCheck, Users } from 'lucide-react'
import { FormEvent, useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { auth } from '../api'
import Brand from '../components/Brand'

export default function LoginPage() {
  const [search] = useSearchParams()
  const mobileRole = search.get('mobile')
  const mobile = mobileRole === 'advisor' || mobileRole === 'student'
  useEffect(() => {
    if (mobile) sessionStorage.setItem('mahyaad-mobile', '1')
    else sessionStorage.setItem('mahyaad-mobile', 'site')
  }, [mobile])
  const [mode, setMode] = useState<'password' | 'staff'>('password')
  const [phone, setPhone] = useState('')
  const [password, setPassword] = useState('')
  const [code, setCode] = useState('')
  const [codeSent, setCodeSent] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const navigate = useNavigate(); const queryClient = useQueryClient()

  async function submit(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError('')
    try {
      if (mode === 'staff' && !codeSent) { await auth.requestOtp(phone); setCodeSent(true); return }
      const result = mode === 'staff' ? await auth.staffLogin(phone, code) : await auth.login(phone, password)
      if (mobile && result.user.role !== mobileRole) {
        await auth.logout()
        queryClient.clear()
        setError('نوع حساب با گزینهٔ ورود انتخاب‌شده یکسان نیست.')
        return
      }
      sessionStorage.setItem('mahyaad-mobile', mobile ? '1' : 'site')
      queryClient.clear(); queryClient.setQueryData(['me'], result.user); navigate(result.user.role === 'student' && result.user.subscription_expired ? '/app/renewal' : '/app', { replace: true })
    } catch (caught) { setError(caught instanceof Error ? caught.message : 'ورود ناموفق بود.') }
    finally { setBusy(false) }
  }

  function switchMode(next: 'password' | 'staff') { setMode(next); setError(''); setCodeSent(false) }
  return <div className={mobile ? "login-page mobile-layout-login" : "login-page"}><div className="login-visual"><Link to="/" className="back-link"><ArrowRight /> بازگشت به خانه</Link><div><span className="floating-shield"><ShieldCheck /></span><h1>مهیاد<br />موفقیت شما</h1><p>برنامه، آزمون، تحلیل و ارتباط امن اعضای مجموعه.</p></div></div><main className="login-card"><Link to={mobile ? "/mobile/start" : "/"} className="login-mobile-home"><ArrowRight size={18} /> بازگشت به خانه</Link><Brand /><div className="login-heading"><h2>{mobile ? mobileRole === 'advisor' ? 'ورود مشاور' : 'ورود به دنیای مهیاد' : 'ورود به مهیاد'}</h2><p>{mode === 'staff' ? 'ورود مدیر، کارشناس و منشی فقط با کد یک‌بارمصرف پیامکی' : 'ورود دانش‌آموز و مشاور با رمز عبور'}</p></div>
    <div className="login-mode-tabs"><button className={mode === 'password' ? 'active' : ''} onClick={() => switchMode('password')}><KeyRound /> دانش‌آموز و مشاور</button><button className={mode === 'staff' ? 'active' : ''} onClick={() => switchMode('staff')}><Users /> مدیریت و کارکنان</button></div>
    <form onSubmit={submit}><label>شماره موبایل<div className="field"><Phone /><input value={phone} onChange={event => setPhone(event.target.value)} inputMode="tel" required pattern="09[0-9]{9}" placeholder="09123456789" /></div></label>
      {mode === 'password' ? <label>رمز عبور<div className="field"><KeyRound /><input value={password} onChange={event => setPassword(event.target.value)} type="password" minLength={8} required /></div></label> : codeSent ? <label>کد یک‌بارمصرف<div className="field"><ShieldCheck /><input value={code} onChange={event => setCode(event.target.value)} inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} required /></div></label> : <div className="staff-login-note">شماره باید قبلاً برای مدیر، کارشناس یا منشی در سامانه ثبت شده باشد.</div>}
      {error && <div className="form-error">{error}</div>}<button disabled={busy} className="btn btn-primary btn-lg">{busy ? 'کمی صبر کنید...' : mode === 'staff' && !codeSent ? 'دریافت کد ورود' : mobile && mobileRole === 'student' ? 'بزن بریم' : 'ورود به حساب'}</button>{mode === 'staff' && codeSent && <button type="button" className="text-button" onClick={() => setCodeSent(false)}>اصلاح شماره موبایل</button>}
    </form>{mode==='password'&&<p><Link to="/forgot-password">رمز ورود را فراموش کرده‌اید؟</Link></p>}<p className="login-register-link">حساب دانش‌آموز یا مشاور ندارید؟ <Link to="/register">ثبت‌نام</Link></p></main></div>
}
