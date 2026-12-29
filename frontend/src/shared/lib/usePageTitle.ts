import { useEffect } from 'react'

export function usePageTitle(title: string): void {
  useEffect(() => {
    document.title = title ? `${title} · ORATHUM` : 'ORATHUM · Cada señal guarda una historia'
  }, [title])
}
