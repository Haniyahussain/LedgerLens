import { useEffect } from "react"
import { Navigate, Outlet, useLocation } from "react-router-dom"
import { Cpu, LoaderCircle } from "lucide-react"

import { refreshAccessToken } from "@/api/axios"
import { useAuthStore } from "@/store/authStore"

function AuthCheckingScreen() {
  return (
    <main className="relative flex min-h-svh items-center justify-center overflow-hidden bg-background p-6">
      <div className="nvidia-grid absolute inset-0 opacity-70" />
      <div className="relative flex flex-col items-center gap-4 text-center">
        <div className="flex size-12 items-center justify-center rounded-lg bg-primary text-primary-foreground neon-glow">
          <Cpu className="size-6" />
        </div>
        <div className="space-y-2">
          <div className="flex items-center justify-center gap-2 text-sm font-medium text-primary">
            <LoaderCircle className="size-4 animate-spin" />
            Restoring secure session
          </div>
          <p className="text-sm text-muted-foreground">
            Checking your refresh cookie with LedgerLens API.
          </p>
        </div>
      </div>
    </main>
  )
}

export default function AuthGuard({ children }) {
  const location = useLocation()
  const accessToken = useAuthStore((state) => state.accessToken)
  const status = useAuthStore((state) => state.status)
  const refreshChecked = useAuthStore((state) => state.refreshChecked)
  const setChecking = useAuthStore((state) => state.setChecking)

  useEffect(() => {
    if (accessToken || refreshChecked) {
      return
    }

    setChecking()
    refreshAccessToken().catch(() => {
      // refreshAccessToken already clears auth state on failure.
    })
  }, [accessToken, refreshChecked, setChecking])

  if (accessToken) {
    return children || <Outlet />
  }

  if (status === "checking" || !refreshChecked) {
    return <AuthCheckingScreen />
  }

  return <Navigate to="/login" replace state={{ from: location }} />
}
