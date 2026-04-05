import axios from 'axios'

const api = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000',
  timeout: 20000,
})

// Attach JWT token from localStorage on every request
api.interceptors.request.use((config) => {
  if (typeof window !== 'undefined') {
    const stored = localStorage.getItem('gym-store')
    if (stored) {
      const { state } = JSON.parse(stored)
      if (state?.token) {
        config.headers.Authorization = `Bearer ${state.token}`
      }
    }
  }
  return config
})

// Redirect to /login on 401
api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401 && typeof window !== 'undefined') {
      localStorage.removeItem('gym-store')
      window.location.href = '/login'
    }
    return Promise.reject(err)
  }
)

// ── Auth ────────────────────────────────────────────────
export const registerUser = (data: object) =>
  api.post('/auth/register', data)

export const loginUser = (email: string, password: string) => {
  const form = new URLSearchParams()
  form.append('username', email)
  form.append('password', password)
  return api.post('/auth/login', form, {
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
  })
}

export const getMe = () => api.get('/auth/me')

// ── Module 1 – Workout ──────────────────────────────────
export const analyzeFrame    = (data: object) => api.post('/workout/analyze', data)
export const saveSession     = (data: object) => api.post('/workout/session', data)
export const getWorkoutHistory = (limit = 20) => api.get(`/workout/history?limit=${limit}`)
export const resetCounter    = ()             => api.delete('/workout/session/reset')

// ── Module 2 – Diet ─────────────────────────────────────
export const getBMI          = ()             => api.get('/diet/bmi')
export const getMealPlan     = (data: object) => api.post('/diet/plan', data)
export const searchFood      = (q: string)    => api.get(`/diet/search-food?q=${encodeURIComponent(q)}`)
export const logMeal         = (data: object) => api.post('/diet/log', data)
export const getTodayIntake  = ()             => api.get('/diet/today')
export const getDietHistory  = (days = 7)     => api.get(`/diet/history?days=${days}`)

// ── Module 3 – IoT ──────────────────────────────────────
export const ingestIoT       = (data: object) => api.post('/iot/ingest', data)
export const getDevices      = ()             => api.get('/iot/devices')
export const simulateDevice  = (type: string) => api.post(`/iot/simulate?equipment_type=${type}`)

// ── Module 4 – Habits ───────────────────────────────────
export const predictHabit     = ()  => api.get('/habits/predict')
export const getStreak        = ()  => api.get('/habits/streak')
export const getWeeklySummary = ()  => api.get('/habits/weekly-summary')
export const getSchedule      = ()  => api.get('/habits/schedule-suggestion')

// ── Module 5 – Chat ─────────────────────────────────────
export const sendMessage     = (data: object) => api.post('/chat/message', data)
export const getChatHistory  = (limit = 50)   => api.get(`/chat/history?limit=${limit}`)

// ── Module 6 – Pose Analyzer ────────────────────────────
export const getPoseScore    = ()         => api.get('/pose/score')
export const getWeeklyReport = ()         => api.get('/pose/weekly-report')
export const getScoreHistory = (weeks=4)  => api.get(`/pose/history?weeks=${weeks}`)

// ── Module 7 – Recommender ──────────────────────────────
export const findGyms        = (data: object) => api.post('/recommend/gyms', data)
export const getPrograms     = ()             => api.get('/recommend/programs')
export const getChallenges   = ()             => api.get('/recommend/challenges')
export const getNextWorkout  = ()             => api.get('/recommend/next-workout')

export default api
