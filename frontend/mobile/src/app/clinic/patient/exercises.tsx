import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Image } from 'expo-image'
import { router, useLocalSearchParams } from 'expo-router'
import { useDeferredValue, useState } from 'react'
import { KeyboardAvoidingView, Modal, Platform, Pressable, ScrollView, TextInput, View } from 'react-native'

import { Button, Card, Chip, Divider, ErrorText, Field, Loading, Text } from '@/components/ui'
import { api, type Schemas } from '@/lib/api'
import { useClinic } from '@/lib/useClinic'
import { colors, font } from '@shared/tokens'

type Exercise = Schemas['ExerciseOut']
type Item = Schemas['PlanExerciseIn'] & { name: string; dose_unit: string; image?: string | null }

const FREQ = [
  { value: 'daily', label: 'Daily' },
  { value: 'alternate_days', label: 'Alternate days' },
  { value: 'weekly_3x', label: '3× a week' },
  { value: 'weekly', label: 'Weekly' },
] as const

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

/** Choose exercises from the library (the master list, with animations) and set the dose; saved to the patient's app. */
export default function PrescribeExercises() {
  const { id } = useLocalSearchParams<{ id: string }>()
  const { clinicId } = useClinic()
  const file = useQuery({ queryKey: ['patient-file', id], queryFn: () => api<Schemas['PatientFileOut']>(`/clinic/patients/${id}`, { clinicId }) })
  if (file.isLoading) return <Loading />
  const plan = file.data?.active_plan
  if (!file.data || !plan) {
    return (
      <View style={{ padding: 20, gap: 12 }}>
        <Text>Start a care plan first — exercises are prescribed as part of a plan.</Text>
        <Button title="Start care plan" onPress={() => router.replace({ pathname: '/clinic/patient/plan', params: { id } })} />
      </View>
    )
  }
  return <Editor key={plan.id} patientId={file.data.id} plan={plan} clinicId={clinicId} />
}

function Editor({ patientId, plan, clinicId }: { patientId: string; plan: Schemas['CarePlanOut']; clinicId: string }) {
  const qc = useQueryClient()
  const [items, setItems] = useState<Item[]>(plan.exercises.map((e) => ({
    exercise_id: e.exercise_id, name: e.name, dose_unit: e.dose_unit, image: e.thumbnail_url, sets: e.sets, reps: e.reps,
    hold_seconds: e.hold_seconds, rest_seconds: e.rest_seconds, frequency: e.frequency, times_per_day: e.times_per_day, notes: e.notes,
  })))
  const [picking, setPicking] = useState(plan.exercises.length === 0)
  const [preview, setPreview] = useState<string | null>(null)

  const save = useMutation({
    mutationFn: () => api(`/clinic/care-plans/${plan.id}/exercises`, {
      method: 'PUT', clinicId, json: items.map(({ name: _n, dose_unit: _d, image: _i, ...rest }) => rest),
    }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['patient-file', patientId] })
      router.back()
    },
  })
  const add = (e: Exercise) => {
    if (items.some((i) => i.exercise_id === e.id)) return
    const seconds = e.dose_unit === 'seconds'
    setItems([...items, {
      exercise_id: e.id, name: e.name, dose_unit: e.dose_unit, image: e.media.find((m) => m.kind === 'image')?.url,
      sets: e.default_sets ?? 3, reps: seconds ? null : e.default_reps ?? 10, hold_seconds: seconds ? e.default_hold_seconds ?? 10 : null,
      rest_seconds: e.default_rest_seconds ?? 30, frequency: 'daily', times_per_day: 1, notes: null,
    }])
  }
  const update = (i: number, patch: Partial<Item>) => setItems(items.map((x, j) => (j === i ? { ...x, ...patch } : x)))
  const move = (i: number, d: number) => {
    const next = [...items]
    const [x] = next.splice(i, 1)
    next.splice(Math.max(0, Math.min(next.length, i + d)), 0, x)
    setItems(next)
  }

  return (
    <KeyboardAvoidingView style={{ flex: 1, backgroundColor: colors.canvas }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView contentContainerStyle={{ padding: 20, gap: 14 }} keyboardShouldPersistTaps="handled">
        <Text variant="title">Prescribe exercises</Text>
        <Text variant="caption">{plan.condition}{plan.stage ? ` · ${plan.stage}` : ''}</Text>

        <Text variant="eyebrow">Program · {items.length} exercise{items.length === 1 ? '' : 's'}</Text>
        {items.length === 0 && <Text>Add exercises from the library below.</Text>}
        {items.map((it, i) => (
          <Card key={it.exercise_id} style={{ gap: 10, padding: 14 }}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
              {it.image && (
                <Pressable onPress={() => setPreview(it.image!)} accessibilityLabel={`See ${it.name}`}>
                  <Image source={{ uri: it.image }} style={{ width: 48, height: 48, borderWidth: 1, borderColor: colors.line }} contentFit="cover" />
                </Pressable>
              )}
              <Text style={{ flex: 1, fontFamily: font.semibold, color: colors.ink }}>{i + 1}. {it.name}</Text>
              <Chip label="↑" onPress={() => move(i, -1)} disabled={i === 0} />
              <Chip label="↓" onPress={() => move(i, 1)} disabled={i === items.length - 1} />
              <Chip label="✕" onPress={() => setItems(items.filter((_, j) => j !== i))} />
            </View>
            <View style={{ flexDirection: 'row', gap: 8 }}>
              <Num label="Sets" value={it.sets} onChange={(v) => update(i, { sets: v ?? 1 })} />
              {it.dose_unit === 'seconds'
                ? <Num label="Hold (s)" value={it.hold_seconds} onChange={(v) => update(i, { hold_seconds: v, reps: null })} />
                : <Num label="Reps" value={it.reps} onChange={(v) => update(i, { reps: v, hold_seconds: null })} />}
              <Num label="Rest (s)" value={it.rest_seconds} onChange={(v) => update(i, { rest_seconds: v ?? 0 })} />
            </View>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
              {FREQ.map((f) => <Chip key={f.value} label={f.label} selected={it.frequency === f.value} onPress={() => update(i, { frequency: f.value })} />)}
            </View>
            <TextInput value={it.notes ?? ''} onChangeText={(v) => update(i, { notes: v || null })} placeholder="Note for the patient (optional)"
              placeholderTextColor={colors.subtle} style={{ borderWidth: 1, borderColor: colors.lineStrong, height: 44, paddingHorizontal: 12, fontFamily: font.medium, color: colors.ink }} />
          </Card>
        ))}

        {save.error && <ErrorText>{(save.error as Error).message}</ErrorText>}
        <Button title="Assign to patient app" onPress={() => save.mutate()} loading={save.isPending} />

        {picking
          ? <Library clinicId={clinicId} added={new Set(items.map((i) => i.exercise_id))} onAdd={add} onPreview={setPreview} />
          : <Button variant="ghost" title="+ Add exercises" onPress={() => setPicking(true)} />}
      </ScrollView>

      <Modal visible={!!preview} transparent animationType="fade" onRequestClose={() => setPreview(null)}>
        <Pressable onPress={() => setPreview(null)} style={{ flex: 1, backgroundColor: 'rgba(0,0,0,0.75)', justifyContent: 'center', padding: 20 }}>
          {preview && <Image source={{ uri: preview }} style={{ width: '100%', aspectRatio: 1, backgroundColor: '#fff' }} contentFit="contain" />}
          <Text style={{ color: '#fff', textAlign: 'center', marginTop: 12 }}>Tap to close</Text>
        </Pressable>
      </Modal>
    </KeyboardAvoidingView>
  )
}

function Library({ clinicId, added, onAdd, onPreview }: { clinicId: string; added: Set<string>; onAdd: (e: Exercise) => void; onPreview: (url: string) => void }) {
  const [q, setQ] = useState('')
  const [region, setRegion] = useState('')
  const search = useDeferredValue(q.trim())
  const regions = useQuery({ queryKey: ['exercise-regions'], queryFn: () => api<string[]>('/clinic/exercises/regions', { clinicId }) })
  const library = useQuery({
    queryKey: ['exercise-library', search, region],
    queryFn: () => api<Schemas['ExercisePage']>('/clinic/exercises', { clinicId, query: { q: search, body_region: region, limit: 60 } }),
  })
  return (
    <View style={{ gap: 10, marginTop: 8 }}>
      <Text variant="eyebrow">Exercise library{library.data ? ` · ${library.data.total}` : ''}</Text>
      <Field label="Search" value={q} onChangeText={setQ} placeholder="Knee, shoulder, squat…" autoCapitalize="none" />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
        <Chip label="All" selected={!region} onPress={() => setRegion('')} />
        {regions.data?.map((r) => <Chip key={r} label={cap(r)} selected={region === r} onPress={() => setRegion(r)} />)}
      </View>
      {library.isLoading ? <Loading /> : !library.data?.items.length ? <Text>No exercises match.</Text> : (
        <Card style={{ padding: 0 }}>
          {library.data.items.map((e, i) => {
            const picture = e.media.find((m) => m.kind === 'image')
            const isAdded = added.has(e.id)
            return (
              <View key={e.id}>
                {i > 0 && <Divider />}
                <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12, padding: 12 }}>
                  {picture ? (
                    <Pressable onPress={() => onPreview(picture.url)} accessibilityLabel={`See ${e.name}`}>
                      <Image source={{ uri: picture.url }} style={{ width: 56, height: 56, borderWidth: 1, borderColor: colors.line }} contentFit="cover" />
                    </Pressable>
                  ) : <View style={{ width: 56, height: 56, borderWidth: 1, borderColor: colors.line }} />}
                  <View style={{ flex: 1 }}>
                    <Text style={{ fontFamily: font.semibold, color: colors.ink }}>{e.name}</Text>
                    <Text variant="caption">{[cap(e.body_region), e.category].filter(Boolean).join(' · ')}</Text>
                  </View>
                  <Chip label={isAdded ? 'Added' : 'Add'} selected={!isAdded} disabled={isAdded} onPress={() => onAdd(e)} />
                </View>
              </View>
            )
          })}
        </Card>
      )}
    </View>
  )
}

function Num({ label, value, onChange }: { label: string; value: number | null | undefined; onChange: (v: number | null) => void }) {
  return (
    <View style={{ flex: 1 }}>
      <Field label={label} value={value == null ? '' : String(value)} keyboardType="number-pad" style={{ height: 44 }}
        onChangeText={(v) => { const d = v.replace(/\D/g, ''); onChange(d === '' ? null : Number(d)) }} />
    </View>
  )
}
