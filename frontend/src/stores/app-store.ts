import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { ScanStatus } from '@/types'

interface AppState {
  isUnlocked: boolean
  isFirstRun: boolean
  sidebarCollapsed: boolean
  theme: 'light' | 'dark' | 'system'
  language: 'nl' | 'en'
  scanStatus: ScanStatus | null

  setUnlocked: (unlocked: boolean) => void
  setFirstRun: (firstRun: boolean) => void
  toggleSidebar: () => void
  setTheme: (theme: 'light' | 'dark' | 'system') => void
  setLanguage: (language: 'nl' | 'en') => void
  setScanStatus: (status: ScanStatus | null) => void
  lock: () => void
}

export const useAppStore = create<AppState>()(
  persist(
    (set) => ({
      isUnlocked: false,
      isFirstRun: false,
      sidebarCollapsed: false,
      theme: 'system',
      language: 'nl',
      scanStatus: null,

      setUnlocked: (unlocked) => set({ isUnlocked: unlocked }),
      setFirstRun: (firstRun) => set({ isFirstRun: firstRun }),
      toggleSidebar: () => set((state) => ({ sidebarCollapsed: !state.sidebarCollapsed })),
      setTheme: (theme) => set({ theme }),
      setLanguage: (language) => set({ language }),
      setScanStatus: (scanStatus) => set({ scanStatus }),
      lock: () => set({ isUnlocked: false }),
    }),
    {
      name: 'easybtw-app',
      partialize: (state) => ({
        isFirstRun: state.isFirstRun,
        sidebarCollapsed: state.sidebarCollapsed,
        theme: state.theme,
        language: state.language,
      }),
    }
  )
)
