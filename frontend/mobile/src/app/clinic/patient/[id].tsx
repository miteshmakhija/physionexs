import { useMutation, useQuery } from '@tanstack/react-query'
import { router, useLocalSearchParams } from 'expo-router'
import { Pressable, ScrollView, View } from 'react-native'

import { Avatar, Button, Card, Divider, ErrorText, Loading, Row, Text } from '@/components/ui'
import { api, type Schemas } from '@/lib/api'
import { useClinic } from '@/lib/useClinic'
import { dayLabel, rupees, shortDate } from '@shared/format'
import { colors, font } from '@shared/tokens'

const FREQ_LABEL: Record<string, string> = { daily: 'daily', alternate_days: 'alternate days', weekly_3x: '3× a week', weekly: 'weekly' }

export default function PatientFile() {
  const { id } = useLocalSearchParams<{ id: string }>()
  const { clinicId, isClinician } = useClinic()
  const q = useQuery({ queryKey: ['patient-file', id], queryFn: () => api<Schemas['PatientFileOut']>(`/clinic/patients/${id}`, { clinicId }) })
  const rx = useQuery({ queryKey: ['patient-rx', id], queryFn: () => api<Schemas['PrescriptionOut'][]>(`/clinic/patients/${id}/prescriptions`, { clinicId }) })
  const invoices = useQuery({ queryKey: ['patient-invoices', id], queryFn: () => api<Schemas['InvoiceListItem'][]>(`/clinic/invoices/patient/${id}`, { clinicId }) })
  const issue = useMutation({
    mutationFn: (planId: string) => api<Schemas['PrescriptionOut']>(`/clinic/care-plans/${planId}/prescriptions`, { method: 'POST', clinicId }),
    onSuccess: (r) => {
      void rx.refetch()
      router.push({ pathname: '/clinic/rx/[id]', params: { id: r.id } })
    },
  })
  if (q.isLoading) return <Loading />
  if (!q.data) return <Text style={{ padding: 20 }}>Patient not found.</Text>
  const p = q.data
  const plan = p.active_plan
  const bg = p.background
  const go = (pathname: '/clinic/patient/consult' | '/clinic/patient/plan' | '/clinic/patient/exercises' | '/clinic/patient/medicines', extra?: Record<string, string>) =>
    router.push({ pathname, params: { id: p.id, ...extra } })

  return (
    <ScrollView style={{ backgroundColor: colors.canvas }} contentContainerStyle={{ padding: 20, gap: 16 }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
        <Avatar name={p.full_name} size={52} />
        <View style={{ flex: 1 }}>
          <Text variant="title">{p.full_name}</Text>
          <Text variant="caption">{[p.age != null ? `${p.age} yrs` : null, p.sex, plan?.condition, p.has_app ? 'Uses the app' : null].filter(Boolean).join(' · ')}</Text>
        </View>
      </View>

      <View style={{ flexDirection: 'row', gap: 8 }}>
        <MiniStat label="Adherence" value={p.adherence_7d == null ? '—' : `${p.adherence_7d}%`} />
        <MiniStat label="Pain (VAS)" value={p.latest_pain == null ? '—' : `${p.latest_pain}/10`} />
        <MiniStat label="Sessions" value={plan?.sessions_planned ? `${p.sessions_done}/${plan.sessions_planned}` : String(p.sessions_done)} />
      </View>

      {isClinician && <Button title="Start consultation" onPress={() => go('/clinic/patient/consult')} />}

      <Card style={{ gap: 8 }}>
        <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
          <Text variant="eyebrow">Current plan</Text>
          {isClinician && <Link label={plan ? 'Edit plan' : 'Start plan'} onPress={() => go('/clinic/patient/plan')} />}
        </View>
        {plan ? (
          <>
            <Text variant="heading">{[plan.condition, plan.condition_detail].filter(Boolean).join(' — ')}{plan.stage ? ` · ${plan.stage}` : ''}</Text>
            {plan.goal && <Text>Goal: {plan.goal}</Text>}

            <Divider />
            <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
              <Text variant="label">Exercises · {plan.exercises.length}</Text>
              {isClinician && <Link label={plan.exercises.length ? 'Change' : '+ Assign'} onPress={() => go('/clinic/patient/exercises')} />}
            </View>
            {plan.exercises.map((e) => <Row key={e.id} label={e.name} value={`${e.sets}×${e.reps ?? `${e.hold_seconds}s`} · ${FREQ_LABEL[e.frequency] ?? e.frequency}`} />)}

            <Divider />
            <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
              <Text variant="label">Medicines & tests</Text>
              {isClinician && <Link label={plan.medications.length || plan.tests.length ? 'Change' : '+ Add'} onPress={() => go('/clinic/patient/medicines')} />}
            </View>
            {plan.medications.map((m) => <Row key={m.id} label={m.name} value={[m.frequency, m.duration_days ? `${m.duration_days} d` : null].filter(Boolean).join(' · ')} />)}
            {plan.tests.map((t) => <Row key={t.id} label={t.name} value={t.status === 'result_ready' ? 'Result ready' : 'Ordered'} />)}
            {!plan.medications.length && !plan.tests.length && <Text variant="caption">None.</Text>}

            {isClinician && (
              <>
                {issue.error && <ErrorText>{(issue.error as Error).message}</ErrorText>}
                <Button variant="leaf" title="Generate prescription" onPress={() => issue.mutate(plan.id)} loading={issue.isPending} />
              </>
            )}
          </>
        ) : <Text>No active plan.{isClinician ? ' Start one to prescribe exercises and medicines to the patient app.' : ''}</Text>}
      </Card>

      <Card style={{ gap: 8 }}>
        <Text variant="eyebrow">Visit history</Text>
        {p.consultations.length === 0 ? <Text>No notes yet.</Text> : p.consultations.map((c, i) => (
          <View key={c.id} style={{ gap: 2 }}>
            {i > 0 && <Divider />}
            <Text style={{ fontFamily: font.semibold, color: colors.ink, marginTop: i > 0 ? 8 : 0 }}>
              {c.title} · {dayLabel(c.created_at)}{c.signed_at ? '' : ' · Draft'}
              {c.red_flags.length > 0 && <Text style={{ color: colors.danger, fontFamily: font.semibold }}> · Red flag</Text>}
            </Text>
            <Text variant="caption">{c.physio_name}{c.pain_vas != null ? ` · Pain ${c.pain_vas}/10` : ''}</Text>
            {c.assessment && <Text>A: {c.assessment}</Text>}
            {c.plan && <Text>P: {c.plan}</Text>}
            {!c.signed_at && isClinician && <Link label="Continue draft" onPress={() => go('/clinic/patient/consult', { note: c.id })} />}
          </View>
        ))}
      </Card>

      <Card style={{ gap: 4 }}>
        <Text variant="eyebrow">Prescriptions</Text>
        {!rx.data?.length ? <Text>None issued yet.</Text> : rx.data.map((r, i) => (
          <View key={r.id}>
            {i > 0 && <Divider />}
            <ListLink title={r.rx_no} right={dayLabel(r.issued_at)} onPress={() => router.push({ pathname: '/clinic/rx/[id]', params: { id: r.id } })} />
          </View>
        ))}
      </Card>

      <Card style={{ gap: 4 }}>
        <Text variant="eyebrow">Invoices</Text>
        {!invoices.data?.length ? <Text>None issued yet.</Text> : invoices.data.map((v, i) => (
          <View key={v.id}>
            {i > 0 && <Divider />}
            <ListLink title={`${v.number} · ${v.service}`} sub={shortDate(v.issued_on)} right={`${rupees(v.total_paise)} · ${v.status === 'paid' ? 'Paid' : v.status === 'void' ? 'Void' : 'Due'}`}
              onPress={() => router.push({ pathname: '/clinic/invoice/[id]', params: { id: v.id } })} />
          </View>
        ))}
      </Card>

      <Card style={{ gap: 8 }}>
        <Text variant="eyebrow">Medical background</Text>
        {bg ? (
          <>
            {bg.past_history && <Text>{bg.past_history}</Text>}
            {!!bg.conditions?.length && <Row label="Conditions" value={bg.conditions.join(', ')} />}
            {!!bg.prior_medicines?.length && <Row label="Prior medicines" value={bg.prior_medicines.map((m) => m.name).join(', ')} />}
            {bg.core_strengths && <Row label="Core strengths" value={bg.core_strengths} />}
            {bg.weaknesses && <Row label="Weaknesses" value={bg.weaknesses} />}
          </>
        ) : <Text>Not recorded.</Text>}
      </Card>
    </ScrollView>
  )
}

function Link({ label, onPress }: { label: string; onPress: () => void }) {
  return (
    <Pressable onPress={onPress} hitSlop={8} accessibilityRole="button">
      <Text style={{ fontFamily: font.semibold, color: colors.ink, textDecorationLine: 'underline', fontSize: 13 }}>{label}</Text>
    </Pressable>
  )
}

function ListLink({ title, sub, right, onPress }: { title: string; sub?: string; right: string; onPress: () => void }) {
  return (
    <Pressable onPress={onPress} style={({ pressed }) => ({ flexDirection: 'row', alignItems: 'center', gap: 8, paddingVertical: 10, opacity: pressed ? 0.7 : 1 })}>
      <View style={{ flex: 1 }}>
        <Text style={{ fontFamily: font.semibold, color: colors.ink }} numberOfLines={1}>{title}</Text>
        {sub && <Text variant="caption">{sub}</Text>}
      </View>
      <Text variant="caption">{right}</Text>
      <Text style={{ color: colors.subtle, fontSize: 18 }}>›</Text>
    </Pressable>
  )
}

function MiniStat({ label, value }: { label: string; value: string }) {
  return (
    <View style={{ flex: 1, borderWidth: 1, borderColor: colors.line, padding: 12, gap: 4 }}>
      <Text variant="eyebrow">{label}</Text>
      <Text style={{ fontFamily: font.bold, fontSize: 18, color: colors.ink }}>{value}</Text>
    </View>
  )
}
