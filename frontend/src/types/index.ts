export interface Invoice {
  id: string
  date: string
  supplier: string
  filename: string
  source: 'email' | 'portal' | 'fixed_cost'
  source_name: string
  file_size: number
  file_path: string
  created_at: string
}

export interface InvoiceFilters {
  date_from?: string
  date_to?: string
  supplier?: string
  source?: 'email' | 'portal' | 'fixed_cost' | ''
  search?: string
  page?: number
  per_page?: number
  sort_by?: string
  sort_order?: 'asc' | 'desc'
}

export interface PaginatedResponse<T> {
  items: T[]
  total: number
  page: number
  per_page: number
  total_pages: number
}

export interface EmailAccount {
  id: string
  name: string
  provider: string
  server: string
  port: number
  username: string
  password?: string
  mailboxes: string[]
  search_terms: string[]
  scan_from_date: string
  is_active: boolean
  last_scan_at: string | null
  created_at: string
}

export interface EmailProvider {
  id: string
  name: string
  server: string
  port: number
  help_url?: string
  help_text?: string
}

export interface Portal {
  id: string
  name: string
  login_url: string
  is_active: boolean
  last_scrape_at: string | null
  last_scrape_status: string | null
  scrape_interval_days: number
  instructions: ScrapeStep[]
  created_at: string
  updated_at: string
}

export interface ScrapeStep {
  action: string
  selector?: string | null
  value?: string | null
  description?: string | null
  timeout_ms?: number
  optional?: boolean
}

export interface PortalTemplate {
  name: string
  login_url: string
  instructions: ScrapeStep[]
}

export interface FixedCost {
  id: number
  supplier_name: string
  original_filename: string
  stored_path: string
  valid_from: string
  valid_to: string
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface ScanStatus {
  is_scanning: boolean
  scan_type: 'email' | 'portal' | null
  scan_target: string | null
  progress: number
  message: string | null
}

export interface ScanHistoryEntry {
  id: string
  type: 'email' | 'portal'
  target: string
  started_at: string
  completed_at: string | null
  status: 'success' | 'error' | 'in_progress'
  invoices_found: number
  error_message: string | null
}

export interface Settings {
  storage_path: string
  scan_interval: number
  language: string
  organize_by: string
  scan_mode: string
  scan_period: string
  scan_date_from: string | null
  scan_date_to: string | null
}

export interface DashboardStats {
  invoices_this_month: number
  invoices_today: number
  active_portals: number
  active_email_accounts: number
  next_scan_at: string | null
}

export interface AppSetupStatus {
  is_setup: boolean
  is_unlocked: boolean
  password_required: boolean
}

export interface CaptchaConfig {
  service: string  // "none" | "2captcha"
  has_api_key: boolean
}

export interface BrowseEntry {
  name: string
  path: string
  is_dir: boolean
}

export interface BrowseResponse {
  current_path: string
  parent_path: string | null
  entries: BrowseEntry[]
  can_select: boolean
}
