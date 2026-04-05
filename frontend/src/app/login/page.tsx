'use client'
import { useState } from 'react'
import { useRouter } from 'next/navigation'
import { loginUser, registerUser } from '@/lib/api'
import useStore from '@/store/useStore'
import { Dumbbell } from 'lucide-react'

export default function LoginPage() {
  const router = useRouter()
  const { setToken, setUser } = useStore()

  const [tab,     setTab]     = useState<'login'|'register'>('login')
  const [loading, setLoading] = useState(false)
  const [error,   setError]   = useState('')

  // Login fields
  const [email,    setEmail]    = useState('')
  const [password, setPassword] = useState('')

  // Register fields
  const [form, setForm] = useState({
    email: '', password: '', full_name: '',
    age: '', weight_kg: '', height_cm: '',
    fitness_goal: 'lose_weight', activity_level: 'moderate',
  })

  async function handleLogin(e: React.FormEvent) {
    e.preventDefault()
    setLoading(true); setError('')
    try {
      const res = await loginUser(email, password)
      setToken(res.data.access_token)
      router.push('/')
    } catch (e: any) {
      setError(e.response?.data?.detail || 'Login failed')
    }
    setLoading(false)
  }

  async function handleRegister(e: React.FormEvent) {
    e.preventDefault()
    setLoading(true); setError('')
    try {
      const payload = {
        ...form,
        age:       parseInt(form.age),
        weight_kg: parseFloat(form.weight_kg),
        height_cm: parseFloat(form.height_cm),
      }
      const regRes = await registerUser(payload)
      setUser(regRes.data)
      const loginRes = await loginUser(form.email, form.password)
      setToken(loginRes.data.access_token)
      router.push('/')
    } catch (e: any) {
      setError(e.response?.data?.detail || 'Registration failed')
    }
    setLoading(false)
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100 flex items-center justify-center px-4 py-10">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-md p-8">

        {/* Logo */}
        <div className="flex items-center gap-3 mb-8">
          <div className="bg-blue-600 text-white p-2 rounded-xl"><Dumbbell size={22} /></div>
          <div>
            <h1 className="text-xl font-bold text-gray-900">AI Gym Assistant</h1>
            <p className="text-xs text-gray-400">Your smart fitness companion</p>
          </div>
        </div>

        {/* Tabs */}
        <div className="flex bg-gray-100 rounded-xl p-1 mb-6">
          {(['login','register'] as const).map((t) => (
            <button key={t} onClick={() => { setTab(t); setError('') }}
              className={`flex-1 py-2 rounded-lg text-sm font-medium capitalize transition-all ${
                tab === t ? 'bg-white shadow text-gray-900' : 'text-gray-500'
              }`}>
              {t}
            </button>
          ))}
        </div>

        {error && (
          <div className="bg-red-50 border border-red-200 text-red-600 text-sm rounded-lg px-4 py-3 mb-4">
            {error}
          </div>
        )}

        {/* ── LOGIN ─────────────────────────────── */}
        {tab === 'login' && (
          <form onSubmit={handleLogin} className="space-y-4">
            <Field label="Email" type="email" value={email} onChange={setEmail} />
            <Field label="Password" type="password" value={password} onChange={setPassword} />
            <Btn loading={loading}>Sign In</Btn>
          </form>
        )}

        {/* ── REGISTER ──────────────────────────── */}
        {tab === 'register' && (
          <form onSubmit={handleRegister} className="space-y-3">
            <Field label="Full Name" value={form.full_name}
              onChange={(v) => setForm({ ...form, full_name: v })} />
            <Field label="Email" type="email" value={form.email}
              onChange={(v) => setForm({ ...form, email: v })} />
            <Field label="Password" type="password" value={form.password}
              onChange={(v) => setForm({ ...form, password: v })} />

            <div className="grid grid-cols-3 gap-3">
              <Field label="Age" type="number" value={form.age}
                onChange={(v) => setForm({ ...form, age: v })} />
              <Field label="Weight kg" type="number" value={form.weight_kg}
                onChange={(v) => setForm({ ...form, weight_kg: v })} />
              <Field label="Height cm" type="number" value={form.height_cm}
                onChange={(v) => setForm({ ...form, height_cm: v })} />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Fitness Goal</label>
              <select value={form.fitness_goal}
                onChange={(e) => setForm({ ...form, fitness_goal: e.target.value })}
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500">
                <option value="lose_weight">Lose Weight</option>
                <option value="build_muscle">Build Muscle</option>
                <option value="maintain">Maintain Fitness</option>
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Activity Level</label>
              <select value={form.activity_level}
                onChange={(e) => setForm({ ...form, activity_level: e.target.value })}
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500">
                <option value="sedentary">Sedentary (desk job, little exercise)</option>
                <option value="moderate">Moderate (exercise 2–3×/week)</option>
                <option value="active">Active (exercise 5+×/week)</option>
              </select>
            </div>

            <Btn loading={loading}>Create Account</Btn>
          </form>
        )}
      </div>
    </div>
  )
}

function Field({ label, type = 'text', value, onChange, required = true }: any) {
  return (
    <div>
      <label className="block text-sm font-medium text-gray-700 mb-1">{label}</label>
      <input type={type} value={value} onChange={(e) => onChange(e.target.value)} required={required}
        className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
    </div>
  )
}

function Btn({ children, loading }: any) {
  return (
    <button type="submit" disabled={loading}
      className="w-full bg-blue-600 hover:bg-blue-700 text-white font-medium py-2.5 rounded-lg transition-colors disabled:opacity-50 mt-2">
      {loading ? 'Please wait...' : children}
    </button>
  )
}
