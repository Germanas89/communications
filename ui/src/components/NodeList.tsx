import { useState } from 'react'
import type { MeshNode } from '../types/mesh'

interface Props {
  nodes: MeshNode[]
  selectedId: string | null
  onSelect: (id: string) => void
  onScan: () => void
  scanning: boolean
}

function formatLastHeard(ts: number | null): string {
  if (!ts) return 'never'
  const delta = Math.floor(Date.now() / 1000 - ts)
  if (delta < 60) return 'just now'
  if (delta < 3600) return `${Math.floor(delta / 60)}m ago`
  if (delta < 86400) return `${Math.floor(delta / 3600)}h ago`
  return `${Math.floor(delta / 86400)}d ago`
}

function formatUptime(seconds: number | null): string {
  if (!seconds) return ''
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m`
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h`
  return `${Math.floor(seconds / 86400)}d`
}

export function NodeList({ nodes, selectedId, onSelect, onScan, scanning }: Props) {
  const [tracingId, setTracingId] = useState<string | null>(null)
  const [traceResult, setTraceResult] = useState<string | null>(null)
  const [rangeTestActive, setRangeTestActive] = useState(false)

  async function handleTraceroute(e: React.MouseEvent, nodeId: string) {
    e.stopPropagation()
    setTracingId(nodeId)
    setTraceResult(null)
    try {
      const res = await fetch('/api/traceroute', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ to: nodeId }),
      })
      const data = await res.json()
      if (data.ok) {
        setTraceResult('Sent — response shows in chat if node is reachable')
      } else {
        setTraceResult(data.error || 'Failed')
      }
    } catch {
      setTraceResult('Error sending traceroute')
    }
    setTimeout(() => setTracingId(null), 3000)
    setTimeout(() => setTraceResult(null), 6000)
  }

  async function handleRangeTest() {
    const newState = !rangeTestActive
    setRangeTestActive(newState)
    try {
      await fetch('/api/range-test', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ enabled: newState, sender: newState ? 30 : 0 }),
      })
    } catch {
      setRangeTestActive(!newState)
    }
  }

  return (
    <div>
      {/* Action buttons */}
      <div className="flex gap-1.5 mb-3">
        <button
          onClick={onScan}
          disabled={scanning}
          className="flex-1 px-2 py-1.5 text-xs font-medium bg-gray-800 hover:bg-gray-700
                     border border-gray-700 rounded-lg transition-colors disabled:opacity-40"
        >
          {scanning ? 'Scanning…' : 'Scan'}
        </button>
        <button
          onClick={handleRangeTest}
          className={`flex-1 px-2 py-1.5 text-xs font-medium border rounded-lg transition-colors ${
            rangeTestActive
              ? 'bg-orange-900/40 border-orange-600 text-orange-300'
              : 'bg-gray-800 hover:bg-gray-700 border-gray-700'
          }`}
        >
          {rangeTestActive ? 'Stop Range' : 'Range Test'}
        </button>
      </div>

      {/* Trace result banner */}
      {traceResult && (
        <div className="mb-2 px-2 py-1.5 text-[11px] bg-indigo-900/30 border border-indigo-700/50 rounded-lg text-indigo-300">
          {traceResult}
        </div>
      )}

      {!nodes.length && (
        <p className="text-gray-500 text-sm px-3 py-2">No nodes discovered</p>
      )}

      <ul className="space-y-1">
        {nodes.map((node) => (
          <li
            key={node.id}
            onClick={() => onSelect(node.id)}
            className={`px-3 py-2 rounded-lg transition-colors cursor-pointer select-none ${
              selectedId === node.id
                ? 'bg-blue-600/20 border border-blue-500/40'
                : 'hover:bg-white/5 border border-transparent'
            }`}
          >
            <div className="flex items-center gap-2">
              <span
                className={`h-2 w-2 rounded-full shrink-0 ${
                  node.online ? 'bg-green-500' : 'bg-gray-600'
                }`}
                title={node.online ? 'Online (heard < 15m)' : 'Offline'}
              />
              <span className="font-medium text-sm truncate flex-1">
                {node.longName || node.shortName || node.id}
              </span>
              {node.battery != null && (
                <span className={`text-xs shrink-0 ${
                  node.battery > 50 ? 'text-green-400' :
                  node.battery > 20 ? 'text-yellow-400' : 'text-red-400'
                }`}>
                  {node.battery > 100 ? 'USB' : `${node.battery}%`}
                </span>
              )}
            </div>

            <div className="text-[11px] text-gray-500 mt-1 flex flex-wrap gap-x-2">
              <span>{node.hwModel || '?'}</span>
              <span>{formatLastHeard(node.lastHeard)}</span>
              {node.snr != null && <span>SNR {node.snr.toFixed(1)}</span>}
              {node.hopsAway != null && <span>{node.hopsAway} hop{node.hopsAway !== 1 ? 's' : ''}</span>}
              {node.uptimeSeconds != null && node.uptimeSeconds > 0 && (
                <span>up {formatUptime(node.uptimeSeconds)}</span>
              )}
            </div>

            {(node.channelUtil != null || node.airUtilTx != null) && (
              <div className="text-[10px] text-gray-600 mt-0.5">
                {node.channelUtil != null && <span>ch {node.channelUtil.toFixed(1)}%</span>}
                {node.airUtilTx != null && <span className="ml-2">tx {node.airUtilTx.toFixed(2)}%</span>}
              </div>
            )}

            {/* Traceroute button */}
            <button
              onClick={(e) => handleTraceroute(e, node.id)}
              disabled={tracingId === node.id}
              className="mt-1.5 px-2 py-0.5 text-[10px] bg-indigo-900/30 hover:bg-indigo-800/40
                         border border-indigo-700/40 rounded text-indigo-300 transition-colors
                         disabled:opacity-40"
            >
              {tracingId === node.id ? 'Tracing…' : 'Traceroute'}
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}
