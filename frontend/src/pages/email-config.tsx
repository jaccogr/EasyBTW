import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import {
  useEmailAccounts,
  useCreateEmailAccount,
  useDeleteEmailAccount,
  useTestEmailConnection,
  useScanEmail,
  useUpdateEmailAccount,
  useEmailScanHistory,
} from '@/hooks/use-email-config'
import { EMAIL_PROVIDERS } from '@/components/email/email-provider-presets'
import { PageHeader } from '@/components/shared/page-header'
import { EmptyState } from '@/components/shared/empty-state'
import { ConfirmDialog } from '@/components/shared/confirm-dialog'
import { StatusBadge } from '@/components/shared/status-badge'
import { Card, CardHeader, CardTitle, CardDescription, CardContent, CardFooter } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { Badge } from '@/components/ui/badge'
import { Separator } from '@/components/ui/separator'
import { Skeleton } from '@/components/ui/skeleton'
import { PasswordInput } from '@/components/shared/password-input'
import { useToast } from '@/components/ui/toast'
import {
  Mail, Plus, Trash2, Play, Pencil, CheckCircle, XCircle,
  AlertCircle, ExternalLink, Loader2,
} from 'lucide-react'
import { format } from 'date-fns'
import { nl } from 'date-fns/locale'

const emailSchemaCreate = z.object({
  name: z.string().min(1, 'Naam is verplicht'),
  provider: z.string().min(1, 'Kies een provider'),
  server: z.string().min(1, 'Server is verplicht'),
  port: z.coerce.number().int().min(1).max(65535, 'Ongeldig poortnummer'),
  username: z.string().min(1, 'E-mailadres is verplicht'),
  password: z.string().min(1, 'Wachtwoord is verplicht'),
})

const emailSchemaEdit = emailSchemaCreate.extend({
  password: z.string().default(''),
})

type EmailForm = z.infer<typeof emailSchemaCreate>

export default function EmailConfigPage() {
  const { addToast } = useToast()
  const { data: accounts, isLoading } = useEmailAccounts()
  const { data: history } = useEmailScanHistory()
  const createAccount = useCreateEmailAccount()
  const updateAccount = useUpdateEmailAccount()
  const deleteAccount = useDeleteEmailAccount()
  const testConnection = useTestEmailConnection()
  const scanEmail = useScanEmail()

  const [showForm, setShowForm] = useState(false)
  const [editingId, setEditingId] = useState<string | null>(null)
  const [deleteId, setDeleteId] = useState<string | null>(null)
  const [testResult, setTestResult] = useState<{ success: boolean; message: string } | null>(null)

  const form = useForm<EmailForm>({
    resolver: zodResolver(emailSchemaEdit),
    defaultValues: {
      name: '',
      provider: '',
      server: '',
      port: 993,
      username: '',
      password: '',
    },
  })

  const selectedProvider = EMAIL_PROVIDERS.find((p) => p.id === form.watch('provider'))

  const onProviderChange = (providerId: string) => {
    const provider = EMAIL_PROVIDERS.find((p) => p.id === providerId)
    if (provider) {
      form.setValue('provider', providerId)
      form.setValue('server', provider.server)
      form.setValue('port', provider.port)
      if (provider.id !== 'custom') {
        form.setValue('name', provider.name)
      }
    }
  }

  const onTestConnection = async () => {
    const values = form.getValues()
    setTestResult(null)
    try {
      const result = await testConnection.mutateAsync({
        server: values.server,
        port: values.port,
        username: values.username,
        password: values.password,
      })
      setTestResult(result)
      if (result.success) {
        addToast({ title: 'Verbinding gelukt', description: 'Succesvol verbonden met de mailserver.', variant: 'success' })
      }
    } catch {
      setTestResult({ success: false, message: 'Kon geen verbinding maken. Controleer je gegevens en probeer opnieuw.' })
    }
  }

  const onEdit = (account: { id: string; name: string; server: string; port: number; username: string }) => {
    setEditingId(account.id)
    setShowForm(true)
    form.setValue('name', account.name)
    form.setValue('provider', 'custom')
    form.setValue('server', account.server)
    form.setValue('port', account.port)
    form.setValue('username', account.username)
    form.setValue('password', '')
  }

  const onCancelForm = () => {
    setShowForm(false)
    setEditingId(null)
    form.reset()
    setTestResult(null)
  }

  const onSubmit = async (data: EmailForm) => {
    if (!editingId && !data.password) {
      form.setError('password', { message: 'Wachtwoord is verplicht' })
      return
    }
    try {
      if (editingId) {
        await updateAccount.mutateAsync({
          id: editingId,
          name: data.name,
          server: data.server,
          port: data.port,
          username: data.username,
          password: data.password || undefined,
        })
        addToast({ title: 'Account bijgewerkt', variant: 'success' })
      } else {
        await createAccount.mutateAsync({
          name: data.name,
          provider: data.provider,
          server: data.server,
          port: data.port,
          username: data.username,
          password: data.password,
        })
        addToast({ title: 'Account toegevoegd', variant: 'success' })
      }
      form.reset()
      setShowForm(false)
      setEditingId(null)
      setTestResult(null)
    } catch {
      addToast({ title: editingId ? 'Bijwerken mislukt' : 'Fout bij toevoegen', description: 'Kon het account niet opslaan. Probeer het opnieuw.', variant: 'error' })
    }
  }

  const onDelete = async () => {
    if (!deleteId) return
    try {
      await deleteAccount.mutateAsync(deleteId)
      addToast({ title: 'Account verwijderd', variant: 'success' })
    } catch {
      addToast({ title: 'Verwijderen mislukt', variant: 'error' })
    }
    setDeleteId(null)
  }

  const onScanNow = async (accountId: string) => {
    try {
      await scanEmail.mutateAsync(accountId)
      addToast({ title: 'Scan gestart', variant: 'info' })
    } catch {
      addToast({ title: 'Scan mislukt', description: 'Controleer je email configuratie.', variant: 'error' })
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Email"
        description="Configureer emailaccounts om automatisch facturen op te halen"
        actions={
          !showForm && (
            <Button onClick={() => setShowForm(true)}>
              <Plus className="mr-2 h-4 w-4" />
              Account toevoegen
            </Button>
          )
        }
      />

      {/* Add form */}
      {showForm && (
        <Card>
          <form onSubmit={form.handleSubmit(onSubmit)}>
            <CardHeader>
              <CardTitle>{editingId ? 'Account bewerken' : 'Nieuw emailaccount'}</CardTitle>
              <CardDescription>{editingId ? 'Pas de instellingen aan' : 'Voeg een IMAP emailaccount toe'}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {/* Provider select */}
              <div className="space-y-2">
                <Label htmlFor="provider">Email provider</Label>
                <Select
                  id="provider"
                  value={form.watch('provider')}
                  onChange={(e) => onProviderChange(e.target.value)}
                >
                  <option value="">Kies een provider...</option>
                  {EMAIL_PROVIDERS.map((p) => (
                    <option key={p.id} value={p.id}>{p.name}</option>
                  ))}
                </Select>
              </div>

              {/* Provider help text */}
              {selectedProvider?.help_text && (
                <div className="rounded-md bg-blue-50 dark:bg-blue-950 p-3 text-sm" role="note">
                  <div className="flex items-start gap-2">
                    <AlertCircle className="h-4 w-4 text-blue-500 mt-0.5 shrink-0" />
                    <div>
                      <p className="text-blue-800 dark:text-blue-200">{selectedProvider.help_text}</p>
                      {selectedProvider.help_url && (
                        <a
                          href={selectedProvider.help_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="mt-1 inline-flex items-center gap-1 text-blue-600 dark:text-blue-400 hover:underline"
                        >
                          Meer informatie
                          <ExternalLink className="h-3 w-3" />
                        </a>
                      )}
                    </div>
                  </div>
                </div>
              )}

              {/* Server + Port (auto-filled or manual) */}
              {(form.watch('provider') === 'custom' || editingId) && (
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-2">
                    <Label htmlFor="server">IMAP server</Label>
                    <Input id="server" placeholder="imap.voorbeeld.nl" {...form.register('server')} aria-invalid={!!form.formState.errors.server} />
                    {form.formState.errors.server && <p className="text-sm text-destructive">{form.formState.errors.server.message}</p>}
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="port">Poort</Label>
                    <Input id="port" type="number" {...form.register('port')} aria-invalid={!!form.formState.errors.port} />
                    {form.formState.errors.port && <p className="text-sm text-destructive">{form.formState.errors.port.message}</p>}
                  </div>
                </div>
              )}

              {/* Name */}
              <div className="space-y-2">
                <Label htmlFor="account-name">Accountnaam</Label>
                <Input id="account-name" placeholder="Bijv. Zakelijk Gmail" {...form.register('name')} aria-invalid={!!form.formState.errors.name} />
                {form.formState.errors.name && <p className="text-sm text-destructive">{form.formState.errors.name.message}</p>}
              </div>

              {/* Credentials */}
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-2">
                  <Label htmlFor="email-username">E-mailadres</Label>
                  <Input id="email-username" type="email" placeholder="je@voorbeeld.nl" {...form.register('username')} aria-invalid={!!form.formState.errors.username} />
                  {form.formState.errors.username && <p className="text-sm text-destructive">{form.formState.errors.username.message}</p>}
                </div>
                <div className="space-y-2">
                  <Label htmlFor="email-password">Wachtwoord</Label>
                  <PasswordInput id="email-password" placeholder={editingId ? 'Laat leeg om niet te wijzigen' : selectedProvider?.id === 'gmail' ? 'App-specifiek wachtwoord' : 'Wachtwoord'} {...form.register('password')} aria-invalid={!!form.formState.errors.password} />
                  {form.formState.errors.password && <p className="text-sm text-destructive">{form.formState.errors.password.message}</p>}
                </div>
              </div>

              {/* Test result */}
              {testResult && (
                <div className={`flex items-center gap-2 rounded-md p-3 text-sm ${testResult.success ? 'bg-green-50 dark:bg-green-950 text-green-800 dark:text-green-200' : 'bg-destructive/10 text-destructive'}`} role="alert">
                  {testResult.success ? <CheckCircle className="h-4 w-4 shrink-0" /> : <XCircle className="h-4 w-4 shrink-0" />}
                  {testResult.message}
                </div>
              )}
            </CardContent>
            <CardFooter className="flex justify-between">
              <Button type="button" variant="outline" onClick={onCancelForm}>
                Annuleren
              </Button>
              <div className="flex gap-2">
                <Button type="button" variant="outline" onClick={onTestConnection} disabled={testConnection.isPending}>
                  {testConnection.isPending ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : null}
                  Verbinding testen
                </Button>
                <Button type="submit" disabled={createAccount.isPending || updateAccount.isPending}>
                  {(createAccount.isPending || updateAccount.isPending) ? 'Opslaan...' : editingId ? 'Bijwerken' : 'Opslaan'}
                </Button>
              </div>
            </CardFooter>
          </form>
        </Card>
      )}

      {/* Account list */}
      {isLoading ? (
        <div className="space-y-4">
          {Array.from({ length: 2 }).map((_, i) => <Skeleton key={i} className="h-24" />)}
        </div>
      ) : !accounts?.length && !showForm ? (
        <EmptyState
          icon={Mail}
          title="Geen emailaccounts geconfigureerd"
          description="Voeg een emailaccount toe om automatisch facturen uit je mailbox op te halen."
          action={
            <Button onClick={() => setShowForm(true)}>
              <Plus className="mr-2 h-4 w-4" />
              Account toevoegen
            </Button>
          }
        />
      ) : (
        <div className="space-y-4">
          {accounts?.map((account) => (
            <Card key={account.id}>
              <CardContent className="flex items-center justify-between p-4">
                <div className="flex items-center gap-4">
                  <div className="rounded-full bg-primary/10 p-2">
                    <Mail className="h-5 w-5 text-primary" />
                  </div>
                  <div>
                    <p className="font-medium">{account.name}</p>
                    <p className="text-sm text-muted-foreground">{account.username}</p>
                    <div className="flex items-center gap-2 mt-1">
                      <Badge variant={account.is_active ? 'success' : 'secondary'}>
                        {account.is_active ? 'Actief' : 'Inactief'}
                      </Badge>
                      {account.last_scan_at && (
                        <span className="text-xs text-muted-foreground">
                          Laatste scan: {format(new Date(account.last_scan_at), 'd MMM HH:mm', { locale: nl })}
                        </span>
                      )}
                    </div>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => onScanNow(account.id)}
                    disabled={scanEmail.isPending}
                  >
                    <Play className="mr-1 h-3 w-3" />
                    Scan
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={() => onEdit({ id: account.id, name: account.name, server: account.server, port: account.port, username: account.username })}
                    aria-label={`${account.name} bewerken`}
                  >
                    <Pencil className="h-4 w-4" />
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={() => setDeleteId(account.id)}
                    aria-label={`${account.name} verwijderen`}
                  >
                    <Trash2 className="h-4 w-4 text-destructive" />
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {/* Scan history */}
      {history && history.length > 0 && (
        <>
          <Separator />
          <Card>
            <CardHeader>
              <CardTitle className="text-lg">Scan historie</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-2">
                {history.map((entry) => (
                  <div key={entry.id} className="flex items-center justify-between rounded-md border p-3 text-sm">
                    <div className="flex items-center gap-3">
                      <StatusBadge status={entry.status === 'success' ? 'success' : entry.status === 'error' ? 'error' : 'in_progress'} />
                      <span className="font-medium">{entry.target}</span>
                    </div>
                    <div className="flex items-center gap-4 text-muted-foreground">
                      <span>{entry.invoices_found} facturen</span>
                      <span>{format(new Date(entry.started_at), 'd MMM HH:mm', { locale: nl })}</span>
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </>
      )}

      <ConfirmDialog
        open={!!deleteId}
        onOpenChange={() => setDeleteId(null)}
        title="Account verwijderen"
        description="Weet je zeker dat je dit emailaccount wilt verwijderen? Eerder opgehaalde facturen blijven bewaard."
        confirmLabel="Verwijderen"
        variant="destructive"
        onConfirm={onDelete}
        loading={deleteAccount.isPending}
      />
    </div>
  )
}
