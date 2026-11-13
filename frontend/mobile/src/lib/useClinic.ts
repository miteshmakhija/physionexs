import { useSession } from '@/auth/session'

/** The clinic the signed-in physio/staff member works at (first membership for now). */
export function useClinic() {
  const { me } = useSession()
  const membership = me?.memberships[0] ?? null
  return {
    clinicId: membership?.clinic_id ?? '',
    clinicName: membership?.clinic_name ?? '',
    isOwner: membership?.role === 'owner',
    // Clinical notes are for physiotherapists and staff the owner gave clinical access; others view and run the queue.
    isClinician: membership?.can_treat ?? (membership?.role === 'owner' || membership?.role === 'physio'),
  }
}
