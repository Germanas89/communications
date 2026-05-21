import { useEffect, useRef, useState } from 'react'
import type { MeshMessage } from '../types/mesh'

interface Props {
  messages: MeshMessage[]
  myNodeNum: number | null
  selectedNodeId: string | null
  selectedNodeName: string | null
  onClearSelection: () => void
}

type Filter = 'all' | 'text' | 'telemetry'

export function Chat({ messages, myNodeNum, selectedNodeId, selectedNodeName, onClearSelection }: Props) {
  const bottomRef = useRef<HTMLDivElement>(null)
  const [filter, setFilter] = useState<Filter>('all')

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages.length, selectedNodeId])

  const myId = myNodeNum ? `!${myNodeNum.toString(16)}` : null

  // Filter by selected node conversation
  const conversationFiltered = selectedNodeId
    ? messages.filter(
        (msg) => msg.from === selectedNodeId || msg.to === selectedNodeId
      )
    : messages

  // Then apply type filter
  const filtered = conversationFiltered.filter((msg) => {
    if (filter === 'text') return !!msg.text
    if (filter === 'telemetry') return !msg.text
    return true
  })

  return (
    <div className="flex-1 flex flex-col overflow-hidden">
      {/* Chat header bar */}
      <div className="flex items-center gap-2 px-4 py-2 border-b border-gray-800/50">
        {/* Conversation indicator */}
        {selectedNodeId ? (
          <div className="flex items-center gap-2 flex-1">
            <span className="text-sm font-medium text-gray-200">
              {selectedNodeName || selectedNodeId}
            </span>
            <span className="text-[11px] text-gray-500">Direct conversation</span>
            <button
              onClick={onClearSelection}
              className="ml-2 px-2 py-0.5 text-[10px] text-gray-400 hover:text-gray-200
                         bg-gray-800 rounded transition-colors"
            >
              ← All messages
            </button>
          </div>
        ) : (
          <span className="text-sm font-medium text-gray-400 flex-1">All traffic</span>
        )}

        {/* Filter tabs */}
        <div className="flex items-center gap-1">
          {(['all', 'text', 'telemetry'] as Filter[]).map((f) => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={`px-2.5 py-1 text-[11px] rounded-md transition-colors ${
                filter === f
                  ? 'bg-gray-700 text-gray-100'
                  : 'text-gray-500 hover:text-gray-300'
              }`}
            >
              {f === 'all' ? 'All' : f === 'text' ? 'Msgs' : 'Telem'}
            </button>
          ))}
        </div>

        <span className="text-[10px] text-gray-600 ml-2">
          {filtered.length}
        </span>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-4 py-3 space-y-2">
        {filtered.length === 0 && (
          <p className="text-gray-600 text-sm text-center mt-8">
            {selectedNodeId
              ? `No messages with ${selectedNodeName || selectedNodeId} yet.`
              : filter === 'text'
                ? 'No text messages yet. Send something or wait for incoming.'
                : 'No packets received yet.'}
          </p>
        )}
        {filtered.map((msg, i) => {
          const isMine = myId != null && msg.from === myId
          const isText = !!msg.text

          if (!isText) {
            return (
              <div key={i} className="flex items-center gap-2 py-1">
                <span className="h-1.5 w-1.5 rounded-full bg-gray-700 shrink-0" />
                <span className="text-[11px] text-gray-600">
                  <span className="text-gray-500">{msg.fromName || msg.from}</span>
                  {' · '}
                  <span className="font-mono">{msg.portnum}</span>
                  {msg.snr != null && <span className="ml-2">SNR {msg.snr}</span>}
                  {' · '}
                  {new Date(msg.ts * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
                </span>
              </div>
            )
          }

          return (
            <div
              key={i}
              className={`flex ${isMine ? 'justify-end' : 'justify-start'}`}
            >
              <div
                className={`max-w-[70%] px-3 py-2 rounded-xl text-sm ${
                  msg.isAlert
                    ? 'bg-red-900/40 border border-red-500/60'
                    : isMine
                      ? 'bg-blue-600/30 border border-blue-500/40'
                      : 'bg-gray-800 border border-gray-700'
                }`}
              >
                <div className="text-[11px] text-gray-500 mb-0.5 flex items-center gap-1.5">
                  <span>{msg.fromName || msg.from}</span>
                  <span>·</span>
                  <span>
                    {new Date(msg.ts * 1000).toLocaleTimeString([], {
                      hour: '2-digit',
                      minute: '2-digit',
                    })}
                  </span>
                  {msg.to && msg.to !== 'broadcast' && !selectedNodeId && (
                    <span className="px-1.5 py-0 rounded bg-gray-700 text-[9px]">
                      → {msg.to}
                    </span>
                  )}
                  {msg.channelName && msg.channelName !== 'Primary' && (
                    <span className="px-1.5 py-0 rounded bg-gray-700 text-[9px]">
                      {msg.channelName}
                    </span>
                  )}
                  {msg.isAlert && (
                    <span className="px-1.5 py-0 rounded bg-red-800 text-red-200 text-[9px] font-bold">
                      ALERT
                    </span>
                  )}
                </div>
                <div className="break-words">{msg.text}</div>
              </div>
            </div>
          )
        })}
        <div ref={bottomRef} />
      </div>
    </div>
  )
}
