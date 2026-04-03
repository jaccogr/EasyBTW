import { useState, useEffect } from 'react'
import { useCaptchaConfig, useUpdateCaptchaConfig } from '@/hooks/use-settings'
import { PageHeader } from '@/components/shared/page-header'
import { PasswordInput } from '@/components/shared/password-input'
import { Button } from '@/components/ui/button'
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '@/components/ui/card'
import { Label } from '@/components/ui/label'
import { useToast } from '@/components/ui/toast'
import { Shield, ShieldCheck, ExternalLink, AlertCircle, Monitor } from 'lucide-react'

export default function CaptchaServicesPage() {
  const { data: config, isLoading } = useCaptchaConfig()
  const updateConfig = useUpdateCaptchaConfig()
  const { addToast } = useToast()

  const [service, setService] = useState<string>('none')
  const [apiKey, setApiKey] = useState('')
  const [hasChanges, setHasChanges] = useState(false)

  useEffect(() => {
    if (config) {
      setService(config.service)
      setApiKey('')
      setHasChanges(false)
    }
  }, [config])

  const handleSave = async () => {
    try {
      await updateConfig.mutateAsync({
        service,
        api_key: service === '2captcha' && apiKey ? apiKey : undefined,
      })
      setApiKey('')
      setHasChanges(false)
      addToast({
        title: 'Captcha-instellingen opgeslagen',
        variant: 'success',
      })
    } catch {
      addToast({
        title: 'Opslaan mislukt',
        description: 'Controleer je invoer en probeer opnieuw.',
        variant: 'error',
      })
    }
  }

  if (isLoading) {
    return (
      <div className="space-y-6">
        <PageHeader title="Captcha Services" description="Configureer automatische captcha-oplossing voor portal scraping" />
        <div className="animate-pulse space-y-4">
          <div className="h-48 rounded-lg bg-muted" />
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Captcha Services"
        description="Configureer automatische captcha-oplossing voor portal scraping"
      />

      {/* Explanation card */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Shield className="h-5 w-5" />
            Waarom captcha-oplossing?
          </CardTitle>
        </CardHeader>
        <CardContent className="text-sm text-muted-foreground space-y-2">
          <p>
            Sommige websites (zoals OpenAI) gebruiken Cloudflare Turnstile om geautomatiseerde toegang te blokkeren.
            Zonder captcha-service verschijnt er een browservenster waar je de captcha handmatig kunt oplossen.
          </p>
          <p>
            Met een 2Captcha API key worden deze captcha's automatisch opgelost, zodat het scrapen volledig automatisch verloopt.
          </p>
        </CardContent>
      </Card>

      {/* Service selection */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Service kiezen</CardTitle>
          <CardDescription>Selecteer hoe captcha's worden opgelost</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {/* Option: No service */}
          <label
            className={`flex items-start gap-4 rounded-lg border p-4 cursor-pointer transition-colors ${
              service === 'none' ? 'border-primary bg-primary/5' : 'hover:bg-muted/50'
            }`}
          >
            <input
              type="radio"
              name="captcha-service"
              value="none"
              checked={service === 'none'}
              onChange={() => { setService('none'); setHasChanges(true) }}
              className="mt-1"
            />
            <div className="flex-1">
              <div className="flex items-center gap-2 font-medium">
                <Monitor className="h-4 w-4" />
                Handmatig (gratis)
              </div>
              <p className="text-sm text-muted-foreground mt-1">
                Bij een captcha verschijnt een browservenster. Je klikt de captcha zelf aan en de scraper gaat daarna verder.
              </p>
            </div>
          </label>

          {/* Option: 2Captcha */}
          <label
            className={`flex items-start gap-4 rounded-lg border p-4 cursor-pointer transition-colors ${
              service === '2captcha' ? 'border-primary bg-primary/5' : 'hover:bg-muted/50'
            }`}
          >
            <input
              type="radio"
              name="captcha-service"
              value="2captcha"
              checked={service === '2captcha'}
              onChange={() => { setService('2captcha'); setHasChanges(true) }}
              className="mt-1"
            />
            <div className="flex-1">
              <div className="flex items-center gap-2 font-medium">
                <ShieldCheck className="h-4 w-4" />
                2Captcha (automatisch)
              </div>
              <p className="text-sm text-muted-foreground mt-1">
                Captcha's worden automatisch opgelost via de 2Captcha API. Kosten: ~$2,99 per 1000 captcha's.
              </p>
              <a
                href="https://2captcha.com/?from=easybtw"
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 text-sm text-primary hover:underline mt-1"
                onClick={(e) => e.stopPropagation()}
              >
                2captcha.com <ExternalLink className="h-3 w-3" />
              </a>
            </div>
          </label>

          {/* API Key input (shown when 2captcha is selected) */}
          {service === '2captcha' && (
            <div className="ml-8 space-y-3 pt-2">
              <div className="space-y-2">
                <Label htmlFor="captcha-api-key">API Key</Label>
                <PasswordInput
                  id="captcha-api-key"
                  placeholder={config?.has_api_key ? 'API key is ingesteld (laat leeg om te behouden)' : 'Voer je 2Captcha API key in'}
                  value={apiKey}
                  onChange={(e) => { setApiKey(e.target.value); setHasChanges(true) }}
                />
                {config?.has_api_key && !apiKey && (
                  <p className="text-xs text-muted-foreground flex items-center gap-1">
                    <ShieldCheck className="h-3 w-3 text-green-500" />
                    API key is opgeslagen en versleuteld
                  </p>
                )}
              </div>
              {!config?.has_api_key && !apiKey && (
                <div className="flex items-start gap-2 rounded-md bg-amber-50 dark:bg-amber-950 border border-amber-200 dark:border-amber-800 p-3 text-sm">
                  <AlertCircle className="h-4 w-4 text-amber-600 dark:text-amber-400 mt-0.5 shrink-0" />
                  <p className="text-amber-800 dark:text-amber-200">
                    Voer je API key in. Je vindt deze op{' '}
                    <a
                      href="https://2captcha.com/enterpage"
                      target="_blank"
                      rel="noopener noreferrer"
                      className="underline"
                    >
                      2captcha.com/enterpage
                    </a>{' '}
                    na het aanmaken van een account.
                  </p>
                </div>
              )}
            </div>
          )}

          {/* Save button */}
          {hasChanges && (
            <div className="flex justify-end pt-2">
              <Button
                onClick={handleSave}
                disabled={updateConfig.isPending || (service === '2captcha' && !config?.has_api_key && !apiKey)}
              >
                {updateConfig.isPending ? 'Opslaan...' : 'Opslaan'}
              </Button>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
