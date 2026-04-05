'use client'
import { useEffect, useState } from 'react'
import { getPrograms, getChallenges } from '@/lib/api'
import { Dumbbell, Trophy, Star } from 'lucide-react'

export default function ProgramsPage() {
  const [programs,   setPrograms]   = useState<any[]>([])
  const [challenges, setChallenges] = useState<any>(null)
  const [tab,        setTab]        = useState<'programs'|'challenges'>('programs')
  const [loading,    setLoading]    = useState(true)

  useEffect(() => {
    Promise.allSettled([getPrograms(), getChallenges()])
      .then(([p, c]) => {
        if (p.status === 'fulfilled') setPrograms(p.value.data)
        if (c.status === 'fulfilled') setChallenges(c.value.data)
      })
      .finally(() => setLoading(false))
  }, [])

  if (loading) return <div className="flex justify-center items-center min-h-[40vh]"><div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-500"/></div>

  const diffColor: Record<string, string> = {
    beginner:     'bg-green-100 text-green-700',
    intermediate: 'bg-yellow-100 text-yellow-700',
    advanced:     'bg-red-100 text-red-700',
  }
  const challengeDiff: Record<string, string> = {
    easy:   'bg-green-100 text-green-700',
    medium: 'bg-yellow-100 text-yellow-700',
    hard:   'bg-red-100 text-red-700',
  }

  return (
    <div className="max-w-2xl mx-auto pb-24 md:pb-8">
      <h1 className="text-2xl font-bold text-gray-900 mb-5">🏆 Programs & Challenges</h1>

      {/* Tabs */}
      <div className="flex bg-gray-100 rounded-xl p-1 mb-5">
        {(['programs','challenges'] as const).map(t => (
          <button key={t} onClick={() => setTab(t)}
            className={`flex-1 py-2 rounded-lg text-sm font-medium capitalize transition-all ${
              tab === t ? 'bg-white shadow text-gray-900' : 'text-gray-500'
            }`}>{t}</button>
        ))}
      </div>

      {/* Programs */}
      {tab === 'programs' && (
        <div className="space-y-3">
          {programs.map((prog, i) => (
            <div key={i} className={`bg-white border rounded-xl p-4 transition-all ${
              i === 0 ? 'border-blue-300 shadow-sm' : 'border-gray-200'
            }`}>
              {i === 0 && (
                <div className="flex items-center gap-1 text-xs text-blue-600 font-medium mb-2">
                  <Star size={12} fill="currentColor"/> Best match for you
                </div>
              )}
              <div className="flex items-start justify-between gap-2">
                <div className="flex-1">
                  <p className="font-semibold text-gray-800">{prog.program_name}</p>
                  <p className="text-sm text-gray-500 mt-1">{prog.description}</p>
                </div>
                <div className="text-right flex-shrink-0">
                  <span className={`text-xs px-2 py-0.5 rounded-full capitalize ${diffColor[prog.difficulty]}`}>
                    {prog.difficulty}
                  </span>
                  <p className="text-xs text-gray-400 mt-1">{prog.duration_weeks} weeks</p>
                </div>
              </div>
              <div className="flex items-center justify-between mt-3">
                <div className="flex items-center gap-1">
                  {Array.from({ length: 5 }).map((_, j) => (
                    <div key={j} className={`w-2 h-2 rounded-full ${
                      j < Math.round(prog.match_score * 5) ? 'bg-blue-400' : 'bg-gray-200'
                    }`}/>
                  ))}
                  <span className="text-xs text-gray-400 ml-1">{Math.round(prog.match_score * 100)}% match</span>
                </div>
                <button className="text-xs text-blue-600 hover:underline font-medium">Start Program →</button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Challenges */}
      {tab === 'challenges' && challenges && (
        <div className="space-y-3">
          <p className="text-xs text-gray-500 capitalize">
            Showing challenges for: <span className="font-medium">{challenges.goal?.replace('_',' ')}</span>
          </p>
          {challenges.challenges?.map((ch: any, i: number) => (
            <div key={i} className="bg-white border border-gray-200 rounded-xl p-4">
              <div className="flex items-start justify-between gap-3">
                <div className="flex-1">
                  <div className="flex items-center gap-2 mb-1">
                    <Trophy size={14} className="text-yellow-500"/>
                    <p className="font-semibold text-gray-800 text-sm">{ch.name}</p>
                  </div>
                  <p className="text-sm text-gray-600">{ch.target}</p>
                </div>
                <span className={`text-xs px-2 py-0.5 rounded-full flex-shrink-0 capitalize ${challengeDiff[ch.difficulty]}`}>
                  {ch.difficulty}
                </span>
              </div>
              <button className="mt-3 w-full text-sm border border-blue-200 text-blue-600 hover:bg-blue-50 py-1.5 rounded-lg transition-colors font-medium">
                Accept Challenge
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
