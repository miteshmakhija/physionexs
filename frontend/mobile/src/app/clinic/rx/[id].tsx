import { useQuery } from '@tanstack/react-query'
import { useLocalSearchParams } from 'expo-router'
import { View } from 'react-native'

import { DocumentView } from '@/components/DocumentView'
import { ErrorText, Loading } from '@/components/ui'
import { api, type Schemas } from '@/lib/api'
import { rxHtml } from '@/lib/documents'
import { useClinic } from '@/lib/useClinic'

export default function ClinicPrescription() {
  const { id } = useLocalSearchParams<{ id: string }>()
  const { clinicId } = useClinic()
  const rx = useQuery({ queryKey: ['rx', id], queryFn: () => api<Schemas['PrescriptionOut']>(`/clinic/prescriptions/${id}`, { clinicId }) })
  if (rx.isLoading) return <Loading />
  if (!rx.data) return <View style={{ padding: 20 }}><ErrorText>Prescription not found.</ErrorText></View>
  return <DocumentView html={rxHtml(rx.data)} title={`Prescription ${rx.data.rx_no}`} />
}
