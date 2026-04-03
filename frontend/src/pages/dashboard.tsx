import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useDashboardStats, useSettings } from '@/hooks/use-settings'
import { useRecentInvoices } from '@/hooks/use-invoices'
import { useEmailAccounts } from '@/hooks/use-email-config'
import { usePortals, useScanPortal, usePollScrapeStatus } from '@/hooks/use-portals'
import { useFixedCosts } from '@/hooks/use-fixed-costs'
import { useAppStore } from '@/stores/app-store'
import { PageHeader } from '@/components/shared/page-header'
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { StatusBadge } from '@/components/shared/status-badge'
import { useToast } from '@/components/ui/toast'
import api from '@/lib/api'
import { FileText, Globe, Mail, Landmark, Clock, ArrowRight, Loader2, FolderOpen, CheckCircle2, RefreshCw } from 'lucide-react'
import { format } from 'date-fns'
import { nl } from 'date-fns/locale'

export default function DashboardPage() {
  const navigate = useNavigate()
  const { addToast } = useToast()
  const { data: stats, isLoading: statsLoading } = useDashboardStats()
  const { data: settings } = useSettings()
  const { data: emailAccounts } = useEmailAccounts()
  const { data: portals } = usePortals()
  const { data: fixedCosts } = useFixedCosts()
  const { data: recentInvoices, isLoading: invoicesLoading } = useRecentInvoices()
  const scanPortal = useScanPortal()
  const { pollUntilDone } = usePollScrapeStatus()
  const scanStatus = useAppStore((s) => s.scanStatus)
  const [fetchingAll, setFetchingAll] = useState(false)

  const hasStorage = !!settings?.storage_path
  const hasEmail = !!emailAccounts?.length
  const hasPortal = !!portals?.length
  const hasFixedCosts = !!fixedCosts?.length

  const handleFetchAll = async () => {
    setFetchingAll(true)
    let portalSuccess = 0
    let portalErrors = 0
    let emailSuccess = 0
    let emailErrors = 0

    // Trigger all portal scrapes in parallel (they return immediately now)
    const activePortals = portals?.filter((p) => p.is_active) ?? []
    await Promise.all(
      activePortals.map(p =>
        scanPortal.mutateAsync(p.id).catch(() => null)
      )
    )

    // Poll until all portal scrapes are done
    if (activePortals.length > 0) {
      const results = await pollUntilDone(activePortals.map(p => p.id))
      for (const [, log] of results) {
        if (log.status === 'success') portalSuccess++
        else portalErrors++
      }
    }

    // Scan all active email accounts (these are quick)
    const activeEmails = emailAccounts?.filter((a) => a.is_active) ?? []
    for (const account of activeEmails) {
      try {
        await api.post(`/email/configs/${account.id}/scan`)
        emailSuccess++
      } catch {
        emailErrors++
      }
    }

    // Sync fixed costs
    let fixedCostsSynced = 0
    let fixedCostsError = false
    try {
      const { data } = await api.post('/fixed-costs/sync')
      fixedCostsSynced = data.synced
    } catch {
      fixedCostsError = true
    }

    setFetchingAll(false)

    // Summary toast
    const parts: string[] = []
    if (portalSuccess) parts.push(`${portalSuccess} portal${portalSuccess > 1 ? 's' : ''}`)
    if (emailSuccess) parts.push(`${emailSuccess} email account${emailSuccess > 1 ? 's' : ''}`)
    if (fixedCostsSynced) parts.push(`${fixedCostsSynced} vaste last${fixedCostsSynced > 1 ? 'en' : ''}`)
    const errorParts: string[] = []
    if (portalErrors) errorParts.push(`${portalErrors} portal${portalErrors > 1 ? 's' : ''} mislukt`)
    if (emailErrors) errorParts.push(`${emailErrors} email scan${emailErrors > 1 ? 's' : ''} mislukt`)
    if (fixedCostsError) errorParts.push('vaste lasten sync mislukt')

    const hasErrors = portalErrors > 0 || emailErrors > 0
    addToast({
      title: 'Ophalen voltooid',
      description: [
        parts.length ? `Succesvol: ${parts.join(', ')}.` : 'Geen actieve bronnen gevonden.',
        errorParts.length ? errorParts.join(', ') + '.' : '',
      ].filter(Boolean).join(' '),
      variant: hasErrors ? 'error' : 'success',
    })

  }

  const statCards = [
    { label: 'Facturen deze maand', value: stats?.invoices_this_month ?? 0, icon: FileText },
    { label: 'Vandaag opgehaald', value: stats?.invoices_today ?? 0, icon: FileText },
    { label: 'Actieve portals', value: stats?.active_portals ?? 0, icon: Globe },
    { label: 'Email accounts', value: stats?.active_email_accounts ?? 0, icon: Mail },
  ]

  const setupIncomplete = !hasStorage || !hasEmail || !hasPortal || !hasFixedCosts

  return (
    <div className="space-y-6">
      <PageHeader
        title="Overzicht"
        description="Welkom bij EasyBTW"
        actions={
          <Button
            onClick={handleFetchAll}
            disabled={fetchingAll}
          >
            {fetchingAll ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : (
              <RefreshCw className="mr-2 h-4 w-4" />
            )}
            {fetchingAll ? 'Bezig met ophalen...' : 'Alles ophalen'}
          </Button>
        }
      />

      {/* Stats or Getting started */}
      {setupIncomplete ? (
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">Aan de slag</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <button
                onClick={() => navigate('/settings')}
                className={`flex items-center gap-3 rounded-lg border p-4 text-left transition-colors hover:bg-accent ${hasStorage ? 'border-green-200 bg-green-50 dark:border-green-800 dark:bg-green-950' : ''}`}
              >
                <div className={`rounded-full p-2 ${hasStorage ? 'bg-green-100 dark:bg-green-900' : 'bg-primary/10'}`}>
                  {hasStorage ? <CheckCircle2 className="h-5 w-5 text-green-600 dark:text-green-400" /> : <FolderOpen className="h-5 w-5 text-primary" />}
                </div>
                <div>
                  <p className="font-medium text-sm">{hasStorage ? 'Opslagmap ingesteld' : 'Opslagmap instellen'}</p>
                  <p className="text-xs text-muted-foreground truncate max-w-[200px]">{hasStorage ? settings.storage_path : 'Kies waar facturen worden opgeslagen'}</p>
                </div>
              </button>
              <button
                onClick={() => navigate('/email')}
                className={`flex items-center gap-3 rounded-lg border p-4 text-left transition-colors hover:bg-accent ${hasEmail ? 'border-green-200 bg-green-50 dark:border-green-800 dark:bg-green-950' : ''}`}
              >
                <div className={`rounded-full p-2 ${hasEmail ? 'bg-green-100 dark:bg-green-900' : 'bg-primary/10'}`}>
                  {hasEmail ? <CheckCircle2 className="h-5 w-5 text-green-600 dark:text-green-400" /> : <Mail className="h-5 w-5 text-primary" />}
                </div>
                <div>
                  <p className="font-medium text-sm">{hasEmail ? 'Email gekoppeld' : 'Email koppelen'}</p>
                  <p className="text-xs text-muted-foreground">{hasEmail ? `${emailAccounts.length} account${emailAccounts.length > 1 ? 's' : ''}` : 'Haal facturen automatisch uit je inbox'}</p>
                </div>
              </button>
              <button
                onClick={() => navigate('/portals/new')}
                className={`flex items-center gap-3 rounded-lg border p-4 text-left transition-colors hover:bg-accent ${hasPortal ? 'border-green-200 bg-green-50 dark:border-green-800 dark:bg-green-950' : ''}`}
              >
                <div className={`rounded-full p-2 ${hasPortal ? 'bg-green-100 dark:bg-green-900' : 'bg-primary/10'}`}>
                  {hasPortal ? <CheckCircle2 className="h-5 w-5 text-green-600 dark:text-green-400" /> : <Globe className="h-5 w-5 text-primary" />}
                </div>
                <div>
                  <p className="font-medium text-sm">{hasPortal ? 'Portal ingesteld' : 'Portal toevoegen'}</p>
                  <p className="text-xs text-muted-foreground">{hasPortal ? `${portals.length} portal${portals.length > 1 ? 's' : ''}` : 'Download facturen van webportalen'}</p>
                </div>
              </button>
              <button
                onClick={() => navigate('/fixed-costs')}
                className={`flex items-center gap-3 rounded-lg border p-4 text-left transition-colors hover:bg-accent ${hasFixedCosts ? 'border-green-200 bg-green-50 dark:border-green-800 dark:bg-green-950' : ''}`}
              >
                <div className={`rounded-full p-2 ${hasFixedCosts ? 'bg-green-100 dark:bg-green-900' : 'bg-primary/10'}`}>
                  {hasFixedCosts ? <CheckCircle2 className="h-5 w-5 text-green-600 dark:text-green-400" /> : <Landmark className="h-5 w-5 text-primary" />}
                </div>
                <div>
                  <p className="font-medium text-sm">{hasFixedCosts ? 'Vaste lasten ingesteld' : 'Vaste lasten toevoegen'}</p>
                  <p className="text-xs text-muted-foreground">{hasFixedCosts ? `${fixedCosts.length} vaste last${fixedCosts.length > 1 ? 'en' : ''}` : 'Upload jaarfacturen en abonnementen'}</p>
                </div>
              </button>
            </div>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 xl:grid-cols-4">
          {statCards.map((stat) => (
            <Card key={stat.label}>
              <CardContent className="p-6">
                {statsLoading ? (
                  <Skeleton className="h-16" />
                ) : (
                  <div className="flex items-center gap-4">
                    <div className="rounded-full bg-primary/10 p-3">
                      <stat.icon className="h-5 w-5 text-primary" />
                    </div>
                    <div>
                      <p className="text-2xl font-bold">{stat.value}</p>
                      <p className="text-sm text-muted-foreground">{stat.label}</p>
                    </div>
                  </div>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {/* Scan status */}
      {scanStatus?.is_scanning && (
        <Card>
          <CardContent className="flex items-center gap-3 p-4">
            <Loader2 className="h-5 w-5 animate-spin text-primary" />
            <div>
              <p className="text-sm font-medium">Scan bezig...</p>
              <p className="text-sm text-muted-foreground">{scanStatus.message}</p>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Next scan */}
      {stats?.next_scan_at && (
        <Card>
          <CardContent className="flex items-center gap-3 p-4">
            <Clock className="h-5 w-5 text-muted-foreground" />
            <p className="text-sm text-muted-foreground">
              Volgende scan: {format(new Date(stats.next_scan_at), "d MMMM 'om' HH:mm", { locale: nl })}
            </p>
          </CardContent>
        </Card>
      )}

      {/* Recent invoices */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle className="text-lg">Recente facturen</CardTitle>
          <Button variant="ghost" size="sm" onClick={() => navigate('/invoices')}>
            Alles bekijken
            <ArrowRight className="ml-1 h-4 w-4" />
          </Button>
        </CardHeader>
        <CardContent>
          {invoicesLoading ? (
            <div className="space-y-3">
              {Array.from({ length: 5 }).map((_, i) => (
                <Skeleton key={i} className="h-10" />
              ))}
            </div>
          ) : !recentInvoices?.length ? (
            <p className="py-8 text-center text-sm text-muted-foreground">
              Nog geen facturen gevonden. Configureer je email of voeg een portal toe om te starten.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm" role="table">
                <thead>
                  <tr className="border-b text-left text-muted-foreground">
                    <th className="pb-2 pr-4 font-medium">Datum</th>
                    <th className="pb-2 pr-4 font-medium">Leverancier</th>
                    <th className="pb-2 pr-4 font-medium">Bron</th>
                    <th className="pb-2 font-medium">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {recentInvoices.map((invoice) => (
                    <tr
                      key={invoice.id}
                      className="border-b last:border-0 hover:bg-muted/50 cursor-pointer"
                      onClick={() => window.open(`/api/invoices/${invoice.id}/download`, '_blank')}
                      role="row"
                      tabIndex={0}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') window.open(`/api/invoices/${invoice.id}/download`, '_blank')
                      }}
                    >
                      <td className="py-2 pr-4">{format(new Date(invoice.date), 'd MMM yyyy', { locale: nl })}</td>
                      <td className="py-2 pr-4 font-medium">{invoice.supplier}</td>
                      <td className="py-2 pr-4">
                        <span className="flex items-center gap-1">
                          {invoice.source === 'email' ? <Mail className="h-3 w-3" /> : invoice.source === 'fixed_cost' ? <Landmark className="h-3 w-3" /> : <Globe className="h-3 w-3" />}
                          {invoice.source === 'fixed_cost' ? 'Vaste lasten' : invoice.source_name}
                        </span>
                      </td>
                      <td className="py-2">
                        <StatusBadge status="success" label="Opgehaald" />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
