'use client'
import { useState, useRef, useCallback, useEffect } from 'react'
import Webcam from 'react-webcam'
import { analyzeFrame, saveSession, resetCounter } from '@/lib/api'
import { Play, Square, RotateCcw, CheckCircle, AlertTriangle } from 'lucide-react'

const EXERCISES = [
  { id: 'bicep_curl', label: 'Bicep Curl',  emoji: '💪' },
  { id: 'squat',      label: 'Squat',        emoji: '🏋️' },
  { id: 'pushup',     label: 'Push-up',      emoji: '🤸' },
  { id: 'deadlift',   label: 'Deadlift',     emoji: '🔱' },
]

export default function WorkoutPage() {
  const webcamRef   = useRef<Webcam>(null)
  const intervalRef = useRef<ReturnType<typeof setInterval>>()
  const startRef    = useRef<Date>()

  const [exercise,    setExercise]    = useState('bicep_curl')
  const [isActive,    setIsActive]    = useState(false)
  const [reps,        setReps]        = useState(0)
  const [formScore,   setFormScore]   = useState(0)
  const [corrections, setCorrections] = useState<string[]>([])
  const [elapsed,     setElapsed]     = useState(0)
  const [allScores,   setAllScores]   = useState<number[]>([])
  const [saved,       setSaved]       = useState(false)
  const [camError,    setCamError]    = useState(false)
  const [analyzing,   setAnalyzing]   = useState(false)

  // Elapsed timer
  useEffect(() => {
    if (!isActive) return
    const t = setInterval(() => {
      setElapsed(Math.floor((Date.now() - (startRef.current?.getTime() ?? Date.now())) / 1000))
    }, 1000)
    return () => clearInterval(t)
  }, [isActive])

  const capture = useCallback(async () => {
    if (!webcamRef.current || !isActive) return
    const img = webcamRef.current.getScreenshot({ width: 640, height: 480 })
    if (!img) return
    setAnalyzing(true)
    try {
      const res  = await analyzeFrame({ image_base64: img.split(',')[1], exercise })
      const data = res.data
      setReps(data.rep_count)
      setFormScore(data.form_score)
      setCorrections(data.corrections)
      setAllScores(prev => [...prev.slice(-49), data.form_score])
    } catch { /* skip bad frames */ }
    setAnalyzing(false)
  }, [isActive, exercise])

  function start() {
    resetCounter()
    setReps(0); setFormScore(0); setCorrections([]); setAllScores([])
    setSaved(false); setElapsed(0)
    startRef.current = new Date()
    setIsActive(true)
    intervalRef.current = setInterval(capture, 300)  // ~3 FPS
  }

  async function stop() {
    setIsActive(false)
    clearInterval(intervalRef.current)

    const avgForm = allScores.length
      ? Math.round(allScores.reduce((a, b) => a + b, 0) / allScores.length)
      : formScore

    const perfScore = Math.min(100, Math.round(avgForm * 0.7 + Math.min(reps * 0.5, 30)))

    try {
      await saveSession({
        exercise, rep_count: reps,
        duration_sec: elapsed,
        avg_form_score: avgForm,
        performance_score: perfScore,
        notes: '',
      })
      setSaved(true)
    } catch (e) { console.error(e) }
  }

  const fmt = (s: number) =>
    `${String(Math.floor(s / 60)).padStart(2,'0')}:${String(s % 60).padStart(2,'0')}`

  const scoreColor = formScore > 80
    ? 'text-green-500' : formScore > 60 ? 'text-yellow-500' : 'text-red-500'

  return (
    <div className="max-w-3xl mx-auto pb-24 md:pb-8">
      <h1 className="text-2xl font-bold text-gray-900 mb-5">🏋️ AI Gym Trainer</h1>

      {/* Exercise selector */}
      {!isActive && (
        <div className="grid grid-cols-4 gap-2 mb-5">
          {EXERCISES.map(ex => (
            <button key={ex.id} onClick={() => setExercise(ex.id)}
              className={`py-3 rounded-xl border-2 text-center text-xs font-medium transition-all ${
                exercise === ex.id
                  ? 'border-blue-500 bg-blue-50 text-blue-700'
                  : 'border-gray-200 text-gray-600 hover:border-gray-300'
              }`}>
              <div className="text-xl mb-1">{ex.emoji}</div>
              {ex.label}
            </button>
          ))}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        {/* Webcam feed */}
        <div className="relative bg-gray-900 rounded-2xl overflow-hidden aspect-video">
          {camError ? (
            <div className="absolute inset-0 flex items-center justify-center text-gray-400 text-sm text-center p-4">
              📷 Camera unavailable.<br/>Allow camera access in your browser.
            </div>
          ) : (
            <Webcam
              ref={webcamRef}
              screenshotFormat="image/jpeg"
              screenshotQuality={0.75}
              className="w-full h-full object-cover"
              onUserMediaError={() => setCamError(true)}
              mirrored
            />
          )}

          {/* Overlays */}
          {isActive && (
            <div className="absolute top-3 left-3 bg-black/60 text-white text-sm px-3 py-1 rounded-full font-mono">
              {fmt(elapsed)}
            </div>
          )}
          {analyzing && (
            <div className="absolute top-3 right-3 bg-blue-600/80 text-white text-xs px-2 py-1 rounded-full">
              analyzing...
            </div>
          )}
          {isActive && reps > 0 && (
            <div className="absolute bottom-3 left-3 bg-black/60 text-white text-2xl font-bold px-3 py-1 rounded-lg">
              {reps} reps
            </div>
          )}
        </div>

        {/* Stats panel */}
        <div className="space-y-4">
          {/* Form score */}
          <div className="bg-white border border-gray-200 rounded-xl p-4">
            <p className="text-sm text-gray-500 mb-1">Form Score</p>
            <div className="flex items-end gap-2">
              <span className={`text-4xl font-bold ${isActive ? scoreColor : 'text-gray-300'}`}>
                {isActive ? formScore : '—'}
              </span>
              <span className="text-gray-400 text-sm mb-1">/ 100</span>
            </div>
            {isActive && (
              <div className="mt-2 h-2 bg-gray-100 rounded-full overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all ${
                    formScore > 80 ? 'bg-green-400' : formScore > 60 ? 'bg-yellow-400' : 'bg-red-400'
                  }`}
                  style={{ width: `${formScore}%` }}
                />
              </div>
            )}
          </div>

          {/* Reps counter */}
          <div className="bg-white border border-gray-200 rounded-xl p-4">
            <p className="text-sm text-gray-500 mb-1">Reps</p>
            <p className={`text-4xl font-bold ${isActive ? 'text-blue-600' : 'text-gray-300'}`}>
              {isActive ? reps : '—'}
            </p>
          </div>

          {/* Corrections */}
          <div className="bg-white border border-gray-200 rounded-xl p-4 min-h-[80px]">
            <p className="text-sm font-medium text-gray-600 mb-2">Feedback</p>
            {corrections.length > 0 ? corrections.map((c, i) => (
              <div key={i} className="flex gap-2 items-start text-sm">
                {c.includes('Good') || c.includes('Keep going')
                  ? <CheckCircle size={14} className="text-green-500 mt-0.5 flex-shrink-0"/>
                  : <AlertTriangle size={14} className="text-amber-500 mt-0.5 flex-shrink-0"/>
                }
                <span className="text-gray-700">{c}</span>
              </div>
            )) : (
              <p className="text-sm text-gray-400">
                {isActive ? 'Position yourself in frame...' : 'Start a workout to see feedback'}
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Controls */}
      <div className="flex gap-3 mt-5">
        {!isActive ? (
          <button onClick={start}
            className="flex-1 bg-blue-600 hover:bg-blue-700 text-white font-medium py-3 rounded-xl flex items-center justify-center gap-2 transition-colors">
            <Play size={18}/> Start Workout
          </button>
        ) : (
          <button onClick={stop}
            className="flex-1 bg-red-500 hover:bg-red-600 text-white font-medium py-3 rounded-xl flex items-center justify-center gap-2 transition-colors">
            <Square size={18}/> Stop & Save
          </button>
        )}
        {!isActive && (
          <button onClick={() => { setReps(0); setFormScore(0); setCorrections([]); setSaved(false) }}
            className="px-4 py-3 border border-gray-300 rounded-xl text-gray-600 hover:bg-gray-50 transition-colors">
            <RotateCcw size={18}/>
          </button>
        )}
      </div>

      {saved && (
        <div className="mt-3 bg-green-50 border border-green-200 text-green-700 rounded-xl px-4 py-3 text-sm flex items-center gap-2">
          <CheckCircle size={16}/> Session saved! {reps} reps in {fmt(elapsed)}.
        </div>
      )}
    </div>
  )
}
