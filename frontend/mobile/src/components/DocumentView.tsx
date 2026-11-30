import * as Print from 'expo-print'
import { useState } from 'react'
import { View } from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'
import { WebView } from 'react-native-webview'

import { Button, ErrorText } from '@/components/ui'
import { sharePdf } from '@/lib/documents'
import { colors } from '@shared/tokens'

/** A prescription or invoice as it prints, with "Share PDF" (WhatsApp, email…) and "Print" underneath. */
export function DocumentView({ html, title }: { html: string; title: string }) {
  const insets = useSafeAreaInsets()
  const [busy, setBusy] = useState<'share' | 'print' | null>(null)
  const [error, setError] = useState<string | null>(null)
  const run = (kind: 'share' | 'print') => async () => {
    setBusy(kind)
    setError(null)
    try {
      if (kind === 'share') await sharePdf(html, title)
      else await Print.printAsync({ html })
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Something went wrong')
    } finally {
      setBusy(null)
    }
  }
  return (
    <View style={{ flex: 1, backgroundColor: colors.canvas }}>
      <WebView originWhitelist={['*']} source={{ html }} style={{ flex: 1, backgroundColor: '#fff' }} setSupportMultipleWindows={false} />
      <View style={{ padding: 16, paddingBottom: 16 + insets.bottom, gap: 8, borderTopWidth: 1, borderTopColor: colors.line, backgroundColor: colors.surface }}>
        {error && <ErrorText>{error}</ErrorText>}
        <Button title="Share PDF" onPress={run('share')} loading={busy === 'share'} />
        <Button variant="ghost" title="Print" onPress={run('print')} loading={busy === 'print'} />
      </View>
    </View>
  )
}
