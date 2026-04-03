import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import api from '@/lib/api'
import type { FixedCost } from '@/types'

export function useFixedCosts() {
  return useQuery({
    queryKey: ['fixed-costs'],
    queryFn: async () => {
      const { data } = await api.get<FixedCost[]>('/fixed-costs')
      return data
    },
  })
}

export function useFixedCost(id: number | undefined) {
  return useQuery({
    queryKey: ['fixed-costs', id],
    queryFn: async () => {
      const { data } = await api.get<FixedCost>(`/fixed-costs/${id}`)
      return data
    },
    enabled: !!id,
  })
}

export function useCreateFixedCost() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (formData: FormData) => {
      const { data } = await api.post<FixedCost>('/fixed-costs', formData, {
        headers: { 'Content-Type': undefined },
      })
      return data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['fixed-costs'] })
    },
  })
}

export function useUpdateFixedCost() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async ({
      id,
      ...body
    }: {
      id: number
      supplier_name?: string
      valid_from?: string
      valid_to?: string
      is_active?: boolean
    }) => {
      const { data } = await api.put<FixedCost>(`/fixed-costs/${id}`, body)
      return data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['fixed-costs'] })
    },
  })
}

export function useDeleteFixedCost() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (id: number) => {
      await api.delete(`/fixed-costs/${id}`)
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['fixed-costs'] })
    },
  })
}

export function useSyncFixedCosts() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async () => {
      const { data } = await api.post<{ synced: number; skipped: number; message: string }>(
        '/fixed-costs/sync'
      )
      return data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['invoices'] })
      queryClient.invalidateQueries({ queryKey: ['fixed-costs'] })
    },
  })
}
