import { Stack } from 'expo-router/stack'

import { colors, font } from '@shared/tokens'

export default function ClinicStack() {
  return (
    <Stack
      screenOptions={{
        headerShadowVisible: false,
        headerTintColor: colors.ink,
        headerTitleStyle: { fontFamily: font.semibold, fontSize: 15 },
        headerBackButtonDisplayMode: 'minimal',
        contentStyle: { backgroundColor: colors.canvas },
      }}
    >
      <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
      <Stack.Screen name="patient/[id]" options={{ title: 'Patient file' }} />
      <Stack.Screen name="patient/consult" options={{ title: 'Consultation' }} />
      <Stack.Screen name="patient/plan" options={{ title: 'Care plan' }} />
      <Stack.Screen name="patient/exercises" options={{ title: 'Exercises' }} />
      <Stack.Screen name="patient/medicines" options={{ title: 'Medicines & tests' }} />
      <Stack.Screen name="rx/[id]" options={{ title: 'Prescription' }} />
      <Stack.Screen name="invoice/[id]" options={{ title: 'Invoice' }} />
    </Stack>
  )
}
