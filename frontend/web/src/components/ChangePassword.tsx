import { useMutation } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'

import { useAuth } from '@/auth/AuthProvider'
import { Alert, Button, Card, Field, Logo, PasswordInput } from '@/components/ui'
import { api, applyTokens, type TokenOut } from '@/lib/api'

/** Choose a new password while signed in. Signs out every other device. */
export function ChangePasswordForm({ onDone }: { onDone?: () => void }) {
  const { me } = useAuth()
  const [f, setF] = useState({ current: '', next: '', again: '' })
  const [done, setDone] = useState(false)
  const mismatch = f.again.length > 0 && f.next !== f.again
  const save = useMutation({
    mutationFn: () => api<TokenOut>('/auth/password/change', { method: 'POST', json: { current_password: f.current || null, new_password: f.next } }),
    onSuccess: (tokens) => {
      applyTokens(tokens)
      setF({ current: '', next: '', again: '' })
      setDone(true)
      onDone?.()
    },
  })
  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (!mismatch) save.mutate()
  }
  return (
    <form onSubmit={submit} className="space-y-4">
      {save.error && <Alert>{(save.error as Error).message}</Alert>}
      {done && <Alert tone="info">Password changed. Other devices have been signed out.</Alert>}
      {me?.has_password !== false && (
        <Field label={me?.must_change_password ? 'Temporary password' : 'Current password'}>
          <PasswordInput value={f.current} onChange={(e) => setF({ ...f, current: e.target.value })} autoComplete="current-password" required />
        </Field>
      )}
      <Field label="New password" hint="At least 8 characters.">
        <PasswordInput value={f.next} onChange={(e) => setF({ ...f, next: e.target.value })} autoComplete="new-password" minLength={8} required />
      </Field>
      <Field label="Type it again" hint={mismatch ? 'The two passwords don’t match.' : undefined}>
        <PasswordInput value={f.again} onChange={(e) => setF({ ...f, again: e.target.value })} autoComplete="new-password" minLength={8} required />
      </Field>
      <Button type="submit" loading={save.isPending} disabled={mismatch}>Change password</Button>
    </form>
  )
}

/** Shown instead of the console until someone given a temporary password chooses their own. */
export function MustChangePassword() {
  const { me, logout } = useAuth()
  return (
    <div className="grid min-h-dvh place-items-center px-4 py-10">
      <div className="w-full max-w-[460px]">
        <Logo className="mx-auto mb-8 h-10" />
        <Card className="space-y-5 p-6 sm:p-8">
          <div>
            <h1 className="text-[24px] font-bold tracking-[-0.02em]">Choose your own password</h1>
            <p className="mt-1 text-[13.5px] text-muted">
              Your clinic gave you a temporary password. Pick a new one that only you know before you continue.
            </p>
          </div>
          <ChangePasswordForm />
          <p className="text-center text-[12.5px] text-muted">
            Signed in as {me?.email}. <button type="button" onClick={() => void logout()} className="underline hover:text-ink">Sign out</button>
          </p>
        </Card>
      </div>
    </div>
  )
}
