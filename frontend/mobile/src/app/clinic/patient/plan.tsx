import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { router, useLocalSearchParams } from 'expo-router'
import { useState } from 'react'
import { Alert, KeyboardAvoidingView, Platform, ScrollView, View } from 'react-native'

import { Button, ErrorText, Field, Loading, Text } from '@/components/ui'
import { api, type Schemas } from '@/lib/api'
import { useClinic } from '@/lib/useClinic'
import { planFromAssessment, type FormValues } from '@shared/assessment'
import { colors } from '@shared/tokens'

type Plan = Schemas['CarePlanOut']

/**
 * Start or edit the care plan: diagnosis, goal, stage, sessions and advice (all shown in the patient's app).
 * A new plan starts from the latest signed assessment, like the website. Knee-replacement tracking stays on the web;
 * saving here keeps whatever was set there.
 */
export default function CarePlanScreen() {
  const { id } = useLocalSearchParams<{ id: string }>()
  const { clinicId } = useClinic()
  const file = useQuery({ queryKey: ['patient-file', id], queryFn: () => api<Schemas['PatientFileOut']>(`/clinic/patients/${id}`, { clinicId }) })
  if (file.isLoading) return <Loading />
  if (!file.data) return <View style={{ padding: 20 }}><ErrorText>Couldn’t load this patient. Go back and try again.</ErrorText></View>
  return <PlanForm key={file.data.active_plan?.id ?? 'new'} patient={file.data} clinicId={clinicId} />
}

function PlanForm({ patient, clinicId }: { patient: Schemas['PatientFileOut']; clinicId: string }) {
  const qc = useQueryClient()
  const plan = patient.active_plan
  const source = plan ? undefined : patient.consultations.find((c) => c.signed_at && c.assessment_form)
  const sections = (source?.assessment_form as { sections?: FormValues } | undefined)?.sections
  const suggested = sections ? planFromAssessment(sections) : undefined
  const [f, setF] = useState({
    condition: plan?.condition ?? suggested?.condition ?? '',
    condition_detail: plan?.condition_detail ?? suggested?.condition_detail ?? '',
    goal: plan?.goal ?? suggested?.goal ?? '',
    stage: plan?.stage ?? suggested?.stage ?? '',
    sessions_planned: plan?.sessions_planned?.toString() ?? suggested?.sessions_planned?.toString() ?? '',
    ends_on: plan?.ends_on ?? suggested?.ends_on ?? '',
    notes: plan?.notes ?? '',
  })
  const set = (k: keyof typeof f) => (v: string) => setF({ ...f, [k]: v })
  const done = () => void qc.invalidateQueries({ queryKey: ['patient-file', patient.id] })

  const save = useMutation({
    mutationFn: () => {
      if (f.ends_on && !/^\d{4}-\d{2}-\d{2}$/.test(f.ends_on)) throw new Error('Write the planned end as YYYY-MM-DD, e.g. 2026-12-31.')
      const json = {
        condition: f.condition.trim(), condition_detail: f.condition_detail.trim() || null, goal: f.goal.trim() || null,
        stage: f.stage.trim() || null, sessions_planned: f.sessions_planned ? Number(f.sessions_planned) : null,
        ends_on: f.ends_on || null, notes: f.notes.trim() || null,
      }
      return plan
        ? api<Plan>(`/clinic/care-plans/${plan.id}`, { method: 'PUT', clinicId, json })
        : api<Plan>(`/clinic/patients/${patient.id}/care-plans`, { method: 'POST', clinicId, json })
    },
    onSuccess: () => {
      done()
      // A new plan goes straight on to choosing exercises, as on the website.
      if (plan) router.back()
      else router.replace({ pathname: '/clinic/patient/exercises', params: { id: patient.id } })
    },
  })
  const complete = useMutation({
    mutationFn: () => api<Plan>(`/clinic/care-plans/${plan!.id}/complete`, { method: 'POST', clinicId }),
    onSuccess: () => { done(); router.back() },
  })
  const confirmComplete = () => Alert.alert('Mark plan completed?', 'It leaves the patient’s app.', [
    { text: 'Cancel', style: 'cancel' },
    { text: 'Mark completed', onPress: () => complete.mutate() },
  ])
  const tall = { height: 96, textAlignVertical: 'top' as const, paddingTop: 12 }

  return (
    <KeyboardAvoidingView style={{ flex: 1, backgroundColor: colors.canvas }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView contentContainerStyle={{ padding: 20, gap: 14 }} keyboardShouldPersistTaps="handled">
        <Text variant="title">{plan ? 'Edit care plan' : 'Start care plan'}</Text>
        <Text variant="caption">{patient.full_name} sees the diagnosis, goal, stage and your advice in their app.</Text>
        {suggested && !plan && <Text style={{ color: colors.ink }}>Filled from the assessment. Check each field before saving.</Text>}
        <Field label="Diagnosis" value={f.condition} onChangeText={set('condition')} placeholder="Grade II MCL sprain" />
        <Field label="Detail" value={f.condition_detail} onChangeText={set('condition_detail')} placeholder="Right knee" />
        <Field label="Goal" value={f.goal} onChangeText={set('goal')} placeholder="Pain-free stairs in 6 weeks" />
        <Field label="Stage" value={f.stage} onChangeText={set('stage')} placeholder="Week 2 of 6" />
        <View style={{ flexDirection: 'row', gap: 12 }}>
          <View style={{ flex: 1 }}><Field label="Sessions" value={f.sessions_planned} onChangeText={(v) => set('sessions_planned')(v.replace(/\D/g, ''))} keyboardType="number-pad" placeholder="10" /></View>
          <View style={{ flex: 1.4 }}><Field label="Planned end" value={f.ends_on} onChangeText={set('ends_on')} placeholder="YYYY-MM-DD" keyboardType="numbers-and-punctuation" /></View>
        </View>
        <Field label="Advice to patient" hint="Shown on the care plan and printed on the prescription." value={f.notes} onChangeText={set('notes')} multiline style={tall}
          placeholder="Avoid deep squats for 2 weeks. Ice after exercises." />
        {(save.error || complete.error) && <ErrorText>{((save.error ?? complete.error) as Error).message}</ErrorText>}
        <Button title={plan ? 'Save plan' : 'Create & choose exercises'} onPress={() => save.mutate()} loading={save.isPending} disabled={f.condition.trim().length < 2} />
        {plan && <Button variant="ghost" title="Mark plan completed" onPress={confirmComplete} loading={complete.isPending} />}
      </ScrollView>
    </KeyboardAvoidingView>
  )
}
