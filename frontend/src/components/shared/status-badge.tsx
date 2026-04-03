import { Badge } from '@/components/ui/badge'
import { CheckCircle, XCircle, Clock, Loader2 } from 'lucide-react'

type Status = 'success' | 'error' | 'pending' | 'in_progress'

interface StatusBadgeProps {
  status: Status
  label?: string
}

const config: Record<Status, {
  variant: 'success' | 'destructive' | 'secondary' | 'warning'
  icon: typeof CheckCircle
  defaultLabel: string
}> = {
  success: { variant: 'success', icon: CheckCircle, defaultLabel: 'Succesvol' },
  error: { variant: 'destructive', icon: XCircle, defaultLabel: 'Fout' },
  pending: { variant: 'secondary', icon: Clock, defaultLabel: 'Wachtend' },
  in_progress: { variant: 'warning', icon: Loader2, defaultLabel: 'Bezig' },
}

export function StatusBadge({ status, label }: StatusBadgeProps) {
  const { variant, icon: Icon, defaultLabel } = config[status]

  return (
    <Badge variant={variant} className="gap-1">
      <Icon className={`h-3 w-3 ${status === 'in_progress' ? 'animate-spin' : ''}`} />
      {label ?? defaultLabel}
    </Badge>
  )
}
