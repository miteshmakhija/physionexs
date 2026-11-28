import { useAuth } from '@/auth/AuthProvider'
import type { Me } from '@/lib/api'

const KEY = 'pnx_clinic_id'

/** The clinic this person last chose, if they still work there; otherwise their first (own clinic first). */
export function currentMembership(me: Me | null) {
  const all = me?.memberships ?? []
  let chosen: string | null = null
  try {
    chosen = localStorage.getItem(KEY)
  } catch {
    // storage blocked: use the first clinic
  }
  return all.find((m) => m.clinic_id === chosen) ?? all[0] ?? null
}

/** Open the console at another clinic. Reloads, so nothing cached from the previous clinic is shown. */
export function switchClinic(clinicId: string) {
  try {
    localStorage.setItem(KEY, clinicId)
  } catch {
    // storage blocked: the switch lasts only until the reload
  }
  window.location.assign('/clinic')
}

/** The clinic the signed-in physio/staff member is working in right now. */
export function useClinic() {
  const { me } = useAuth()
  const membership = currentMembership(me)
  return {
    clinicId: membership?.clinic_id ?? '',
    clinicName: membership?.clinic_name ?? '',
    role: membership?.role ?? null,
    isOwner: membership?.role === 'owner',
    // Writes patient records: the owner, physios, and staff the owner gave clinical access.
    isClinician: membership?.can_treat ?? (membership?.role === 'owner' || membership?.role === 'physio'),
    // Recovery-twin pilot (knee tracking, check-ins, flags, camera), switched on per clinic by the Super Admin.
    twinPilot: membership?.twin_pilot ?? false,
    // AI assist (OpenAI drafts for physios): switched on per clinic and configured on the server.
    aiAssist: (membership?.twin_pilot && membership?.ai_assist) ?? false,
  }
}
