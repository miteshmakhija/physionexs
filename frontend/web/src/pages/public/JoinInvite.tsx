import { useMutation, useQuery } from '@tanstack/react-query'
import { Link, useNavigate, useSearchParams } from 'react-router'

import { useAuth } from '@/auth/AuthProvider'
import { Alert, Button, Card, Logo, Spinner } from '@/components/ui'
import { api, refreshSession, type Schemas } from '@/lib/api'

/** A clinic's invite: the patient signs in (or signs up), then takes their clinic record into their account. */
export default function JoinInvite() {
  const [params] = useSearchParams()
  const token = params.get('t') ?? ''
  const navigate = useNavigate()
  const { me } = useAuth()
  const info = useQuery({
    queryKey: ['patient-invite', token],
    queryFn: () => api<Schemas['PatientInviteInfo']>('/auth/patient-invite', { query: { t: token } }),
    enabled: !!token,
    retry: false,
  })
  const accept = useMutation({
    mutationFn: () => api<Schemas['PatientInviteInfo']>('/auth/patient-invite/accept', { method: 'POST', json: { token } }),
    onSuccess: async () => {
      await refreshSession() // the account's patient record may have changed
      navigate('/app', { replace: true })
    },
  })
  const here = `/join?t=${encodeURIComponent(token)}`

  return (
    <div className="grid min-h-dvh place-items-center px-4 py-10">
      <div className="w-full max-w-[460px]">
        <Link to="/" className="mb-8 flex justify-center"><Logo className="h-10" /></Link>
        <Card className="space-y-5 p-6 sm:p-8">
          {!token ? (
            <Alert>This invite link is incomplete. Open the full link your clinic sent you.</Alert>
          ) : info.isLoading ? (
            <div className="grid place-items-center py-8 text-muted"><Spinner /></div>
          ) : info.error ? (
            <>
              <Alert>{(info.error as Error).message}</Alert>
              <Link to="/signin?as=patient" className="block text-center text-[14px] font-semibold underline">Sign in to Physionexs</Link>
            </>
          ) : (
            <>
              <div>
                <h1 className="text-[24px] font-bold tracking-[-0.02em]">Hello {info.data!.first_name}</h1>
                <p className="mt-1 text-[14px] text-muted">
                  <span className="font-semibold text-ink">{info.data!.clinic_name}</span> has invited you to Physionexs to see your exercise plan,
                  prescriptions and progress, and to book your next visit.
                </p>
              </div>
              {accept.error && <Alert>{(accept.error as Error).message}</Alert>}
              {me?.role === 'patient' ? (
                <>
                  <Button className="w-full" loading={accept.isPending} onClick={() => accept.mutate()}>Add my records to my account</Button>
                  <p className="text-center text-[12.5px] text-muted">Signed in as {me.email ?? me.full_name}. Not you? Sign out first.</p>
                </>
              ) : me ? (
                <Alert>You’re signed in with a clinic account. Sign out, then open this link again to join as a patient.</Alert>
              ) : (
                <>
                  <Link to={`/signin?as=patient&mode=register&next=${encodeURIComponent(here)}`}
                    className="flex h-11 w-full items-center justify-center rounded-md bg-ink text-[12.5px] font-semibold uppercase tracking-[0.09em] text-white hover:bg-ink-2">
                    Create my free account
                  </Link>
                  <p className="text-center text-[13px] text-muted">
                    Already have an account? <Link to={`/signin?as=patient&next=${encodeURIComponent(here)}`} className="font-semibold text-ink underline">Sign in</Link>
                  </p>
                </>
              )}
            </>
          )}
        </Card>
      </div>
    </div>
  )
}
