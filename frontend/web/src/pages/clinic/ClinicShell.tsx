import { useAuth } from '@/auth/AuthProvider'
import { currentMembership, switchClinic } from '@/auth/useClinic'
import { ConsoleLayout, type NavSection } from '@/components/ConsoleLayout'
import { useMutation } from '@tanstack/react-query'
import { Link } from 'react-router'

import { MustChangePassword } from '@/components/ChangePassword'
import { Alert, Button, Select } from '@/components/ui'
import { api, refreshSession } from '@/lib/api'

const ROLE_LABEL = { owner: 'Owner', physio: 'Physiotherapist', staff: 'Staff' } as const

/** A clinic added someone who already had an account: they get no access there until they accept. */
function ClinicInvite({ member_id, clinic_name, role }: { member_id: string; clinic_name: string; role: keyof typeof ROLE_LABEL }) {
  const answer = useMutation({
    mutationFn: (action: 'accept' | 'decline') => api(`/auth/clinic-invites/${member_id}/${action}`, { method: 'POST' }),
    onSuccess: () => void refreshSession(),
  })
  return (
    <div className="mb-6 flex flex-wrap items-center gap-3 border border-line p-4 text-[14px]">
      <span className="min-w-0 flex-1">
        <span className="font-semibold">{clinic_name}</span> added you to their team as {ROLE_LABEL[role].toLowerCase()}.
        <span className="block text-[12.5px] text-muted">They get no access to your account, and can't change your sign-in details. Decline if you don't know them.</span>
        {answer.error && <span className="block text-[12.5px] text-danger">{(answer.error as Error).message}</span>}
      </span>
      <Button variant="secondary" onClick={() => answer.mutate('decline')} disabled={answer.isPending}>Decline</Button>
      <Button onClick={() => answer.mutate('accept')} loading={answer.isPending && answer.variables === 'accept'}>Accept</Button>
    </div>
  )
}

export default function ClinicShell() {
  const { me } = useAuth()
  const membership = currentMembership(me)
  const isOwner = membership?.role === 'owner'
  const isClinician = isOwner || membership?.role === 'physio' // has a physio profile and hours
  const canTreat = membership?.can_treat ?? isClinician
  const twinPilot = membership?.twin_pilot ?? false

  const sections: NavSection[] = [
    {
      items: [
        { to: '/clinic', label: 'Dashboard', end: true },
        { to: '/clinic/queue', label: 'Token queue' },
        { to: '/clinic/schedule', label: 'Schedule' },
        { to: '/clinic/patients', label: 'Patients' },
        ...(twinPilot ? [{ to: '/clinic/flags', label: 'Flags' }] : []),
        ...(isClinician ? [{ to: '/clinic/hours', label: 'Profile & hours' }] : []),
        ...(canTreat && twinPilot ? [{ to: '/clinic/validation', label: 'Camera validation' }] : []),
        ...(isOwner
          ? [
              { to: '/clinic/billing', label: 'Billing' },
              { to: '/clinic/analytics', label: 'Analytics' },
              { to: '/clinic/profile', label: 'Clinic profile' },
            ]
          : []),
      ],
    },
    { title: 'STAFF MANAGEMENT', items: [...(isOwner ? [{ to: '/clinic/staff', label: 'Staff' }] : []), { to: '/clinic/leave', label: 'My leave' }] },
    { title: 'ACCOUNT', items: [{ to: '/clinic/security', label: 'Password & security' }] },
  ]

  const banner =
    isClinician && !me?.physio_verification ? (
      <div className="mb-6">
        <Alert tone="warning">
          Add your council registration to go live: patients can find and book you once it’s verified.{' '}
          <Link to="/clinic/hours" className="font-semibold underline">Add it now →</Link>
        </Alert>
      </div>
    ) : me?.physio_verification === 'pending' ? (
      <div className="mb-6">
        <Alert tone="warning">
          Your council registration is being verified. You can set up your clinic now — your public profile goes live
          once it's approved.
        </Alert>
      </div>
    ) : me?.physio_verification === 'rejected' ? (
      <div className="mb-6">
        <Alert>We couldn't verify your council registration. <Link to="/clinic/hours" className="font-semibold underline">See why and resubmit →</Link></Alert>
      </div>
    ) : null

  if (me?.must_change_password) return <MustChangePassword />
  const invites = me?.clinic_invites ?? []
  return (
    <ConsoleLayout
      badge="PRACTICE CONSOLE"
      sections={sections}
      subtitle={membership ? `${membership.clinic_name} · ${isOwner ? 'Doctor-Admin' : membership.role === 'physio' ? 'Physiotherapist' : 'Staff'}` : undefined}
      switcher={(me?.memberships.length ?? 0) > 1 && membership ? (
        <label className="mt-3 block">
          <span className="sr-only">Clinic</span>
          <Select value={membership.clinic_id} onChange={(e) => switchClinic(e.target.value)} className="h-9 text-[13px]">
            {me?.memberships.map((m) => <option key={m.clinic_id} value={m.clinic_id}>{m.clinic_name}</option>)}
          </Select>
        </label>
      ) : undefined}
      banner={invites.length ? <>{invites.map((i) => <ClinicInvite key={i.member_id} {...i} />)}{banner}</> : banner}
    />
  )
}
