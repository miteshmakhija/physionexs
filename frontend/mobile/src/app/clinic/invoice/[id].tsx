import { useQuery } from '@tanstack/react-query'
import { useLocalSearchParams } from 'expo-router'
import { View } from 'react-native'

import { DocumentView } from '@/components/DocumentView'
import { ErrorText, Loading } from '@/components/ui'
import { api, type Schemas } from '@/lib/api'
import { invoiceHtml } from '@/lib/documents'
import { useClinic } from '@/lib/useClinic'

export default function ClinicInvoice() {
  const { id } = useLocalSearchParams<{ id: string }>()
  const { clinicId } = useClinic()
  const inv = useQuery({ queryKey: ['invoice', id], queryFn: () => api<Schemas['InvoiceOut']>(`/clinic/invoices/${id}`, { clinicId }) })
  if (inv.isLoading) return <Loading />
  if (!inv.data) return <View style={{ padding: 20 }}><ErrorText>Invoice not found.</ErrorText></View>
  return <DocumentView html={invoiceHtml(inv.data)} title={`Invoice ${inv.data.number}`} />
}
