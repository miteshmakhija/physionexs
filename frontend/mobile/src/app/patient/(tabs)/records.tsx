import { useQuery } from '@tanstack/react-query'
import { router } from 'expo-router'
import { Pressable, View } from 'react-native'

import { Card, Divider, Loading, Screen, Text } from '@/components/ui'
import { api, type Schemas } from '@/lib/api'
import { dayLabel, rupees, shortDate } from '@shared/format'
import { colors, font } from '@shared/tokens'

/** The patient's prescriptions and payment history; each opens as a document they can share or save as a PDF. */
export default function RecordsTab() {
  const rx = useQuery({ queryKey: ['my-rx'], queryFn: () => api<Schemas['PrescriptionOut'][]>('/me/prescriptions') })
  const invoices = useQuery({ queryKey: ['my-invoices'], queryFn: () => api<Schemas['InvoiceListItem'][]>('/me/invoices') })

  return (
    <Screen>
      <Text variant="title">My records</Text>

      <Text variant="eyebrow">Prescriptions</Text>
      {rx.isLoading ? <Loading /> : !rx.data?.length ? <Card><Text>No prescriptions yet. Your physio’s prescriptions appear here.</Text></Card> : (
        <Card style={{ padding: 0 }}>
          {rx.data.map((r, i) => {
            const s = r.snapshot as { clinic?: { name?: string }; diagnosis?: { condition?: string } }
            return (
              <View key={r.id}>
                {i > 0 && <Divider />}
                <Item title={s.diagnosis?.condition ?? r.rx_no} sub={`${r.rx_no} · ${s.clinic?.name ?? ''} · ${dayLabel(r.issued_at)}`}
                  onPress={() => router.push({ pathname: '/patient/rx/[id]', params: { id: r.id } })} />
              </View>
            )
          })}
        </Card>
      )}

      <Text variant="eyebrow">Payment history</Text>
      {invoices.isLoading ? <Loading /> : !invoices.data?.length ? <Card><Text>No payments yet.</Text></Card> : (
        <Card style={{ padding: 0 }}>
          {invoices.data.map((v, i) => (
            <View key={v.id}>
              {i > 0 && <Divider />}
              <Item title={v.service} sub={`${v.number} · ${shortDate(v.issued_on)}`} right={rupees(v.total_paise)} rightSub={v.status === 'paid' ? 'Paid' : v.status === 'void' ? 'Void' : 'Due'}
                onPress={() => router.push({ pathname: '/patient/invoice/[id]', params: { id: v.id } })} />
            </View>
          ))}
        </Card>
      )}
    </Screen>
  )
}

function Item({ title, sub, right, rightSub, onPress }: { title: string; sub: string; right?: string; rightSub?: string; onPress: () => void }) {
  return (
    <Pressable onPress={onPress} style={({ pressed }) => ({ flexDirection: 'row', alignItems: 'center', gap: 12, padding: 16, opacity: pressed ? 0.7 : 1 })}>
      <View style={{ flex: 1 }}>
        <Text style={{ fontFamily: font.semibold, color: colors.ink }}>{title}</Text>
        <Text variant="caption">{sub}</Text>
      </View>
      {right && (
        <View style={{ alignItems: 'flex-end' }}>
          <Text style={{ fontFamily: font.semibold, color: colors.ink }}>{right}</Text>
          {rightSub && <Text variant="eyebrow">{rightSub}</Text>}
        </View>
      )}
      <Text style={{ color: colors.subtle, fontSize: 18 }}>›</Text>
    </Pressable>
  )
}
