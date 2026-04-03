import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { useAppStore } from '@/stores/app-store'
import { useUpdateSettings } from '@/hooks/use-settings'
import { useCreateEmailAccount, useTestEmailConnection, useEmailAccounts } from '@/hooks/use-email-config'
import { usePortals, useCreatePortal } from '@/hooks/use-portals'
import { EMAIL_PROVIDERS } from '@/components/email/email-provider-presets'
import { PORTAL_TEMPLATES } from '@/components/portals/portal-templates'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { Card, CardHeader, CardTitle, CardDescription, CardContent, CardFooter } from '@/components/ui/card'
import { FolderBrowser } from '@/components/shared/folder-browser'
import { PasswordInput } from '@/components/shared/password-input'
import { useToast } from '@/components/ui/toast'
import {
  FolderOpen, Mail, Globe, CheckCircle, AlertCircle,
  ExternalLink, Loader2, Plus, ArrowRight, Keyboard,
} from 'lucide-react'

/* ---------- schemas ---------- */

const storageSchema = z.object({
  storage_path: z.string().min(1, 'Opslagmap is verplicht'),
})
type StorageForm = z.infer<typeof storageSchema>

const emailSchema = z.object({
  name: z.string().min(1, 'Naam is verplicht'),
  provider: z.string().min(1, 'Kies een provider'),
  server: z.string().min(1, 'Server is verplicht'),
  port: z.coerce.number().int().min(1).max(65535, 'Ongeldig poortnummer'),
  username: z.string().min(1, 'E-mailadres is verplicht'),
  password: z.string().min(1, 'Wachtwoord is verplicht'),
})
type EmailForm = z.infer<typeof emailSchema>

const portalSchema = z.object({
  name: z.string().min(1, 'Naam is verplicht'),
  login_url: z.string().url('Ongeldige URL'),
  username: z.string().min(1, 'Gebruikersnaam is verplicht'),
  password: z.string().min(1, 'Wachtwoord is verplicht'),
})
type PortalForm = z.infer<typeof portalSchema>

/* ---------- step definitions ---------- */

const steps = [
  { icon: FolderOpen, label: 'Opslagmap' },
  { icon: Mail, label: 'Email' },
  { icon: Globe, label: 'Portals' },
  { icon: CheckCircle, label: 'Klaar' },
]

/* ---------- component ---------- */

export default function OnboardingPage() {
  const navigate = useNavigate()
  const { addToast } = useToast()
  const setFirstRun = useAppStore((s) => s.setFirstRun)
  const updateSettings = useUpdateSettings()
  const createEmail = useCreateEmailAccount()
  const testConnection = useTestEmailConnection()
  const createPortal = useCreatePortal()
  const { data: emailAccounts } = useEmailAccounts()
  const { data: portals } = usePortals()

  const [currentStep, setCurrentStep] = useState(0)
  const [storageMode, setStorageMode] = useState<null | 'browse' | 'manual'>(null)
  const [manualPath, setManualPath] = useState('')
  const [emailSaved, setEmailSaved] = useState(false)
  const [testResult, setTestResult] = useState<{ success: boolean; message: string } | null>(null)
  const [selectedTemplate, setSelectedTemplate] = useState<string | null>(null)
  const [portalSaved, setPortalSaved] = useState(false)

  /* ---- storage form ---- */
  const storageForm = useForm<StorageForm>({
    resolver: zodResolver(storageSchema),
    defaultValues: { storage_path: '' },
  })

  const onStorageSave = async (data: StorageForm) => {
    try {
      await updateSettings.mutateAsync({ storage_path: data.storage_path })
      setCurrentStep(1)
    } catch {
      // Error handled by toast
    }
  }

  /* ---- email form ---- */
  const emailForm = useForm<EmailForm>({
    resolver: zodResolver(emailSchema),
    defaultValues: {
      name: '', provider: '', server: '', port: 993,
      username: '', password: '',
    },
  })

  const selectedProvider = EMAIL_PROVIDERS.find((p) => p.id === emailForm.watch('provider'))

  const onProviderChange = (providerId: string) => {
    const provider = EMAIL_PROVIDERS.find((p) => p.id === providerId)
    if (provider) {
      emailForm.setValue('provider', providerId)
      emailForm.setValue('server', provider.server)
      emailForm.setValue('port', provider.port)
      if (provider.id !== 'custom') {
        emailForm.setValue('name', provider.name)
      }
    }
  }

  const onTestEmail = async () => {
    const v = emailForm.getValues()
    setTestResult(null)
    try {
      const res = await testConnection.mutateAsync({
        server: v.server, port: v.port, username: v.username, password: v.password,
      })
      setTestResult(res)
    } catch {
      setTestResult({ success: false, message: 'Kon geen verbinding maken.' })
    }
  }

  const onEmailSave = async (data: EmailForm) => {
    try {
      await createEmail.mutateAsync({
        name: data.name,
        provider: data.provider,
        server: data.server,
        port: data.port,
        username: data.username,
        password: data.password,
      })
      addToast({ title: 'E-mailaccount toegevoegd', variant: 'success' })
      setEmailSaved(true)
    } catch {
      addToast({ title: 'Fout bij opslaan', variant: 'error' })
    }
  }

  /* ---- portal form ---- */
  const portalForm = useForm<PortalForm>({
    resolver: zodResolver(portalSchema),
    defaultValues: { name: '', login_url: '', username: '', password: '' },
  })

  const onSelectTemplate = (templateId: string) => {
    const tmpl = PORTAL_TEMPLATES.find((t) => t.id === templateId)
    if (!tmpl || templateId === 'custom') {
      setSelectedTemplate('custom')
      portalForm.reset({ name: '', login_url: '', username: '', password: '' })
      return
    }
    setSelectedTemplate(templateId)
    portalForm.setValue('name', tmpl.name)
    portalForm.setValue('login_url', tmpl.login_url)
  }

  const onPortalSave = async (data: PortalForm) => {
    const tmpl = PORTAL_TEMPLATES.find((t) => t.id === selectedTemplate)
    try {
      await createPortal.mutateAsync({
        name: data.name,
        login_url: data.login_url,
        username: data.username,
        password: data.password,
        instructions: tmpl?.instructions || [],
      })
      addToast({ title: 'Portal toegevoegd', variant: 'success' })
      setPortalSaved(true)
    } catch {
      addToast({ title: 'Fout bij opslaan', variant: 'error' })
    }
  }

  /* ---- finish ---- */
  const finish = () => {
    setFirstRun(false)
    navigate('/')
  }

  /* ---- totals for summary ---- */
  const emailCount = (emailAccounts?.length ?? 0) + (emailSaved ? 1 : 0)
  const portalCount = (portals?.length ?? 0) + (portalSaved ? 1 : 0)

  return (
    <div className="flex min-h-screen flex-col items-center justify-center p-4 bg-background">
      <div className="mb-8 text-center">
        <h1 className="text-3xl font-bold text-primary">EasyBTW instellen</h1>
        <p className="mt-2 text-muted-foreground">Configureer de basis om te beginnen</p>
      </div>

      {/* Step indicator */}
      <div className="mb-8 flex items-center gap-2" role="navigation" aria-label="Setup stappen">
        {steps.map((step, index) => (
          <div key={step.label} className="flex items-center">
            <div
              className={`flex items-center gap-2 rounded-full px-3 py-1.5 text-sm font-medium ${
                index === currentStep
                  ? 'bg-primary text-primary-foreground'
                  : index < currentStep
                    ? 'bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-200'
                    : 'bg-muted text-muted-foreground'
              }`}
              aria-current={index === currentStep ? 'step' : undefined}
            >
              <step.icon className="h-4 w-4" />
              <span className="hidden sm:inline">{step.label}</span>
            </div>
            {index < steps.length - 1 && (
              <div className={`mx-2 h-0.5 w-8 ${index < currentStep ? 'bg-green-500' : 'bg-muted'}`} />
            )}
          </div>
        ))}
      </div>

      {/* ===================== STEP 0: OPSLAGMAP ===================== */}
      {currentStep === 0 && (
        <Card className="w-full max-w-lg">
          <form onSubmit={storageForm.handleSubmit(onStorageSave)}>
            <CardHeader>
              <CardTitle>Opslagmap kiezen</CardTitle>
              <CardDescription>
                Kies de map waar EasyBTW je facturen opslaat. Alle PDF's worden hier geplaatst met het format: YYYYMMDD Leverancier.pdf
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {/* Selected path indicator — only show outside browse mode */}
              {storageForm.watch('storage_path') && storageMode !== 'browse' && (
                <div className="flex items-center gap-2 rounded-md bg-green-50 dark:bg-green-950 p-3 text-sm text-green-800 dark:text-green-200">
                  <CheckCircle className="h-4 w-4 shrink-0" />
                  <span className="font-mono text-xs truncate">{storageForm.watch('storage_path')}</span>
                </div>
              )}

              {!storageMode ? (
                /* Initial view: action cards */
                <div className="space-y-3">
                  <button
                    type="button"
                    onClick={() => setStorageMode('browse')}
                    className="flex w-full items-center gap-4 rounded-lg border p-4 text-left hover:border-primary hover:bg-accent transition-colors"
                  >
                    <div className="rounded-full bg-primary/10 p-3">
                      <FolderOpen className="h-5 w-5 text-primary" />
                    </div>
                    <div>
                      <p className="font-medium">Map selecteren of aanmaken</p>
                      <p className="text-sm text-muted-foreground">Blader door je mappen en kies een opslaglocatie</p>
                    </div>
                  </button>
                  <button
                    type="button"
                    onClick={() => setStorageMode('manual')}
                    className="flex w-full items-center justify-center gap-2 py-2 text-sm text-muted-foreground hover:text-foreground transition-colors"
                  >
                    <Keyboard className="h-3.5 w-3.5" />
                    Of voer direct een pad in
                  </button>
                </div>
              ) : storageMode === 'browse' ? (
                /* Folder browser view — "Bevestig" saves + advances */
                <div className="space-y-2">
                  <FolderBrowser
                    value={storageForm.getValues('storage_path')}
                    confirmLabel="Bevestig"
                    onSelect={async (path) => {
                      storageForm.setValue('storage_path', path, { shouldValidate: true })
                      try {
                        await updateSettings.mutateAsync({ storage_path: path })
                        setCurrentStep(1)
                      } catch {
                        // Error handled by toast
                      }
                    }}
                  />
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => setStorageMode(null)}
                    className="text-muted-foreground"
                  >
                    Terug naar opties
                  </Button>
                </div>
              ) : (
                /* Manual path input view */
                <div className="space-y-3">
                  <div className="space-y-2">
                    <Label htmlFor="ob-manual-path">Volledig pad</Label>
                    <Input
                      id="ob-manual-path"
                      value={manualPath}
                      onChange={(e) => setManualPath(e.target.value)}
                      placeholder="/pad/naar/facturen/map"
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') {
                          e.preventDefault()
                          if (manualPath.trim()) storageForm.setValue('storage_path', manualPath.trim(), { shouldValidate: true })
                        }
                      }}
                    />
                  </div>
                  <div className="flex items-center gap-2">
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() => setStorageMode(null)}
                      className="text-muted-foreground"
                    >
                      Terug naar opties
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      disabled={!manualPath.trim()}
                      onClick={() => storageForm.setValue('storage_path', manualPath.trim(), { shouldValidate: true })}
                    >
                      Pad gebruiken
                    </Button>
                  </div>
                </div>
              )}

              {storageForm.formState.errors.storage_path && (
                <p className="text-sm text-destructive">
                  {storageForm.formState.errors.storage_path.message}
                </p>
              )}
            </CardContent>
            {/* Hide footer in browse mode — "Bevestig" in the browser handles save + advance */}
            {storageMode !== 'browse' && (
              <CardFooter className="justify-end">
                <Button type="submit" disabled={updateSettings.isPending || !storageForm.watch('storage_path')}>
                  {updateSettings.isPending ? 'Opslaan...' : 'Volgende'}
                </Button>
              </CardFooter>
            )}
          </form>
        </Card>
      )}

      {/* ===================== STEP 1: EMAIL ===================== */}
      {currentStep === 1 && (
        <Card className="w-full max-w-lg">
          {emailSaved ? (
            /* Success state after saving */
            <>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <CheckCircle className="h-5 w-5 text-green-500" />
                  E-mailaccount toegevoegd
                </CardTitle>
                <CardDescription>
                  Je e-mailaccount is opgeslagen. EasyBTW zal automatisch facturen ophalen.
                </CardDescription>
              </CardHeader>
              <CardFooter className="justify-between">
                <Button variant="outline" onClick={() => setCurrentStep(0)}>Vorige</Button>
                <Button onClick={() => setCurrentStep(2)}>
                  Volgende
                  <ArrowRight className="ml-2 h-4 w-4" />
                </Button>
              </CardFooter>
            </>
          ) : (
            /* Email configuration form */
            <form onSubmit={emailForm.handleSubmit(onEmailSave)}>
              <CardHeader>
                <CardTitle>E-mail configureren</CardTitle>
                <CardDescription>
                  Voeg een IMAP e-mailaccount toe zodat EasyBTW automatisch facturen uit je mailbox ophaalt.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                {/* Provider select */}
                <div className="space-y-2">
                  <Label htmlFor="ob-provider">E-mail provider</Label>
                  <Select
                    id="ob-provider"
                    value={emailForm.watch('provider')}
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

                {/* Server + Port (only for custom provider) */}
                {emailForm.watch('provider') === 'custom' && (
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div className="space-y-2">
                      <Label htmlFor="ob-server">IMAP server</Label>
                      <Input id="ob-server" placeholder="imap.voorbeeld.nl" {...emailForm.register('server')} />
                      {emailForm.formState.errors.server && <p className="text-sm text-destructive">{emailForm.formState.errors.server.message}</p>}
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="ob-port">Poort</Label>
                      <Input id="ob-port" type="number" {...emailForm.register('port')} />
                      {emailForm.formState.errors.port && <p className="text-sm text-destructive">{emailForm.formState.errors.port.message}</p>}
                    </div>
                  </div>
                )}

                {/* Account name */}
                <div className="space-y-2">
                  <Label htmlFor="ob-name">Accountnaam</Label>
                  <Input id="ob-name" placeholder="Bijv. Zakelijk Gmail" {...emailForm.register('name')} />
                  {emailForm.formState.errors.name && <p className="text-sm text-destructive">{emailForm.formState.errors.name.message}</p>}
                </div>

                {/* Credentials */}
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-2">
                    <Label htmlFor="ob-email">E-mailadres</Label>
                    <Input id="ob-email" type="email" placeholder="je@voorbeeld.nl" {...emailForm.register('username')} />
                    {emailForm.formState.errors.username && <p className="text-sm text-destructive">{emailForm.formState.errors.username.message}</p>}
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="ob-pass">Wachtwoord</Label>
                    <PasswordInput
                      id="ob-pass"
                      placeholder={selectedProvider?.id === 'gmail' ? 'App-specifiek wachtwoord' : 'Wachtwoord'}
                      {...emailForm.register('password')}
                    />
                    {emailForm.formState.errors.password && <p className="text-sm text-destructive">{emailForm.formState.errors.password.message}</p>}
                  </div>
                </div>

                {/* Test result */}
                {testResult && (
                  <div className={`flex items-center gap-2 rounded-md p-3 text-sm ${testResult.success ? 'bg-green-50 dark:bg-green-950 text-green-800 dark:text-green-200' : 'bg-destructive/10 text-destructive'}`} role="alert">
                    {testResult.success ? <CheckCircle className="h-4 w-4 shrink-0" /> : <AlertCircle className="h-4 w-4 shrink-0" />}
                    {testResult.message}
                  </div>
                )}
              </CardContent>
              <CardFooter className="justify-between">
                <Button type="button" variant="outline" onClick={() => setCurrentStep(0)}>Vorige</Button>
                <div className="flex gap-2">
                  <Button type="button" variant="ghost" onClick={() => setCurrentStep(2)}>
                    Overslaan
                  </Button>
                  <Button type="button" variant="outline" onClick={onTestEmail} disabled={testConnection.isPending}>
                    {testConnection.isPending && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                    Testen
                  </Button>
                  <Button type="submit" disabled={createEmail.isPending}>
                    {createEmail.isPending ? 'Opslaan...' : 'Opslaan & volgende'}
                  </Button>
                </div>
              </CardFooter>
            </form>
          )}
        </Card>
      )}

      {/* ===================== STEP 2: PORTALS ===================== */}
      {currentStep === 2 && (
        <Card className="w-full max-w-lg">
          {portalSaved ? (
            /* Success state after saving */
            <>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <CheckCircle className="h-5 w-5 text-green-500" />
                  Portal toegevoegd
                </CardTitle>
                <CardDescription>
                  Het portal is opgeslagen. Je kunt later meer portals toevoegen via het menu.
                </CardDescription>
              </CardHeader>
              <CardFooter className="justify-between">
                <Button variant="outline" onClick={() => { setPortalSaved(false); setSelectedTemplate(null) }}>
                  <Plus className="mr-2 h-4 w-4" />
                  Nog een portal
                </Button>
                <Button onClick={() => setCurrentStep(3)}>
                  Volgende
                  <ArrowRight className="ml-2 h-4 w-4" />
                </Button>
              </CardFooter>
            </>
          ) : !selectedTemplate ? (
            /* Template selection */
            <>
              <CardHeader>
                <CardTitle>Portal toevoegen</CardTitle>
                <CardDescription>
                  Kies een dienst om automatisch facturen van te downloaden. Je kunt later meer portals toevoegen.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="grid gap-3 sm:grid-cols-2">
                  {PORTAL_TEMPLATES.filter((t) => t.id !== 'custom').map((tmpl) => (
                    <button
                      key={tmpl.id}
                      type="button"
                      onClick={() => onSelectTemplate(tmpl.id)}
                      className="flex items-center gap-3 rounded-lg border p-3 text-left hover:border-primary hover:bg-accent transition-colors"
                    >
                      <div className="rounded-full bg-primary/10 p-2">
                        <Globe className="h-4 w-4 text-primary" />
                      </div>
                      <div>
                        <p className="font-medium text-sm">{tmpl.name}</p>
                        <p className="text-xs text-muted-foreground">{new URL(tmpl.login_url).hostname}</p>
                      </div>
                    </button>
                  ))}
                  <button
                    type="button"
                    onClick={() => onSelectTemplate('custom')}
                    className="flex items-center gap-3 rounded-lg border border-dashed p-3 text-left hover:border-primary hover:bg-accent transition-colors"
                  >
                    <div className="rounded-full bg-muted p-2">
                      <Plus className="h-4 w-4 text-muted-foreground" />
                    </div>
                    <div>
                      <p className="font-medium text-sm">Ander portal</p>
                      <p className="text-xs text-muted-foreground">Handmatig instellen</p>
                    </div>
                  </button>
                </div>
              </CardContent>
              <CardFooter className="justify-between">
                <Button variant="outline" onClick={() => setCurrentStep(1)}>Vorige</Button>
                <Button variant="ghost" onClick={() => setCurrentStep(3)}>
                  Overslaan
                </Button>
              </CardFooter>
            </>
          ) : (
            /* Portal credentials form */
            <form onSubmit={portalForm.handleSubmit(onPortalSave)}>
              <CardHeader>
                <CardTitle>
                  {portalForm.watch('name') || 'Portal'} — inloggegevens
                </CardTitle>
                <CardDescription>
                  Voer je inloggegevens in zodat EasyBTW automatisch kan inloggen en facturen kan downloaden.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                {/* Name + URL (editable for custom, pre-filled for templates) */}
                <div className="space-y-2">
                  <Label htmlFor="ob-portal-name">Naam</Label>
                  <Input id="ob-portal-name" {...portalForm.register('name')} />
                  {portalForm.formState.errors.name && <p className="text-sm text-destructive">{portalForm.formState.errors.name.message}</p>}
                </div>
                <div className="space-y-2">
                  <Label htmlFor="ob-portal-url">Login URL</Label>
                  <Input id="ob-portal-url" placeholder="https://..." {...portalForm.register('login_url')} />
                  {portalForm.formState.errors.login_url && <p className="text-sm text-destructive">{portalForm.formState.errors.login_url.message}</p>}
                </div>
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-2">
                    <Label htmlFor="ob-portal-user">Gebruikersnaam / e-mail</Label>
                    <Input id="ob-portal-user" {...portalForm.register('username')} />
                    {portalForm.formState.errors.username && <p className="text-sm text-destructive">{portalForm.formState.errors.username.message}</p>}
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="ob-portal-pass">Wachtwoord</Label>
                    <PasswordInput id="ob-portal-pass" {...portalForm.register('password')} />
                    {portalForm.formState.errors.password && <p className="text-sm text-destructive">{portalForm.formState.errors.password.message}</p>}
                  </div>
                </div>
              </CardContent>
              <CardFooter className="justify-between">
                <Button type="button" variant="outline" onClick={() => { setSelectedTemplate(null); portalForm.reset() }}>
                  Terug
                </Button>
                <div className="flex gap-2">
                  <Button type="button" variant="ghost" onClick={() => setCurrentStep(3)}>
                    Overslaan
                  </Button>
                  <Button type="submit" disabled={createPortal.isPending}>
                    {createPortal.isPending ? 'Opslaan...' : 'Opslaan & volgende'}
                  </Button>
                </div>
              </CardFooter>
            </form>
          )}
        </Card>
      )}

      {/* ===================== STEP 3: KLAAR ===================== */}
      {currentStep === 3 && (
        <Card className="w-full max-w-lg">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <CheckCircle className="h-5 w-5 text-green-500" />
              Alles klaar!
            </CardTitle>
            <CardDescription>
              EasyBTW is geconfigureerd. Je kunt nu beginnen met het beheren van je facturen.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="space-y-2 text-sm">
              <li className="flex items-center gap-2">
                <CheckCircle className="h-4 w-4 text-green-500" />
                Master wachtwoord aangemaakt
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle className="h-4 w-4 text-green-500" />
                Opslagmap geconfigureerd
              </li>
              <li className="flex items-center gap-2">
                {emailCount > 0
                  ? <CheckCircle className="h-4 w-4 text-green-500" />
                  : <div className="h-4 w-4 rounded-full border-2 border-muted-foreground/30" />
                }
                <span className={emailCount > 0 ? '' : 'text-muted-foreground'}>
                  {emailCount > 0
                    ? `${emailCount} e-mailaccount${emailCount > 1 ? 's' : ''} geconfigureerd`
                    : 'E-mail — later in te stellen via het menu'
                  }
                </span>
              </li>
              <li className="flex items-center gap-2">
                {portalCount > 0
                  ? <CheckCircle className="h-4 w-4 text-green-500" />
                  : <div className="h-4 w-4 rounded-full border-2 border-muted-foreground/30" />
                }
                <span className={portalCount > 0 ? '' : 'text-muted-foreground'}>
                  {portalCount > 0
                    ? `${portalCount} portal${portalCount > 1 ? 's' : ''} geconfigureerd`
                    : 'Portals — later in te stellen via het menu'
                  }
                </span>
              </li>
            </ul>
          </CardContent>
          <CardFooter className="justify-end">
            <Button onClick={finish}>Naar het dashboard</Button>
          </CardFooter>
        </Card>
      )}
    </div>
  )
}
