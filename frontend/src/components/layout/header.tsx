import { useAppStore } from '@/stores/app-store'
import { useTheme } from '@/hooks/use-theme'
import { Button } from '@/components/ui/button'
import { Sun, Moon, Monitor, Menu, Loader2 } from 'lucide-react'

interface HeaderProps {
  onMenuClick: () => void
}

export function Header({ onMenuClick }: HeaderProps) {
  const { theme, setTheme } = useTheme()
  const scanStatus = useAppStore((s) => s.scanStatus)

  const themeIcon = theme === 'dark' ? Moon : theme === 'light' ? Sun : Monitor
  const ThemeIcon = themeIcon

  const cycleTheme = () => {
    const next = theme === 'light' ? 'dark' : theme === 'dark' ? 'system' : 'light'
    setTheme(next)
  }

  const themeLabel = theme === 'light' ? 'Licht' : theme === 'dark' ? 'Donker' : 'Systeem'

  return (
    <header className="flex items-center justify-between border-b h-14 px-4">
      <div className="flex items-center gap-2">
        <Button
          variant="ghost"
          size="icon"
          className="lg:hidden"
          onClick={onMenuClick}
          aria-label="Menu openen"
        >
          <Menu className="h-5 w-5" />
        </Button>
        <span className="text-lg font-bold text-primary lg:hidden">EasyBTW</span>
      </div>

      <div className="flex items-center gap-3">
        {scanStatus?.is_scanning && (
          <div className="flex items-center gap-2 text-sm text-muted-foreground" role="status">
            <Loader2 className="h-4 w-4 animate-spin" />
            <span className="hidden sm:inline">{scanStatus.message ?? 'Scannen...'}</span>
          </div>
        )}
        <Button
          variant="ghost"
          size="icon"
          onClick={cycleTheme}
          aria-label={`Thema: ${themeLabel}. Klik om te wisselen.`}
          title={`Thema: ${themeLabel}`}
        >
          <ThemeIcon className="h-5 w-5" />
        </Button>
      </div>
    </header>
  )
}
