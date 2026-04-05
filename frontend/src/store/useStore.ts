import { create } from 'zustand'
import { persist } from 'zustand/middleware'

interface User {
  id: number
  email: string
  full_name: string
  fitness_goal: string
  weight_kg: number
  height_cm: number
  age: number
  activity_level: string
}

interface Store {
  user:            User | null
  token:           string | null
  isAuthenticated: boolean
  setUser:  (u: User)   => void
  setToken: (t: string) => void
  logout:   ()          => void
}

const useStore = create<Store>()(
  persist(
    (set) => ({
      user:            null,
      token:           null,
      isAuthenticated: false,
      setUser:  (user)  => set({ user }),
      setToken: (token) => set({ token, isAuthenticated: true }),
      logout:   ()      => set({ user: null, token: null, isAuthenticated: false }),
    }),
    { name: 'gym-store' }
  )
)

export default useStore
