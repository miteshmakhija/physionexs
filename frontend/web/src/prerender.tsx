// Build-time render of the home page to static HTML (see scripts/prerender.mjs), so crawlers and link previews see
// the real content instead of an empty #root. main.tsx's createRoot replaces this markup when the app boots.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToString } from 'react-dom/server'
import { StaticRouter } from 'react-router'

import Landing from '@/pages/public/Landing'

export function render(url: string): string {
  const queryClient = new QueryClient({ defaultOptions: { queries: { enabled: false } } })
  return renderToString(
    <QueryClientProvider client={queryClient}>
      <StaticRouter location={url}>
        <Landing />
      </StaticRouter>
    </QueryClientProvider>,
  )
}
