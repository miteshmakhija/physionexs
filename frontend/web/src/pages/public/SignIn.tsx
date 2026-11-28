import { useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useNavigate, useSearchParams } from 'react-router'

import { homePathFor, useAuth } from '@/auth/AuthProvider'
import { Alert, Button, Card, cx, Field, Input, Logo, PasswordInput } from '@/components/ui'
import { api, ApiError, type Me, type Schemas } from '@/lib/api'
import { authConfig, startGoogle, type Intent } from '@/lib/google'

/** Patients and physiotherapists get separate sign-in pages; the role comes from ?as= or where they were going.
 *  Plain /signin opens the patient form (most visitors), with a link across to the practice console. */
export default function SignIn() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const next = params.get('next')
  const as = params.get('as')
  const audience: Intent = as === 'physio' || as === 'patient' ? as : next?.startsWith('/clinic') || next?.startsWith('/admin') ? 'physio' : 'patient'

  const done = (me: Me) => navigate(next && next.startsWith('/') && !next.startsWith('//') ? next : homePathFor(me), { replace: true })

  return (
    <Shell>
      {audience === 'patient' ? <PatientAuth onDone={done} next={next} initialMode={params.get('mode') === 'register' ? 'register' : null} /> : <PhysioAuth onDone={done} next={next} initialMode={params.get('mode') === 'register' ? 'register' : 'signin'} />}
    </Shell>
  )
}

function Shell({ children, footer }: { children: ReactNode; footer?: ReactNode }) {
  return (
    <div className="grid min-h-dvh place-items-center px-4 py-10">
      <div className="w-full max-w-[460px]">
        <Link to="/" className="mb-8 flex justify-center"><Logo className="h-10" /></Link>
        <Card className="p-6 sm:p-8">{children}</Card>
        {footer}
        <p className="mt-5 text-center"><Link to="/" className="eyebrow hover:!text-ink">← physionexs.com</Link></p>
      </div>
    </div>
  )
}

function Heading({ title, sub }: { title: string; sub?: string }) {
  return (
    <div>
      <h1 className="text-[24px] font-bold tracking-[-0.02em]">{title}</h1>
      {sub && <p className="mt-1 text-[13.5px] text-muted">{sub}</p>}
    </div>
  )
}

function Divider() {
  return (
    <div className="flex items-center gap-3 text-[12px] text-subtle">
      <span className="h-px flex-1 bg-line" /> or <span className="h-px flex-1 bg-line" />
    </div>
  )
}

function GoogleButton({ intent, next, label = 'Continue with Google' }: { intent: Intent; next: string | null; label?: string }) {
  const [available, setAvailable] = useState<boolean | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    void authConfig().then((c) => setAvailable(!!c.google_client_id))
  }, [])
  if (available === false) return null
  return (
    <div>
      <button
        type="button"
        disabled={busy || available === null}
        onClick={async () => {
          setBusy(true)
          setError(null)
          try {
            await startGoogle(intent, next)
          } catch (e) {
            setError((e as Error).message)
            setBusy(false)
          }
        }}
        className="flex h-11 w-full items-center justify-center gap-3 rounded-md border border-line-strong bg-white text-[14px] font-semibold text-ink transition hover:bg-surface-2 disabled:opacity-60"
      >
        <svg viewBox="0 0 48 48" className="size-5" aria-hidden>
          <path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z" />
          <path fill="#FF3D00" d="m6.3 14.7 6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z" />
          <path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z" />
          <path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z" />
        </svg>
        {busy ? 'Redirecting to Google…' : label}
      </button>
      {error && <p className="mt-2 text-[12.5px] text-danger">{error}</p>}
    </div>
  )
}

function useRun() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const run = async (fn: () => Promise<void>, onApiError?: (e: ApiError) => boolean) => {
    setBusy(true)
    setError(null)
    try {
      await fn()
    } catch (e) {
      if (!(e instanceof ApiError && onApiError?.(e))) setError(e instanceof Error ? e.message : 'Something went wrong')
    } finally {
      setBusy(false)
    }
  }
  return { busy, error, run, setError }
}

// ── Patient ─────────────────────────────────────────────────────────────────

/** The physio a signed-out visitor was booking with, from `next` (/app/book/:id). */
function useBookingPhysio(next: string | null) {
  const id = /^\/app\/book\/([0-9a-f-]{36})/.exec(next ?? '')?.[1]
  return useQuery({ queryKey: ['physio', id], queryFn: () => api<Schemas['PhysioDetail']>(`/physios/${id}`), enabled: !!id, staleTime: 60_000 })
}

function PatientAuth({ onDone, next, initialMode }: { onDone: (me: Me) => void; next: string | null; initialMode: 'register' | null }) {
  const booking = useBookingPhysio(next)
  const fromBooking = !!next?.startsWith('/app/book/')
  const fromInvite = !!next?.startsWith('/join')
  // Most people arriving from Book or an invite are new: open on sign-up (they can switch to sign in).
  const [emailMode, setEmailMode] = useState<'signin' | 'register' | 'forgot'>(initialMode ?? (fromBooking || fromInvite ? 'register' : 'signin'))
  // The email carries across sign in ⇄ forgot password, so nobody types it twice.
  const [email, setEmail] = useState('')
  if (emailMode === 'forgot') {
    return <ForgotPassword initialEmail={email} onBack={(e) => { setEmail(e); setEmailMode('signin') }} />
  }
  const register = emailMode === 'register'
  const who = booking.data?.full_name
  const title = fromBooking
    ? register ? (who ? `Create a free account to book with ${who}` : 'Create a free account to book') : (who ? `Sign in to book with ${who}` : 'Sign in to book')
    : register ? 'Create your account' : 'Sign in to Physionexs'
  const sub = fromBooking
    ? 'It takes a minute. You’ll come straight back to pick a time.'
    : fromInvite
      ? 'Then your clinic’s records are added to your account.'
      : register ? 'Book physios, follow your exercise plan and track your recovery.' : 'Sign in to book physios and follow your recovery plan.'
  return (
    <div className="space-y-5">
      {fromBooking && next && (
        <Link to={next.replace(/^\/app\/book\//, '/physios/')} className="eyebrow hover:underline">← Back to the profile</Link>
      )}
      <Heading title={title} sub={sub} />
      <GoogleButton intent="patient" next={next} />
      <Divider />
      <PatientEmail mode={emailMode} setMode={setEmailMode} onDone={onDone} email={email} setEmail={setEmail} />
      <p className="border-t border-line pt-4 text-center text-[12.5px] text-muted">
        Physiotherapist or clinic staff? <Link to="/signin?as=physio" className="font-semibold text-ink underline">Practice console →</Link>
      </p>
    </div>
  )
}

/** 10-digit Indian mobile, or empty. */
const MOBILE = /^[6-9]\d{9}$/

function PatientEmail({ mode, setMode, onDone, email, setEmail }: {
  mode: 'signin' | 'register' | 'forgot'
  setMode: (m: 'signin' | 'register' | 'forgot') => void
  onDone: (me: Me) => void
  email: string
  setEmail: (email: string) => void
}) {
  const { login, registerPatient } = useAuth()
  const [f, setF] = useState({ full_name: '', phone: '', password: '' })
  // Errors with a next step: the email already has an account, or belongs to a clinic login.
  const [notice, setNotice] = useState<'exists' | 'clinic' | null>(null)
  const { busy, error, run } = useRun()
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value })
  const switchTo = (m: 'signin' | 'register') => { setNotice(null); setMode(m) }
  const submit = (e: FormEvent) => {
    e.preventDefault()
    setNotice(null)
    void run(
      async () =>
        onDone(mode === 'register'
          ? await registerPatient({ full_name: f.full_name, email, phone: f.phone ? `+91${f.phone}` : null, password: f.password })
          : await login(email, f.password, 'patient')),
      (err) => {
        const kind = mode === 'register' && err.status === 409 && /sign in instead/i.test(err.message) ? 'exists'
          : err.status === 403 && /practice console/i.test(err.message) ? 'clinic' : null
        setNotice(kind)
        return kind !== null
      },
    )
  }
  return (
    <form onSubmit={submit} className="space-y-4">
      {error && <Alert>{error}</Alert>}
      {notice === 'exists' && (
        <Alert tone="info">
          <p>An account with {email} already exists.</p>
          <Button type="button" variant="secondary" className="mt-3 w-full" onClick={() => switchTo('signin')}>Sign in instead</Button>
        </Alert>
      )}
      {notice === 'clinic' && (
        <Alert tone="info">
          <p>{email} is a clinic account. Sign in on the practice console instead.</p>
          <Link to="/signin?as=physio" className="mt-2 inline-block font-semibold text-ink underline">Go to the practice console →</Link>
        </Alert>
      )}
      {mode === 'register' && <Field label="Full name"><Input value={f.full_name} onChange={set('full_name')} autoComplete="name" required minLength={2} /></Field>}
      <Field label="Email"><Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required /></Field>
      {mode === 'register' && (
        <Field label="Mobile number (optional)" hint="For appointment reminders. You sign in with your email.">
          <div className="relative">
            <span aria-hidden className="pointer-events-none absolute inset-y-0 left-3.5 flex items-center text-[14px] text-muted">+91</span>
            <Input
              type="tel" inputMode="numeric" autoComplete="tel-national" placeholder="98123 45678" className="pl-12"
              value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value.replace(/\D/g, '').replace(/^(91|0)(?=\d{10}$)/, '').slice(0, 10) })}
              pattern={MOBILE.source} title="Enter a 10-digit Indian mobile number" aria-label="Mobile number (optional), without +91"
            />
          </div>
        </Field>
      )}
      <Field label="Password" hint={mode === 'register' ? 'At least 8 characters.' : undefined}>
        <PasswordInput value={f.password} onChange={set('password')} autoComplete={mode === 'register' ? 'new-password' : 'current-password'} minLength={mode === 'register' ? 8 : 1} required />
      </Field>
      {mode === 'signin' && (
        <div className="-mt-2 text-right">
          <button type="button" onClick={() => setMode('forgot')} className="text-[13px] font-semibold text-muted hover:text-ink">Forgot password?</button>
        </div>
      )}
      <Button type="submit" loading={busy} className="w-full">{mode === 'register' ? 'Create account' : 'Sign in'}</Button>
      {mode === 'register' ? (
        <>
          <Agree />
          <p className="text-center text-[13px] text-muted">
            Already have an account?{' '}
            <button type="button" onClick={() => switchTo('signin')} className="font-semibold text-ink underline">Sign in</button>
          </p>
        </>
      ) : (
        <div className="rounded-md border border-line p-4 text-center">
          <p className="text-[13.5px] font-semibold">New to Physionexs?</p>
          <p className="mt-0.5 text-[12.5px] text-muted">Book physios and follow your recovery plan. It’s free.</p>
          <Button type="button" variant="secondary" className="mt-3 w-full" onClick={() => switchTo('register')}>Create a free account</Button>
        </div>
      )}
    </form>
  )
}

function Agree() {
  return (
    <p className="text-center text-[12px] text-muted">
      By continuing you agree to the <Link to="/terms" target="_blank" className="underline hover:text-ink">Terms &amp; Conditions</Link> and{' '}
      <Link to="/privacy" target="_blank" className="underline hover:text-ink">Privacy Policy</Link>.
    </p>
  )
}

// ── Forgot password (shared) ────────────────────────────────────────────────

function ForgotPassword({ initialEmail = '', onBack }: { initialEmail?: string; onBack: (email: string) => void }) {
  // 'sent': the email has a link (the main way) and a 6-digit code (for the app, or if the link won't open).
  const [step, setStep] = useState<'ask' | 'sent' | 'code' | 'done'>('ask')
  const [identifier, setIdentifier] = useState(initialEmail)
  const [code, setCode] = useState('')
  const [password, setPassword] = useState('')
  const { busy, error, run } = useRun()

  const ask = (e: FormEvent) => {
    e.preventDefault()
    void run(async () => {
      await api<Schemas['ForgotPasswordOut']>('/auth/password/forgot', { method: 'POST', json: { identifier } })
      setStep('sent')
    })
  }
  const reset = (e: FormEvent) => {
    e.preventDefault()
    void run(async () => {
      await api('/auth/password/reset', { method: 'POST', json: { identifier, code, new_password: password } })
      setStep('done')
    })
  }

  return (
    <div className="space-y-5">
      <Heading title="Reset your password" sub={step === 'ask' ? 'Give us the email on your account and we’ll send a link to choose a new password.' : undefined} />
      {error && <Alert>{error}</Alert>}
      {step === 'ask' && (
        <form onSubmit={ask} className="space-y-4">
          <Field label="Email"><Input type="email" value={identifier} onChange={(e) => setIdentifier(e.target.value)} autoComplete="email" required autoFocus /></Field>
          <Button type="submit" loading={busy} className="w-full">Send reset link</Button>
        </form>
      )}
      {step === 'sent' && (
        <div className="space-y-4">
          <Alert tone="info">If an account exists for {identifier}, we’ve emailed a link to reset your password. It works once and expires in 15 minutes. Check your spam folder if you don’t see it.</Alert>
          <Button variant="secondary" className="w-full" loading={busy} onClick={() => void run(async () => {
            await api('/auth/password/forgot', { method: 'POST', json: { identifier } })
          })}>Send the link again</Button>
          <button type="button" onClick={() => setStep('code')} className="w-full text-[13px] font-semibold text-muted hover:text-ink">Have the 6-digit code from the email? Enter it instead</button>
        </div>
      )}
      {step === 'code' && (
        <form onSubmit={reset} className="space-y-4">
          <Field label="6-digit code"><Input inputMode="numeric" autoComplete="one-time-code" maxLength={6} value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))} required autoFocus className="tracking-[0.4em]" /></Field>
          <Field label="New password" hint="At least 8 characters. You’ll be signed out everywhere else."><PasswordInput value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="new-password" minLength={8} required /></Field>
          <Button type="submit" loading={busy} className="w-full" disabled={code.length !== 6}>Set new password</Button>
          <button type="button" onClick={() => setStep('ask')} className="w-full text-[13px] font-semibold text-muted hover:text-ink">Send a new email</button>
        </form>
      )}
      {step === 'done' ? (
        <>
          <Alert tone="info">Password updated. Sign in with your new password.</Alert>
          <Button type="button" className="w-full" onClick={() => onBack(identifier)}>Sign in</Button>
        </>
      ) : (
        <button type="button" onClick={() => onBack(identifier)} className="text-[13px] font-semibold text-ink underline">← Back to sign in</button>
      )}
    </div>
  )
}

// ── Physiotherapist / clinic team ───────────────────────────────────────────

function PhysioAuth({ onDone, next, initialMode }: { onDone: (me: Me) => void; next: string | null; initialMode: 'signin' | 'register' }) {
  const [mode, setMode] = useState<'signin' | 'register' | 'forgot'>(initialMode)
  const [email, setEmail] = useState('')
  if (mode === 'forgot') return <ForgotPassword initialEmail={email} onBack={(e) => { setEmail(e); setMode('signin') }} />
  if (mode === 'register') return <PhysioRegister onDone={onDone} onSignIn={() => setMode('signin')} />
  // One form for the whole clinic team: the account decides what they see (owner, physiotherapist or staff).
  return (
    <div className="space-y-5">
      <Heading title="Practice console" sub="Sign in to run your clinic." />
      <GoogleButton intent="physio" next={next} label="Sign in with Google" />
      <Divider />
      <PasswordSignIn onDone={onDone} onForgot={() => setMode('forgot')} identifier={email} setIdentifier={setEmail} />
      <p className="text-center text-[13px] text-muted">
        New clinic? <button type="button" onClick={() => setMode('register')} className="font-semibold text-ink underline">Register your clinic</button>
      </p>
      <p className="border-t border-line pt-4 text-center text-[12.5px] text-muted">
        Part of a clinic team? Sign in with the email your clinic owner added you with.
        <br />
        Looking for care? <Link to="/signin?as=patient" className="font-semibold text-ink underline">Patient sign in →</Link>
      </p>
    </div>
  )
}

/** Practice-console password sign-in by email (+ authenticator code when 2FA is on). Patient accounts are refused. */
function PasswordSignIn({ onDone, onForgot, identifier, setIdentifier }: {
  onDone: (me: Me) => void
  onForgot: () => void
  identifier: string
  setIdentifier: (email: string) => void
}) {
  const { login } = useAuth()
  const [password, setPassword] = useState('')
  const [totp, setTotp] = useState('')
  const [needsTotp, setNeedsTotp] = useState(false)
  const { busy, error, run } = useRun()
  const submit = (e: FormEvent) => {
    e.preventDefault()
    void run(
      async () => onDone(await login(identifier, password, 'clinic', needsTotp ? totp : undefined)),
      (e) => {
        if (e.detail !== 'totp_required') return false
        setNeedsTotp(true)
        return true
      },
    )
  }
  return (
    <form onSubmit={submit} className="space-y-4">
      {error && <Alert>{error}</Alert>}
      <Field label="Email"><Input type="email" autoComplete="email" value={identifier} onChange={(e) => setIdentifier(e.target.value)} required /></Field>
      <Field label="Password"><PasswordInput value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" required /></Field>
      <div className="-mt-2 text-right">
        <button type="button" onClick={onForgot} className="text-[13px] font-semibold text-muted hover:text-ink">Forgot password?</button>
      </div>
      {needsTotp && (
        <Field label="Two-factor authentication code" hint="Enter the 6-digit code from your authenticator app.">
          <Input inputMode="numeric" autoComplete="one-time-code" maxLength={6} value={totp} onChange={(e) => setTotp(e.target.value.replace(/\D/g, ''))} required autoFocus className="tracking-[0.4em]" />
        </Field>
      )}
      <Button type="submit" loading={busy} className="w-full">Sign in</Button>
    </form>
  )
}

const PLANS = [
  { value: 'monthly', label: 'Monthly', price: '₹500', unit: '/mo', note: null, fine: 'No fee on app bookings' },
  { value: 'yearly', label: 'Yearly', price: '₹5,000', unit: '/yr', note: '2 mo free', fine: 'No fee on app bookings' },
  { value: 'commission', label: 'Pay per booking', price: '3%', unit: '/booking', note: 'No subscription', fine: 'Of each app booking' },
] as const

function PhysioRegister({ onDone, onSignIn }: { onDone: (me: Me) => void; onSignIn: () => void }) {
  const { registerPhysio } = useAuth()
  const [form, setForm] = useState({ full_name: '', email: '', phone: '', password: '', clinic_name: '', city: '' })
  const [plan, setPlan] = useState<'monthly' | 'yearly' | 'commission'>('monthly')
  const { busy, error, run } = useRun()
  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value })
  const submit = (e: FormEvent) => {
    e.preventDefault()
    void run(async () => onDone(await registerPhysio({ ...form, plan })))
  }
  const chosen = PLANS.find((p) => p.value === plan)!
  return (
    <div className="space-y-5">
      <Heading title="Register your clinic" sub="Takes a minute. You’ll add your council registration from the console to go live for bookings." />
      <form onSubmit={submit} className="space-y-4">
        {error && <Alert>{error}</Alert>}
        <Field label="Full name" required><Input value={form.full_name} onChange={set('full_name')} placeholder="Dr. Ananya Sharma" required minLength={2} /></Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Email" required><Input type="email" value={form.email} onChange={set('email')} autoComplete="email" required /></Field>
          <Field label="Mobile" required><Input type="tel" value={form.phone} onChange={set('phone')} autoComplete="tel" required /></Field>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Clinic name" required><Input value={form.clinic_name} onChange={set('clinic_name')} required minLength={2} /></Field>
          <Field label="City" required><Input value={form.city} onChange={set('city')} required minLength={2} /></Field>
        </div>
        <div>
          <span className="eyebrow mb-1.5 block">Choose your plan *</span>
          <div className="grid gap-2 sm:grid-cols-3">
            {PLANS.map((p) => (
              <button key={p.value} type="button" onClick={() => setPlan(p.value)} aria-pressed={plan === p.value}
                className={cx('rounded-md border p-3 text-left transition', plan === p.value ? 'border-ink bg-surface-2' : 'border-line-strong hover:bg-surface-2')}>
                <span className="block text-[12.5px] font-semibold text-ink-2">{p.label}</span>
                <span className="mt-1 block text-[19px] font-bold">{p.price}<span className="text-[11.5px] font-semibold text-muted">{p.unit}</span></span>
                {p.note && <span className="mt-1 inline-block rounded-full bg-leaf-tint px-2 py-0.5 text-[10.5px] text-leaf-dark">{p.note}</span>}
              </button>
            ))}
          </div>
          <p className="mt-2 text-[12px] text-muted">
            {plan === 'commission'
              ? 'No monthly or yearly fee. Physionexs keeps 3% of each booking patients pay through the app; the rest is settled to your account.'
              : `${chosen.label} subscription with a 14-day free trial — no card needed. No transaction fee on bookings patients pay through the app.`}
          </p>
        </div>
        <Field label="Password" required hint="At least 8 characters.">
          <PasswordInput value={form.password} onChange={set('password')} autoComplete="new-password" minLength={8} required />
        </Field>
        <Button type="submit" loading={busy} className="w-full">{plan === 'commission' ? 'Create clinic account' : 'Start free trial'}</Button>
        <Agree />
      </form>
      <p className="text-center text-[13px] text-muted">
        Already registered? <button type="button" onClick={onSignIn} className="font-semibold text-ink underline">Sign in</button>
      </p>
    </div>
  )
}
