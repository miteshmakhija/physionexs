import { useMutation } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'

import { Alert, Button, Field, Input, Select } from '@/components/ui'
import { api, refreshSession, type Schemas } from '@/lib/api'

// Indian physiotherapists register with the council of their state; the council field records which one.
const STATES = [
  'Andhra Pradesh', 'Arunachal Pradesh', 'Assam', 'Bihar', 'Chandigarh', 'Chhattisgarh', 'Delhi', 'Goa', 'Gujarat', 'Haryana',
  'Himachal Pradesh', 'Jammu & Kashmir', 'Jharkhand', 'Karnataka', 'Kerala', 'Ladakh', 'Madhya Pradesh', 'Maharashtra', 'Manipur',
  'Meghalaya', 'Mizoram', 'Nagaland', 'Odisha', 'Puducherry', 'Punjab', 'Rajasthan', 'Sikkim', 'Tamil Nadu', 'Telangana', 'Tripura',
  'Uttar Pradesh', 'Uttarakhand', 'West Bengal',
]
const OTHER = '__other'

/** Council registration for someone who skipped it at sign-up. Needed before their public profile goes live. */
export function VerificationForm({ clinicId, onDone, rejection }: { clinicId: string; onDone?: () => void; rejection?: string | null }) {
  const [f, setF] = useState({ registration_no: '', state: '', other: '', qualification: '' })
  const council = f.state === OTHER ? f.other.trim() : f.state ? `${f.state} state council` : ''
  const send = useMutation({
    mutationFn: () => api<Schemas['PhysioProfileOut']>('/clinic/verification', { method: 'POST', clinicId, json: { registration_no: f.registration_no.trim(), council, qualification: f.qualification.trim() } }),
    onSuccess: async () => {
      await refreshSession()
      onDone?.()
    },
  })
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value })
  const submit = (e: FormEvent) => {
    e.preventDefault()
    send.mutate()
  }
  return (
    <form onSubmit={submit} className="max-w-xl space-y-4 border border-line p-6">
      <div>
        <h2 className="text-[18px] font-bold tracking-[-0.01em]">{rejection === undefined ? 'Add your council registration' : 'Correct your council registration'}</h2>
        <p className="mt-1 text-[14px] text-muted">
          We check it with your council before your public profile goes live and patients can book you. You can use the console in the meantime.
        </p>
      </div>
      {rejection !== undefined && <Alert tone="warning">We couldn’t verify your registration{rejection ? `: ${rejection}` : '.'} Correct the details and send them again.</Alert>}
      {send.error && <Alert>{(send.error as Error).message}</Alert>}
      <Field label="Registered with" hint="The physiotherapy council of the state where you're registered.">
        <Select value={f.state} onChange={set('state')} required>
          <option value="">Choose your state…</option>
          {STATES.map((s) => <option key={s} value={s}>{s}</option>)}
          <option value={OTHER}>Other / outside India</option>
        </Select>
      </Field>
      {f.state === OTHER && <Field label="Council name"><Input value={f.other} onChange={set('other')} required minLength={2} maxLength={80} /></Field>}
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Registration no."><Input value={f.registration_no} onChange={set('registration_no')} required minLength={3} maxLength={60} /></Field>
        <Field label="Qualification"><Input value={f.qualification} onChange={set('qualification')} placeholder="MPT (Ortho)" required minLength={2} maxLength={120} /></Field>
      </div>
      <Button type="submit" loading={send.isPending} disabled={council.length < 2}>Submit for verification</Button>
    </form>
  )
}
