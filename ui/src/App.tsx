import { useState } from 'react'
import { Chat } from './components/Chat'
import { LoRaSettings } from './components/LoRaSettings'
import { NodeList } from './components/NodeList'
import { NodeMap } from './components/NodeMap'
import { SendForm } from './components/SendForm'
import { StatusBadge } from './components/StatusBadge'
import { useMesh } from './hooks/useMesh'

export default function App() {
  const { connected, wsConnected, nodes, messages, status, sendMessage, refreshNodes } = useMesh()
  const [selectedNode, setSelectedNode] = useState<string | null>(null)
  const [scanning, setScanning] = useState(false)
  const [sidebarTab, setSidebarTab] = useState<'list' | 'map' | 'settings'>('list')

  const myNodeNum = status?.myInfo?.myNodeNum ?? null
  const canSend = connected && wsConnected

  const selectedNodeName = selectedNode
    ? nodes.find((n) => n.id === selectedNode)?.longName ||
      nodes.find((n) => n.id === selectedNode)?.shortName ||
      selectedNode
    : null

  async function handleScan() {
    setScanning(true)
    try {
      await fetch('/api/scan', { method: 'POST' })
      setTimeout(() => {
        refreshNodes()
        setScanning(false)
      }, 5000)
    } catch {
      setScanning(false)
    }
  }

  function handleSelectNode(id: string) {
    setSelectedNode(id === selectedNode ? null : id)
  }

  function handleClearSelection() {
    setSelectedNode(null)
  }

  return (
    <div className="h-screen flex flex-col">
      {/* Header */}
      <header className="flex items-center justify-between px-5 py-3 border-b border-gray-800 bg-gray-900/80 backdrop-blur">
        <h1 className="text-base font-semibold tracking-tight">Mesh Bridge</h1>
        <div className="flex items-center gap-4">
          {status?.metadata && (
            <span className="text-xs text-gray-500 hidden sm:inline">
              {status.metadata.hwModel} · fw {status.metadata.firmwareVersion}
            </span>
          )}
          <StatusBadge connected={connected} wsConnected={wsConnected} />
        </div>
      </header>

      {/* Body */}
      <div className="flex flex-1 overflow-hidden">
        {/* Sidebar */}
        <aside className="w-72 border-r border-gray-800 bg-gray-900/40 overflow-y-auto hidden md:flex md:flex-col">
          {/* Tab bar */}
          <div className="flex border-b border-gray-800 px-2 pt-2">
            {(['list', 'map', 'settings'] as const).map((tab) => (
              <button
                key={tab}
                onClick={() => setSidebarTab(tab)}
                className={`flex-1 px-2 py-1.5 text-xs font-medium rounded-t-lg transition-colors ${
                  sidebarTab === tab ? 'bg-gray-800 text-gray-100' : 'text-gray-500 hover:text-gray-300'
                }`}
              >
                {tab === 'list' ? 'Nodes' : tab === 'map' ? 'Radar' : 'Radio'}
              </button>
            ))}
          </div>

          <div className="flex-1 overflow-y-auto px-2 py-2">
            {sidebarTab === 'list' && (
              <>
                <h2 className="text-[11px] font-semibold uppercase tracking-wider text-gray-500 mb-2 px-1">
                  Nodes ({nodes.length})
                </h2>
                <NodeList
                  nodes={nodes}
                  selectedId={selectedNode}
                  onSelect={handleSelectNode}
                  onScan={handleScan}
                  scanning={scanning}
                />
              </>
            )}
            {sidebarTab === 'map' && (
              <NodeMap
                nodes={nodes}
                selectedId={selectedNode}
                onSelect={handleSelectNode}
              />
            )}
            {sidebarTab === 'settings' && <LoRaSettings />}
          </div>
        </aside>

        {/* Chat + Send area */}
        <main className="flex-1 flex flex-col min-w-0">
          <Chat
            messages={messages}
            myNodeNum={myNodeNum}
            selectedNodeId={selectedNode}
            selectedNodeName={selectedNodeName}
            onClearSelection={handleClearSelection}
          />
          <SendForm
            onSend={(text) => {
              sendMessage(text, selectedNode ?? undefined)
            }}
            disabled={!canSend}
            target={selectedNodeName}
            onClearTarget={handleClearSelection}
          />
        </main>
      </div>
    </div>
  )
}
