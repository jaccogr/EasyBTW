import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, useCallback, useRef } from 'react'
import api from '@/lib/api'
import type { Portal, PortalTemplate } from '@/types'

function mapPortal(p: any): Portal {
  return {
    id: String(p.id),
    name: p.name,
    login_url: p.login_url,
    is_active: p.is_active,
    last_scrape_at: p.last_scrape_at,
    last_scrape_status: p.last_scrape_status,
    scrape_interval_days: p.scrape_interval_days,
    instructions: p.instructions || [],
    created_at: p.created_at,
    updated_at: p.updated_at,
  }
}

export function usePortals() {
  return useQuery({
    queryKey: ['portals'],
    queryFn: async () => {
      const { data } = await api.get('/portals')
      return (data as any[]).map(mapPortal)
    },
  })
}

export function usePortal(id: string | undefined) {
  return useQuery({
    queryKey: ['portals', id],
    queryFn: async () => {
      const { data } = await api.get(`/portals/${id}`)
      return mapPortal(data)
    },
    enabled: !!id,
  })
}

export function usePortalTemplates() {
  return useQuery({
    queryKey: ['portals', 'templates'],
    queryFn: async () => {
      const { data } = await api.get<PortalTemplate[]>('/portals/templates')
      return data
    },
  })
}

export function useCreatePortal() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (portal: {
      name: string
      login_url: string
      username: string
      password: string
      scrape_interval_days?: number
      instructions?: any[]
    }) => {
      const { data } = await api.post('/portals', portal)
      return mapPortal(data)
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['portals'] })
    },
  })
}

export function useUpdatePortal() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async ({ id, ...portal }: { id: string } & Record<string, any>) => {
      const { data } = await api.put(`/portals/${id}`, portal)
      return mapPortal(data)
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['portals'] })
    },
  })
}

export function useDeletePortal() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/portals/${id}`)
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['portals'] })
    },
  })
}

export function useScanPortal() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (id: string) => {
      await api.post(`/portals/${id}/scrape`)
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ['portals'] })
    },
  })
}

export function useTestPortal() {
  return useMutation({
    mutationFn: async (id: string) => {
      const { data } = await api.post<{ success: boolean; message: string }>(`/portals/${id}/test`)
      return data
    },
  })
}

export interface ScrapeLog {
  id: number
  portal_id: number
  started_at: string
  completed_at: string | null
  status: string
  steps_completed: number
  total_steps: number | null
  invoices_found: number
  error_message: string | null
}

/**
 * Poll scrape status for one or more portals until all are done.
 * Returns a promise that resolves with final statuses.
 */
export function usePollScrapeStatus() {
  const queryClient = useQueryClient()
  const [isPolling, setIsPolling] = useState(false)
  const abortRef = useRef(false)

  const pollUntilDone = useCallback(async (
    portalIds: string[],
    onProgress?: (results: Map<string, ScrapeLog>) => void,
  ): Promise<Map<string, ScrapeLog>> => {
    if (portalIds.length === 0) return new Map()

    setIsPolling(true)
    abortRef.current = false
    const results = new Map<string, ScrapeLog>()
    const maxPolls = 100 // 5 minutes at 3s intervals

    for (let i = 0; i < maxPolls; i++) {
      if (abortRef.current) break

      await new Promise(r => setTimeout(r, 3000))
      if (abortRef.current) break

      const pending = portalIds.filter(id => {
        const existing = results.get(id)
        return !existing || existing.status === 'running'
      })

      const statuses = await Promise.all(
        pending.map(id =>
          api.get<ScrapeLog>(`/portals/${id}/scrape/latest`)
            .then(r => ({ id, log: r.data }))
            .catch(() => ({ id, log: null }))
        )
      )

      for (const { id, log } of statuses) {
        if (log) results.set(id, log)
      }

      onProgress?.(results)

      const allDone = portalIds.every(id => {
        const log = results.get(id)
        return log && log.status !== 'running'
      })

      if (allDone) break
    }

    setIsPolling(false)
    queryClient.invalidateQueries({ queryKey: ['portals'] })
    return results
  }, [queryClient])

  const abort = useCallback(() => {
    abortRef.current = true
  }, [])

  return { pollUntilDone, isPolling, abort }
}
