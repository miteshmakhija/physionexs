import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { router, useLocalSearchParams, useNavigation } from 'expo-router'
import { useCallback, useEffect, useRef, useState } from 'react'
import { AppState, KeyboardAvoidingView, Platform, ScrollView, View } from 'react-native'

import { Button, Chip, ErrorText, Field, Loading, Text } from '@/components/ui'
import { api, type Schemas } from '@/lib/api'
import { useClinic } from '@/lib/useClinic'
import { FORM_VERSION, needsScreening, type VisitType } from '@shared/assessment'
import { time } from '@shared/format'
import { colors } from '@shared/tokens'

type YesNo = 'yes' | 'no'
type RedFlagAction = 'referred' | 'medical_review'
type Note = Schemas['ConsultationOut']
interface SavedForm { visit_type?: VisitType; red_flags?: Record<string, YesNo>; red_flag_action?: RedFlagAction | null; red_flag_note?: string | null; sections?: Record<string, unknown> }

/**
 * SOAP note from the phone, with the mandatory red-flag screening. The full structured assessment lives in the web
 * console; a draft started there can be continued here (?note=<id>) and keeps its assessment sections and vitals.
 * Autosaves a draft every 30 seconds, when the app goes to the background and when leaving the screen.
 */
export default function Consult() {
  const { id, note } = useLocalSearchParams<{ id: string; note?: string }>()
  const { clinicId } = useClinic()
  const qc = useQueryClient()
  const file = useQuery({ queryKey: ['patient-file', id], queryFn: () => api<Schemas['PatientFileOut']>(`/clinic/patients/${id}`, { clinicId }) })
  const formDef = useQuery({ queryKey: ['assessment-form'], queryFn: () => api<Schemas['AssessmentFormOut']>('/clinic/assessment-form', { clinicId }), staleTime: Infinity })

  if (file.isLoading || formDef.isLoading) return <Loading />
  if (!file.data || !formDef.data) return <View style={{ padding: 20 }}><ErrorText>Couldn’t load this patient. Go back and try again.</ErrorText></View>
  const draft = note ? file.data.consultations.find((c) => c.id === note && !c.signed_at) : undefined
  return <NoteForm key={draft?.id ?? 'new'} id={id} clinicId={clinicId} draft={draft} firstVisit={file.data.consultations.filter((c) => c.signed_at).length === 0}
    formDef={formDef.data} onChanged={() => void qc.invalidateQueries({ queryKey: ['patient-file', id] })} />
}

function NoteForm({ id, clinicId, draft, firstVisit, formDef, onChanged }: {
  id: string; clinicId: string; draft?: Note; firstVisit: boolean; formDef: Schemas['AssessmentFormOut']; onChanged: () => void
}) {
  const saved = (draft?.assessment_form ?? {}) as SavedForm
  const [noteId, setNoteId] = useState<string | null>(draft?.id ?? null)
  const [visitType, setVisitType] = useState<VisitType>(saved.visit_type ?? (firstVisit ? 'initial' : 'follow_up'))
  const [flags, setFlags] = useState<Record<string, YesNo>>(saved.red_flags ?? {})
  const [action, setAction] = useState<RedFlagAction | null>(saved.red_flag_action ?? null)
  const [soap, setSoap] = useState({ subjective: draft?.subjective ?? '', objective: draft?.objective ?? '', assessment: draft?.assessment ?? '', plan: draft?.plan ?? '' })
  const [pain, setPain] = useState<number | null>(draft?.pain_vas ?? null)
  const [savedAt, setSavedAt] = useState<Date | null>(null)
  const screening = needsScreening(visitType)
  const unanswered = formDef.red_flags.filter((f) => !flags[f.code]).length
  const positive = formDef.red_flags.filter((f) => flags[f.code] === 'yes')
  const signBlock = !screening ? null
    : unanswered ? `Answer all red-flag questions to sign (${unanswered} left).`
    : positive.length && !action ? 'Record the referral or medical review to sign.'
    : null

  // Everything the note saves, as one string: autosave runs only when it differs from what was last saved.
  const snapshot = JSON.stringify({ visitType, flags, action, soap, pain })
  const [savedSnapshot, setSavedSnapshot] = useState(snapshot) // an untouched new note is never saved
  const signed = useRef(false)
  const save = useMutation({
    mutationFn: ({ sign }: { sign: boolean; snap: string; auto?: boolean }) => {
      const json = {
        ...soap, pain_vas: pain, sign,
        vitals: draft?.vitals ?? {}, // a draft from the web keeps its vitals
        assessment_form: {
          version: FORM_VERSION, visit_type: visitType, red_flags: flags, red_flag_action: positive.length ? action : null,
          red_flag_note: positive.length ? saved.red_flag_note ?? null : null, sections: saved.sections ?? {},
        },
      }
      return noteId
        ? api<Note>(`/clinic/consultations/${noteId}`, { method: 'PUT', clinicId, json })
        : api<Note>(`/clinic/patients/${id}/consultations`, { method: 'POST', clinicId, json })
    },
    onSuccess: (n, { sign, snap, auto }) => {
      setNoteId(n.id)
      setSavedSnapshot(snap)
      latest.current.saved = snap // router.back() below fires beforeRemove before the next render
      setSavedAt(new Date())
      onChanged()
      if (sign) signed.current = true
      if (!auto) router.back()
    },
  })

  const latest = useRef({ snapshot, saved: savedSnapshot, pending: save.isPending, mutate: save.mutate })
  useEffect(() => {
    latest.current = { snapshot, saved: savedSnapshot, pending: save.isPending, mutate: save.mutate }
  })
  const autosave = useCallback(() => {
    const l = latest.current
    if (signed.current || l.pending || l.snapshot === l.saved) return
    l.mutate({ sign: false, snap: l.snapshot, auto: true })
  }, [])
  const navigation = useNavigation()
  useEffect(() => {
    const timer = setInterval(autosave, 30_000)
    const app = AppState.addEventListener('change', (s) => s !== 'active' && autosave())
    const leave = navigation.addListener('beforeRemove', autosave) // back button or swipe: keep what was typed as a draft
    return () => {
      clearInterval(timer)
      app.remove()
      leave()
    }
  }, [autosave, navigation])

  const set = (k: keyof typeof soap) => (v: string) => setSoap({ ...soap, [k]: v })
  const tall = { height: 80, textAlignVertical: 'top' as const, paddingTop: 12 }
  const status = save.isPending && save.variables?.auto ? 'Saving…'
    : snapshot !== savedSnapshot ? (savedAt ? `Unsaved changes · last saved ${time(savedAt.toISOString())}` : 'Saves as a draft automatically')
    : savedAt ? `Draft saved ${time(savedAt.toISOString())}` : draft ? 'Draft' : ''

  return (
    <KeyboardAvoidingView style={{ flex: 1, backgroundColor: colors.canvas }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView contentContainerStyle={{ padding: 20, gap: 14 }} keyboardShouldPersistTaps="handled">
        {!!status && <Text variant="caption">{status}</Text>}
        {!!saved.sections && Object.keys(saved.sections).length > 0 && (
          <Text variant="caption">This draft has a structured assessment from the web console; it’s kept as it is.</Text>
        )}
        <Text variant="label">Assessment type</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
          {formDef.visit_types.map((v) => <Chip key={v.code} label={v.label} selected={visitType === v.code} onPress={() => setVisitType(v.code as VisitType)} />)}
        </View>

        {screening && (
          <View style={{ borderWidth: 1, borderColor: positive.length ? colors.danger : colors.line, padding: 14, gap: 10 }}>
            <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
              <Text variant="label">Red-flag screening · required</Text>
              {unanswered > 0 && (
                <Chip label="Rest No" onPress={() => setFlags(Object.fromEntries(formDef.red_flags.map((f) => [f.code, flags[f.code] ?? 'no'])))} />
              )}
            </View>
            {formDef.red_flags.map((f) => (
              <View key={f.code} style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
                <Text style={{ flex: 1, color: flags[f.code] === 'yes' ? colors.danger : colors.ink }}>{f.label}</Text>
                <View style={{ flexDirection: 'row', gap: 6 }}>
                  {(['yes', 'no'] as const).map((a) => <Chip key={a} label={a === 'yes' ? 'Yes' : 'No'} selected={flags[f.code] === a} onPress={() => setFlags({ ...flags, [f.code]: a })} />)}
                </View>
              </View>
            ))}
            {unanswered === 0 && positive.length === 0 && <Text style={{ color: colors.leafDark }}>No red flags identified.</Text>}
            {positive.length > 0 && (
              <>
                <Text style={{ color: colors.danger }}>Red flag identified. Referral or medical review is required.</Text>
                <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
                  {formDef.red_flag_actions.map((a) => <Chip key={a.code} label={a.label} selected={action === a.code} onPress={() => setAction(a.code as RedFlagAction)} />)}
                </View>
              </>
            )}
          </View>
        )}

        <Field label="S — Subjective" value={soap.subjective} onChangeText={set('subjective')} multiline style={tall} />
        <Field label="O — Objective" value={soap.objective} onChangeText={set('objective')} multiline style={tall} />
        <Field label="A — Assessment" value={soap.assessment} onChangeText={set('assessment')} />
        <Field label="P — Plan" value={soap.plan} onChangeText={set('plan')} multiline style={tall} />
        <Text variant="label">Pain (VAS)</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
          {Array.from({ length: 11 }, (_, n) => <Chip key={n} label={String(n)} selected={pain === n} onPress={() => setPain(n)} />)}
        </View>
        {save.error && <ErrorText>{(save.error as Error).message}</ErrorText>}
        {signBlock && <Text style={{ color: colors.danger }}>{signBlock}</Text>}
        <Button title="Save & sign" onPress={() => save.mutate({ sign: true, snap: snapshot })} disabled={!!signBlock} loading={save.isPending && save.variables?.sign === true} />
        <Button variant="ghost" title="Save draft" onPress={() => save.mutate({ sign: false, snap: snapshot })} loading={save.isPending && save.variables?.sign === false && !save.variables.auto} />
      </ScrollView>
    </KeyboardAvoidingView>
  )
}
