import { useState } from 'react'
import { KeyboardAvoidingView, Platform } from 'react-native'

import { useSession } from '@/auth/session'
import { Button, Card, ErrorText, Field, Screen, Text } from '@/components/ui'
import { api, applyTokens, type TokenOut } from '@/lib/api'

/**
 * Shown straight after signing in with a temporary password (set by the clinic owner). The API allows nothing else
 * until a new password is chosen; on success the new session replaces this one and the app opens as usual.
 */
export default function ChangePassword() {
  const { logout } = useSession()
  const [f, setF] = useState({ current: '', next: '', confirm: '' })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const set = (k: keyof typeof f) => (v: string) => setF({ ...f, [k]: v })

  const submit = async () => {
    if (f.next !== f.confirm) return setError('The two new passwords don’t match.')
    setBusy(true)
    setError(null)
    try {
      const tokens = await api<TokenOut>('/auth/password/change', { method: 'POST', json: { current_password: f.current, new_password: f.next } })
      await applyTokens(tokens)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Something went wrong')
    } finally {
      setBusy(false)
    }
  }

  return (
    <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <Screen>
        <Card style={{ gap: 16, marginTop: 24 }}>
          <Text variant="title">Choose your password</Text>
          <Text variant="caption">You signed in with a temporary password from your clinic. Choose your own to continue.</Text>
          {error && <ErrorText>{error}</ErrorText>}
          <Field label="Temporary password" value={f.current} onChangeText={set('current')} secureTextEntry autoComplete="current-password" textContentType="password" />
          <Field label="New password" hint="At least 8 characters." value={f.next} onChangeText={set('next')} secureTextEntry autoComplete="new-password" textContentType="newPassword" />
          <Field label="Repeat new password" value={f.confirm} onChangeText={set('confirm')} secureTextEntry autoComplete="new-password" textContentType="newPassword" />
          <Button title="Save and continue" onPress={submit} loading={busy} />
          <Button variant="ghost" title="Sign out" onPress={() => void logout()} />
        </Card>
      </Screen>
    </KeyboardAvoidingView>
  )
}
