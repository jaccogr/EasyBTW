import type { ScrapeStep } from '@/types'

export interface LocalPortalTemplate {
  id: string
  name: string
  login_url: string
  instructions: ScrapeStep[]
}

export const PORTAL_TEMPLATES: LocalPortalTemplate[] = [
  {
    id: 'anthropic',
    name: 'Anthropic',
    login_url: 'https://platform.claude.com',
    instructions: [
      { action: 'navigate', value: 'https://platform.claude.com/login', description: 'Ga naar loginpagina' },
      { action: 'wait_for', selector: 'input[name="email"]', timeout_ms: 15000, description: 'Wacht tot loginpagina geladen is' },
      { action: 'fill', selector: 'input[name="email"]', value: '{{email}}', description: 'Vul e-mailadres in' },
      { action: 'click_text', value: 'Continue with email', description: 'Klik op "Continue with email"' },
      { action: 'wait_for_email', value: 'no-reply@mail.anthropic.com', timeout_ms: 120000, description: 'Wacht op magic link email' },
      { action: 'follow_email_link', value: 'anthropic\\.com|claude\\.com', description: 'Volg magic link om in te loggen' },
      { action: 'wait', value: '5', description: 'Wacht op inloggen' },
      { action: 'navigate', value: 'https://platform.claude.com/settings/billing', description: 'Ga naar facturering' },
      { action: 'wait', value: '3', description: 'Wacht op laden' },
      { action: 'download_all_pdfs', selector: 'a[href*="invoice"]', description: 'Download alle facturen' },
    ],
  },
  {
    id: 'openai',
    name: 'OpenAI',
    login_url: 'https://platform.openai.com',
    instructions: [
      { action: 'navigate', value: 'https://platform.openai.com/settings/organization/billing/history', description: 'Ga naar facturatiegeschiedenis' },
      { action: 'wait', value: '3', description: 'Wacht op laden' },
      { action: 'download_all_pdfs', selector: 'a[href*="invoice"]', description: 'Download alle facturen' },
    ],
  },
  {
    id: 'kpn',
    name: 'KPN',
    login_url: 'https://www.kpn.com/mijn-kpn',
    instructions: [
      { action: 'navigate', value: 'https://www.kpn.com/mijn-kpn/facturen', description: 'Ga naar facturen' },
      { action: 'wait', value: '3', description: 'Wacht op laden' },
      { action: 'download_all_pdfs', selector: 'a[href*="factuur"]', description: 'Download alle facturen' },
    ],
  },
  {
    id: 'custom',
    name: 'Aangepast portal',
    login_url: '',
    instructions: [],
  },
]
