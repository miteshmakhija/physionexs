import { useQuery } from '@tanstack/react-query'
import { useLocalSearchParams } from 'expo-router'
import { View } from 'react-native'

import { DocumentView } from '@/components/DocumentView'
import { ErrorText, Loading } from '@/components/ui'
import { api, type Schemas } from '@/lib/api'
import { invoiceHtml } from '@/lib/documents'

export default function MyInvoice() {
  const { id } = useLocalSearchParams<{ id: string }>()
  const inv = useQuery({ queryKey: ['my-invoice', id], queryFn: () => api<Schemas['InvoiceOut']>(`/me/invoices/${id}`) })
  if (inv.isLoading) return <Loading />
  if (!inv.data) return <View style={{ padding: 20 }}><ErrorText>Invoice not found.</ErrorText></View>
  return <DocumentView html={invoiceHtml(inv.data)} title={`Invoice ${inv.data.number}`} />
}
