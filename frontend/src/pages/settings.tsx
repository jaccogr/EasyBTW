import { useState, useRef } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { useAppStore } from '@/stores/app-store'
import { useTheme } from '@/hooks/use-theme'
import {
  useSettings,
  useUpdateSettings,
  useChangeMasterPassword,
  useExportConfig,
  useImportConfig,
  useExcludedSuppliers,
  useUpdateExcludedSuppliers,
  useAppSetupStatus,
  useTogglePassword,
} from '@/hooks/use-settings'
import { PageHeader } from '@/components/shared/page-header'
import { FolderBrowser } from '@/components/shared/folder-browser'
import { Card, CardHeader, CardTitle, CardDescription, CardContent, CardFooter } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'

import { PasswordInput } from '@/components/shared/password-input'
import { useToast } from '@/components/ui/toast'
import { Input } from '@/components/ui/input'
import {
  FolderOpen, Palette, Shield, ShieldOff, Database, Info, Ban, X,
  Download, Upload, Save, AlertCircle, Keyboard, CheckCircle2, ScanLine,
} from 'lucide-react'
import { format, startOfQuarter, endOfQuarter, subQuarters } from 'date-fns'
import { nl } from 'date-fns/locale'

const storageSchema = z.object({
  storage_path: z.string().min(1, 'Opslagmap is verplicht'),
})

const passwordSchema = z.object({
  current_password: z.string().min(1, 'Huidig wachtwoord is verplicht'),
  new_password: z.string().min(8, 'Minimaal 8 tekens'),
  confirm_password: z.string().min(1, 'Bevestig je wachtwoord'),
}).refine((d) => d.new_password === d.confirm_password, {
  message: 'Wachtwoorden komen niet overeen',
  path: ['confirm_password'],
})

const enablePasswordSchema = z.object({
  password: z.string().min(8, 'Minimaal 8 tekens'),
  confirm_password: z.string().min(1, 'Bevestig je wachtwoord'),
}).refine((d) => d.password === d.confirm_password, {
  message: 'Wachtwoorden komen niet overeen',
  path: ['confirm_password'],
})

const disablePasswordSchema = z.object({
  current_password: z.string().min(1, 'Wachtwoord is verplicht'),
})

type StorageForm = z.infer<typeof storageSchema>
type PasswordForm = z.infer<typeof passwordSchema>
type EnablePasswordForm = z.infer<typeof enablePasswordSchema>
type DisablePasswordForm = z.infer<typeof disablePasswordSchema>

export default function SettingsPage() {
  const { addToast } = useToast()
  const { theme, setTheme } = useTheme()
  const language = useAppStore((s) => s.language)
  const setLanguage = useAppStore((s) => s.setLanguage)

  const { data: settings, isLoading } = useSettings()
  const updateSettings = useUpdateSettings()
  const changePassword = useChangeMasterPassword()
  const exportConfig = useExportConfig()
  const importConfig = useImportConfig()
  const { data: excludedSuppliers } = useExcludedSuppliers()
  const updateExcluded = useUpdateExcludedSuppliers()
  const { data: setupStatus } = useAppSetupStatus()
  const togglePassword = useTogglePassword()

  const passwordRequired = setupStatus?.password_required ?? true

  const fileInputRef = useRef<HTMLInputElement>(null)
  const [passwordError, setPasswordError] = useState('')
  const [toggleError, setToggleError] = useState('')
  const [showEnableForm, setShowEnableForm] = useState(false)
  const [showDisableForm, setShowDisableForm] = useState(false)
  const [storageMode, setStorageMode] = useState<null | 'choose' | 'browse' | 'manual'>(null)
  const [manualPath, setManualPath] = useState('')

  const storageForm = useForm<StorageForm>({
    resolver: zodResolver(storageSchema),
    values: { storage_path: settings?.storage_path ?? '' },
  })

  const passwordForm = useForm<PasswordForm>({
    resolver: zodResolver(passwordSchema),
    defaultValues: { current_password: '', new_password: '', confirm_password: '' },
  })

  const enablePasswordForm = useForm<EnablePasswordForm>({
    resolver: zodResolver(enablePasswordSchema),
    defaultValues: { password: '', confirm_password: '' },
  })

  const disablePasswordForm = useForm<DisablePasswordForm>({
    resolver: zodResolver(disablePasswordSchema),
    defaultValues: { current_password: '' },
  })

  const onEnablePassword = async (data: EnablePasswordForm) => {
    setToggleError('')
    try {
      await togglePassword.mutateAsync({ enable: true, password: data.password })
      addToast({ title: 'Wachtwoordbeveiliging ingeschakeld', variant: 'success' })
      setShowEnableForm(false)
      enablePasswordForm.reset()
    } catch {
      setToggleError('Kon wachtwoord niet inschakelen. Probeer het opnieuw.')
    }
  }

  const onDisablePassword = async (data: DisablePasswordForm) => {
    setToggleError('')
    try {
      await togglePassword.mutateAsync({ enable: false, current_password: data.current_password })
      addToast({ title: 'Wachtwoordbeveiliging uitgeschakeld', variant: 'success' })
      setShowDisableForm(false)
      disablePasswordForm.reset()
    } catch {
      setToggleError('Onjuist wachtwoord. Controleer je invoer en probeer opnieuw.')
    }
  }

  const onSaveStorage = async (data: StorageForm) => {
    try {
      await updateSettings.mutateAsync({ storage_path: data.storage_path })
      addToast({ title: 'Opslagmap bijgewerkt', variant: 'success' })
    } catch {
      addToast({ title: 'Opslaan mislukt', description: 'Controleer of het pad geldig is en probeer opnieuw.', variant: 'error' })
    }
  }

  const onChangePassword = async (data: PasswordForm) => {
    setPasswordError('')
    try {
      await changePassword.mutateAsync({
        old_password: data.current_password,
        new_password: data.new_password,
      })
      addToast({ title: 'Wachtwoord gewijzigd', variant: 'success' })
      passwordForm.reset()
    } catch {
      setPasswordError('Huidig wachtwoord is onjuist. Controleer je invoer en probeer opnieuw.')
    }
  }

  const onExport = async () => {
    try {
      const blob = await exportConfig.mutateAsync()
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `easybtw-config-${new Date().toISOString().split('T')[0]}.json`
      a.click()
      URL.revokeObjectURL(url)
      addToast({ title: 'Configuratie geexporteerd', variant: 'success' })
    } catch {
      addToast({ title: 'Export mislukt', variant: 'error' })
    }
  }

  const onImport = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    try {
      await importConfig.mutateAsync(file)
      addToast({ title: 'Configuratie geimporteerd', description: 'Herstart de applicatie voor volledige toepassing.', variant: 'success' })
    } catch {
      addToast({ title: 'Import mislukt', description: 'Controleer of het bestand een geldig EasyBTW configuratiebestand is.', variant: 'error' })
    }
    if (fileInputRef.current) fileInputRef.current.value = ''
  }

  const onThemeChange = (newTheme: string) => {
    const t = newTheme as 'light' | 'dark' | 'system'
    setTheme(t)
    addToast({ title: 'Thema gewijzigd', variant: 'success' })
  }

  const onLanguageChange = (newLang: string) => {
    const l = newLang as 'nl' | 'en'
    setLanguage(l)
    addToast({ title: 'Taal gewijzigd', variant: 'success' })
  }

  if (isLoading) {
    return <div className="animate-pulse text-muted-foreground p-8">Laden...</div>
  }

  return (
    <div className="space-y-6 max-w-2xl">
      <PageHeader title="Instellingen" />

      {/* Storage */}
      <Card>
        <form onSubmit={storageForm.handleSubmit(onSaveStorage)}>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-lg">
              <FolderOpen className="h-5 w-5" />
              Opslag
            </CardTitle>
            <CardDescription>Kies waar facturen worden opgeslagen</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-3">
              <Label>Opslagmap</Label>
              {/* Current path display */}
              <div className="flex items-center gap-3">
                {settings?.storage_path ? (
                  <div className="flex flex-1 items-center gap-2 rounded-md border border-green-200 bg-green-50 px-3 py-2 dark:border-green-800 dark:bg-green-950">
                    <CheckCircle2 className="h-4 w-4 shrink-0 text-green-600 dark:text-green-400" />
                    <span className="font-mono text-sm truncate">{storageForm.watch('storage_path')}</span>
                  </div>
                ) : (
                  <div className="flex-1 rounded-md border bg-muted/50 px-3 py-2 font-mono text-sm text-muted-foreground">
                    Niet ingesteld
                  </div>
                )}
                {storageMode ? (
                  <Button type="button" variant="outline" size="sm" onClick={() => setStorageMode(null)}>
                    Sluiten
                  </Button>
                ) : (
                  <Button type="button" variant="outline" size="sm" onClick={() => setStorageMode('choose')}>
                    Wijzigen
                  </Button>
                )}
              </div>

              {/* Step 1: Choose action */}
              {storageMode === 'choose' && (
                <div className="space-y-3">
                  <button
                    type="button"
                    onClick={() => setStorageMode('browse')}
                    className="flex w-full items-center gap-4 rounded-lg border p-3 text-left hover:border-primary hover:bg-accent transition-colors"
                  >
                    <div className="rounded-full bg-primary/10 p-2">
                      <FolderOpen className="h-4 w-4 text-primary" />
                    </div>
                    <div>
                      <p className="font-medium text-sm">Map selecteren of aanmaken</p>
                      <p className="text-xs text-muted-foreground">Blader door je mappen</p>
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
              )}

              {/* Step 2a: Folder browser */}
              {storageMode === 'browse' && (
                <div className="space-y-2">
                  <FolderBrowser
                    value={storageForm.getValues('storage_path')}
                    onSelect={(path) => {
                      storageForm.setValue('storage_path', path, { shouldValidate: true, shouldDirty: true })
                      setStorageMode(null)
                    }}
                  />
                  <Button type="button" variant="ghost" size="sm" onClick={() => setStorageMode('choose')} className="text-muted-foreground">
                    Terug naar opties
                  </Button>
                </div>
              )}

              {/* Step 2b: Manual path input */}
              {storageMode === 'manual' && (
                <div className="space-y-2">
                  <Input
                    value={manualPath}
                    onChange={(e) => setManualPath(e.target.value)}
                    placeholder="/pad/naar/facturen/map"
                    autoFocus
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') {
                        e.preventDefault()
                        if (manualPath.trim()) {
                          storageForm.setValue('storage_path', manualPath.trim(), { shouldValidate: true, shouldDirty: true })
                          setStorageMode(null)
                        }
                      }
                    }}
                  />
                  <div className="flex items-center gap-2">
                    <Button type="button" variant="ghost" size="sm" onClick={() => setStorageMode('choose')} className="text-muted-foreground">
                      Terug naar opties
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      disabled={!manualPath.trim()}
                      onClick={() => {
                        storageForm.setValue('storage_path', manualPath.trim(), { shouldValidate: true, shouldDirty: true })
                        setStorageMode(null)
                      }}
                    >
                      Pad gebruiken
                    </Button>
                  </div>
                </div>
              )}

              {storageForm.formState.errors.storage_path && (
                <p className="text-sm text-destructive">{storageForm.formState.errors.storage_path.message}</p>
              )}
            </div>
          </CardContent>
          <CardFooter>
            <Button type="submit" size="sm" disabled={updateSettings.isPending}>
              <Save className="mr-2 h-4 w-4" />
              {updateSettings.isPending ? 'Opslaan...' : 'Opslaan'}
            </Button>
          </CardFooter>
        </form>
      </Card>

      {/* Scanning */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <ScanLine className="h-5 w-5" />
            Scannen
          </CardTitle>
          <CardDescription>Instellingen voor email- en portalscans</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="scan-mode">Modus</Label>
            <Select
              id="scan-mode"
              value={settings?.scan_mode ?? 'manual'}
              onChange={(e) => updateSettings.mutate({ scan_mode: e.target.value }, {
                onSuccess: () => addToast({ title: 'Scanmodus bijgewerkt', variant: 'success' }),
              })}
            >
              <option value="manual">Handmatig</option>
              <option value="auto">Automatisch</option>
            </Select>
          </div>
          <div className="space-y-2">
            <Label htmlFor="scan-period">Periode</Label>
            <Select
              id="scan-period"
              value={settings?.scan_period ?? 'last_quarter'}
              onChange={(e) => updateSettings.mutate({ scan_period: e.target.value }, {
                onSuccess: () => addToast({ title: 'Scanperiode bijgewerkt', variant: 'success' }),
              })}
            >
              <option value="last_quarter">Afgelopen kwartaal</option>
              <option value="custom">Aangepaste periode</option>
            </Select>
          </div>
          {(settings?.scan_period ?? 'last_quarter') === 'last_quarter' && (
            <div className="rounded-md bg-muted/50 px-3 py-2 text-sm text-muted-foreground">
              {(() => {
                const prev = subQuarters(new Date(), 1)
                const from = startOfQuarter(prev)
                const to = endOfQuarter(prev)
                return `${format(from, 'd MMM yyyy', { locale: nl })} - ${format(to, 'd MMM yyyy', { locale: nl })}`
              })()}
            </div>
          )}
          {settings?.scan_period === 'custom' && (
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor="scan-date-from">Van</Label>
                <Input
                  id="scan-date-from"
                  type="date"
                  value={settings?.scan_date_from ?? ''}
                  onChange={(e) => updateSettings.mutate({ scan_date_from: e.target.value }, {
                    onSuccess: () => addToast({ title: 'Startdatum bijgewerkt', variant: 'success' }),
                  })}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="scan-date-to">Tot</Label>
                <Input
                  id="scan-date-to"
                  type="date"
                  value={settings?.scan_date_to ?? ''}
                  onChange={(e) => updateSettings.mutate({ scan_date_to: e.target.value }, {
                    onSuccess: () => addToast({ title: 'Einddatum bijgewerkt', variant: 'success' }),
                  })}
                />
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Excluded Suppliers */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <Ban className="h-5 w-5" />
            Uitgesloten leveranciers
          </CardTitle>
          <CardDescription>Facturen van deze leveranciers worden niet getoond en bij scans overgeslagen</CardDescription>
        </CardHeader>
        <CardContent>
          {excludedSuppliers && excludedSuppliers.length > 0 ? (
            <div className="flex flex-wrap gap-2">
              {excludedSuppliers.map((supplier) => (
                <span
                  key={supplier}
                  className="inline-flex items-center gap-1 rounded-md border bg-muted/50 px-2.5 py-1 text-sm"
                >
                  {supplier}
                  <button
                    onClick={async () => {
                      const updated = excludedSuppliers.filter((s) => s !== supplier)
                      try {
                        await updateExcluded.mutateAsync(updated)
                        addToast({ title: `${supplier} weer toegevoegd`, variant: 'success' })
                      } catch {
                        addToast({ title: 'Verwijderen mislukt', variant: 'error' })
                      }
                    }}
                    className="ml-0.5 rounded-sm hover:bg-muted"
                    aria-label={`${supplier} weer toevoegen`}
                    disabled={updateExcluded.isPending}
                  >
                    <X className="h-3 w-3 text-muted-foreground hover:text-foreground" />
                  </button>
                </span>
              ))}
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">Geen leveranciers uitgesloten</p>
          )}
        </CardContent>
      </Card>

      {/* Appearance */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <Palette className="h-5 w-5" />
            Weergave
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="settings-theme">Thema</Label>
            <Select id="settings-theme" value={theme} onChange={(e) => onThemeChange(e.target.value)}>
              <option value="system">Systeem (volg OS)</option>
              <option value="light">Licht</option>
              <option value="dark">Donker</option>
            </Select>
          </div>
          <div className="space-y-2">
            <Label htmlFor="settings-language">Taal</Label>
            <Select id="settings-language" value={language} onChange={(e) => onLanguageChange(e.target.value)}>
              <option value="nl">Nederlands</option>
              <option value="en">English</option>
            </Select>
          </div>
        </CardContent>
      </Card>

      {/* Security */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <Shield className="h-5 w-5" />
            Beveiliging
          </CardTitle>
          <CardDescription>
            {passwordRequired ? 'Wachtwoordbeveiliging is ingeschakeld' : 'Geen wachtwoord ingesteld'}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {toggleError && (
            <div className="flex items-center gap-2 rounded-md bg-destructive/10 p-3 text-sm text-destructive" role="alert">
              <AlertCircle className="h-4 w-4 shrink-0" />
              {toggleError}
            </div>
          )}

          {passwordRequired ? (
            <>
              {/* Change password form */}
              <form onSubmit={passwordForm.handleSubmit(onChangePassword)} className="space-y-4">
                {passwordError && (
                  <div className="flex items-center gap-2 rounded-md bg-destructive/10 p-3 text-sm text-destructive" role="alert">
                    <AlertCircle className="h-4 w-4 shrink-0" />
                    {passwordError}
                  </div>
                )}
                <div className="space-y-2">
                  <Label htmlFor="current-password">Huidig wachtwoord</Label>
                  <PasswordInput id="current-password" {...passwordForm.register('current_password')} aria-invalid={!!passwordForm.formState.errors.current_password} />
                  {passwordForm.formState.errors.current_password && <p className="text-sm text-destructive">{passwordForm.formState.errors.current_password.message}</p>}
                </div>
                <div className="space-y-2">
                  <Label htmlFor="new-password">Nieuw wachtwoord</Label>
                  <PasswordInput id="new-password" placeholder="Minimaal 8 tekens" {...passwordForm.register('new_password')} aria-invalid={!!passwordForm.formState.errors.new_password} />
                  {passwordForm.formState.errors.new_password && <p className="text-sm text-destructive">{passwordForm.formState.errors.new_password.message}</p>}
                </div>
                <div className="space-y-2">
                  <Label htmlFor="confirm-new-password">Bevestig nieuw wachtwoord</Label>
                  <PasswordInput id="confirm-new-password" {...passwordForm.register('confirm_password')} aria-invalid={!!passwordForm.formState.errors.confirm_password} />
                  {passwordForm.formState.errors.confirm_password && <p className="text-sm text-destructive">{passwordForm.formState.errors.confirm_password.message}</p>}
                </div>
                <Button type="submit" size="sm" disabled={changePassword.isPending}>
                  {changePassword.isPending ? 'Wijzigen...' : 'Wachtwoord wijzigen'}
                </Button>
              </form>

              <div className="border-t pt-4">
                {showDisableForm ? (
                  <form onSubmit={disablePasswordForm.handleSubmit(onDisablePassword)} className="space-y-3">
                    <p className="text-sm text-muted-foreground">Voer je huidig wachtwoord in om beveiliging uit te schakelen.</p>
                    <div className="space-y-2">
                      <Label htmlFor="disable-password">Huidig wachtwoord</Label>
                      <PasswordInput id="disable-password" autoFocus {...disablePasswordForm.register('current_password')} />
                      {disablePasswordForm.formState.errors.current_password && <p className="text-sm text-destructive">{disablePasswordForm.formState.errors.current_password.message}</p>}
                    </div>
                    <div className="flex gap-2">
                      <Button type="button" variant="ghost" size="sm" onClick={() => { setShowDisableForm(false); setToggleError(''); disablePasswordForm.reset() }}>Annuleren</Button>
                      <Button type="submit" variant="destructive" size="sm" disabled={togglePassword.isPending}>
                        {togglePassword.isPending ? 'Bezig...' : 'Beveiliging uitschakelen'}
                      </Button>
                    </div>
                  </form>
                ) : (
                  <Button variant="outline" size="sm" onClick={() => setShowDisableForm(true)}>
                    <ShieldOff className="mr-2 h-4 w-4" />
                    Wachtwoord uitschakelen
                  </Button>
                )}
              </div>
            </>
          ) : (
            <>
              <div className="flex items-center gap-2 rounded-md bg-muted/50 p-3 text-sm text-muted-foreground">
                <ShieldOff className="h-4 w-4 shrink-0" />
                De app opent zonder wachtwoord. Credentials zijn lokaal versleuteld.
              </div>

              {showEnableForm ? (
                <form onSubmit={enablePasswordForm.handleSubmit(onEnablePassword)} className="space-y-3">
                  <div className="space-y-2">
                    <Label htmlFor="enable-password">Nieuw wachtwoord</Label>
                    <PasswordInput id="enable-password" placeholder="Minimaal 8 tekens" autoFocus {...enablePasswordForm.register('password')} />
                    {enablePasswordForm.formState.errors.password && <p className="text-sm text-destructive">{enablePasswordForm.formState.errors.password.message}</p>}
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="enable-confirm">Bevestig wachtwoord</Label>
                    <PasswordInput id="enable-confirm" {...enablePasswordForm.register('confirm_password')} />
                    {enablePasswordForm.formState.errors.confirm_password && <p className="text-sm text-destructive">{enablePasswordForm.formState.errors.confirm_password.message}</p>}
                  </div>
                  <div className="flex gap-2">
                    <Button type="button" variant="ghost" size="sm" onClick={() => { setShowEnableForm(false); setToggleError(''); enablePasswordForm.reset() }}>Annuleren</Button>
                    <Button type="submit" size="sm" disabled={togglePassword.isPending}>
                      {togglePassword.isPending ? 'Bezig...' : 'Wachtwoord inschakelen'}
                    </Button>
                  </div>
                </form>
              ) : (
                <Button variant="outline" size="sm" onClick={() => setShowEnableForm(true)}>
                  <Shield className="mr-2 h-4 w-4" />
                  Wachtwoord inschakelen
                </Button>
              )}
            </>
          )}
        </CardContent>
      </Card>

      {/* Data */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <Database className="h-5 w-5" />
            Data
          </CardTitle>
          <CardDescription>Exporteer of importeer je configuratie</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="flex flex-wrap gap-3">
            <Button variant="outline" onClick={onExport} disabled={exportConfig.isPending}>
              <Download className="mr-2 h-4 w-4" />
              {exportConfig.isPending ? 'Exporteren...' : 'Configuratie exporteren'}
            </Button>
            <Button variant="outline" onClick={() => fileInputRef.current?.click()} disabled={importConfig.isPending}>
              <Upload className="mr-2 h-4 w-4" />
              {importConfig.isPending ? 'Importeren...' : 'Configuratie importeren'}
            </Button>
            <input
              ref={fileInputRef}
              type="file"
              accept=".json"
              className="hidden"
              onChange={onImport}
              aria-label="Configuratiebestand selecteren"
            />
          </div>
        </CardContent>
      </Card>

      {/* About */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <Info className="h-5 w-5" />
            Over EasyBTW
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="space-y-1 text-sm text-muted-foreground">
            <p>Versie 1.0.0</p>
            <p>Automatische Factuur Manager</p>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
