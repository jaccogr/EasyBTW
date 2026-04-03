import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { useAppStore } from '@/stores/app-store'
import { useTheme } from '@/hooks/use-theme'
import { useUnlock, useSetupMasterPassword, useAppSetupStatus } from '@/hooks/use-settings'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Card, CardHeader, CardTitle, CardDescription, CardContent, CardFooter } from '@/components/ui/card'
import { PasswordInput } from '@/components/shared/password-input'
import { Sun, Moon, Monitor, Lock, AlertCircle, ShieldOff } from 'lucide-react'

const unlockSchema = z.object({
  password: z.string().min(1, 'Wachtwoord is verplicht'),
})

const setupSchema = z.object({
  password: z.string().min(8, 'Minimaal 8 tekens'),
  confirmPassword: z.string().min(1, 'Bevestig je wachtwoord'),
}).refine((data) => data.password === data.confirmPassword, {
  message: 'Wachtwoorden komen niet overeen',
  path: ['confirmPassword'],
})

type UnlockForm = z.infer<typeof unlockSchema>
type SetupForm = z.infer<typeof setupSchema>

export default function UnlockPage() {
  const navigate = useNavigate()
  const setUnlocked = useAppStore((s) => s.setUnlocked)
  const setFirstRun = useAppStore((s) => s.setFirstRun)
  const { theme, setTheme } = useTheme()
  const { data: setupStatus, isLoading: statusLoading } = useAppSetupStatus()
  const unlockMutation = useUnlock()
  const setupMutation = useSetupMasterPassword()
  const [error, setError] = useState('')
  const [setupMode, setSetupMode] = useState<'choose' | 'password'>('choose')

  const needsSetup = setupStatus ? !setupStatus.is_setup : false

  // Auto-redirect if already unlocked (no-password mode auto-unlock)
  useEffect(() => {
    if (setupStatus?.is_setup && setupStatus?.is_unlocked) {
      setUnlocked(true)
      setFirstRun(false)
      navigate('/')
    }
  }, [setupStatus, setUnlocked, setFirstRun, navigate])

  const unlockForm = useForm<UnlockForm>({
    resolver: zodResolver(unlockSchema),
    defaultValues: { password: '' },
  })

  const setupForm = useForm<SetupForm>({
    resolver: zodResolver(setupSchema),
    defaultValues: { password: '', confirmPassword: '' },
  })

  const onUnlock = async (data: UnlockForm) => {
    setError('')
    try {
      await unlockMutation.mutateAsync(data.password)
      setUnlocked(true)
      setFirstRun(false)
      navigate('/')
    } catch {
      setError('Onjuist wachtwoord. Controleer je invoer en probeer opnieuw.')
      // Re-set the password value so the field is not cleared on error
      unlockForm.setValue('password', data.password)
    }
  }

  const onSetup = async (data: SetupForm) => {
    setError('')
    try {
      await setupMutation.mutateAsync({ password: data.password })
      setUnlocked(true)
      setFirstRun(true)
      navigate('/setup')
    } catch {
      setError('Er ging iets mis bij het aanmaken van het wachtwoord. Probeer het opnieuw.')
    }
  }

  const onSkipPassword = async () => {
    setError('')
    try {
      await setupMutation.mutateAsync({ skip_password: true })
      setUnlocked(true)
      setFirstRun(true)
      navigate('/setup')
    } catch {
      setError('Er ging iets mis. Probeer het opnieuw.')
    }
  }

  const ThemeIcon = theme === 'dark' ? Moon : theme === 'light' ? Sun : Monitor
  const cycleTheme = () => {
    const next = theme === 'light' ? 'dark' : theme === 'dark' ? 'system' : 'light'
    setTheme(next)
  }

  if (statusLoading) {
    return (
      <div className="flex h-screen items-center justify-center">
        <div className="animate-pulse text-muted-foreground">Laden...</div>
      </div>
    )
  }

  return (
    <div className="flex min-h-screen flex-col items-center justify-center p-4 bg-background">
      <Button
        variant="ghost"
        size="icon"
        className="absolute top-4 right-4"
        onClick={cycleTheme}
        aria-label={`Thema wisselen (huidig: ${theme})`}
      >
        <ThemeIcon className="h-5 w-5" />
      </Button>

      <div className="mb-8 text-center">
        <h1 className="text-4xl font-bold text-primary">EasyBTW</h1>
        <p className="mt-2 text-muted-foreground">Automatische Factuur Manager</p>
      </div>

      {needsSetup ? (
        setupMode === 'choose' ? (
          <Card className="w-full max-w-md">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Lock className="h-5 w-5" />
                Welkom bij EasyBTW
              </CardTitle>
              <CardDescription>
                Kies hoe je de app wilt beveiligen. Je kunt dit later altijd wijzigen in Instellingen.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {error && (
                <div className="flex items-center gap-2 rounded-md bg-destructive/10 p-3 text-sm text-destructive" role="alert">
                  <AlertCircle className="h-4 w-4 shrink-0" />
                  {error}
                </div>
              )}
              <button
                type="button"
                onClick={() => setSetupMode('password')}
                className="flex w-full items-center gap-4 rounded-lg border p-4 text-left hover:border-primary hover:bg-accent transition-colors"
              >
                <div className="rounded-full bg-primary/10 p-2.5">
                  <Lock className="h-5 w-5 text-primary" />
                </div>
                <div>
                  <p className="font-medium">Beveilig met wachtwoord</p>
                  <p className="text-sm text-muted-foreground">Elke keer ontgrendelen met een master wachtwoord</p>
                </div>
              </button>
              <button
                type="button"
                onClick={onSkipPassword}
                disabled={setupMutation.isPending}
                className="flex w-full items-center gap-4 rounded-lg border p-4 text-left hover:border-primary hover:bg-accent transition-colors disabled:opacity-50"
              >
                <div className="rounded-full bg-muted p-2.5">
                  <ShieldOff className="h-5 w-5 text-muted-foreground" />
                </div>
                <div>
                  <p className="font-medium">
                    {setupMutation.isPending ? 'Bezig...' : 'Zonder wachtwoord doorgaan'}
                  </p>
                  <p className="text-sm text-muted-foreground">De app opent direct, credentials zijn lokaal versleuteld</p>
                </div>
              </button>
            </CardContent>
          </Card>
        ) : (
          <Card className="w-full max-w-md">
            <form onSubmit={setupForm.handleSubmit(onSetup)}>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Lock className="h-5 w-5" />
                  Wachtwoord aanmaken
                </CardTitle>
                <CardDescription>
                  Dit wachtwoord is nodig om de applicatie te ontgrendelen.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex items-start gap-2 rounded-md bg-amber-50 dark:bg-amber-950 border border-amber-200 dark:border-amber-800 p-3 text-sm" role="alert">
                  <AlertCircle className="h-4 w-4 text-amber-600 dark:text-amber-400 mt-0.5 shrink-0" />
                  <div className="text-amber-800 dark:text-amber-200">
                    <p className="font-medium">Onthoud dit wachtwoord goed!</p>
                    <p className="mt-1">Als je dit wachtwoord vergeet, kunnen je opgeslagen gegevens niet meer worden ontsleuteld.</p>
                  </div>
                </div>
                {error && (
                  <div className="flex items-center gap-2 rounded-md bg-destructive/10 p-3 text-sm text-destructive" role="alert">
                    <AlertCircle className="h-4 w-4 shrink-0" />
                    {error}
                  </div>
                )}
                <div className="space-y-2">
                  <Label htmlFor="setup-password">Master wachtwoord</Label>
                  <PasswordInput
                    id="setup-password"
                    placeholder="Minimaal 8 tekens"
                    autoFocus
                    {...setupForm.register('password')}
                    aria-invalid={!!setupForm.formState.errors.password}
                    aria-describedby={setupForm.formState.errors.password ? 'setup-password-error' : undefined}
                  />
                  {setupForm.formState.errors.password && (
                    <p id="setup-password-error" className="text-sm text-destructive">
                      {setupForm.formState.errors.password.message}
                    </p>
                  )}
                </div>
                <div className="space-y-2">
                  <Label htmlFor="setup-confirm">Bevestig wachtwoord</Label>
                  <PasswordInput
                    id="setup-confirm"
                    placeholder="Herhaal je wachtwoord"
                    {...setupForm.register('confirmPassword')}
                    aria-invalid={!!setupForm.formState.errors.confirmPassword}
                    aria-describedby={setupForm.formState.errors.confirmPassword ? 'setup-confirm-error' : undefined}
                  />
                  {setupForm.formState.errors.confirmPassword && (
                    <p id="setup-confirm-error" className="text-sm text-destructive">
                      {setupForm.formState.errors.confirmPassword.message}
                    </p>
                  )}
                </div>
              </CardContent>
              <CardFooter className="flex gap-2">
                <Button
                  type="button"
                  variant="ghost"
                  onClick={() => { setSetupMode('choose'); setError('') }}
                >
                  Terug
                </Button>
                <Button
                  type="submit"
                  className="flex-1"
                  disabled={setupMutation.isPending}
                >
                  {setupMutation.isPending ? 'Bezig...' : 'Wachtwoord aanmaken'}
                </Button>
              </CardFooter>
            </form>
          </Card>
        )
      ) : (
        <Card className="w-full max-w-md">
          <form onSubmit={unlockForm.handleSubmit(onUnlock)}>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Lock className="h-5 w-5" />
                Ontgrendelen
              </CardTitle>
              <CardDescription>
                Voer je master wachtwoord in om EasyBTW te gebruiken.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div aria-live="assertive">
                {error && (
                  <div className="flex items-center gap-2 rounded-md bg-destructive/10 p-3 text-sm text-destructive" role="alert">
                    <AlertCircle className="h-4 w-4 shrink-0" />
                    {error}
                  </div>
                )}
              </div>
              <div className="space-y-2">
                <Label htmlFor="unlock-password">Wachtwoord</Label>
                <PasswordInput
                  id="unlock-password"
                  placeholder="Voer je master wachtwoord in"
                  autoFocus
                  {...unlockForm.register('password')}
                  aria-invalid={!!unlockForm.formState.errors.password || !!error}
                />
                {unlockForm.formState.errors.password && (
                  <p className="text-sm text-destructive">
                    {unlockForm.formState.errors.password.message}
                  </p>
                )}
              </div>
            </CardContent>
            <CardFooter>
              <Button
                type="submit"
                className="w-full"
                disabled={unlockMutation.isPending}
              >
                {unlockMutation.isPending ? 'Bezig...' : 'Ontgrendelen'}
              </Button>
            </CardFooter>
          </form>
        </Card>
      )}
    </div>
  )
}
