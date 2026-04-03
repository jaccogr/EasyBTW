import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import api from '@/lib/api'
import type { Invoice, InvoiceFilters, PaginatedResponse } from '@/types'

export function useInvoices(filters: InvoiceFilters) {
  return useQuery({
    queryKey: ['invoices', filters],
    queryFn: async () => {
      const params = Object.fromEntries(
        Object.entries(filters).filter(([, v]) => v !== undefined && v !== '')
      )
      const { data } = await api.get<PaginatedResponse<Invoice>>('/invoices', { params })
      return data
    },
  })
}

export function useRecentInvoices(limit = 10) {
  return useQuery({
    queryKey: ['invoices', 'recent', limit],
    queryFn: async () => {
      const { data } = await api.get<Invoice[]>('/invoices/recent', { params: { limit } })
      return data
    },
  })
}

export function useDeleteInvoice() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/invoices/${id}`)
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['invoices'] })
    },
  })
}

export function useUpdateSupplier() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async ({ id, supplier_name }: { id: string; supplier_name: string }) => {
      await api.patch(`/invoices/${id}/supplier`, { supplier_name })
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['invoices'] })
    },
  })
}

export function useSuppliers() {
  return useQuery({
    queryKey: ['invoices', 'suppliers'],
    queryFn: async () => {
      const { data } = await api.get<string[]>('/invoices/suppliers')
      return data
    },
  })
}
