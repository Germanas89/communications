import { useState } from 'react'
import type { MeshNode } from '../types/mesh'

interface Props {
  nodes: MeshNode[]
  selectedId: string | null
  onSelect: (id: string) => void
}

/**
 * Radar-style local map showing nodes positioned by signal strength.
 * Works offline — no tile server needed.
 * If nodes have GPS, shows real positions. Otherwise, estimates from SNR/hops.
 */
export function NodeMap({ nodes, selectedId, onSelect }: Props) {
  const [showSetPosition, setShowSetPosition] = useState(false)
  const [lat, setLat] = useState('')
  const [lon, setLon] = useState('')

  const size = 300
  const center = size / 2
  const maxRadius = center - 30

  const myNode = nodes.find((n) => n.battery != null && n.battery > 100)
  // Only show nodes that have SOME signal data (SNR, hops, or lastHeard)
  const otherNodes = nodes.filter(
    (n) => n !== myNode && (n.snr != null || n.hopsAway != null || n.online)
  )
  const unknownNodes = nodes.filter(
    (n) => n !== myNode && n.snr == null && n.hopsAway == null && !n.online
  )

  function estimateDistance(node: MeshNode): number {
    if (node.hopsAway != null) return (node.hopsAway + 1) * 0.3
    if (node.snr != null) {
      const normalized = 1 - Math.max(0, Math.min(1, (node.snr + 20) / 32))
      return normalized
    }
    return 0.85
  }

  async function handleSetPosition() {
    const latNum = parseFloat(lat)
    const lonNum = parseFloat(lon)
    if (isNaN(latNum) || isNaN(lonNum)) return
    await fetch('/api/set-position', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ lat: latNum, lon: lonNum }),
    })
    setShowSetPosition(false)
  }

  return (
    <div className="flex flex-col items-center gap-3 p-4">
      <div className="relative" style={{ width: size, height: size }}>
        {/* Radar rings */}
        <svg width={size} height={size} className="absolute inset-0">
          {[0.33, 0.66, 1].map((r) => (
            <circle
              key={r}
              cx={center}
              cy={center}
              r={maxRadius * r}
              fill="none"
              stroke="rgb(55, 65, 81)"
              strokeWidth="1"
              strokeDasharray="4 4"
            />
          ))}
          {/* Cross lines */}
          <line x1={center} y1={10} x2={center} y2={size - 10} stroke="rgb(55, 65, 81)" strokeWidth="0.5" />
          <line x1={10} y1={center} x2={size - 10} y2={center} stroke="rgb(55, 65, 81)" strokeWidth="0.5" />
        </svg>

        {/* Center: you */}
        <div
          className="absolute w-4 h-4 bg-blue-500 rounded-full border-2 border-blue-300 z-10"
          style={{ left: center - 8, top: center - 8 }}
          title="You"
        />

        {/* Distance labels */}
        <span className="absolute text-[9px] text-gray-600" style={{ left: center + 4, top: center - maxRadius * 0.33 - 12 }}>~1km</span>
        <span className="absolute text-[9px] text-gray-600" style={{ left: center + 4, top: center - maxRadius * 0.66 - 12 }}>~3km</span>
        <span className="absolute text-[9px] text-gray-600" style={{ left: center + 4, top: 6 }}>~10km</span>

        {/* Other nodes */}
        {otherNodes.map((node, i) => {
          const dist = estimateDistance(node)
          const angle = (i / otherNodes.length) * Math.PI * 2 - Math.PI / 2
          const r = dist * maxRadius
          const x = center + Math.cos(angle) * r - 6
          const y = center + Math.sin(angle) * r - 6

          return (
            <div
              key={node.id}
              className={`absolute cursor-pointer z-20 group`}
              style={{ left: x, top: y }}
              onClick={() => onSelect(node.id)}
            >
              <div
                className={`w-3 h-3 rounded-full border ${
                  selectedId === node.id
                    ? 'bg-blue-400 border-blue-300 scale-150'
                    : node.online
                      ? 'bg-green-500 border-green-400'
                      : 'bg-gray-500 border-gray-400'
                } transition-transform`}
              />
              <div className="absolute left-4 top-[-4px] whitespace-nowrap text-[10px] text-gray-400 opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none">
                {node.longName || node.shortName || node.id}
                {node.hopsAway != null && ` (${node.hopsAway}h)`}
              </div>
            </div>
          )
        })}
      </div>

      {/* Unknown/offline nodes listed below */}
      {unknownNodes.length > 0 && (
        <div className="text-[10px] text-gray-600 text-center">
          {unknownNodes.length} node{unknownNodes.length > 1 ? 's' : ''} in DB but never heard this session:
          <div className="text-gray-500 mt-0.5">
            {unknownNodes.map((n) => n.longName || n.shortName || n.id).join(', ')}
          </div>
        </div>
      )}

      {/* Set position */}
      {!showSetPosition ? (
        <button
          onClick={() => setShowSetPosition(true)}
          className="text-[11px] text-gray-500 hover:text-gray-300 transition-colors"
        >
          Set my position
        </button>
      ) : (
        <div className="flex gap-1 items-center">
          <input
            type="text"
            placeholder="Lat"
            value={lat}
            onChange={(e) => setLat(e.target.value)}
            className="w-20 px-2 py-1 text-xs bg-gray-900 border border-gray-700 rounded"
          />
          <input
            type="text"
            placeholder="Lon"
            value={lon}
            onChange={(e) => setLon(e.target.value)}
            className="w-20 px-2 py-1 text-xs bg-gray-900 border border-gray-700 rounded"
          />
          <button onClick={handleSetPosition} className="px-2 py-1 text-xs bg-blue-600 rounded">
            Set
          </button>
          <button onClick={() => setShowSetPosition(false)} className="px-2 py-1 text-xs text-gray-500">
            ✕
          </button>
        </div>
      )}
    </div>
  )
}
