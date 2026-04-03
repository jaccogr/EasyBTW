import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { usePortals, useDeletePortal, useScanPortal, usePollScrapeStatus } from '@/hooks/use-portals'
import { PageHeader } from '@/components/shared/page-header'
import { EmptyState } from '@/components/shared/empty-state'
import { ConfirmDialog } from '@/components/shared/confirm-dialog'
import { StatusBadge } from '@/components/shared/status-badge'
import { Card, CardContent } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { useToast } from '@/components/ui/toast'
import { Globe, Plus, Pencil, Trash2, Play, Search, ExternalLink, Loader2 } from 'lucide-react'
import { format } from 'date-fns'
import { nl } from 'date-fns/locale'

export default function PortalManagementPage() {
  const navigate = useNavigate()
  const { addToast } = useToast()
  const { data: portals, isLoading } = usePortals()
  const deletePortal = useDeletePortal()
  const scanPortal = useScanPortal()
  const { pollUntilDone } = usePollScrapeStatus()

  const [search, setSearch] = useState('')
  const [deleteId, setDeleteId] = useState<string | null>(null)
  const [scanningId, setScanningId] = useState<string | null>(null)

  const filtered = portals?.filter((p) =>
    p.name.toLowerCase().includes(search.toLowerCase())
  )

  const onDelete = async () => {
    if (!deleteId) return
    try {
      await deletePortal.mutateAsync(deleteId)
      addToast({ title: 'Portal verwijderd', variant: 'success' })
    } catch {
      addToast({ title: 'Verwijderen mislukt', variant: 'error' })
    }
    setDeleteId(null)
  }

  const onScan = async (id: string) => {
    setScanningId(id)
    addToast({ title: 'Scan gestart...', description: 'De scan draait op de achtergrond. Je kunt de app blijven gebruiken.', variant: 'info' })
    try {
      await scanPortal.mutateAsync(id)
      // Poll for completion
      const results = await pollUntilDone([id])
      const log = results.get(id)
      if (log?.status === 'success') {
        const found = log.invoices_found || 0
        addToast({ title: 'Scan voltooid', description: found > 0 ? `${found} factuur${found > 1 ? 'uren' : ''} gevonden.` : 'Geen nieuwe facturen gevonden.', variant: 'success' })
      } else {
        addToast({ title: 'Scan mislukt', description: log?.error_message || 'Controleer de portal configuratie.', variant: 'error' })
      }
    } catch (err: any) {
      const errorData = err?.response?.data
      const detailObj = errorData?.detail
      const detail =
        (typeof detailObj === 'object' && detailObj?.user_message) ||
        errorData?.user_message ||
        (typeof detailObj === 'string' ? detailObj : null) ||
        'Controleer de portal configuratie.'
      addToast({ title: 'Scan mislukt', description: String(detail), variant: 'error' })
    } finally {
      setScanningId(null)
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Portals"
        description="Beheer webportalen voor automatisch facturen downloaden"
        actions={
          <Button onClick={() => navigate('/portals/new')}>
            <Plus className="mr-2 h-4 w-4" />
            Portal toevoegen
          </Button>
        }
      />

      {/* Search */}
      {portals && portals.length > 0 && (
        <div className="relative max-w-sm">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            placeholder="Zoek portalen..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-9"
            aria-label="Zoek portalen"
          />
        </div>
      )}

      {/* Portal list */}
      {isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-40" />)}
        </div>
      ) : !portals?.length ? (
        <EmptyState
          icon={Globe}
          title="Geen portalen geconfigureerd"
          description="Voeg een webportal toe om automatisch facturen te downloaden van diensten als Anthropic, OpenAI, of je telecomprovider."
          action={
            <Button onClick={() => navigate('/portals/new')}>
              <Plus className="mr-2 h-4 w-4" />
              Portal toevoegen
            </Button>
          }
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filtered?.map((portal) => (
            <Card key={portal.id} className="flex flex-col">
              <CardContent className="flex flex-1 flex-col p-4">
                <div className="flex items-start justify-between mb-3">
                  <div className="flex items-center gap-3">
                    <div className="rounded-full bg-primary/10 p-2">
                      <Globe className="h-5 w-5 text-primary" />
                    </div>
                    <div>
                      <h3 className="font-semibold">{portal.name}</h3>
                      <a
                        href={portal.login_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-xs text-muted-foreground hover:underline flex items-center gap-1"
                      >
                        {(() => { try { return new URL(portal.login_url).hostname } catch { return portal.login_url } })()}
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    </div>
                  </div>
                  <Badge variant={portal.is_active ? 'success' : 'secondary'}>
                    {portal.is_active ? 'Actief' : 'Inactief'}
                  </Badge>
                </div>

                {/* Status */}
                <div className="flex-1">
                  {scanningId === portal.id ? (
                    <div className="flex items-center gap-2 text-sm text-muted-foreground">
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Bezig met scannen...
                    </div>
                  ) : portal.last_scrape_at ? (
                    <div className="space-y-1 text-sm">
                      <div className="flex items-center gap-2">
                        <StatusBadge
                          status={portal.last_scrape_status === 'success' ? 'success' : portal.last_scrape_status === 'error' ? 'error' : 'pending'}
                        />
                      </div>
                      <p className="text-muted-foreground">
                        Laatste scan: {format(new Date(portal.last_scrape_at), 'd MMM HH:mm', { locale: nl })}
                      </p>
                      {portal.last_scrape_status === 'error' && (
                        <p className="text-xs text-destructive">Laatste scan mislukt</p>
                      )}
                    </div>
                  ) : (
                    <p className="text-sm text-muted-foreground">Nog niet gescand</p>
                  )}
                </div>

                {/* Actions */}
                <div className="flex items-center gap-2 mt-4 pt-3 border-t">
                  <Button
                    variant="outline"
                    size="sm"
                    className="flex-1"
                    onClick={() => onScan(portal.id)}
                    disabled={scanningId !== null}
                  >
                    {scanningId === portal.id ? (
                      <>
                        <Loader2 className="mr-1 h-3 w-3 animate-spin" />
                        Bezig...
                      </>
                    ) : (
                      <>
                        <Play className="mr-1 h-3 w-3" />
                        Scan
                      </>
                    )}
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={() => navigate(`/portals/${portal.id}/edit`)}
                    aria-label={`${portal.name} bewerken`}
                  >
                    <Pencil className="h-4 w-4" />
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={() => setDeleteId(portal.id)}
                    aria-label={`${portal.name} verwijderen`}
                  >
                    <Trash2 className="h-4 w-4 text-destructive" />
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <ConfirmDialog
        open={!!deleteId}
        onOpenChange={() => setDeleteId(null)}
        title="Portal verwijderen"
        description="Weet je zeker dat je dit portal wilt verwijderen? Eerder gedownloade facturen blijven bewaard."
        confirmLabel="Verwijderen"
        variant="destructive"
        onConfirm={onDelete}
        loading={deletePortal.isPending}
      />
    </div>
  )
}
