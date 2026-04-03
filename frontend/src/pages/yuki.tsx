import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api'
import { PageHeader } from '@/components/shared/page-header'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { useAppStore } from '@/stores/app-store'
import { BookOpen, CheckCircle, Upload, AlertCircle, Loader2 } from 'lucide-react'

interface YukiConfig {
  is_configured: boolean
  has_api_key: boolean
  administration_id: string | null
}

interface YukiUploadResponse {
  message: string
  uploaded: number
  skipped: number
  failed: number
}

export default function YukiPage() {
  const addToast = useAppStore((s) => s.addToast)
  const queryClient = useQueryClient()

  const [apiKey, setApiKey] = useState('')
  const [adminId, setAdminId] = useState('')

  const { data: config, isLoading } = useQuery<YukiConfig>({
    queryKey: ['yuki-config'],
    queryFn: () => api.get('/api/yuki/config').then((r) => r.json()),
  })

  const updateConfig = useMutation({
    mutationFn: (body: { api_key?: string; administration_id?: string }) =>
      api.put('/api/yuki/config', body).then((r) => r.json()),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['yuki-config'] })
      addToast({ title: 'Yuki-instellingen opgeslagen', variant: 'success' })
      setApiKey('')
    },
    onError: (e: Error) => {
      addToast({ title: `Fout: ${e.message}`, variant: 'error' })
    },
  })

  const testConnection = useMutation({
    mutationFn: () => api.post('/api/yuki/test').then((r) => r.json()),
    onSuccess: (data: { success: boolean; message: string }) => {
      addToast({ title: data.message, variant: 'success' })
    },
    onError: (e: Error) => {
      addToast({ title: `Verbinding mislukt: ${e.message}`, variant: 'error' })
    },
  })

  const uploadAll = useMutation({
    mutationFn: () => api.post('/api/yuki/upload-all').then((r) => r.json()),
    onSuccess: (data: YukiUploadResponse) => {
      addToast({ title: data.message, variant: data.failed > 0 ? 'error' : 'success' })
      queryClient.invalidateQueries({ queryKey: ['invoices'] })
    },
    onError: (e: Error) => {
      addToast({ title: `Upload mislukt: ${e.message}`, variant: 'error' })
    },
  })

  const handleSave = () => {
    const body: { api_key?: string; administration_id?: string } = {}
    if (apiKey) body.api_key = apiKey
    if (adminId) body.administration_id = adminId
    if (Object.keys(body).length === 0) return
    updateConfig.mutate(body)
  }

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Yuki"
        description="Koppeling met Yuki boekhoudpakket — upload facturen automatisch"
      />

      {/* Connection status */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <BookOpen className="h-5 w-5" />
            Verbindingsstatus
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex items-center gap-3">
            {config?.is_configured ? (
              <>
                <CheckCircle className="h-5 w-5 text-green-500" />
                <span className="text-sm">Yuki is geconfigureerd</span>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => testConnection.mutate()}
                  disabled={testConnection.isPending}
                >
                  {testConnection.isPending ? (
                    <Loader2 className="h-4 w-4 animate-spin mr-2" />
                  ) : null}
                  Test verbinding
                </Button>
              </>
            ) : (
              <>
                <AlertCircle className="h-5 w-5 text-amber-500" />
                <span className="text-sm text-muted-foreground">
                  Yuki is nog niet ingesteld. Vul hieronder je API-sleutel en Administratie-ID in.
                </span>
              </>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Credentials */}
      <Card>
        <CardHeader>
          <CardTitle className="text-lg">API-instellingen</CardTitle>
          <CardDescription>
            Te vinden in Yuki onder Instellingen → Webservices. Zorg dat "Archief" is aangevinkt bij de rechten.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="yuki-api-key">API-sleutel</Label>
            <div className="flex gap-2">
              <Input
                id="yuki-api-key"
                type="password"
                placeholder={config?.has_api_key ? '••••••••••••••••' : 'Voer je Yuki API-sleutel in'}
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
              />
            </div>
          </div>
          <div className="space-y-2">
            <Label htmlFor="yuki-admin-id">Administratie-ID</Label>
            <Input
              id="yuki-admin-id"
              placeholder={config?.administration_id || 'Voer je Administratie-ID in'}
              value={adminId}
              onChange={(e) => setAdminId(e.target.value)}
            />
            {config?.administration_id && !adminId && (
              <p className="text-xs text-muted-foreground">
                Huidig: {config.administration_id}
              </p>
            )}
          </div>
          <Button onClick={handleSave} disabled={updateConfig.isPending || (!apiKey && !adminId)}>
            {updateConfig.isPending ? <Loader2 className="h-4 w-4 animate-spin mr-2" /> : null}
            Opslaan
          </Button>
        </CardContent>
      </Card>

      {/* Bulk upload */}
      {config?.is_configured && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-lg">
              <Upload className="h-5 w-5" />
              Exporteer naar Yuki
            </CardTitle>
            <CardDescription>
              Upload alle nieuwe facturen uit de huidige scanperiode naar Yuki's postbus.
              Yuki's "scan & herken" verwerkt ze automatisch.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Button
              onClick={() => uploadAll.mutate()}
              disabled={uploadAll.isPending}
            >
              {uploadAll.isPending ? (
                <Loader2 className="h-4 w-4 animate-spin mr-2" />
              ) : (
                <Upload className="h-4 w-4 mr-2" />
              )}
              Alle facturen uploaden naar Yuki
            </Button>
            {uploadAll.data && (
              <p className="mt-3 text-sm text-muted-foreground">
                {uploadAll.data.message}
              </p>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  )
}
