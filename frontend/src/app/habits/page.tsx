'use client'
import { useEffect, useState } from 'react'
import { predictHabit, getStreak, getWeeklySummary, getSchedule } from '@/lib/api'
import { Flame, Calendar, TrendingUp, Clock } from 'lucide-react'

export default function HabitsPage() {
  const [habit,   setHabit]   = useState<any>(null)
  const [streak,  setStreak]  = useState<any>(null)
  const [summary, setSummary] = useState<any>(null)
  const [schedule,setSchedule]= useState<any>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.allSettled([predictHabit(), getStreak(), getWeeklySummary(), getSchedule()])
      .then(([h, s, sum, sch]) => {
        if (h.status   === 'fulfilled') setHabit(h.value.data)
        if (s.status   === 'fulfilled') setStreak(s.value.data)
        if (sum.status === 'fulfilled') setSummary(sum.value.data)
        if (sch.status === 'fulfilled') setSchedule(sch.value.data)
      })
      .finally(() => setLoading(false))
  }, [])

  if (loading) return <Loading/>

  const riskStyle: Record<string, string> = {
    low:    'bg-green-50 border-green-200 text-green-800',
    medium: 'bg-yellow-50 border-yellow-200 text-yellow-800',
    high:   'bg-red-50 border-red-200 text-red-800',
  }
  const riskEmoji: Record<string, string> = { low: '🟢', medium: '🟡', high: '🔴' }

  return (
    <div className="max-w-2xl mx-auto pb-24 md:pb-8">
      <h1 className="text-2xl font-bold text-gray-900 mb-5">🧠 Habit Tracker</h1>

      {/* Skip prediction */}
      {habit && (
        <div className={`border rounded-xl p-5 mb-5 ${riskStyle[habit.risk_level]}`}>
          <div className="flex items-center justify-between mb-2">
            <p className="font-semibold">{riskEmoji[habit.risk_level]} Today's Risk: {habit.risk_level.toUpperCase()}</p>
            <span className="text-2xl font-bold">{Math.round(habit.skip_probability * 100)}%</span>
          </div>
          <p className="text-sm mb-2">{habit.nudge_message}</p>
          <div className="flex items-center gap-1.5 text-xs opacity-70">
            <Clock size={12}/> Best time: {habit.recommended_time}
          </div>

          {/* Risk bar */}
          <div className="mt-3 h-2 bg-white/50 rounded-full overflow-hidden">
            <div className="h-full bg-current opacity-40 rounded-full transition-all"
              style={{ width: `${habit.skip_probability * 100}%` }}/>
          </div>
        </div>
      )}

      {/* Stats row */}
      <div className="grid grid-cols-3 gap-3 mb-5">
        <div className="bg-white border border-gray-200 rounded-xl p-4 text-center">
          <Flame size={20} className="text-orange-500 mx-auto mb-1"/>
          <p className="text-2xl font-bold text-gray-900">{streak?.streak_days ?? 0}</p>
          <p className="text-xs text-gray-500">Day streak</p>
        </div>
        <div className="bg-white border border-gray-200 rounded-xl p-4 text-center">
          <Calendar size={20} className="text-blue-500 mx-auto mb-1"/>
          <p className="text-2xl font-bold text-gray-900">{summary?.total_sessions ?? 0}</p>
          <p className="text-xs text-gray-500">This week</p>
        </div>
        <div className="bg-white border border-gray-200 rounded-xl p-4 text-center">
          <TrendingUp size={20} className="text-green-500 mx-auto mb-1"/>
          <p className="text-2xl font-bold text-gray-900">{streak?.total_sessions ?? 0}</p>
          <p className="text-xs text-gray-500">All time</p>
        </div>
      </div>

      {/* Weekly summary */}
      {summary && summary.total_sessions > 0 && (
        <div className="bg-white border border-gray-200 rounded-xl p-5 mb-5">
          <h2 className="font-semibold text-gray-800 mb-3">This Week</h2>
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div><span className="text-gray-500">Reps completed:</span> <span className="font-medium">{summary.total_reps}</span></div>
            <div><span className="text-gray-500">Time trained:</span> <span className="font-medium">{summary.total_duration_min} min</span></div>
            <div><span className="text-gray-500">Avg form score:</span> <span className="font-medium">{summary.avg_form_score}/100</span></div>
            <div><span className="text-gray-500">Exercises:</span> <span className="font-medium capitalize">{summary.exercises_done?.join(', ') || '—'}</span></div>
          </div>

          {/* Per-exercise bars */}
          {summary.sessions_per_exercise && Object.keys(summary.sessions_per_exercise).length > 0 && (
            <div className="mt-4 space-y-2">
              {Object.entries(summary.sessions_per_exercise).map(([ex, cnt]: any) => (
                <div key={ex} className="flex items-center gap-3">
                  <span className="text-xs text-gray-500 capitalize w-24 flex-shrink-0">
                    {ex.replace('_', ' ')}
                  </span>
                  <div className="flex-1 h-2 bg-gray-100 rounded-full overflow-hidden">
                    <div className="h-full bg-blue-400 rounded-full"
                      style={{ width: `${(cnt / Math.max(...Object.values(summary.sessions_per_exercise) as number[])) * 100}%` }}/>
                  </div>
                  <span className="text-xs text-gray-500 w-12 text-right">{cnt} sessions</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Suggested schedule */}
      {schedule && (
        <div className="bg-white border border-gray-200 rounded-xl p-5">
          <h2 className="font-semibold text-gray-800 mb-1">Suggested Schedule</h2>
          <p className="text-xs text-blue-600 mb-3">{schedule.plan}</p>
          <div className="space-y-2">
            {Object.entries(schedule.days).map(([day, plan]: any) => (
              <div key={day} className="flex gap-3 text-sm">
                <span className="w-20 flex-shrink-0 font-medium text-gray-700">{day}</span>
                <span className="text-gray-600">{plan}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

function Loading() {
  return (
    <div className="flex justify-center items-center min-h-[40vh]">
      <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-500"/>
    </div>
  )
}
