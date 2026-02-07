import { useState, useEffect } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { usePortal, useCreatePortal, useUpdatePortal } from '@/hooks/use-portals'
import { useEmailAccounts } from '@/hooks/use-email-config'
import { PORTAL_TEMPLATES } from '@/components/portals/portal-templates'
import { PageHeader } from '@/components/shared/page-header'
import { Card, CardHeader, CardTitle, CardDescription, CardContent, CardFooter } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { PasswordInput } from '@/components/shared/password-input'
import { useToast } from '@/components/ui/toast'
import type { ScrapeStep } from '@/types'
import {
  Globe, User, MousePointer, CheckCircle, ChevronRight, ChevronLeft,
  Plus, Trash2, Loader2,
} from 'lucide-react'

// --- Schemas ---

const step1Schema = z.object({
  name: z.string().min(1, 'Naam is verplicht').max(100),
  login_url: z.string().url('Voer een geldige URL in (inclusief https://)'),
})

const step2Schema = z.object({
  username: z.string().min(1, 'Gebruikersnaam is verplicht'),
  password: z.string().default(''),
})

type Step1Form = z.infer<typeof step1Schema>
type Step2Form = z.infer<typeof step2Schema>

const ACTION_OPTIONS = [
  { value: 'click', label: 'Klik op element (CSS)' },
  { value: 'click_text', label: 'Klik op tekst' },
  { value: 'fill', label: 'Tekst invoeren' },
  { value: 'navigate', label: 'Navigeer naar URL' },
  { value: 'wait', label: 'Wacht (seconden)' },
  { value: 'wait_for', label: 'Wacht op element' },
  { value: 'wait_for_email', label: 'Wacht op email' },
  { value: 'follow_email_link', label: 'Volg link uit email' },
  { value: 'download_pdf', label: 'Download PDF' },
  { value: 'download_all_pdfs', label: 'Download alle PDFs' },
]

const wizardSteps = [
  { icon: Globe, label: 'URL & Naam' },
  { icon: User, label: 'Login' },
  { icon: MousePointer, label: 'Instructies' },
  { icon: CheckCircle, label: 'Bevestig' },
]

export default function PortalWizardPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const { addToast } = useToast()
  const isEdit = !!id

  const { data: existingPortal } = usePortal(id)
  const { data: emailAccounts } = useEmailAccounts()
  const createPortal = useCreatePortal()
  const updatePortal = useUpdatePortal()

  const [currentStep, setCurrentStep] = useState(0)
  const [selectedTemplate, setSelectedTemplate] = useState<string | null>(null)
  const [instructions, setInstructions] = useState<ScrapeStep[]>([])

  const step1Form = useForm<Step1Form>({
    resolver: zodResolver(step1Schema),
    defaultValues: { name: '', login_url: '' },
  })

  const step2Form = useForm<Step2Form>({
    resolver: zodResolver(step2Schema),
    defaultValues: { username: '', password: '' },
  })

  // Load existing portal data
  useEffect(() => {
    if (existingPortal) {
      step1Form.reset({ name: existingPortal.name, login_url: existingPortal.login_url })
      step2Form.reset({ username: '', password: '' })
      setInstructions(existingPortal.instructions)
    }
  }, [existingPortal]) // eslint-disable-line react-hooks/exhaustive-deps

  const onTemplateSelect = (templateId: string) => {
    setSelectedTemplate(templateId)
    const template = PORTAL_TEMPLATES.find((t) => t.id === templateId)
    if (template && template.id !== 'custom') {
      step1Form.setValue('name', template.name)
      step1Form.setValue('login_url', template.login_url)
      setInstructions(template.instructions)

      // Auto-fill email from first active email account
      const activeAccount = emailAccounts?.find((a) => a.is_active)
      if (activeAccount?.username) {
        step2Form.setValue('username', activeAccount.username)
      }
    }
  }

  const addInstruction = () => {
    setInstructions([...instructions, { action: 'click', selector: '', description: '' }])
  }

  const updateInstruction = (index: number, field: string, value: string) => {
    const updated = [...instructions]
    updated[index] = { ...updated[index], [field]: value }
    setInstructions(updated)
  }

  const removeInstruction = (index: number) => {
    setInstructions(instructions.filter((_, i) => i !== index))
  }

  const goNext = async () => {
    if (currentStep === 0) {
      const valid = await step1Form.trigger()
      if (!valid) return
    } else if (currentStep === 1) {
      const valid = await step2Form.trigger()
      if (!valid) return
    }
    setCurrentStep(currentStep + 1)
  }

  const goBack = () => {
    setCurrentStep(currentStep - 1)
  }

  const getPlaceholder = (action: string) => {
    switch (action) {
      case 'navigate': return 'https://...'
      case 'click_text': return 'Bijv. "Facturen" of "Downloaden"'
      case 'wait': return 'Bijv. 3'
      case 'fill': return 'CSS selector'
      case 'download_pdf':
      case 'download_all_pdfs': return 'CSS selector voor download links'
      case 'wait_for': return 'CSS selector om op te wachten'
      case 'wait_for_email': return 'Afzender email (bijv. billing@anthropic.com)'
      case 'follow_email_link': return 'URL patroon (bijv. invoice|download)'
      default: return 'CSS selector'
    }
  }

  const VALUE_ACTIONS = ['navigate', 'wait', 'fill', 'click_text', 'wait_for_email', 'follow_email_link']

  const getInstructionValue = (step: ScrapeStep): string => {
    if (VALUE_ACTIONS.includes(step.action)) {
      return step.value ?? ''
    }
    return step.selector ?? ''
  }

  const getInstructionField = (action: string): string => {
    if (VALUE_ACTIONS.includes(action)) {
      return 'value'
    }
    return 'selector'
  }

  const onSave = async () => {
    try {
      const portalData = {
        name: step1Form.getValues('name'),
        login_url: step1Form.getValues('login_url'),
        username: step2Form.getValues('username'),
        password: step2Form.getValues('password'),
        instructions: instructions,
      }
      if (isEdit) {
        await updatePortal.mutateAsync({ id: id!, ...portalData })
      } else {
        await createPortal.mutateAsync(portalData)
      }
      addToast({ title: isEdit ? 'Portal bijgewerkt' : 'Portal aangemaakt', variant: 'success' })
      navigate('/portals')
    } catch {
      addToast({ title: 'Opslaan mislukt', description: 'Kon het portal niet opslaan. Probeer het opnieuw.', variant: 'error' })
    }
  }

  const isSaving = createPortal.isPending || updatePortal.isPending

  return (
    <div className="space-y-6 max-w-2xl">
      {/* Breadcrumb */}
      <nav className="flex items-center gap-1 text-sm text-muted-foreground" aria-label="Breadcrumb">
        <button onClick={() => navigate('/portals')} className="hover:text-foreground transition-colors">
          Portals
        </button>
        <ChevronRight className="h-3 w-3" />
        <span className="text-foreground font-medium">
          {isEdit ? existingPortal?.name ?? 'Bewerken' : 'Nieuw portal'}
        </span>
      </nav>

      <PageHeader
        title={isEdit ? 'Portal bewerken' : 'Portal toevoegen'}
        description={isEdit ? 'Pas de configuratie van dit portal aan' : 'Configureer een nieuw webportal voor automatisch facturen downloaden'}
      />

      {/* Template selection (only for new portals) */}
      {!isEdit && currentStep === 0 && !selectedTemplate && (
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">Kies een template</CardTitle>
            <CardDescription>Selecteer een bekende dienst of kies &apos;Aangepast&apos; om handmatig te configureren.</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid gap-3 sm:grid-cols-2">
              {PORTAL_TEMPLATES.map((template) => (
                <button
                  key={template.id}
                  onClick={() => onTemplateSelect(template.id)}
                  className="flex items-center gap-3 rounded-lg border p-4 text-left transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <div className="rounded-full bg-primary/10 p-2">
                    <Globe className="h-5 w-5 text-primary" />
                  </div>
                  <div>
                    <p className="font-medium">{template.name}</p>
                    {template.login_url && (
                      <p className="text-xs text-muted-foreground">{template.login_url}</p>
                    )}
                  </div>
                </button>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Wizard steps */}
      {(isEdit || selectedTemplate) && (
        <>
          {/* Step indicator */}
          <div className="flex items-center gap-2" role="navigation" aria-label="Wizard stappen">
            {wizardSteps.map((step, index) => (
              <div key={step.label} className="flex items-center">
                <div
                  className={`flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-medium transition-colors ${
                    index === currentStep
                      ? 'bg-primary text-primary-foreground'
                      : index < currentStep
                        ? 'bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-200'
                        : 'bg-muted text-muted-foreground'
                  }`}
                  aria-current={index === currentStep ? 'step' : undefined}
                >
                  <step.icon className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">{step.label}</span>
                </div>
                {index < wizardSteps.length - 1 && (
                  <ChevronRight className="mx-1 h-4 w-4 text-muted-foreground" />
                )}
              </div>
            ))}
          </div>

          <Card>
            {/* Step 1: URL & Name */}
            {currentStep === 0 && (
              <>
                <CardHeader>
                  <CardTitle>URL & Naam</CardTitle>
                  <CardDescription>Voer de naam en login-URL van het webportal in.</CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="space-y-2">
                    <Label htmlFor="portal-name">Portalnaam</Label>
                    <Input id="portal-name" placeholder="Bijv. Anthropic" autoFocus {...step1Form.register('name')} aria-invalid={!!step1Form.formState.errors.name} />
                    {step1Form.formState.errors.name && <p className="text-sm text-destructive">{step1Form.formState.errors.name.message}</p>}
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="portal-url">Login URL</Label>
                    <Input id="portal-url" placeholder="https://voorbeeld.com/login" {...step1Form.register('login_url')} aria-invalid={!!step1Form.formState.errors.login_url} />
                    {step1Form.formState.errors.login_url && <p className="text-sm text-destructive">{step1Form.formState.errors.login_url.message}</p>}
                  </div>
                </CardContent>
              </>
            )}

            {/* Step 2: Credentials */}
            {currentStep === 1 && (
              <>
                <CardHeader>
                  <CardTitle>Login-gegevens</CardTitle>
                  <CardDescription>Deze worden versleuteld opgeslagen en alleen gebruikt om in te loggen op het portal.</CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="space-y-2">
                    <Label htmlFor="portal-username">Gebruikersnaam / e-mailadres</Label>
                    <Input id="portal-username" autoFocus {...step2Form.register('username')} aria-invalid={!!step2Form.formState.errors.username} />
                    {step2Form.formState.errors.username && <p className="text-sm text-destructive">{step2Form.formState.errors.username.message}</p>}
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="portal-password">Wachtwoord <span className="text-muted-foreground font-normal">(optioneel, niet nodig voor magic-link portals)</span></Label>
                    <PasswordInput id="portal-password" {...step2Form.register('password')} aria-invalid={!!step2Form.formState.errors.password} />
                    {step2Form.formState.errors.password && <p className="text-sm text-destructive">{step2Form.formState.errors.password.message}</p>}
                  </div>
                </CardContent>
              </>
            )}

            {/* Step 3: Instructions */}
            {currentStep === 2 && (
              <>
                <CardHeader>
                  <CardTitle>Scrape-instructies</CardTitle>
                  <CardDescription>Configureer de stappen om facturen te vinden en downloaden.</CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="flex items-center justify-between">
                    <Label>Stappen</Label>
                    <Button type="button" variant="outline" size="sm" onClick={addInstruction}>
                      <Plus className="mr-1 h-3 w-3" />
                      Stap toevoegen
                    </Button>
                  </div>
                  {instructions.length === 0 && (
                    <p className="text-sm text-muted-foreground py-2">Geen stappen geconfigureerd. Voeg stappen toe om het scrape-proces te definiëren.</p>
                  )}
                  {instructions.map((instruction, index) => (
                    <div key={index} className="flex items-start gap-2 rounded-md border p-3">
                      <span className="mt-2 text-sm font-medium text-muted-foreground w-6">{index + 1}.</span>
                      <div className="flex-1 grid gap-2 sm:grid-cols-3">
                        <div>
                          <Label htmlFor={`instr-action-${index}`} className="sr-only">Actie</Label>
                          <Select
                            id={`instr-action-${index}`}
                            value={instruction.action}
                            onChange={(e) => updateInstruction(index, 'action', e.target.value)}
                          >
                            {ACTION_OPTIONS.map((opt) => (
                              <option key={opt.value} value={opt.value}>{opt.label}</option>
                            ))}
                          </Select>
                        </div>
                        <div>
                          <Label htmlFor={`instr-value-${index}`} className="sr-only">Waarde</Label>
                          <Input
                            id={`instr-value-${index}`}
                            placeholder={getPlaceholder(instruction.action)}
                            value={getInstructionValue(instruction)}
                            onChange={(e) => updateInstruction(index, getInstructionField(instruction.action), e.target.value)}
                          />
                        </div>
                        <div>
                          <Label htmlFor={`instr-desc-${index}`} className="sr-only">Beschrijving</Label>
                          <Input
                            id={`instr-desc-${index}`}
                            placeholder="Beschrijving (optioneel)"
                            value={instruction.description ?? ''}
                            onChange={(e) => updateInstruction(index, 'description', e.target.value)}
                          />
                        </div>
                      </div>
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        className="mt-0.5"
                        onClick={() => removeInstruction(index)}
                        aria-label={`Stap ${index + 1} verwijderen`}
                      >
                        <Trash2 className="h-4 w-4 text-destructive" />
                      </Button>
                    </div>
                  ))}
                </CardContent>
              </>
            )}

            {/* Step 4: Confirm */}
            {currentStep === 3 && (
              <>
                <CardHeader>
                  <CardTitle>Bevestig</CardTitle>
                  <CardDescription>Controleer de configuratie en sla op.</CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="rounded-md border p-4 space-y-3 text-sm">
                    <div className="flex justify-between">
                      <span className="text-muted-foreground">Naam</span>
                      <span className="font-medium">{step1Form.getValues('name')}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-muted-foreground">URL</span>
                      <span className="font-medium truncate max-w-xs">{step1Form.getValues('login_url')}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-muted-foreground">Gebruikersnaam</span>
                      <span className="font-medium">{step2Form.getValues('username')}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-muted-foreground">Scrape-stappen</span>
                      <span className="font-medium">{instructions.length}</span>
                    </div>
                  </div>

                  {instructions.length > 0 && (
                    <div className="rounded-md border p-4 space-y-2">
                      <p className="text-sm font-medium">Stappen:</p>
                      {instructions.map((step, i) => (
                        <div key={i} className="flex gap-2 text-sm text-muted-foreground">
                          <span className="font-mono">{i + 1}.</span>
                          <span>{step.description || `${step.action}: ${step.selector || step.value || ''}`}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </CardContent>
              </>
            )}

            {/* Navigation */}
            <CardFooter className="flex justify-between">
              <Button
                variant="outline"
                onClick={currentStep === 0 ? () => navigate('/portals') : goBack}
              >
                <ChevronLeft className="mr-1 h-4 w-4" />
                {currentStep === 0 ? 'Annuleren' : 'Vorige'}
              </Button>
              <div className="flex gap-2">
                {currentStep < 3 ? (
                  <Button onClick={goNext}>
                    Volgende
                    <ChevronRight className="ml-1 h-4 w-4" />
                  </Button>
                ) : (
                  <Button onClick={onSave} disabled={isSaving}>
                    {isSaving ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : null}
                    {isSaving ? 'Opslaan...' : 'Opslaan'}
                  </Button>
                )}
              </div>
            </CardFooter>
          </Card>
        </>
      )}
    </div>
  )
}
