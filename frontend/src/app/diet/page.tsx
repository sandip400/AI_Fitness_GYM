'use client'
import { useState, useEffect } from 'react'
import { getBMI, getMealPlan, searchFood, logMeal, getTodayIntake } from '@/lib/api'
import { Search, Plus, Apple } from 'lucide-react'

export default function DietPage() {
  const [tab,        setTab]        = useState<'today'|'plan'|'search'>('today')
  const [intake,     setIntake]     = useState<any>(null)
  const [mealPlan,   setMealPlan]   = useState<any>(null)
  const [bmi,        setBmi]        = useState<any>(null)
  const [pref,       setPref]       = useState('non_veg')
  const [query,      setQuery]      = useState('')
  const [results,    setResults]    = useState<any[]>([])
  const [searching,  setSearching]  = useState(false)
  const [loading,    setLoading]    = useState(false)
  const [logMsg,     setLogMsg]     = useState('')

  useEffect(() => {
    loadToday()
    getBMI().then(r => setBmi(r.data)).catch(() => {})
  }, [])

  async function loadToday() {
    try { setIntake((await getTodayIntake()).data) } catch {}
  }

  async function loadPlan() {
    setLoading(true)
    try {
      const res = await getMealPlan({ dietary_preference: pref, allergies: [] })
      setMealPlan(res.data)
    } catch (e: any) {
      alert(e.response?.data?.detail || 'Failed to load plan')
    }
    setLoading(false)
  }

  async function doSearch() {
    if (!query.trim()) return
    setSearching(true)
    try { setResults((await searchFood(query)).data) } catch {}
    setSearching(false)
  }

  async function logItem(item: any) {
    try {
      await logMeal({
        meal_name: item.name,
        calories:  item.calories_per_100g,
        protein_g: item.protein_g,
        carbs_g:   item.carbs_g,
        fat_g:     item.fat_g,
      })
      setLogMsg(`✓ "${item.name.slice(0,30)}" logged (per 100g)`)
      loadToday()
      setTimeout(() => setLogMsg(''), 3000)
    } catch {}
  }

  const calPct = intake
    ? Math.min(100, Math.round((intake.calories_consumed / intake.target_calories) * 100))
    : 0

  return (
    <div className="max-w-2xl mx-auto pb-24 md:pb-8">
      <h1 className="text-2xl font-bold text-gray-900 mb-5">🥗 Diet & Nutrition</h1>

      {/* BMI badge */}
      {bmi && (
        <div className="bg-blue-50 border border-blue-200 rounded-xl px-4 py-3 mb-5 flex items-center gap-4">
          <div>
            <p className="text-xs text-blue-500 font-medium">Your BMI</p>
            <p className="text-2xl font-bold text-blue-700">{bmi.bmi}</p>
          </div>
          <div>
            <p className="text-xs text-blue-500">Category</p>
            <p className="font-medium text-blue-800">{bmi.category}</p>
          </div>
          <div className="ml-auto text-right">
            <p className="text-xs text-blue-500">{bmi.weight_kg} kg</p>
            <p className="text-xs text-blue-500">{bmi.height_cm} cm</p>
          </div>
        </div>
      )}

      {/* Tabs */}
      <div className="flex bg-gray-100 rounded-xl p-1 mb-5">
        {([['today','Today'], ['plan','Meal Plan'], ['search','Food Search']] as const).map(([t, l]) => (
          <button key={t} onClick={() => setTab(t)}
            className={`flex-1 py-2 rounded-lg text-sm font-medium transition-all ${
              tab === t ? 'bg-white shadow text-gray-900' : 'text-gray-500'
            }`}>{l}</button>
        ))}
      </div>

      {/* ── TODAY ─────────────────────────────────── */}
      {tab === 'today' && intake && (
        <div className="space-y-4">
          {/* Calorie ring */}
          <div className="bg-white border border-gray-200 rounded-xl p-5">
            <div className="flex items-center justify-between mb-3">
              <div>
                <p className="text-sm text-gray-500">Calories today</p>
                <p className="text-3xl font-bold text-gray-900">{intake.calories_consumed}</p>
                <p className="text-xs text-gray-400">target: {intake.target_calories} kcal</p>
              </div>
              <div className="text-right">
                <p className="text-lg font-bold text-blue-600">{intake.calories_remaining > 0 ? intake.calories_remaining : 0}</p>
                <p className="text-xs text-gray-400">remaining</p>
              </div>
            </div>
            <div className="h-3 bg-gray-100 rounded-full overflow-hidden">
              <div className={`h-full rounded-full transition-all ${calPct > 100 ? 'bg-red-400' : 'bg-green-400'}`}
                style={{ width: `${Math.min(calPct, 100)}%` }} />
            </div>
            <p className="text-xs text-gray-400 mt-1">{calPct}% of daily goal</p>
          </div>

          {/* Macros */}
          <div className="grid grid-cols-3 gap-3">
            {[
              { label: 'Protein', value: intake.protein_g, unit: 'g', color: 'text-blue-600' },
              { label: 'Carbs',   value: intake.carbs_g,   unit: 'g', color: 'text-yellow-600' },
              { label: 'Fat',     value: intake.fat_g,     unit: 'g', color: 'text-red-500' },
            ].map(m => (
              <div key={m.label} className="bg-white border border-gray-200 rounded-xl p-3 text-center">
                <p className="text-xs text-gray-500">{m.label}</p>
                <p className={`text-xl font-bold ${m.color}`}>{m.value}</p>
                <p className="text-xs text-gray-400">{m.unit}</p>
              </div>
            ))}
          </div>
          <p className="text-xs text-gray-400 text-center">{intake.meals_logged} meals logged today</p>
        </div>
      )}

      {/* ── MEAL PLAN ─────────────────────────────── */}
      {tab === 'plan' && (
        <div>
          <div className="flex gap-3 mb-4">
            <select value={pref} onChange={e => setPref(e.target.value)}
              className="flex-1 border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500">
              <option value="non_veg">Non-Vegetarian</option>
              <option value="vegetarian">Vegetarian</option>
              <option value="vegan">Vegan</option>
              <option value="keto">Keto</option>
            </select>
            <button onClick={loadPlan} disabled={loading}
              className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50 transition-colors">
              {loading ? '...' : 'Generate'}
            </button>
          </div>

          {mealPlan && (
            <div className="space-y-3">
              {/* Macro targets */}
              <div className="bg-blue-50 border border-blue-100 rounded-xl p-4">
                <p className="text-sm font-semibold text-blue-800 mb-2">
                  Daily Target: {mealPlan.target_calories} kcal
                </p>
                <div className="flex gap-4 text-xs text-blue-600">
                  <span>Protein: {mealPlan.protein_g}g</span>
                  <span>Carbs: {mealPlan.carbs_g}g</span>
                  <span>Fat: {mealPlan.fat_g}g</span>
                </div>
              </div>

              {/* Meals */}
              {mealPlan.meals.map((m: any) => (
                <div key={m.meal} className="bg-white border border-gray-200 rounded-xl p-4">
                  <div className="flex items-center justify-between mb-2">
                    <p className="font-semibold text-gray-800">{m.meal}</p>
                    <span className="text-xs bg-gray-100 text-gray-600 px-2 py-1 rounded-full">
                      ~{m.calories} kcal
                    </span>
                  </div>
                  <ul className="space-y-1">
                    {m.items.map((item: string, i: number) => (
                      <li key={i} className="text-sm text-gray-600 flex items-start gap-1.5">
                        <Apple size={12} className="text-green-500 mt-0.5 flex-shrink-0"/>
                        {item}
                      </li>
                    ))}
                  </ul>
                </div>
              ))}

              {/* Grocery list */}
              <div className="bg-green-50 border border-green-100 rounded-xl p-4">
                <p className="text-sm font-semibold text-green-800 mb-2">🛒 Grocery List</p>
                <div className="flex flex-wrap gap-2">
                  {mealPlan.grocery_list.map((item: string) => (
                    <span key={item} className="text-xs bg-white border border-green-200 text-green-700 px-2 py-1 rounded-full">
                      {item}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ── FOOD SEARCH ───────────────────────────── */}
      {tab === 'search' && (
        <div>
          <div className="flex gap-2 mb-4">
            <input value={query} onChange={e => setQuery(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && doSearch()}
              placeholder="Search food (e.g. chicken breast, oats...)"
              className="flex-1 border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
            <button onClick={doSearch} disabled={searching}
              className="bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700 disabled:opacity-50 transition-colors">
              <Search size={16}/>
            </button>
          </div>

          {logMsg && (
            <div className="bg-green-50 border border-green-200 text-green-700 text-sm rounded-lg px-3 py-2 mb-3">
              {logMsg}
            </div>
          )}

          <div className="space-y-2">
            {results.map((item, i) => (
              <div key={i} className="bg-white border border-gray-200 rounded-xl p-4 flex items-start justify-between gap-3">
                <div className="flex-1 min-w-0">
                  <p className="font-medium text-gray-800 text-sm truncate">{item.name}</p>
                  <p className="text-xs text-gray-500 mt-0.5">Per 100g</p>
                  <div className="flex gap-3 mt-1 text-xs text-gray-600">
                    <span>🔥 {Math.round(item.calories_per_100g)} kcal</span>
                    <span>P: {Math.round(item.protein_g)}g</span>
                    <span>C: {Math.round(item.carbs_g)}g</span>
                    <span>F: {Math.round(item.fat_g)}g</span>
                  </div>
                </div>
                <button onClick={() => logItem(item)}
                  className="flex-shrink-0 bg-blue-50 text-blue-600 hover:bg-blue-100 p-2 rounded-lg transition-colors">
                  <Plus size={16}/>
                </button>
              </div>
            ))}
            {results.length === 0 && query && !searching && (
              <p className="text-center text-gray-400 text-sm py-8">No results found. Try a different search term.</p>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
