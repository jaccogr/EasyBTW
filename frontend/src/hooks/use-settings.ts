import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import api from '@/lib/api'
import type { Settings, DashboardStats, AppSetupStatus, CaptchaConfig } from '@/types'

export function useSettings() {
  return useQuery({
    queryKey: ['settings'],
    queryFn: async () => {
      const { data } = await api.get<Settings>('/settings')
      return data
    },
  })
}

export function useUpdateSettings() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (settings: Partial<Settings>) => {
      const { data } = await api.put<Settings>('/settings', settings)
      return data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['settings'] })
    },
  })
}

export function useDashboardStats() {
  return useQuery({
    queryKey: ['dashboard', 'stats'],
    queryFn: async () => {
      const { data } = await api.get<DashboardStats>('/settings/stats')
      return data
    },
    refetchInterval: 60_000,
  })
}

export function useAppSetupStatus() {
  return useQuery({
    queryKey: ['auth', 'setup-status'],
    queryFn: async () => {
      const { data } = await api.get<AppSetupStatus>('/auth/status')
      return data
    },
  })
}

export function useUnlock() {
  return useMutation({
    mutationFn: async (password: string) => {
      const { data } = await api.post<{ message: string }>('/auth/unlock', { password })
      return data
    },
  })
}

export function useSetupMasterPassword() {
  return useMutation({
    mutationFn: async (params: { password?: string; skip_password?: boolean }) => {
      const { data } = await api.post<{ message: string }>('/auth/setup', params)
      return data
    },
  })
}

export function useTogglePassword() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (params: { enable: boolean; password?: string; current_password?: string }) => {
      const { data } = await api.put<{ message: string }>('/auth/toggle-password', params)
      return data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['auth', 'setup-status'] })
    },
  })
}

export function useChangeMasterPassword() {
  return useMutation({
    mutationFn: async (params: { old_password: string; new_password: string }) => {
      await api.put('/auth/change-password', params)
    },
  })
}

export function useExportConfig() {
  return useMutation({
    mutationFn: async () => {
      const { data } = await api.post('/settings/export', {}, { responseType: 'blob' })
      return data as Blob
    },
  })
}

export function useImportConfig() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (file: File) => {
      const formData = new FormData()
      formData.append('file', file)
      await api.post('/settings/import', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
    },
    onSuccess: () => {
      queryClient.invalidateQueries()
    },
  })
}

export function useCaptchaConfig() {
  return useQuery({
    queryKey: ['settings', 'captcha'],
    queryFn: async () => {
      const { data } = await api.get<CaptchaConfig>('/settings/captcha')
      return data
    },
  })
}

export function useUpdateCaptchaConfig() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (config: { service: string; api_key?: string }) => {
      const { data } = await api.put<CaptchaConfig>('/settings/captcha', config)
      return data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['settings', 'captcha'] })
    },
  })
}

export function useExcludedSuppliers() {
  return useQuery({
    queryKey: ['settings', 'excluded_suppliers'],
    queryFn: async () => {
      const { data } = await api.get<string[]>('/settings/excluded-suppliers')
      return data
    },
  })
}

export function useUpdateExcludedSuppliers() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (suppliers: string[]) => {
      const { data } = await api.put<string[]>('/settings/excluded-suppliers', { suppliers })
      return data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['settings', 'excluded_suppliers'] })
      queryClient.invalidateQueries({ queryKey: ['invoices'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard'] })
    },
  })
}
