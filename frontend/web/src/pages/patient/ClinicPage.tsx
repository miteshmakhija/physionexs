import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useParams } from 'react-router'

import { ClinicMark } from '@/components/clinical'
import { cx, Spinner } from '@/components/ui'
import { api, type Schemas } from '@/lib/api'
import { PhysioRow } from '@/pages/patient/FindPhysio'
import { useDirectoryBase, usePageTitle } from '@/pages/public/PublicShell'

const GENERAL = 'General physiotherapy'

/** A clinic's public page: its branches and its physios, grouped by speciality. */
export default function ClinicPage() {
  const { id } = useParams()
  const q = useQuery({ queryKey: ['clinic-public', id], queryFn: () => api<Schemas['ClinicPublicOut']>(`/clinics/${id}`) })
  const [only, setOnly] = useState('')
  const base = useDirectoryBase()
  const city = q.data?.branches[0]?.city
  usePageTitle(q.data && `${q.data.name}${city ? `, ${city}` : ''}: physiotherapists`)

  if (q.isLoading) return <div className="grid place-items-center py-20 text-muted"><Spinner /></div>
  if (q.isError || !q.data) return <p className="py-10 text-danger">{(q.error as Error)?.message ?? 'Clinic not found'}</p>
  const c = q.data

  // One group per listed speciality that someone here practises, in the list's order; everyone else under "General".
  const groups = c.specialities
    .map((s) => ({ name: s, physios: c.physios.filter((p) => p.specializations.includes(s)) }))
    .filter((g) => g.physios.length > 0)
  const general = c.physios.filter((p) => !p.specializations.some((s) => c.specialities.includes(s)))
  if (general.length) groups.push({ name: GENERAL, physios: general })
  // "All" lists each physio once; a speciality chip narrows to the physios who practise it.
  const shown = only ? groups.find((g) => g.name === only)?.physios ?? [] : c.physios

  return (
    <div className="max-w-4xl">
      <Link to={`${base}/find`} className="eyebrow hover:underline">← Find a physio</Link>
      <header className="mt-6 flex flex-wrap items-start gap-5">
        <ClinicMark name={c.name} logoUrl={c.logo_url} size="sm" />
        <div className="min-w-0 flex-1">
          <h1 className="text-[28px] font-bold tracking-[-0.02em]">{c.name}</h1>
          <p className="text-[14px] text-muted">
            {c.physios.length} physio{c.physios.length === 1 ? '' : 's'}
            {groups.length > 1 ? ` · ${groups.length} specialities` : ''}
            {c.phone && <> · <a href={`tel:${c.phone}`} className="text-ink underline">{c.phone}</a></>}
          </p>
        </div>
      </header>

      {c.branches.length > 0 && (
        <section className="mt-8 grid gap-4 border-t border-line pt-5 sm:grid-cols-2">
          {c.branches.map((b) => (
            <div key={b.id} className="text-[14px]">
              <p className="font-semibold">{b.name}</p>
              <p className="text-muted">{[b.address, b.area, b.city].filter(Boolean).join(', ')}</p>
              {b.hours && <p className="text-ink-2">{b.hours}</p>}
            </div>
          ))}
        </section>
      )}

      {c.physios.length === 0 ? (
        <p className="mt-10 border-y border-line py-10 text-center text-[14px] text-muted">No physios are taking bookings here yet.</p>
      ) : (
        <>
          {groups.length > 1 && (
            <nav aria-label="Specialities" className="mt-8 flex flex-wrap gap-1.5">
              {[{ name: '', label: 'All' }, ...groups.map((g) => ({ name: g.name, label: `${g.name} · ${g.physios.length}` }))].map((x) => (
                <button key={x.name || 'all'} type="button" aria-pressed={only === x.name} onClick={() => setOnly(x.name)}
                  className={cx('min-h-8 border px-3 text-[13px]', only === x.name ? 'border-ink bg-ink text-white' : 'border-line-strong text-ink-2 hover:border-ink')}>
                  {x.label}
                </button>
              ))}
            </nav>
          )}
          <section className="mt-8">
            <h2 className="eyebrow">{only ? `${only} · ${shown.length}` : `All physios · ${shown.length}`}</h2>
            <ul className="mt-2 divide-y divide-line border-y border-line">
              {shown.map((p) => <li key={p.id}><PhysioRow p={p} /></li>)}
            </ul>
          </section>
        </>
      )}
    </div>
  )
}
