import { create } from "zustand"

const anonymousState = {
  accessToken: null,
  user: null,
  status: "anonymous",
  refreshChecked: true,
}

export const useAuthStore = create((set, get) => ({
  accessToken: null,
  user: null,
  status: "checking",
  refreshChecked: false,

  setAccessToken: (token) =>
    set({
      accessToken: token,
      status: token ? "authenticated" : "anonymous",
      refreshChecked: true,
    }),

  setUser: (user) => set({ user }),

  setChecking: () =>
    set({
      status: "checking",
      refreshChecked: false,
    }),

  logout: () => set(anonymousState),

  isAuthenticated: () => {
    const state = get()
    return Boolean(state.accessToken)
  },
}))
