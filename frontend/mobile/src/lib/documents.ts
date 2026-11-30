import * as Print from 'expo-print'
import * as Sharing from 'expo-sharing'

import type { Schemas } from '@/lib/api'
import { dayLabel, shortDate } from '@shared/format'

/**
 * Prescriptions and invoices as printable HTML: shown in a WebView, turned into a PDF on the phone (expo-print) and
 * shared through the system sheet (WhatsApp, email, Drive). Same layout as the website's RxDocument/InvoiceDocument.
 */

interface RxSnapshot {
  clinic: { name: string; logo_url?: string | null; phone?: string | null; email?: string | null; gstin?: string | null; address?: string | null }
  physio: { name: string; qualification?: string | null; registration_no?: string | null; council?: string | null }
  patient: { name: string; age?: number | null; sex?: string | null }
  diagnosis: { condition: string; detail?: string | null }
  assessment?: {
    title?: string | null; date: string; pain_score?: number | null; first_pain_score?: number | null
    complaints?: string | null; evaluation?: string | null; assessment?: string | null; treatment?: string | null
  } | null
  plan?: { goal?: string | null; sessions_planned?: number | null; ends_on?: string | null }
  medications: { name: string; dose?: string | null; frequency: string; timing?: string | null; duration?: string | null; instructions?: string | null }[]
  exercises: { name: string; detail: string; notes?: string | null }[]
  tests: string[]
  advice?: string | null
  next_review?: string | null
}

const esc = (s: unknown) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]!)
const lines = (s: string) => esc(s).replace(/\n/g, '<br>')
const when = (cond: unknown, html: () => string) => (cond ? html() : '')

const CSS = `
  * { box-sizing: border-box; }
  body { margin: 0; padding: 24px; font-family: -apple-system, Roboto, 'Helvetica Neue', Arial, sans-serif; font-size: 13px; line-height: 1.5; color: #141414; background: #fff; }
  .muted { color: #6b6b6b; } .small { font-size: 11.5px; }
  .eyebrow { font-size: 10.5px; font-weight: 600; letter-spacing: .09em; text-transform: uppercase; color: #6b6b6b; margin: 0 0 4px; }
  header { display: flex; justify-content: space-between; gap: 16px; border-bottom: 2px solid #141414; padding-bottom: 14px; }
  .right { text-align: right; }
  .mark { width: 52px; height: 52px; background: #141414; color: #fff; font-weight: 700; font-size: 20px; display: flex; align-items: center; justify-content: center; margin-bottom: 8px; }
  .logo { height: 56px; max-width: 200px; object-fit: contain; margin-bottom: 8px; }
  h1 { font-size: 18px; margin: 0; }
  section { padding: 12px 0; }
  .grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; border-bottom: 1px solid #ececed; }
  .bt { border-top: 1px solid #ececed; }
  table { width: 100%; border-collapse: collapse; }
  th { text-align: left; font-size: 10.5px; letter-spacing: .09em; text-transform: uppercase; color: #6b6b6b; border-bottom: 1px solid #141414; padding: 6px 4px 6px 0; }
  td { border-bottom: 1px solid #ececed; padding: 7px 4px 7px 0; vertical-align: top; }
  .num { text-align: right; font-variant-numeric: tabular-nums; }
  ol { margin: 0; padding-left: 18px; } li { margin: 3px 0; }
  footer { margin-top: 28px; border-top: 1px solid #ececed; padding-top: 12px; display: flex; justify-content: space-between; gap: 16px; font-size: 11.5px; color: #6b6b6b; }
  .sig { font-family: Georgia, serif; font-style: italic; font-size: 17px; color: #141414; }
  .totals { margin-left: auto; max-width: 260px; } .totals div { display: flex; justify-content: space-between; padding: 2px 0; }
  .total { border-top: 1px solid #141414; font-weight: 700; font-size: 15px; padding-top: 6px !important; }
`

function page(title: string, body: string) {
  return `<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>${esc(title)}</title><style>${CSS}</style></head><body>${body}</body></html>`
}

function clinicMark(name: string, logo?: string | null) {
  if (logo) return `<img class="logo" src="${esc(logo)}" alt="">`
  const initials = name.split(/[\s']+/).filter((w) => /^[A-Za-z]/.test(w)).slice(0, 2).map((w) => w[0].toUpperCase()).join('') || name.slice(0, 1).toUpperCase()
  return `<div class="mark">${esc(initials)}</div>`
}

const meta = (label: string, value: string) => `<div><p class="eyebrow">${esc(label)}</p><div>${esc(value)}</div></div>`
const block = (label: string, text?: string | null) => when(text, () => `<div style="margin-bottom:10px"><p class="eyebrow">${esc(label)}</p><div>${lines(text!)}</div></div>`)

export function rxHtml(rx: Schemas['PrescriptionOut']) {
  const s = rx.snapshot as unknown as RxSnapshot
  const a = s.assessment
  const sessions = [s.plan?.sessions_planned ? `${s.plan.sessions_planned} sessions` : null, s.plan?.ends_on ? `until ${shortDate(s.plan.ends_on)}` : null].filter(Boolean).join(' · ')
  const ageSex = [s.patient.age != null ? `${s.patient.age} yrs` : null, s.patient.sex].filter(Boolean).join(' · ') || '—'
  return page(`Prescription ${rx.rx_no}`, `
    <header>
      <div>${clinicMark(s.clinic.name, s.clinic.logo_url)}<h1>${esc(s.clinic.name)}</h1><div class="muted">Physiotherapy &amp; Rehabilitation</div></div>
      <div class="right"><b>${esc(s.physio.name)}</b>
        ${when(s.physio.qualification, () => `<div>${esc(s.physio.qualification)}</div>`)}
        ${when(s.physio.registration_no, () => `<div class="muted">Reg. No. ${esc(s.physio.registration_no)}${s.physio.council ? ` (${esc(s.physio.council)})` : ''}</div>`)}
      </div>
    </header>
    <section class="grid">${meta('Patient', s.patient.name)}${meta('Age / Sex', ageSex)}${meta('Rx No.', rx.rx_no)}${meta('Date', dayLabel(rx.issued_at))}</section>
    <section>
      <p class="eyebrow">Diagnosis</p>
      <div style="font-size:15px;font-weight:600">${esc(s.diagnosis.condition)}${when(s.diagnosis.detail, () => `<span class="muted" style="font-weight:400"> — ${esc(s.diagnosis.detail)}</span>`)}</div>
      ${when(a?.pain_score != null, () => `<div style="margin-top:6px">Pain score: <b>${a!.pain_score}/10</b>${a!.first_pain_score != null ? ` <span class="muted">(from ${a!.first_pain_score}/10 at first visit)</span>` : ''}</div>`)}
    </section>
    ${when(a && (a.complaints || a.evaluation || a.assessment), () => `<section class="bt">
      <p class="small muted">Clinical findings · ${esc(a!.title ?? 'Consultation')}, ${esc(shortDate(a!.date))}</p>
      ${block('Chief complaints & history', a!.complaints)}${block('Evaluation', a!.evaluation)}${block('Clinical assessment', a!.assessment)}
    </section>`)}
    ${when(s.plan?.goal || sessions || a?.treatment, () => `<section class="bt">
      <p class="eyebrow">Goals &amp; treatment plan</p>
      ${when(s.plan?.goal, () => `<div><span class="muted">Goals: </span>${esc(s.plan!.goal)}</div>`)}
      ${when(sessions, () => `<div><span class="muted">Plan: </span>${esc(sessions)}</div>`)}
      ${when(a?.treatment, () => `<div>${lines(a!.treatment!)}</div>`)}
    </section>`)}
    ${when(s.medications.length, () => `<section>
      <div style="font-size:20px;font-weight:700">℞</div>
      <table><thead><tr><th>Medicine</th><th>Dosage</th><th>Frequency</th><th>Duration</th></tr></thead><tbody>
      ${s.medications.map((m) => `<tr><td><b>${esc(m.name)}</b>${when(m.instructions, () => `<div class="small muted">${esc(m.instructions)}</div>`)}</td>
        <td>${esc(m.dose ?? '—')}</td><td>${esc(m.frequency)}${m.timing ? ` · ${esc(m.timing)}` : ''}</td><td>${esc(m.duration ?? '—')}</td></tr>`).join('')}
      </tbody></table></section>`)}
    ${when(s.exercises.length, () => `<section><p class="eyebrow">Prescribed exercises</p><ol>
      ${s.exercises.map((e) => `<li><b>${esc(e.name)}</b> — ${esc(e.detail)}${e.notes ? ` · ${esc(e.notes)}` : ''}</li>`).join('')}</ol></section>`)}
    ${when(s.tests.length, () => `<section><p class="eyebrow">Investigations</p><div>${esc(s.tests.join(' · '))}</div></section>`)}
    ${when(s.advice, () => `<section><p class="eyebrow">Advice</p><div>${lines(s.advice!)}</div>${when(s.next_review, () => `<div class="muted" style="margin-top:6px">Next review: ${esc(s.next_review)}</div>`)}</section>`)}
    <footer>
      <div>${when(s.clinic.address, () => `<div>${esc(s.clinic.address)}</div>`)}
        <div>${esc([s.clinic.phone, s.clinic.email, s.clinic.gstin ? `GSTIN ${s.clinic.gstin}` : null].filter(Boolean).join(' · '))}</div>
        <div style="margin-top:6px">Synced to the patient's app care plan.</div></div>
      <div class="right"><div class="sig">${esc(s.physio.name.replace(/^Dr\.?\s*/, ''))}</div><div>${esc(s.physio.name)}</div><div style="margin-top:8px">Powered by Physionexs</div></div>
    </footer>`)
}

export function invoiceHtml(inv: Schemas['InvoiceOut']) {
  const c = inv.clinic as { name: string; logo_url?: string | null; address?: string | null; phone?: string | null; email?: string | null; gstin?: string | null }
  const p = inv.patient as { name: string; phone?: string | null }
  const money = (v: number) => '₹' + (v / 100).toLocaleString('en-IN', { minimumFractionDigits: 2 })
  const status = inv.status === 'paid' ? 'Paid' : inv.status === 'void' ? 'Void' : 'Payment due'
  return page(`Invoice ${inv.number}`, `
    <header>
      <div>${clinicMark(c.name, c.logo_url)}<h1>${esc(c.name)}</h1><div class="muted">Physiotherapy &amp; Rehabilitation</div></div>
      <div class="right"><div style="font-size:20px;font-weight:700;letter-spacing:.12em">INVOICE</div><b>${esc(inv.number)}</b><p class="eyebrow" style="margin-top:6px">${status}</p></div>
    </header>
    <section class="grid">
      <div><p class="eyebrow">Billed to</p><b>${esc(p.name)}</b>${when(p.phone, () => `<div class="muted">${esc(p.phone)}</div>`)}</div>
      ${meta('Issue date', shortDate(inv.issued_on))}
      ${meta(inv.status === 'paid' ? 'Paid' : 'Due', inv.status === 'paid' ? (inv.paid_at ? dayLabel(inv.paid_at) : '—') : inv.due_on ? shortDate(inv.due_on) : 'On receipt')}
    </section>
    <section><table><thead><tr><th>Description</th><th class="num">Qty</th><th class="num">Rate</th><th class="num">Amount</th></tr></thead><tbody>
      ${inv.items.map((it) => `<tr><td><b>${esc(it.description)}</b>${when(it.detail, () => `<div class="small muted">${esc(it.detail)}</div>`)}</td>
        <td class="num">${it.quantity}</td><td class="num">${money(it.rate_paise)}</td><td class="num">${money(it.amount_paise)}</td></tr>`).join('')}
    </tbody></table></section>
    <div class="totals">
      <div><span class="muted">Subtotal</span><span>${money(inv.subtotal_paise)}</span></div>
      <div><span class="muted">GST</span><span>${inv.tax_paise ? money(inv.tax_paise) : 'Exempt · healthcare'}</span></div>
      <div class="total"><span>Total</span><span>${money(inv.total_paise)}</span></div>
      ${when(inv.paid_via, () => `<div class="small muted" style="justify-content:flex-end">Paid via ${esc(inv.paid_via!.toUpperCase())}</div>`)}
    </div>
    ${when(inv.notes, () => `<p class="muted" style="margin-top:16px">${lines(inv.notes!)}</p>`)}
    <footer>
      <div>${when(c.gstin, () => `<div>GSTIN ${esc(c.gstin)}</div>`)}${when(c.address, () => `<div>${esc(c.address)}</div>`)}
        <div>${esc([c.phone, c.email].filter(Boolean).join(' · '))}</div>
        <div style="margin-top:6px">Thank you for choosing ${esc(c.name)}. This is a computer-generated invoice.</div></div>
      <div class="right"><div>Authorised signatory</div><div style="margin-top:8px">Powered by Physionexs</div></div>
    </footer>`)
}

/** Make a PDF from the document and open the share sheet (WhatsApp, email, Files…). */
export async function sharePdf(html: string, title: string) {
  const { uri } = await Print.printToFileAsync({ html })
  if (!(await Sharing.isAvailableAsync())) throw new Error('Sharing isn’t available on this device')
  await Sharing.shareAsync(uri, { mimeType: 'application/pdf', dialogTitle: title, UTI: 'com.adobe.pdf' })
}
