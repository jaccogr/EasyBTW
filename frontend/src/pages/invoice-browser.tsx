import { useState, useRef, useEffect } from 'react'
import { useInvoices, useDeleteInvoice, useSuppliers, useUpdateSupplier } from '@/hooks/use-invoices'
import { useExcludedSuppliers, useUpdateExcludedSuppliers } from '@/hooks/use-settings'
import type { InvoiceFilters } from '@/types'
import { PageHeader } from '@/components/shared/page-header'
import { EmptyState } from '@/components/shared/empty-state'
import { ConfirmDialog } from '@/components/shared/confirm-dialog'
import { Card, CardContent } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { useToast } from '@/components/ui/toast'
import { Badge } from '@/components/ui/badge'
import {
  FileText, Search, Trash2, ExternalLink, Landmark, Ban,
  ChevronLeft, ChevronRight, ArrowUpDown, Mail, Globe, Pencil, Check, X,
} from 'lucide-react'
import { format } from 'date-fns'
import { nl } from 'date-fns/locale'

export default function InvoiceBrowserPage() {
  const { addToast } = useToast()
  const currentYear = new Date().getFullYear()
  const [filters, setFilters] = useState<InvoiceFilters>({
    page: 1,
    per_page: 25,
    sort_by: 'date',
    sort_order: 'desc',
    date_from: `${currentYear}-01-01`,
    date_to: `${currentYear}-12-31`,
  })
  const [deleteId, setDeleteId] = useState<string | null>(null)
  const [excludeSupplier, setExcludeSupplier] = useState<string | null>(null)
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set())
  const [editingSupplier, setEditingSupplier] = useState<string | null>(null)
  const [editValue, setEditValue] = useState('')
  const editInputRef = useRef<HTMLInputElement>(null)

  const { data, isLoading } = useInvoices(filters)
  const { data: suppliers } = useSuppliers()
  const { data: excludedSuppliers } = useExcludedSuppliers()
  const deleteInvoice = useDeleteInvoice()
  const updateSupplier = useUpdateSupplier()
  const updateExcluded = useUpdateExcludedSuppliers()

  useEffect(() => {
    if (editingSupplier && editInputRef.current) {
      editInputRef.current.focus()
      editInputRef.current.select()
    }
  }, [editingSupplier])

  const startEditSupplier = (id: string, currentName: string) => {
    setEditingSupplier(id)
    setEditValue(currentName)
  }

  const saveSupplier = async (id: string) => {
    if (editValue.trim()) {
      try {
        await updateSupplier.mutateAsync({ id, supplier_name: editValue.trim() })
        addToast({ title: 'Leveranciersnaam bijgewerkt', variant: 'success' })
      } catch {
        addToast({ title: 'Bijwerken mislukt', variant: 'error' })
      }
    }
    setEditingSupplier(null)
  }

  const isDuplicate = (filename: string) => /\(\d+\)\.pdf$/.test(filename)

  const updateFilter = (key: keyof InvoiceFilters, value: string | number) => {
    setFilters((prev) => ({ ...prev, [key]: value, page: key === 'page' ? value as number : 1 }))
  }

  const toggleSort = (column: string) => {
    setFilters((prev) => ({
      ...prev,
      sort_by: column,
      sort_order: prev.sort_by === column && prev.sort_order === 'asc' ? 'desc' : 'asc',
    }))
  }

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const toggleSelectAll = () => {
    if (!data) return
    if (selectedIds.size === data.items.length) {
      setSelectedIds(new Set())
    } else {
      setSelectedIds(new Set(data.items.map((i) => i.id)))
    }
  }

  const onDelete = async () => {
    if (!deleteId) return
    try {
      await deleteInvoice.mutateAsync(deleteId)
      addToast({ title: 'Factuur verwijderd', variant: 'success' })
      setSelectedIds((prev) => { const next = new Set(prev); next.delete(deleteId); return next })
    } catch {
      addToast({ title: 'Verwijderen mislukt', variant: 'error' })
    }
    setDeleteId(null)
  }

  const onBulkDelete = async () => {
    const count = selectedIds.size
    for (const id of selectedIds) {
      try {
        await deleteInvoice.mutateAsync(id)
      } catch {
        // continue
      }
    }
    setSelectedIds(new Set())
    setDeleteId(null)
    addToast({ title: `${count} facturen verwijderd`, variant: 'success' })
  }

  const onExcludeSupplier = async () => {
    if (!excludeSupplier) return
    const current = excludedSuppliers ?? []
    if (!current.includes(excludeSupplier)) {
      try {
        await updateExcluded.mutateAsync([...current, excludeSupplier])
        addToast({ title: `${excludeSupplier} uitgesloten`, variant: 'success' })
      } catch {
        addToast({ title: 'Uitsluiten mislukt', variant: 'error' })
      }
    }
    setExcludeSupplier(null)
  }

  const formatFileSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
  }

  const SortIcon = ({ column }: { column: string }) => (
    <ArrowUpDown className={`ml-1 h-3 w-3 inline ${filters.sort_by === column ? 'text-foreground' : 'text-muted-foreground/50'}`} />
  )

  const allSelected = data && data.items.length > 0 && selectedIds.size === data.items.length

  return (
    <div className="space-y-6">
      <PageHeader
        title="Facturen"
        description="Alle opgehaalde facturen"
        actions={
          selectedIds.size > 0 && (
            <Button variant="destructive" size="sm" onClick={() => setDeleteId('bulk')}>
              <Trash2 className="mr-2 h-4 w-4" />
              {selectedIds.size} verwijderen
            </Button>
          )
        }
      />

      {/* Filters */}
      <Card>
        <CardContent className="p-4">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="space-y-1">
              <Label htmlFor="filter-search" className="text-xs">Zoeken</Label>
              <div className="relative">
                <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                <Input
                  id="filter-search"
                  placeholder="Bestandsnaam..."
                  className="pl-9"
                  value={filters.search ?? ''}
                  onChange={(e) => updateFilter('search', e.target.value)}
                />
              </div>
            </div>
            <div className="space-y-1">
              <Label htmlFor="filter-supplier" className="text-xs">Leverancier</Label>
              <Select
                id="filter-supplier"
                value={filters.supplier ?? ''}
                onChange={(e) => updateFilter('supplier', e.target.value)}
              >
                <option value="">Alle leveranciers</option>
                {suppliers?.map((s) => (
                  <option key={s} value={s}>{s}</option>
                ))}
              </Select>
            </div>
            <div className="space-y-1">
              <Label htmlFor="filter-source" className="text-xs">Bron</Label>
              <Select
                id="filter-source"
                value={filters.source ?? ''}
                onChange={(e) => updateFilter('source', e.target.value)}
              >
                <option value="">Alle bronnen</option>
                <option value="email">Email</option>
                <option value="portal">Portal</option>
                <option value="fixed_cost">Vaste lasten</option>
              </Select>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div className="space-y-1">
                <Label htmlFor="filter-from" className="text-xs">Vanaf</Label>
                <Input
                  id="filter-from"
                  type="date"
                  value={filters.date_from ?? ''}
                  onChange={(e) => updateFilter('date_from', e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="filter-to" className="text-xs">Tot</Label>
                <Input
                  id="filter-to"
                  type="date"
                  value={filters.date_to ?? ''}
                  onChange={(e) => updateFilter('date_to', e.target.value)}
                />
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Table */}
      {isLoading ? (
        <div className="space-y-2">
          {Array.from({ length: 10 }).map((_, i) => <Skeleton key={i} className="h-12" />)}
        </div>
      ) : !data?.items.length ? (
        <EmptyState
          icon={FileText}
          title="Geen facturen gevonden"
          description={filters.search || filters.supplier || filters.source || filters.date_from
            ? 'Pas je filters aan om meer resultaten te vinden.'
            : 'Er zijn nog geen facturen opgehaald. Configureer een emailaccount of portal om te starten.'}
        />
      ) : (
        <>
          <div className="overflow-x-auto rounded-md border">
            <table className="w-full text-sm" role="table">
              <thead>
                <tr className="border-b bg-muted/50 text-left">
                  <th className="p-3 w-10">
                    <input
                      type="checkbox"
                      checked={allSelected ?? false}
                      onChange={toggleSelectAll}
                      aria-label="Alles selecteren"
                      className="rounded border-input"
                    />
                  </th>
                  <th className="p-3 cursor-pointer select-none" onClick={() => toggleSort('date')}>
                    Datum <SortIcon column="date" />
                  </th>
                  <th className="p-3 cursor-pointer select-none" onClick={() => toggleSort('supplier')}>
                    Leverancier <SortIcon column="supplier" />
                  </th>
                  <th className="p-3 hidden md:table-cell">Bestandsnaam</th>
                  <th className="p-3 hidden lg:table-cell">Bron</th>
                  <th className="p-3 hidden lg:table-cell cursor-pointer select-none" onClick={() => toggleSort('file_size')}>
                    Grootte <SortIcon column="file_size" />
                  </th>
                  <th className="p-3 w-28">Acties</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((invoice) => (
                  <tr key={invoice.id} className="border-b last:border-0 hover:bg-muted/50">
                    <td className="p-3">
                      <input
                        type="checkbox"
                        checked={selectedIds.has(invoice.id)}
                        onChange={() => toggleSelect(invoice.id)}
                        aria-label={`${invoice.supplier} ${invoice.date} selecteren`}
                        className="rounded border-input"
                      />
                    </td>
                    <td className="p-3">{format(new Date(invoice.date), 'd MMM yyyy', { locale: nl })}</td>
                    <td className="p-3">
                      {editingSupplier === invoice.id ? (
                        <div className="flex items-center gap-1">
                          <Input
                            ref={editInputRef}
                            value={editValue}
                            onChange={(e) => setEditValue(e.target.value)}
                            className="h-7 text-sm w-40"
                            onKeyDown={(e) => {
                              if (e.key === 'Enter') saveSupplier(invoice.id)
                              if (e.key === 'Escape') setEditingSupplier(null)
                            }}
                          />
                          <Button variant="ghost" size="icon" className="h-6 w-6" onClick={() => saveSupplier(invoice.id)} aria-label="Opslaan">
                            <Check className="h-3 w-3 text-green-600" />
                          </Button>
                          <Button variant="ghost" size="icon" className="h-6 w-6" onClick={() => setEditingSupplier(null)} aria-label="Annuleren">
                            <X className="h-3 w-3" />
                          </Button>
                        </div>
                      ) : (
                        <span className="flex items-center gap-1 group">
                          <span className="font-medium">{invoice.supplier}</span>
                          <button
                            onClick={() => startEditSupplier(invoice.id, invoice.supplier)}
                            className="opacity-0 group-hover:opacity-100 transition-opacity"
                            aria-label="Leveranciersnaam bewerken"
                          >
                            <Pencil className="h-3 w-3 text-muted-foreground hover:text-foreground" />
                          </button>
                        </span>
                      )}
                    </td>
                    <td className="p-3 hidden md:table-cell text-muted-foreground">
                      <span className="flex items-center gap-2">
                        {invoice.filename}
                        {isDuplicate(invoice.filename) && (
                          <Badge variant="secondary" className="text-xs">Duplicaat</Badge>
                        )}
                      </span>
                    </td>
                    <td className="p-3 hidden lg:table-cell">
                      <span className="flex items-center gap-1 text-muted-foreground">
                        {invoice.source === 'email' ? <Mail className="h-3 w-3" /> : invoice.source === 'fixed_cost' ? <Landmark className="h-3 w-3" /> : <Globe className="h-3 w-3" />}
                        {invoice.source === 'fixed_cost' ? 'Vaste lasten' : invoice.source_name}
                      </span>
                    </td>
                    <td className="p-3 hidden lg:table-cell text-muted-foreground">{formatFileSize(invoice.file_size)}</td>
                    <td className="p-3">
                      <div className="flex items-center gap-1">
                        <Button
                          variant="ghost"
                          size="icon"
                          className="h-8 w-8"
                          onClick={() => window.open(`/api/invoices/${invoice.id}/download`, '_blank')}
                          aria-label="PDF openen"
                          title="PDF openen"
                        >
                          <ExternalLink className="h-4 w-4" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="icon"
                          className="h-8 w-8"
                          onClick={() => setExcludeSupplier(invoice.supplier)}
                          aria-label="Leverancier uitsluiten"
                          title="Leverancier uitsluiten"
                        >
                          <Ban className="h-4 w-4 text-muted-foreground" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="icon"
                          className="h-8 w-8"
                          onClick={() => setDeleteId(invoice.id)}
                          aria-label="Verwijderen"
                          title="Verwijderen"
                        >
                          <Trash2 className="h-4 w-4 text-destructive" />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Pagination */}
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <span>{data.total} facturen</span>
              <Select
                value={String(filters.per_page ?? 25)}
                onChange={(e) => updateFilter('per_page', Number(e.target.value))}
                className="w-20 h-8"
                aria-label="Resultaten per pagina"
              >
                <option value="25">25</option>
                <option value="50">50</option>
                <option value="100">100</option>
              </Select>
              <span>per pagina</span>
            </div>
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={data.page <= 1}
                onClick={() => updateFilter('page', data.page - 1)}
                aria-label="Vorige pagina"
              >
                <ChevronLeft className="h-4 w-4" />
              </Button>
              <span className="text-sm">
                {data.page} / {data.total_pages}
              </span>
              <Button
                variant="outline"
                size="sm"
                disabled={data.page >= data.total_pages}
                onClick={() => updateFilter('page', data.page + 1)}
                aria-label="Volgende pagina"
              >
                <ChevronRight className="h-4 w-4" />
              </Button>
            </div>
          </div>
        </>
      )}

      <ConfirmDialog
        open={!!deleteId}
        onOpenChange={() => setDeleteId(null)}
        title={deleteId === 'bulk' ? `${selectedIds.size} facturen verwijderen` : 'Factuur verwijderen'}
        description={deleteId === 'bulk'
          ? `Weet je zeker dat je ${selectedIds.size} facturen wilt verwijderen? De PDF-bestanden worden ook verwijderd.`
          : 'Weet je zeker dat je deze factuur wilt verwijderen? Het PDF-bestand wordt ook verwijderd.'}
        confirmLabel="Verwijderen"
        variant="destructive"
        onConfirm={deleteId === 'bulk' ? onBulkDelete : onDelete}
        loading={deleteInvoice.isPending}
      />

      <ConfirmDialog
        open={!!excludeSupplier}
        onOpenChange={() => setExcludeSupplier(null)}
        title="Leverancier uitsluiten"
        description={`Weet je zeker dat je "${excludeSupplier}" wilt uitsluiten? Facturen van deze leverancier worden niet meer getoond en bij scans overgeslagen. Je kunt dit ongedaan maken via Instellingen.`}
        confirmLabel="Uitsluiten"
        variant="destructive"
        onConfirm={onExcludeSupplier}
        loading={updateExcluded.isPending}
      />
    </div>
  )
}
