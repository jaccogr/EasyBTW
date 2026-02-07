import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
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
