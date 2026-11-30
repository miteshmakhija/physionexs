import * as Crypto from 'expo-crypto'
import { router } from 'expo-router'
import * as WebBrowser from 'expo-web-browser'
import { useEffect, useState } from 'react'
import { ActivityIndicator, Pressable, StyleSheet, View } from 'react-native'
import Svg, { Path } from 'react-native-svg'

import { ErrorText, Text } from '@/components/ui'
import { api, ApiError, applyTokens, type Schemas, type TokenOut } from '@/lib/api'
import { colors, font } from '@shared/tokens'

/**
 * "Continue with Google" for patients. It reuses the website's Google client and its registered redirect page: Google
 * returns to <web>/auth/google/callback, which sees the `app.` state and hands the reply to physionexs://google-auth.
 * PKCE ties the code to this phone, so a code caught on the way back is useless to anyone else.
 */
const WEB = (process.env.EXPO_PUBLIC_WEB_URL ?? 'https://physionexs-web.vercel.app').replace(/\/$/, '')
const REDIRECT_URI = `${WEB}/auth/google/callback`
const RETURN_URL = 'physionexs://google-auth'

const base64url = (b64: string) => b64.replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
const randomString = (bytes: number) => base64url(btoa(String.fromCharCode(...Crypto.getRandomBytes(bytes))))

export function GoogleButton() {
  const [clientId, setClientId] = useState<string | null | undefined>(undefined)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api<Schemas['AuthConfigOut']>('/platform/auth-config').then((c) => setClientId(c.google_client_id ?? null), () => setClientId(null))
  }, [])
  if (clientId === null) return null // Google sign-in isn't set up on the server

  const start = async () => {
    if (!clientId) return
    setBusy(true)
    setError(null)
    try {
      const state = `app.${randomString(24)}`
      const verifier = randomString(48)
      const challenge = base64url(await Crypto.digestStringAsync(Crypto.CryptoDigestAlgorithm.SHA256, verifier, { encoding: Crypto.CryptoEncoding.BASE64 }))
      const params = new URLSearchParams({
        client_id: clientId, redirect_uri: REDIRECT_URI, response_type: 'code', scope: 'openid email profile',
        state, prompt: 'select_account', code_challenge: challenge, code_challenge_method: 'S256',
      })
      const result = await WebBrowser.openAuthSessionAsync(`https://accounts.google.com/o/oauth2/v2/auth?${params}`, RETURN_URL)
      if (result.type !== 'success') return // closed or cancelled
      const back = new URL(result.url).searchParams
      if (back.get('error')) return setError('Google sign-in was cancelled.')
      if (back.get('state') !== state || !back.get('code')) return setError('This sign-in has expired. Please try again.')
      const tokens = await api<TokenOut>('/auth/google', {
        method: 'POST', json: { code: back.get('code'), redirect_uri: REDIRECT_URI, intent: 'patient', code_verifier: verifier },
      })
      await applyTokens(tokens)
      router.replace('/')
    } catch (e) {
      const totp = e instanceof ApiError && (e.detail as { code?: string } | null)?.code === 'totp_required'
      setError(totp ? 'This account uses two-factor authentication. Sign in with your email and password.' : e instanceof Error ? e.message : 'Google sign-in failed.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <View style={{ gap: 8 }}>
      <Pressable accessibilityRole="button" onPress={start} disabled={busy || !clientId}
        style={({ pressed }) => [styles.button, { opacity: !clientId ? 0.6 : pressed ? 0.85 : 1 }]}>
        {busy ? <ActivityIndicator color={colors.ink} /> : (
          <>
            <Svg viewBox="0 0 48 48" width={20} height={20}>
              <Path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z" />
              <Path fill="#FF3D00" d="m6.3 14.7 6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z" />
              <Path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z" />
              <Path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z" />
            </Svg>
            <Text style={styles.label}>Continue with Google</Text>
          </>
        )}
      </Pressable>
      {error && <ErrorText>{error}</ErrorText>}
    </View>
  )
}

const styles = StyleSheet.create({
  button: {
    height: 48, borderRadius: 8, borderWidth: 1, borderColor: colors.line, backgroundColor: '#fff',
    flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 12,
  },
  label: { fontFamily: font.bold, fontSize: 15, color: colors.ink },
})
