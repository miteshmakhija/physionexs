// After `vite build`: keep the empty SPA shell as dist/spa.html (vercel.json serves it for every app route, and the
// API's /seo pages fill it per profile), then write the prerendered home page into dist/index.html, which Vercel
// serves for "/" only.
import { copyFileSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { fileURLToPath, pathToFileURL } from 'node:url'

const dist = fileURLToPath(new URL('../dist/', import.meta.url))
const ssr = fileURLToPath(new URL('../dist-ssr/', import.meta.url))

const shell = readFileSync(`${dist}index.html`, 'utf8')
const EMPTY_ROOT = '<div id="root"></div>'
if (!shell.includes(EMPTY_ROOT)) throw new Error('dist/index.html has no empty #root to fill')
copyFileSync(`${dist}index.html`, `${dist}spa.html`)

const { render } = await import(pathToFileURL(`${ssr}prerender.js`).href)
const html = render('/')
if (!html.includes('<h1')) throw new Error('prerendered home page has no <h1>')
writeFileSync(`${dist}index.html`, shell.replace(EMPTY_ROOT, `<div id="root">${html}</div>`))
rmSync(ssr, { recursive: true, force: true })
console.log(`prerendered / (${(html.length / 1024).toFixed(1)} kB) and wrote spa.html`)
