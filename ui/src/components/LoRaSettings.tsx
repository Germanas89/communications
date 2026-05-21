import { useEffect, useState } from 'react'

const PRESETS = [
  { value: 'SHORT_FAST', label: 'Short Fast', desc: 'Fastest, ~2km' },
  { value: 'MEDIUM_FAST', label: 'Medium Fast', desc: '~5km' },
  { value: 'LONG_FAST', label: 'Long Fast', desc: 'Default, ~10km' },
  { value: 'LONG_MODERATE', label: 'Long Moderate', desc: '~15km' },
  { value: 'LONG_SLOW', label: 'Long Slow', desc: '~20km, slower' },
  { value: 'VERY_LONG_SLOW', label: 'Very Long Slow', desc: 'Max range, very slow' },
]

export function LoRaSettings() {
  const [current, setCurrent] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState<string | null>(null)

  useEffect(() => {
    fetch('/api/lora-config')
      .then((r) => r.json())
      .then((d) => {
        if (d.modemPreset) setCurrent(d.modemPreset)
      })
      .catch(() => {})
  }, [])

  async function handleChange(preset: string) {
    if (preset === current) return
    setSaving(true)
    setMessage(null)
    try {
      const res = await fetch('/api/lora-preset', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ preset }),
      })
      const data = await res.json()
      if (data.ok) {
        setCurrent(preset)
        setMessage('Applied — device rebooting')
      } else {
        setMessage(data.error || 'Failed')
      }
    } catch {
      setMessage('Error')
    }
    setSaving(false)
    setTimeout(() => setMessage(null), 5000)
  }

  return (
    <div className="px-3 py-3">
      <h2 className="text-[11px] font-semibold uppercase tracking-wider text-gray-500 mb-2">
        LoRa Preset
      </h2>
      <div className="space-y-1">
        {PRESETS.map((p) => (
          <button
            key={p.value}
            onClick={() => handleChange(p.value)}
            disabled={saving}
            className={`w-full text-left px-3 py-1.5 rounded-lg text-xs transition-colors ${
              current === p.value
                ? 'bg-blue-600/20 border border-blue-500/40 text-blue-300'
                : 'hover:bg-white/5 border border-transparent text-gray-400'
            } disabled:opacity-40`}
          >
            <span className="font-medium">{p.label}</span>
            <span className="ml-2 text-gray-600">{p.desc}</span>
          </button>
        ))}
      </div>
      {message && (
        <p className="mt-2 text-[11px] text-yellow-400">{message}</p>
      )}
      <p className="mt-2 text-[10px] text-gray-600">
        All nodes must use the same preset to communicate.
        Changing this reboots the device.
      </p>
    </div>
  )
}
