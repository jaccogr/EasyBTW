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
      { action: 'navigate', value: 'https://console.anthropic.com/login', description: 'Ga naar loginpagina' },
      { action: 'wait_for', selector: 'input#email, input[name="email"], input[type="email"]', timeout_ms: 15000, description: 'Wacht tot loginpagina geladen is' },
      { action: 'click_text', value: 'Reject All Cookies', optional: true, description: 'Sluit cookie-banner (indien aanwezig)' },
      { action: 'wait', value: '1', description: 'Wacht even' },
      { action: 'fill', selector: 'input#email, input[name="email"], input[type="email"]', value: '{{email}}', description: 'Vul e-mailadres in' },
      { action: 'click_text', value: 'Continue with email', description: 'Klik op doorgaan met email' },
      { action: 'wait_for_email', value: 'anthropic.com', timeout_ms: 120000, description: 'Wacht op magic link email van Anthropic' },
      { action: 'follow_email_link', value: 'login|authenticate|verify|token|magic', description: 'Volg magic link om in te loggen' },
      { action: 'wait', value: '8', description: 'Wacht op inloggen en redirect' },
      { action: 'navigate', value: 'https://console.anthropic.com/settings/billing', description: 'Ga naar facturering' },
      { action: 'wait', value: '5', description: 'Wacht tot facturen geladen zijn' },
      { action: 'screenshot', description: 'Debug screenshot van facturenpagina' },
      { action: 'download_all_pdfs', selector: 'a[href*="invoice"], a[href*="receipt"], a[href*="pdf"], a[download]', timeout_ms: 45000, description: 'Download alle facturen' },
    ],
  },
  {
    id: 'openai',
    name: 'OpenAI',
    login_url: 'https://platform.openai.com',
    instructions: [
      { action: 'navigate', value: 'https://platform.openai.com/login', description: 'Ga naar loginpagina' },
      { action: 'wait', value: '3', description: 'Wacht tot loginpagina geladen is' },
      { action: 'fill', selector: 'input[name="username"], input[name="email"], input[type="email"]', value: '{{email}}', description: 'Vul e-mailadres in' },
      { action: 'click_text', value: 'Continue', description: 'Klik op doorgaan' },
      { action: 'wait', value: '2', description: 'Wacht op wachtwoord-pagina' },
      { action: 'fill', selector: 'input[name="password"], input[type="password"]', value: '{{password}}', description: 'Vul wachtwoord in' },
      { action: 'click_text', value: 'Log in', description: 'Klik op inloggen' },
      { action: 'wait', value: '5', description: 'Wacht op inloggen en redirect' },
      { action: 'navigate', value: 'https://platform.openai.com/settings/organization/billing/history', description: 'Ga naar facturatiegeschiedenis' },
      { action: 'wait', value: '5', description: 'Wacht tot facturen geladen zijn' },
      { action: 'screenshot', description: 'Debug screenshot van facturenpagina' },
      { action: 'download_all_pdfs', selector: 'a[href*="invoice"], a[href*="receipt"], a[href*="pdf"], a[download]', timeout_ms: 45000, description: 'Download alle facturen' },
    ],
  },
  {
    id: 'kpn',
    name: 'KPN',
    login_url: 'https://www.kpn.com/mijn-kpn',
    instructions: [
      { action: 'navigate', value: 'https://www.kpn.com/login', description: 'Ga naar loginpagina' },
      { action: 'wait', value: '3', description: 'Wacht tot loginpagina geladen is' },
      { action: 'click_text', value: 'Cookies accepteren', optional: true, description: 'Sluit cookie-banner (indien aanwezig)' },
      { action: 'wait', value: '1', description: 'Wacht even' },
      { action: 'fill', selector: 'input[id="username"], input[name="username"], input[type="email"]', value: '{{username}}', description: 'Vul gebruikersnaam in' },
      { action: 'fill', selector: 'input[id="password"], input[name="password"], input[type="password"]', value: '{{password}}', description: 'Vul wachtwoord in' },
      { action: 'click', selector: 'button[type="submit"]', description: 'Klik op inloggen' },
      { action: 'wait', value: '5', description: 'Wacht op inloggen' },
      { action: 'navigate', value: 'https://www.kpn.com/mijn-kpn/facturen', description: 'Ga naar facturen' },
      { action: 'wait', value: '5', description: 'Wacht tot facturen geladen zijn' },
      { action: 'screenshot', description: 'Debug screenshot van facturenpagina' },
      { action: 'download_all_pdfs', selector: 'a[href*="factuur"], a[href*="invoice"], a[href*="pdf"], a[download]', timeout_ms: 45000, description: 'Download alle facturen' },
    ],
  },
  {
    id: 'custom',
    name: 'Aangepast portal',
    login_url: '',
    instructions: [],
  },
]
