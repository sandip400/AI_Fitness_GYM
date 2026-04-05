'use client'
import { useState } from 'react'
import { simulateDevice, ingestIoT } from '@/lib/api'
import { Wifi, Activity, Zap, TrendingUp } from 'lucide-react'

const DEVICES = [
  { type: 'treadmill', label: 'Treadmill',   icon: '🏃', fields: ['speed (km/h)', 'heart_rate (bpm)', 'duration_min'] },
  { type: 'bike',      label: 'Stationary Bike', icon: '🚴', fields: ['resistance (1-20)', 'power_watts', 'heart_rate (bpm)'] },
  { type: 'weights',   label: 'Weight Machine', icon: '🏋️', fields: ['weight_kg', 'reps', 'rest_seconds'] },
]

export default function IoTPage() {
  const [selected,   setSelected]   = useState('treadmill')
  const [rec,        setRec]        = useState<any>(null)
  const [simData,    setSimData]    = useState<any>(null)
  const [loading,    setLoading]    = useState(false)
  const [manualVals, setManualVals] = useState({ metric: '', value: '', unit: '' })
  const [manualRec,  setManualRec]  = useState<any>(null)

  async function simulate() {
    setLoading(true); setRec(null); setSimData(null)
    try {
      const res = await simulateDevice(selected)
      setSimData(res.data.simulated_data)
      setRec(res.data.recommendation)
    } catch (e: any) {
      alert(e.response?.data?.detail || 'Simulation failed')
    }
    setLoading(false)
  }

  async function sendManual() {
    if (!manualVals.metric || !manualVals.value) return
    setLoading(true)
    try {
      const res = await ingestIoT({
        device_id:      `manual_${selected}`,
        equipment_type: selected,
        metric:         manualVals.metric,
        value:          parseFloat(manualVals.value),
        unit:           manualVals.unit,
      })
      setManualRec(res.data)
    } catch (e: any) {
      alert(e.response?.data?.detail || 'Failed to send reading')
    }
    setLoading(false)
  }

  const actionColor: Record<string, string> = {
    increase_resistance: 'bg-blue-50 border-blue-200 text-blue-800',
    decrease_resistance: 'bg-yellow-50 border-yellow-200 text-yellow-800',
    increase_speed:      'bg-blue-50 border-blue-200 text-blue-800',
    decrease_speed:      'bg-yellow-50 border-yellow-200 text-yellow-800',
    rest:                'bg-red-50 border-red-200 text-red-800',
    continue:            'bg-green-50 border-green-200 text-green-800',
  }

  return (
    <div className="max-w-2xl mx-auto pb-24 md:pb-8">
      <h1 className="text-2xl font-bold text-gray-900 mb-1">📡 Smart Gym (IoT)</h1>
      <p className="text-sm text-gray-500 mb-5">Simulate or send real equipment sensor data for AI recommendations</p>

      {/* Device selector */}
      <div className="grid grid-cols-3 gap-3 mb-5">
        {DEVICES.map(d => (
          <button key={d.type} onClick={() => { setSelected(d.type); setRec(null); setSimData(null) }}
            className={`py-3 rounded-xl border-2 text-center text-xs font-medium transition-all ${
              selected === d.type
                ? 'border-blue-500 bg-blue-50 text-blue-700'
                : 'border-gray-200 text-gray-600 hover:border-gray-300'
            }`}>
            <div className="text-xl mb-1">{d.icon}</div>
            {d.label}
          </button>
        ))}
      </div>

      {/* Simulate button */}
      <div className="bg-white border border-gray-200 rounded-xl p-5 mb-4">
        <h2 className="font-semibold text-gray-800 mb-1">Simulate Device</h2>
        <p className="text-xs text-gray-400 mb-3">Generates a random sensor reading and returns an AI recommendation — no real hardware needed</p>
        <button onClick={simulate} disabled={loading}
          className="w-full bg-blue-600 hover:bg-blue-700 text-white font-medium py-2.5 rounded-lg flex items-center justify-center gap-2 transition-colors disabled:opacity-50">
          <Zap size={16}/>{loading ? 'Simulating...' : `Simulate ${DEVICES.find(d => d.type === selected)?.label}`}
        </button>

        {/* Simulated data */}
        {simData && (
          <div className="mt-4 bg-gray-50 rounded-lg p-3">
            <p className="text-xs font-medium text-gray-500 mb-2">Simulated sensor reading:</p>
            <div className="flex flex-wrap gap-3">
              {Object.entries(simData)
                .filter(([k]) => k !== 'device_id' && k !== 'equipment_type')
                .map(([k, v]: any) => (
                  <div key={k} className="text-xs">
                    <span className="text-gray-400">{k.replace('_', ' ')}: </span>
                    <span className="font-medium text-gray-700">{v}</span>
                  </div>
                ))}
            </div>
          </div>
        )}

        {/* Recommendation */}
        {rec && (
          <div className={`mt-3 border rounded-lg p-4 ${actionColor[rec.action] || 'bg-gray-50 border-gray-200'}`}>
            <div className="flex items-center gap-2 mb-1">
              <Activity size={14}/>
              <span className="font-semibold text-sm capitalize">{rec.action.replace(/_/g, ' ')}</span>
              {rec.new_value && <span className="text-xs ml-auto">→ {rec.new_value}</span>}
              {rec.rest_duration_sec && <span className="text-xs ml-auto">Rest: {rec.rest_duration_sec}s</span>}
            </div>
            <p className="text-sm">{rec.reason}</p>
          </div>
        )}
      </div>

      {/* Manual input */}
      <div className="bg-white border border-gray-200 rounded-xl p-5">
        <h2 className="font-semibold text-gray-800 mb-1">Send Manual Reading</h2>
        <p className="text-xs text-gray-400 mb-3">Use this to send real data from your equipment via HTTP instead of MQTT</p>
        <div className="grid grid-cols-3 gap-2 mb-3">
          <div>
            <label className="block text-xs text-gray-500 mb-1">Metric</label>
            <input value={manualVals.metric} onChange={e => setManualVals({...manualVals, metric: e.target.value})}
              placeholder="e.g. speed"
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"/>
          </div>
          <div>
            <label className="block text-xs text-gray-500 mb-1">Value</label>
            <input type="number" value={manualVals.value} onChange={e => setManualVals({...manualVals, value: e.target.value})}
              placeholder="e.g. 8.5"
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"/>
          </div>
          <div>
            <label className="block text-xs text-gray-500 mb-1">Unit</label>
            <input value={manualVals.unit} onChange={e => setManualVals({...manualVals, unit: e.target.value})}
              placeholder="e.g. km/h"
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"/>
          </div>
        </div>
        <button onClick={sendManual} disabled={loading || !manualVals.metric || !manualVals.value}
          className="w-full bg-gray-800 hover:bg-gray-900 text-white font-medium py-2.5 rounded-lg flex items-center justify-center gap-2 transition-colors disabled:opacity-40">
          <TrendingUp size={16}/> Send Reading
        </button>

        {manualRec && (
          <div className={`mt-3 border rounded-lg p-4 ${actionColor[manualRec.action] || 'bg-gray-50 border-gray-200'}`}>
            <p className="font-semibold text-sm capitalize mb-1">{manualRec.action.replace(/_/g, ' ')}</p>
            <p className="text-sm">{manualRec.reason}</p>
          </div>
        )}
      </div>

      {/* MQTT info */}
      <div className="mt-4 bg-blue-50 border border-blue-100 rounded-xl p-4">
        <div className="flex items-center gap-2 mb-2">
          <Wifi size={14} className="text-blue-600"/>
          <p className="text-sm font-medium text-blue-800">MQTT Setup (real hardware)</p>
        </div>
        <p className="text-xs text-blue-700 font-mono">mosquitto_pub -t "gym/equipment/treadmill" \</p>
        <p className="text-xs text-blue-700 font-mono ml-4">-m '{`{"speed":8,"heart_rate":145,"duration_min":20}`}'</p>
        <p className="text-xs text-blue-500 mt-2">The backend subscribes automatically and processes readings in real time.</p>
      </div>
    </div>
  )
}
