'use client'
import { useState } from 'react'
import { findGyms } from '@/lib/api'
import { MapPin, Navigation, Phone, Clock, Search } from 'lucide-react'

export default function GymsPage() {
  const [lat,     setLat]     = useState('')
  const [lon,     setLon]     = useState('')
  const [radius,  setRadius]  = useState('5')
  const [gyms,    setGyms]    = useState<any[]>([])
  const [loading, setLoading] = useState(false)
  const [error,   setError]   = useState('')
  const [locating,setLocating]= useState(false)

  function useMyLocation() {
    setLocating(true)
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLat(pos.coords.latitude.toFixed(5))
        setLon(pos.coords.longitude.toFixed(5))
        setLocating(false)
      },
      () => { setError('Location access denied.'); setLocating(false) }
    )
  }

  async function search() {
    if (!lat || !lon) { setError('Enter coordinates or use your location.'); return }
    setLoading(true); setError(''); setGyms([])
    try {
      const res = await findGyms({ latitude: parseFloat(lat), longitude: parseFloat(lon), radius_km: parseFloat(radius) })
      setGyms(res.data)
    } catch (e: any) {
      setError(e.response?.data?.detail || 'Search failed. Try a larger radius.')
    }
    setLoading(false)
  }

  return (
    <div className="max-w-2xl mx-auto pb-24 md:pb-8">
      <h1 className="text-2xl font-bold text-gray-900 mb-2">🗺️ Find Nearby Gyms</h1>
      <p className="text-sm text-gray-500 mb-5">Powered by OpenStreetMap — completely free</p>

      {/* Search form */}
      <div className="bg-white border border-gray-200 rounded-xl p-5 mb-5">
        <button onClick={useMyLocation} disabled={locating}
          className="w-full flex items-center justify-center gap-2 bg-blue-50 hover:bg-blue-100 text-blue-700 border border-blue-200 rounded-lg py-2.5 text-sm font-medium mb-4 transition-colors disabled:opacity-50">
          <Navigation size={16}/>
          {locating ? 'Getting location...' : 'Use My Current Location'}
        </button>

        <div className="flex gap-2 text-xs text-gray-400 items-center mb-4">
          <div className="flex-1 h-px bg-gray-200"/><span>or enter manually</span><div className="flex-1 h-px bg-gray-200"/>
        </div>

        <div className="grid grid-cols-3 gap-2 mb-3">
          <div>
            <label className="block text-xs text-gray-500 mb-1">Latitude</label>
            <input value={lat} onChange={e => setLat(e.target.value)} placeholder="13.0827"
              className="w-full border border-gray-300 rounded-lg px-2 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"/>
          </div>
          <div>
            <label className="block text-xs text-gray-500 mb-1">Longitude</label>
            <input value={lon} onChange={e => setLon(e.target.value)} placeholder="80.2707"
              className="w-full border border-gray-300 rounded-lg px-2 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"/>
          </div>
          <div>
            <label className="block text-xs text-gray-500 mb-1">Radius (km)</label>
            <select value={radius} onChange={e => setRadius(e.target.value)}
              className="w-full border border-gray-300 rounded-lg px-2 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500">
              {['1','2','5','10','15'].map(r => <option key={r} value={r}>{r} km</option>)}
            </select>
          </div>
        </div>

        {error && <p className="text-red-500 text-xs mb-3">{error}</p>}

        <button onClick={search} disabled={loading}
          className="w-full bg-blue-600 hover:bg-blue-700 text-white font-medium py-2.5 rounded-lg flex items-center justify-center gap-2 transition-colors disabled:opacity-50">
          <Search size={16}/>{loading ? 'Searching...' : 'Search Gyms'}
        </button>
      </div>

      {/* Results */}
      {gyms.length > 0 && (
        <div>
          <p className="text-sm text-gray-500 mb-3">{gyms.length} gyms found within {radius} km</p>
          <div className="space-y-3">
            {gyms.map((gym, i) => (
              <div key={i} className="bg-white border border-gray-200 rounded-xl p-4">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex-1 min-w-0">
                    <p className="font-semibold text-gray-800 truncate">{gym.name}</p>
                    <div className="flex items-center gap-1.5 text-xs text-gray-500 mt-1">
                      <MapPin size={11}/> {gym.address}
                    </div>
                  </div>
                  <span className="flex-shrink-0 text-sm font-medium text-blue-600 bg-blue-50 px-2 py-1 rounded-lg">
                    {gym.distance_km} km
                  </span>
                </div>

                {gym.amenities.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {gym.amenities.map((a: string, j: number) => (
                      <span key={j} className="text-xs bg-gray-100 text-gray-600 px-2 py-0.5 rounded-full flex items-center gap-1">
                        {a.startsWith('Tel') ? <Phone size={10}/> : a.startsWith('Hours') ? <Clock size={10}/> : null}
                        {a}
                      </span>
                    ))}
                  </div>
                )}

                {/* Open in Maps */}
                <a href={`https://www.openstreetmap.org/?mlat=${gym.lat}&mlon=${gym.lon}&zoom=16`}
                  target="_blank" rel="noopener noreferrer"
                  className="mt-2 inline-flex items-center gap-1 text-xs text-blue-600 hover:underline">
                  <MapPin size={11}/> View on OpenStreetMap
                </a>
              </div>
            ))}
          </div>
        </div>
      )}

      {gyms.length === 0 && !loading && (
        <div className="text-center py-10 text-gray-400">
          <MapPin size={32} className="mx-auto mb-2 opacity-30"/>
          <p className="text-sm">Enter your location and search for gyms near you.</p>
        </div>
      )}
    </div>
  )
}
