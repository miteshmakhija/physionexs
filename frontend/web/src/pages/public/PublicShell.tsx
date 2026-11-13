import { useEffect } from 'react'
import { Link, Navigate, Outlet, useLocation } from 'react-router'

import { homePathFor, useAuth } from '@/auth/AuthProvider'
import { SupportFooter } from '@/components/Support'
import { Logo } from '@/components/ui'

/** Where the directory pages live: inside the patient app (/app/…) or public (/find, /physios/…, /clinics/…). */
export function useDirectoryBase(): '' | '/app' {
  return useLocation().pathname.startsWith('/app/') ? '/app' : ''
}

/** Sets the browser tab and search-result title for a page. */
export function usePageTitle(title: string | null | undefined) {
  useEffect(() => {
    if (!title) return
    const previous = document.title
    document.title = `${title} · Physionexs`
    return () => {
      document.title = previous
    }
  }, [title])
}

/** Public directory: anyone can search physios and see profiles and clinics; booking asks them to sign in. */
export default function PublicShell() {
  const { me } = useAuth()
  const { pathname, search } = useLocation()
  // Signed-in patients get the same page inside their app, with their navigation.
  if (me?.role === 'patient') return <Navigate to={`/app${pathname}${search}`} replace />

  return (
    <div className="flex min-h-dvh flex-col bg-canvas">
      <header className="mx-auto flex w-full max-w-6xl items-center justify-between gap-6 border-b border-line px-4 py-5 sm:px-6">
        <Link to="/" aria-label="Physionexs home"><Logo className="h-9" /></Link>
        <nav className="flex items-center gap-5" aria-label="Main">
          <Link to="/find" className="eyebrow !text-ink hover:underline">Find a physio</Link>
          <Link to={me ? homePathFor(me) : '/signin'} className="eyebrow !text-ink hover:underline">{me ? 'My console' : 'Sign in'}</Link>
        </nav>
      </header>
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 pb-16 pt-8 sm:px-6">
        <Outlet />
      </main>
      <SupportFooter />
    </div>
  )
}
