import { useAuth } from '@/auth/AuthProvider'
import { ConsoleLayout, type NavSection } from '@/components/ConsoleLayout'
import { Link } from 'react-router'

import { MustChangePassword } from '@/components/ChangePassword'
import { Alert } from '@/components/ui'

export default function ClinicShell() {
  const { me } = useAuth()
  const membership = me?.memberships[0]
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
        <Alert>We couldn't verify your council registration. Please contact support.</Alert>
      </div>
    ) : null

  if (me?.must_change_password) return <MustChangePassword />
  return (
    <ConsoleLayout
      badge="PRACTICE CONSOLE"
      sections={sections}
      subtitle={membership ? `${membership.clinic_name} · ${isOwner ? 'Doctor-Admin' : membership.role === 'physio' ? 'Physiotherapist' : 'Staff'}` : undefined}
      banner={banner}
    />
  )
}
