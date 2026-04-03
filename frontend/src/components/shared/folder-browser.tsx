import { useState, useEffect, useRef } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import api from '@/lib/api'
import type { BrowseResponse } from '@/types'
import { Folder, ChevronUp, Check, Loader2, FolderPlus, X } from 'lucide-react'

interface FolderBrowserProps {
  value: string
  onSelect: (path: string) => void
  confirmLabel?: string
}

export function FolderBrowser({ value, onSelect, confirmLabel = 'Selecteer' }: FolderBrowserProps) {
  const [browseData, setBrowseData] = useState<BrowseResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [manualPath, setManualPath] = useState(value)
  const [showNewFolder, setShowNewFolder] = useState(false)
  const [newFolderName, setNewFolderName] = useState('')
  const [newFolderError, setNewFolderError] = useState('')
  const [creating, setCreating] = useState(false)
  const newFolderRef = useRef<HTMLInputElement>(null)

  const browse = async (path?: string) => {
    setLoading(true)
    try {
      const { data } = await api.post<BrowseResponse>('/settings/storage-path/browse', {
        path: path ?? null,
      })
      setBrowseData(data)
      setManualPath(data.current_path)
    } catch {
      // fail silently
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    browse(value || undefined)
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const handleManualGo = () => {
    if (manualPath.trim()) {
      browse(manualPath.trim())
    }
  }

  const handleCreateFolder = async () => {
    const name = newFolderName.trim()
    if (!name || !browseData) return
    setCreating(true)
    setNewFolderError('')
    try {
      const { data } = await api.post<{ path: string; message: string }>(
        '/settings/storage-path/create-directory',
        { parent_path: browseData.current_path, name },
      )
      setShowNewFolder(false)
      setNewFolderName('')
      await browse(data.path)
    } catch (err: any) {
      const msg = err?.response?.data?.user_message || 'Kon map niet aanmaken.'
      setNewFolderError(msg)
    } finally {
      setCreating(false)
    }
  }

  const openNewFolder = () => {
    setShowNewFolder(true)
    setNewFolderName('')
    setNewFolderError('')
    setTimeout(() => newFolderRef.current?.focus(), 50)
  }

  return (
    <div className="space-y-3">
      {/* Manual path input + Go */}
      <div className="flex gap-2">
        <Input
          value={manualPath}
          onChange={(e) => setManualPath(e.target.value)}
          placeholder="/pad/naar/map"
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault()
              handleManualGo()
            }
          }}
        />
        <Button type="button" variant="outline" size="sm" onClick={handleManualGo} className="shrink-0">
          Ga
        </Button>
      </div>

      {/* Browser panel */}
      {browseData && (
        <div className="rounded-md border bg-background">
          {/* Current path header */}
          <div className="flex items-center justify-between border-b px-3 py-2 text-xs text-muted-foreground">
            <span className="truncate font-mono">{browseData.current_path}</span>
            <div className="ml-2 flex gap-1 shrink-0">
              {browseData.can_select && (
                <>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={openNewFolder}
                  >
                    <FolderPlus className="mr-1 h-3 w-3" />
                    Nieuwe map
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    onClick={() => onSelect(browseData.current_path)}
                  >
                    <Check className="mr-1 h-3 w-3" />
                    {confirmLabel}
                  </Button>
                </>
              )}
            </div>
          </div>

          {/* New folder inline input */}
          {showNewFolder && (
            <div className="border-b px-3 py-2 space-y-1">
              <div className="flex gap-1">
                <Input
                  ref={newFolderRef}
                  value={newFolderName}
                  onChange={(e) => { setNewFolderName(e.target.value); setNewFolderError('') }}
                  placeholder="Naam nieuwe map"
                  className="h-8 text-sm"
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') { e.preventDefault(); handleCreateFolder() }
                    if (e.key === 'Escape') setShowNewFolder(false)
                  }}
                />
                <Button
                  type="button"
                  size="sm"
                  className="h-8 shrink-0"
                  disabled={!newFolderName.trim() || creating}
                  onClick={handleCreateFolder}
                >
                  {creating ? <Loader2 className="h-3 w-3 animate-spin" /> : <Check className="h-3 w-3" />}
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  className="h-8 shrink-0"
                  onClick={() => setShowNewFolder(false)}
                >
                  <X className="h-3 w-3" />
                </Button>
              </div>
              {newFolderError && (
                <p className="text-xs text-destructive">{newFolderError}</p>
              )}
            </div>
          )}

          {/* Parent directory */}
          {browseData.parent_path && (
            <button
              type="button"
              className="flex w-full items-center gap-2 px-3 py-2 text-sm hover:bg-accent text-left border-b"
              onClick={() => browse(browseData.parent_path!)}
            >
              <ChevronUp className="h-4 w-4 text-muted-foreground" />
              <span className="text-muted-foreground">..</span>
            </button>
          )}

          {/* Directory list */}
          <div className="max-h-60 overflow-y-auto">
            {loading ? (
              <div className="flex items-center justify-center py-6">
                <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
              </div>
            ) : browseData.entries.length === 0 ? null : (
              browseData.entries.map((entry) => (
                <button
                  type="button"
                  key={entry.path}
                  className="flex w-full items-center gap-2 px-3 py-1.5 text-sm hover:bg-accent text-left"
                  onClick={() => browse(entry.path)}
                >
                  <Folder className="h-4 w-4 text-blue-500 shrink-0" />
                  <span className="truncate">{entry.name}</span>
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  )
}
