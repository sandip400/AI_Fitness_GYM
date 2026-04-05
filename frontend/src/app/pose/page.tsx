'use client'
import { useEffect, useState } from 'react'
import { getPoseScore, getWeeklyReport, getScoreHistory } from '@/lib/api'
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts'
import { TrendingUp, TrendingDown, Minus } from 'lucide-react'

export default function PosePage() {
  const [score,   setScore]   = useState<any>(null)
  const [report,  setReport]  = useState<any>(null)
  const [history, setHistory] = useState<any[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.allSettled([getPoseScore(), getWeeklyReport(), getScoreHistory(4)])
      .then(([s, r, h]) => {
        if (s.status === 'fulfilled') setScore(s.value.data)
        if (r.status === 'fulfilled') setReport(r.value.data)
        if (h.status === 'fulfilled') setHistory(h.value.data)
      })
      .finally(() => setLoading(false))
  }, [])

  if (loading) return <div className="flex justify-center items-center min-h-[40vh]"><div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-500"/></div>

  const TrendIcon = ({ t }: { t: string }) => {
    if (t === 'improving') return <TrendingUp size={16} className="text-green-500"/>
    if (t === 'declining') return <TrendingDown size={16} className="text-red-500"/>
    return <Minus size={16} className="text-gray-400"/>
  }

  return (
    <div className="max-w-2xl mx-auto pb-24 md:pb-8">
      <h1 className="text-2xl font-bold text-gray-900 mb-5">🎯 Performance Analyzer</h1>

      {score && !score.message && (
        <>
          {/* Overall score */}
          <div className="bg-white border border-gray-200 rounded-xl p-5 mb-4">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm text-gray-500">Overall Performance Score</p>
                <p className="text-5xl font-bold text-blue-600 mt-1">{score.overall_performance_score}</p>
                <p className="text-xs text-gray-400 mt-1">{score.total_sessions} total sessions</p>
              </div>
              <div className="text-right">
                <div className="flex items-center gap-1 justify-end mb-1">
                  <TrendIcon t={score.trend}/>
                  <span className="text-sm text-gray-600 capitalize">{score.trend}</span>
                </div>
                <p className="text-xs text-green-600">Best: {score.best_exercise?.replace('_',' ')} ({score.best_score})</p>
                <p className="text-xs text-red-500">Needs work: {score.weakest_exercise?.replace('_',' ')} ({score.weakest_score})</p>
              </div>
            </div>

            {/* Score ring */}
            <div className="mt-4 h-3 bg-gray-100 rounded-full overflow-hidden">
              <div className="h-full bg-blue-500 rounded-full transition-all"
                style={{ width: `${score.overall_performance_score}%` }}/>
            </div>
          </div>

          {/* Exercise breakdown */}
          {score.exercise_breakdown && Object.keys(score.exercise_breakdown).length > 0 && (
            <div className="bg-white border border-gray-200 rounded-xl p-5 mb-4">
              <h2 className="font-semibold text-gray-800 mb-3">Exercise Breakdown</h2>
              <div className="space-y-3">
                {Object.entries(score.exercise_breakdown).map(([ex, avg]: any) => (
                  <div key={ex}>
                    <div className="flex justify-between text-sm mb-1">
                      <span className="capitalize text-gray-700">{ex.replace('_', ' ')}</span>
                      <span className="font-medium text-gray-900">{avg}/100</span>
                    </div>
                    <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
                      <div className={`h-full rounded-full ${avg >= 80 ? 'bg-green-400' : avg >= 65 ? 'bg-yellow-400' : 'bg-red-400'}`}
                        style={{ width: `${avg}%` }}/>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}

      {/* Score history chart */}
      {history.length > 1 && (
        <div className="bg-white border border-gray-200 rounded-xl p-5 mb-4">
          <h2 className="font-semibold text-gray-800 mb-4">Score History (4 weeks)</h2>
          <ResponsiveContainer width="100%" height={180}>
            <LineChart data={history}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0"/>
              <XAxis dataKey="date" tick={{ fontSize: 10 }} tickFormatter={d => d.slice(5)}/>
              <YAxis domain={[0, 100]} tick={{ fontSize: 10 }} width={28}/>
              <Tooltip contentStyle={{ fontSize: 12, borderRadius: 8 }}
                formatter={(v: any) => [`${v}`, 'Score']}/>
              <Line type="monotone" dataKey="score" stroke="#3b82f6" strokeWidth={2}
                dot={{ r: 3, fill: '#3b82f6' }} activeDot={{ r: 5 }}/>
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Weekly report */}
      {report && !report.message && (
        <div className="bg-white border border-gray-200 rounded-xl p-5">
          <div className="flex items-center justify-between mb-3">
            <h2 className="font-semibold text-gray-800">Weekly Report</h2>
            <span className="text-xs text-gray-400">{report.week_of}</span>
          </div>

          <div className="grid grid-cols-2 gap-3 text-sm mb-4">
            <div><span className="text-gray-500">Sessions:</span> <span className="font-medium">{report.sessions_this_week}</span></div>
            <div><span className="text-gray-500">Avg score:</span> <span className="font-medium">{report.avg_performance_score}/100</span></div>
            <div><span className="text-gray-500">Total reps:</span> <span className="font-medium">{report.total_reps}</span></div>
            <div><span className="text-gray-500">Time:</span> <span className="font-medium">{report.total_duration_min} min</span></div>
            {report.improvement !== null && (
              <div className="col-span-2">
                <span className="text-gray-500">vs last week:</span>{' '}
                <span className={`font-medium ${report.improvement >= 0 ? 'text-green-600' : 'text-red-500'}`}>
                  {report.improvement >= 0 ? '+' : ''}{report.improvement} pts
                </span>
              </div>
            )}
          </div>

          {report.recommendations?.length > 0 && (
            <div className="border-t border-gray-100 pt-3 space-y-1.5">
              <p className="text-xs font-semibold text-gray-600 uppercase tracking-wide">Recommendations</p>
              {report.recommendations.map((r: string, i: number) => (
                <p key={i} className="text-sm text-gray-600">• {r}</p>
              ))}
            </div>
          )}
        </div>
      )}

      {(!score || score.message) && (
        <div className="text-center py-12 text-gray-400">
          <p className="text-lg">No workout data yet.</p>
          <p className="text-sm">Complete some workouts to see your performance score!</p>
        </div>
      )}
    </div>
  )
}
