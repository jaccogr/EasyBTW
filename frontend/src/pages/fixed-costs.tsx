import { useRef, useState } from 'react'
import {
  useFixedCosts,
  useCreateFixedCost,
  useUpdateFixedCost,
  useDeleteFixedCost,
} from '@/hooks/use-fixed-costs'
import type { FixedCost } from '@/types'
import { PageHeader } from '@/components/shared/page-header'
import { EmptyState } from '@/components/shared/empty-state'
import { ConfirmDialog } from '@/components/shared/confirm-dialog'
import { Card, CardHeader, CardTitle, CardDescription, CardContent, CardFooter } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { useToast } from '@/components/ui/toast'
import {
  Landmark, Plus, Trash2, Pencil, Download, Loader2, Upload, FileText, X,
} from 'lucide-react'
import { format } from 'date-fns'
import { nl } from 'date-fns/locale'

const currentYear = new Date().getFullYear()
const defaultFrom = `${currentYear}-01-01`
const defaultTo = `${currentYear}-12-31`

export default function FixedCostsPage() {
  const { addToast } = useToast()
  const { data: fixedCosts, isLoading, isError } = useFixedCosts()
  const createFixedCost = useCreateFixedCost()
  const updateFixedCost = useUpdateFixedCost()
  const deleteFixedCost = useDeleteFixedCost()

  const [showForm, setShowForm] = useState(false)
  const [editingItem, setEditingItem] = useState<FixedCost | null>(null)
  const [deleteId, setDeleteId] = useState<number | null>(null)

  // Form state
  const [supplierName, setSupplierName] = useState('')
  const [validFrom, setValidFrom] = useState(defaultFrom)
  const [validTo, setValidTo] = useState(defaultTo)
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const resetForm = () => {
    setSupplierName('')
    setValidFrom(defaultFrom)
    setValidTo(defaultTo)
    setSelectedFile(null)
    setShowForm(false)
    setEditingItem(null)
    if (fileInputRef.current) fileInputRef.current.value = ''
  }

  const onEdit = (item: FixedCost) => {
    setEditingItem(item)
    setSupplierName(item.supplier_name)
    setValidFrom(item.valid_from)
    setValidTo(item.valid_to)
    setShowForm(true)
  }

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault()

    if (editingItem) {
      try {
        await updateFixedCost.mutateAsync({
          id: editingItem.id,
          supplier_name: supplierName,
          valid_from: validFrom,
          valid_to: validTo,
        })
        addToast({ title: 'Vaste last bijgewerkt', variant: 'success' })
        resetForm()
      } catch {
        addToast({ title: 'Bijwerken mislukt', variant: 'error' })
      }
      return
    }

    if (!selectedFile) {
      addToast({ title: 'Selecteer een PDF-bestand', variant: 'error' })
      return
    }
    if (!supplierName.trim()) {
      addToast({ title: 'Vul een bedrijfsnaam in', variant: 'error' })
      return
    }

    const formData = new FormData()
    formData.append('file', selectedFile)
    formData.append('supplier_name', supplierName.trim())
    formData.append('valid_from', validFrom)
    formData.append('valid_to', validTo)

    try {
      await createFixedCost.mutateAsync(formData)
      addToast({ title: 'Vaste last toegevoegd', variant: 'success' })
      resetForm()
    } catch {
      addToast({ title: 'Toevoegen mislukt', description: 'Controleer of het een geldig PDF-bestand is.', variant: 'error' })
    }
  }

  const onDelete = async () => {
    if (!deleteId) return
    try {
      await deleteFixedCost.mutateAsync(deleteId)
      addToast({ title: 'Vaste last verwijderd', variant: 'success' })
    } catch {
      addToast({ title: 'Verwijderen mislukt', variant: 'error' })
    }
    setDeleteId(null)
  }

  const onDownload = (id: number) => {
    window.open(`/api/fixed-costs/${id}/download`, '_blank')
  }

  const handleFileDrop = (e: React.DragEvent) => {
    e.preventDefault()
    const file = e.dataTransfer.files[0]
    if (file?.type === 'application/pdf') {
      setSelectedFile(file)
    } else {
      addToast({ title: 'Alleen PDF-bestanden worden geaccepteerd', variant: 'error' })
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Vaste lasten"
        description="Upload jaarfacturen die maandelijks betaald worden (verzekeringen, abonnementen)"
        actions={
          !showForm && (
            <Button onClick={() => setShowForm(true)}>
              <Plus className="mr-2 h-4 w-4" />
              Toevoegen
            </Button>
          )
        }
      />

      {/* Upload form */}
      {showForm && (
        <Card>
          <form onSubmit={onSubmit}>
            <CardHeader>
              <CardTitle>{editingItem ? 'Vaste last bewerken' : 'Nieuwe vaste last'}</CardTitle>
              <CardDescription>
                {editingItem
                  ? 'Pas de gegevens aan'
                  : 'Upload een jaarfactuur als PDF'}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {/* File upload (only for new) */}
              {!editingItem && (
                <div className="space-y-2">
                  <Label>PDF-bestand</Label>
                  <div
                    className="flex items-center justify-center rounded-lg border-2 border-dashed p-6 transition-colors hover:border-primary/50 cursor-pointer"
                    onDragOver={(e) => e.preventDefault()}
                    onDrop={handleFileDrop}
                    onClick={() => fileInputRef.current?.click()}
                    role="button"
                    tabIndex={0}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') fileInputRef.current?.click()
                    }}
                  >
                    <input
                      ref={fileInputRef}
                      type="file"
                      accept=".pdf,application/pdf"
                      className="hidden"
                      onChange={(e) => {
                        const file = e.target.files?.[0]
                        if (file) setSelectedFile(file)
                      }}
                    />
                    {selectedFile ? (
                      <div className="flex items-center gap-3">
                        <FileText className="h-8 w-8 text-primary" />
                        <div>
                          <p className="font-medium text-sm">{selectedFile.name}</p>
                          <p className="text-xs text-muted-foreground">
                            {(selectedFile.size / 1024).toFixed(0)} KB
                          </p>
                        </div>
                        <Button
                          type="button"
                          variant="ghost"
                          size="icon"
                          className="h-6 w-6"
                          onClick={(e) => {
                            e.stopPropagation()
                            setSelectedFile(null)
                            if (fileInputRef.current) fileInputRef.current.value = ''
                          }}
                        >
                          <X className="h-4 w-4" />
                        </Button>
                      </div>
                    ) : (
                      <div className="flex flex-col items-center gap-2 text-muted-foreground">
                        <Upload className="h-8 w-8" />
                        <p className="text-sm">
                          Klik of sleep een PDF-bestand hierheen
                        </p>
                      </div>
                    )}
                  </div>
                </div>
              )}

              {/* Supplier name */}
              <div className="space-y-2">
                <Label htmlFor="supplier-name">Bedrijfsnaam</Label>
                <Input
                  id="supplier-name"
                  placeholder="Bijv. Centraal Beheer"
                  value={supplierName}
                  onChange={(e) => setSupplierName(e.target.value)}
                  required
                />
              </div>

              {/* Date range */}
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-2">
                  <Label htmlFor="valid-from">Geldig van</Label>
                  <Input
                    id="valid-from"
                    type="date"
                    value={validFrom}
                    onChange={(e) => setValidFrom(e.target.value)}
                    required
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="valid-to">Geldig tot</Label>
                  <Input
                    id="valid-to"
                    type="date"
                    value={validTo}
                    onChange={(e) => setValidTo(e.target.value)}
                    required
                  />
                </div>
              </div>
            </CardContent>
            <CardFooter className="flex justify-between">
              <Button type="button" variant="outline" onClick={resetForm}>
                Annuleren
              </Button>
              <Button
                type="submit"
                disabled={createFixedCost.isPending || updateFixedCost.isPending}
              >
                {(createFixedCost.isPending || updateFixedCost.isPending) ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : null}
                {editingItem ? 'Bijwerken' : 'Opslaan'}
              </Button>
            </CardFooter>
          </form>
        </Card>
      )}

      {/* List */}
      {isLoading && !isError ? (
        <div className="space-y-3">
          {Array.from({ length: 2 }).map((_, i) => (
            <Card key={i}>
              <CardContent className="flex items-center gap-4 p-4">
                <Skeleton className="h-9 w-9 rounded-full shrink-0" />
                <div className="flex-1 space-y-2">
                  <Skeleton className="h-4 w-40" />
                  <Skeleton className="h-3 w-24" />
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      ) : !fixedCosts?.length && !showForm ? (
        <EmptyState
          icon={Landmark}
          title="Geen vaste lasten"
          description="Upload jaarfacturen voor verzekeringen, abonnementen en andere vaste lasten. Bij 'Alles ophalen' worden ze automatisch naar de opslagmap gekopieerd."
          action={
            <Button onClick={() => setShowForm(true)}>
              <Plus className="mr-2 h-4 w-4" />
              Toevoegen
            </Button>
          }
        />
      ) : (
        <div className="space-y-4">
          {fixedCosts?.map((item) => {
            const isValid =
              item.valid_from <= new Date().toISOString().slice(0, 10) &&
              item.valid_to >= new Date().toISOString().slice(0, 10)

            return (
              <Card key={item.id}>
                <CardContent className="flex items-center justify-between p-4">
                  <div className="flex items-center gap-4">
                    <div className="rounded-full bg-primary/10 p-2">
                      <Landmark className="h-5 w-5 text-primary" />
                    </div>
                    <div>
                      <p className="font-medium">{item.supplier_name}</p>
                      <p className="text-sm text-muted-foreground">
                        {item.original_filename}
                      </p>
                      <div className="flex items-center gap-2 mt-1">
                        <Badge variant={item.is_active && isValid ? 'success' : 'secondary'}>
                          {!item.is_active ? 'Inactief' : isValid ? 'Actief' : 'Verlopen'}
                        </Badge>
                        <span className="text-xs text-muted-foreground">
                          {format(new Date(item.valid_from), 'd MMM yyyy', { locale: nl })} — {format(new Date(item.valid_to), 'd MMM yyyy', { locale: nl })}
                        </span>
                      </div>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => onDownload(item.id)}
                    >
                      <Download className="mr-1 h-3 w-3" />
                      PDF
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      onClick={() => onEdit(item)}
                      aria-label={`${item.supplier_name} bewerken`}
                    >
                      <Pencil className="h-4 w-4" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      onClick={() => setDeleteId(item.id)}
                      aria-label={`${item.supplier_name} verwijderen`}
                    >
                      <Trash2 className="h-4 w-4 text-destructive" />
                    </Button>
                  </div>
                </CardContent>
              </Card>
            )
          })}
        </div>
      )}

      <ConfirmDialog
        open={!!deleteId}
        onOpenChange={() => setDeleteId(null)}
        title="Vaste last verwijderen"
        description="Weet je zeker dat je deze vaste last wilt verwijderen? Het geüploade PDF-bestand wordt ook verwijderd."
        confirmLabel="Verwijderen"
        variant="destructive"
        onConfirm={onDelete}
        loading={deleteFixedCost.isPending}
      />
    </div>
  )
}
