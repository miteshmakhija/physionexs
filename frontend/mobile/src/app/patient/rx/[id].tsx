import { useQuery } from '@tanstack/react-query'
import { useLocalSearchParams } from 'expo-router'
import { View } from 'react-native'

import { DocumentView } from '@/components/DocumentView'
import { ErrorText, Loading } from '@/components/ui'
import { api, type Schemas } from '@/lib/api'
import { rxHtml } from '@/lib/documents'

export default function MyPrescription() {
  const { id } = useLocalSearchParams<{ id: string }>()
  const list = useQuery({ queryKey: ['my-rx'], queryFn: () => api<Schemas['PrescriptionOut'][]>('/me/prescriptions') })
  if (list.isLoading) return <Loading />
  const rx = list.data?.find((r) => r.id === id)
  if (!rx) return <View style={{ padding: 20 }}><ErrorText>Prescription not found.</ErrorText></View>
  return <DocumentView html={rxHtml(rx)} title={`Prescription ${rx.rx_no}`} />
}
