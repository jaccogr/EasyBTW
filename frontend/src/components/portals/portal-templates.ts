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
    login_url: 'https://console.anthropic.com',
    instructions: [
      { action: 'navigate', value: 'https://console.anthropic.com/settings/billing', description: 'Ga naar facturering' },
      { action: 'click', selector: 'a[href*="invoice"]', description: 'Klik op factuur download' },
      { action: 'wait_for_email', value: 'billing@anthropic.com', timeout_ms: 120000, description: 'Wacht op email met downloadlink' },
      { action: 'follow_email_link', value: 'invoice|receipt|download', description: 'Volg downloadlink uit email' },
      { action: 'wait', value: '3', description: 'Wacht op download' },
      { action: 'download_pdf', selector: 'a[href*="pdf"]', description: 'Download factuur PDF' },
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
