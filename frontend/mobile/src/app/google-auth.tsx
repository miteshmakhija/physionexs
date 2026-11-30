import { Redirect } from 'expo-router'

/** Google's reply comes back on physionexs://google-auth; GoogleButton reads it. If the link opens the app on its own, go home. */
export default function GoogleAuthReturn() {
  return <Redirect href="/" />
}
