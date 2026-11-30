import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { router, useLocalSearchParams } from 'expo-router'
import { useState } from 'react'
import { KeyboardAvoidingView, Platform, ScrollView, View } from 'react-native'

import { Button, Card, Chip, ErrorText, Field, Loading, Text } from '@/components/ui'
import { api, type Schemas } from '@/lib/api'
import { useClinic } from '@/lib/useClinic'
import { colors, font } from '@shared/tokens'

type Med = Schemas['MedicationIn']
const FREQUENCIES = ['1-0-0', '0-0-1', '1-0-1', '1-1-1', '0-1-0', 'Once daily', 'Twice daily', 'SOS', 'Weekly']
const TIMINGS = ['After food', 'Before food', 'At bedtime']
const QUICK_TESTS = ['X-Ray', 'MRI', 'Ultrasound', 'Blood panel', 'Vitamin D', 'Nerve conduction study']
const BLANK: Med = { name: '', dose: '', frequency: '1-0-1', timing: 'After food', duration_days: 5, instructions: '' }

/** Medicines, the clinical note and test orders for the active plan; the patient gets dose reminders in their app. */
export default function PrescribeMedicines() {
  const { id } = useLocalSearchParams<{ id: string }>()
  const { clinicId } = useClinic()
  const file = useQuery({ queryKey: ['patient-file', id], queryFn: () => api<Schemas['PatientFileOut']>(`/clinic/patients/${id}`, { clinicId }) })
  if (file.isLoading) return <Loading />
  const plan = file.data?.active_plan
  if (!file.data || !plan) {
    return (
      <View style={{ padding: 20, gap: 12 }}>
        <Text>Start a care plan first — medicines and tests are prescribed as part of a plan.</Text>
        <Button title="Start care plan" onPress={() => router.replace({ pathname: '/clinic/patient/plan', params: { id } })} />
      </View>
    )
  }
  return <Editor key={plan.id} patient={file.data} plan={plan} clinicId={clinicId} />
}

function Editor({ patient, plan, clinicId }: { patient: Schemas['PatientFileOut']; plan: Schemas['CarePlanOut']; clinicId: string }) {
  const qc = useQueryClient()
  const [meds, setMeds] = useState<Med[]>(plan.medications.map(({ name, dose, frequency, timing, duration_days, instructions }) => ({ name, dose, frequency, timing, duration_days, instructions })))
  const [notes, setNotes] = useState(plan.notes ?? '')
  const [test, setTest] = useState('')
  const refresh = () => void qc.invalidateQueries({ queryKey: ['patient-file', patient.id] })

  const save = useMutation({
    mutationFn: async () => {
      await api(`/clinic/care-plans/${plan.id}/medications`, {
        method: 'PUT', clinicId,
        json: meds.filter((m) => m.name.trim()).map((m) => ({ ...m, name: m.name.trim(), dose: m.dose || null, timing: m.timing || null, instructions: m.instructions || null })),
      })
      if ((plan.notes ?? '') !== notes) {
        const { condition, condition_detail, goal, stage, sessions_planned, ends_on } = plan
        await api(`/clinic/care-plans/${plan.id}`, { method: 'PUT', clinicId, json: { condition, condition_detail, goal, stage, sessions_planned, ends_on, notes: notes.trim() || null } })
      }
    },
    onSuccess: () => { refresh(); router.back() },
  })
  const order = useMutation({
    mutationFn: (name: string) => api(`/clinic/care-plans/${plan.id}/tests`, { method: 'POST', clinicId, json: { name } }),
    onSuccess: () => { setTest(''); refresh() },
  })
  const update = (i: number, patch: Partial<Med>) => setMeds(meds.map((m, j) => (j === i ? { ...m, ...patch } : m)))
  const ordered = new Set(plan.tests.map((t) => t.name))
  const prior = patient.background?.prior_medicines ?? []

  return (
    <KeyboardAvoidingView style={{ flex: 1, backgroundColor: colors.canvas }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView contentContainerStyle={{ padding: 20, gap: 14 }} keyboardShouldPersistTaps="handled">
        <Text variant="title">Medicines & tests</Text>
        {prior.length > 0 && (
          <View style={{ backgroundColor: colors.dangerTint, padding: 12 }}>
            <Text style={{ color: colors.ink }}>Already taking: {prior.map((m) => m.name).join(', ')}. Check for interactions.</Text>
          </View>
        )}

        <Text variant="eyebrow">Medicines</Text>
        {meds.length === 0 && <Text>No medicines. Add one below if needed.</Text>}
        {meds.map((m, i) => (
          <Card key={i} style={{ gap: 10, padding: 14 }}>
            <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 8 }}>
              <View style={{ flex: 1 }}><Field label={`Medicine ${i + 1}`} value={m.name} onChangeText={(v) => update(i, { name: v })} placeholder="Ibuprofen 400 mg" /></View>
              <Chip label="✕" onPress={() => setMeds(meds.filter((_, j) => j !== i))} />
            </View>
            <View style={{ flexDirection: 'row', gap: 8 }}>
              <View style={{ flex: 1.3 }}><Field label="Dose" value={m.dose ?? ''} onChangeText={(v) => update(i, { dose: v })} placeholder="1 tablet" /></View>
              <View style={{ flex: 1 }}>
                <Field label="Days" value={m.duration_days == null ? '' : String(m.duration_days)} keyboardType="number-pad"
                  onChangeText={(v) => { const d = v.replace(/\D/g, ''); update(i, { duration_days: d ? Number(d) : null }) }} />
              </View>
            </View>
            <Text variant="label">Frequency</Text>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
              {FREQUENCIES.map((f) => <Chip key={f} label={f} selected={m.frequency === f} onPress={() => update(i, { frequency: f })} />)}
            </View>
            <Text variant="label">Timing</Text>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
              {TIMINGS.map((t) => <Chip key={t} label={t} selected={m.timing === t} onPress={() => update(i, { timing: m.timing === t ? '' : t })} />)}
            </View>
            <Field label="Instructions (optional)" value={m.instructions ?? ''} onChangeText={(v) => update(i, { instructions: v })} placeholder="Apply gel after exercises" />
          </Card>
        ))}
        <Button variant="ghost" title="+ Add medicine" onPress={() => setMeds([...meds, { ...BLANK }])} />

        <Field label="Clinical note for patient" hint="Shown in the patient's care plan and printed on the prescription." value={notes} onChangeText={setNotes}
          multiline style={{ height: 90, textAlignVertical: 'top', paddingTop: 12 }} placeholder="Take Ibuprofen with food." />

        <Text variant="eyebrow">Order tests</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
          {QUICK_TESTS.map((t) => <Chip key={t} label={ordered.has(t) ? `✓ ${t}` : `+ ${t}`} disabled={ordered.has(t) || order.isPending} onPress={() => order.mutate(t)} />)}
        </View>
        <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 8 }}>
          <View style={{ flex: 1 }}><Field label="Other test" value={test} onChangeText={setTest} placeholder="MRI knee" /></View>
          <View style={{ width: 96 }}><Button variant="ghost" title="Order" onPress={() => order.mutate(test.trim())} disabled={test.trim().length < 2} loading={order.isPending} /></View>
        </View>
        {plan.tests.length > 0 && <Text variant="caption">Ordered: {plan.tests.map((t) => t.name).join(', ')}</Text>}

        {(save.error || order.error) && <ErrorText>{((save.error ?? order.error) as Error).message}</ErrorText>}
        <Button title="Send to patient app" onPress={() => save.mutate()} loading={save.isPending} />
        <Text variant="caption" style={{ fontFamily: font.medium, textAlign: 'center' }}>Then use “Generate prescription” on the patient file.</Text>
      </ScrollView>
    </KeyboardAvoidingView>
  )
}
