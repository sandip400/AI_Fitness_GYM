'use client'
import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import useStore from '@/store/useStore'
import { getStreak, getWeeklySummary, predictHabit, getTodayIntake, getWeeklyReport, getNextWorkout } from '@/lib/api'
import { Flame, Activity, Target, TrendingUp, Dumbbell, Apple, MessageCircle, MapPin, Brain, ChevronRight } from 'lucide-react'
import Link from 'next/link'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts'

export default function Dashboard() {
  const { user, isAuthenticated } = useStore()
  const router = useRouter()

  const [streak,  setStreak]  = useState<any>(null)
  const [summary, setSummary] = useState<any>(null)
  const [habit,   setHabit]   = useState<any>(null)
  const [intake,  setIntake]  = useState<any>(null)
  const [report,  setReport]  = useState<any>(null)
  const [next,    setNext]    = useState<any>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!isAuthenticated) { router.push('/login'); return }
    load()
  }, [isAuthenticated])

  async function load() {
    try {
      const [s, sum, h, i, r, n] = await Promise.allSettled([
        getStreak(), getWeeklySummary(), predictHabit(),
        getTodayIntake(), getWeeklyReport(), getNextWorkout(),
      ])
      if (s.status  === 'fulfilled') setStreak(s.value.data)
      if (sum.status === 'fulfilled') setSummary(sum.value.data)
      if (h.status  === 'fulfilled') setHabit(h.value.data)
      if (i.status  === 'fulfilled') setIntake(i.value.data)
      if (r.status  === 'fulfilled') setReport(r.value.data)
      if (n.status  === 'fulfilled') setNext(n.value.data)
    } catch (e) { console.error(e) }
    setLoading(false)
  }

  if (!isAuthenticated) return null

  if (loading) return (
    <div className="flex items-center justify-center min-h-[60vh]">
      <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-blue-500" />
    </div>
  )

  const trendArrow: Record<string, string> = { improving: '↑', stable: '→', declining: '↓' }
  const riskBg: Record<string, string> = {
    low: 'bg-green-50 border-green-200 text-green-800',
    medium: 'bg-yellow-50 border-yellow-200 text-yellow-800',
    high: 'bg-red-50 border-red-200 text-red-800',
  }

  const calPct = intake
    ? Math.min(100, Math.round((intake.calories_consumed / intake.target_calories) * 100))
    : 0

  return (
    <div className="max-w-4xl mx-auto pb-24 md:pb-8">
      {/* Header */}
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-gray-900">
          Hey, {user?.full_name?.split(' ')[0]} 👋
        </h1>
        <p className="text-gray-500 text-sm mt-0.5 capitalize">
          Goal: {user?.fitness_goal?.replace('_', ' ')}
        </p>
      </div>

      {/* Habit nudge */}
      {habit && habit.risk_level !== 'low' && (
        <div className={`rounded-xl border p-4 mb-5 ${riskBg[habit.risk_level]}`}>
          <p className="font-medium text-sm">💬 {habit.nudge_message}</p>
          <p className="text-xs mt-1 opacity-70">Best time: {habit.recommended_time}</p>
        </div>
      )}

      {/* Stats row */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
        <Stat icon={<Flame size={18} className="text-orange-500"/>}
          label="Streak" value={`${streak?.streak_days ?? 0}d`} sub="days" />
        <Stat icon={<Activity size={18} className="text-blue-500"/>}
          label="This Week" value={`${summary?.total_sessions ?? 0}`} sub="sessions" />
        <Stat icon={<Target size={18} className="text-green-500"/>}
          label="Calories" value={`${calPct}%`} sub={`${intake?.calories_consumed ?? 0} / ${intake?.target_calories ?? 0}`} />
        <Stat icon={<TrendingUp size={18} className="text-purple-500"/>}
          label="Form Score"
          value={report?.avg_performance_score ? `${report.avg_performance_score}` : '—'}
          sub={report?.trend ? `${trendArrow[report.trend]} ${report.trend}` : 'no data'} />
      </div>

      {/* Next workout suggestion */}
      {next && (
        <div className="bg-blue-600 text-white rounded-xl p-4 mb-5 flex items-center justify-between">
          <div>
            <p className="text-xs text-blue-200 mb-0.5">Suggested next workout</p>
            <p className="font-semibold capitalize">{next.suggestion?.replace('_', ' ')}</p>
            <p className="text-xs text-blue-200 mt-0.5">{next.tip}</p>
          </div>
          <Link href="/workout"
            className="bg-white text-blue-600 text-sm font-medium px-4 py-2 rounded-lg flex items-center gap-1">
            Start <ChevronRight size={14}/>
          </Link>
        </div>
      )}

      {/* Quick links */}
      <h2 className="text-sm font-semibold text-gray-500 uppercase tracking-wide mb-3">Quick Access</h2>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
        {[
          { href: '/workout',  icon: <Dumbbell size={20}/>,      label: 'Start Workout',  color: 'bg-blue-500' },
          { href: '/diet',     icon: <Apple size={20}/>,          label: 'Log Meal',       color: 'bg-green-500' },
          { href: '/chat',     icon: <MessageCircle size={20}/>,  label: 'Gym Buddy',      color: 'bg-purple-500' },
          { href: '/gyms',     icon: <MapPin size={20}/>,         label: 'Find Gyms',      color: 'bg-orange-500' },
        ].map(({ href, icon, label, color }) => (
          <Link key={href} href={href}
            className="bg-white border border-gray-200 rounded-xl p-4 flex flex-col items-center gap-2 hover:shadow-md transition-shadow">
            <div className={`${color} text-white p-2 rounded-lg`}>{icon}</div>
            <span className="text-xs font-medium text-gray-700">{label}</span>
          </Link>
        ))}
      </div>

      {/* Weekly chart */}
      {report?.score_by_day?.length > 0 && (
        <div className="bg-white rounded-xl border border-gray-200 p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-semibold text-gray-800">This Week's Performance</h2>
            <Link href="/pose" className="text-xs text-blue-600 hover:underline">Full report →</Link>
          </div>
          <ResponsiveContainer width="100%" height={160}>
            <BarChart data={report.score_by_day} barSize={28}>
              <XAxis dataKey="date" tick={{ fontSize: 11 }} />
              <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} width={28}/>
              <Tooltip
                formatter={(v: any) => [`${v}`, 'Score']}
                contentStyle={{ fontSize: 12, borderRadius: 8 }} />
              <Bar dataKey="score" fill="#3b82f6" radius={[4,4,0,0]} />
            </BarChart>
          </ResponsiveContainer>

          {/* Recommendations */}
          {report.recommendations?.length > 0 && (
            <div className="mt-4 pt-4 border-t border-gray-100 space-y-1">
              {report.recommendations.map((r: string, i: number) => (
                <p key={i} className="text-xs text-gray-500">• {r}</p>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}

function Stat({ icon, label, value, sub }: any) {
  return (
    <div className="bg-white rounded-xl border border-gray-200 p-4">
      <div className="flex items-center gap-1.5 mb-2 text-xs text-gray-500">
        {icon} {label}
      </div>
      <p className="text-2xl font-bold text-gray-900">{value}</p>
      {sub && <p className="text-xs text-gray-400 mt-0.5">{sub}</p>}
    </div>
  )
}
