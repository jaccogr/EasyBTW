import type { EmailProvider } from '@/types'

export const EMAIL_PROVIDERS: EmailProvider[] = [
  {
    id: 'gmail',
    name: 'Gmail',
    server: 'imap.gmail.com',
    port: 993,
    help_url: 'https://myaccount.google.com/apppasswords',
    help_text: 'Gmail vereist een app-specifiek wachtwoord als je 2-stapsverificatie hebt ingeschakeld. Ga naar myaccount.google.com/apppasswords om er een aan te maken. Gebruik dat wachtwoord hieronder, niet je gewone Gmail wachtwoord.',
  },
  {
    id: 'outlook',
    name: 'Outlook / Hotmail',
    server: 'outlook.office365.com',
    port: 993,
  },
  {
    id: 'yahoo',
    name: 'Yahoo Mail',
    server: 'imap.mail.yahoo.com',
    port: 993,
    help_text: 'Yahoo vereist mogelijk een app-specifiek wachtwoord. Ga naar je Yahoo Account beveiliging.',
  },
  {
    id: 'icloud',
    name: 'iCloud Mail',
    server: 'imap.mail.me.com',
    port: 993,
    help_text: 'iCloud vereist een app-specifiek wachtwoord. Ga naar appleid.apple.com om er een te genereren.',
  },
  {
    id: 'custom',
    name: 'Overig (handmatig)',
    server: '',
    port: 993,
  },
]
