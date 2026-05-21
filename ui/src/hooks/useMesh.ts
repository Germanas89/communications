import { useCallback, useEffect, useRef, useState } from 'react'
import type { DeviceStatus, MeshMessage, MeshNode, WsEvent } from '../types/mesh'

const WS_URL = `${location.protocol === 'https:' ? 'wss:' : 'ws:'}//${location.host}/ws`

export function useMesh() {
  const [connected, setConnected] = useState(false)
  const [nodes, setNodes] = useState<MeshNode[]>([])
  const [messages, setMessages] = useState<MeshMessage[]>([])
  const [status, setStatus] = useState<DeviceStatus | null>(null)
  const wsRef = useRef<WebSocket | null>(null)
  const [wsConnected, setWsConnected] = useState(false)

  useEffect(() => {
    fetch('/api/status')
      .then((r) => r.json())
      .then((d: DeviceStatus) => {
        setStatus(d)
        setConnected(d.connected)
      })
      .catch(() => {})

    fetch('/api/nodes')
      .then((r) => r.json())
      .then((d) => setNodes(d.nodes))
      .catch(() => {})

    fetch('/api/messages')
      .then((r) => r.json())
      .then((d) => setMessages(d.messages))
      .catch(() => {})
  }, [])

  useEffect(() => {
    const id = setInterval(() => {
      fetch('/api/nodes')
        .then((r) => r.json())
        .then((d) => setNodes(d.nodes))
        .catch(() => {})
    }, 30_000)
    return () => clearInterval(id)
  }, [])

  useEffect(() => {
    let ws: WebSocket
    let reconnectTimer: ReturnType<typeof setTimeout>

    function connect() {
      ws = new WebSocket(WS_URL)
      wsRef.current = ws

      ws.onopen = () => setWsConnected(true)

      ws.onmessage = (ev) => {
        const data: WsEvent = JSON.parse(ev.data)
        if (data.type === 'status') {
          setConnected(data.connected)
        } else if (data.type === 'message' || data.type === 'alert') {
          setMessages((prev) => [...prev.slice(-499), data as MeshMessage])
        }
      }

      ws.onclose = () => {
        setWsConnected(false)
        reconnectTimer = setTimeout(connect, 2000)
      }

      ws.onerror = () => ws.close()
    }

    connect()

    return () => {
      clearTimeout(reconnectTimer)
      ws?.close()
    }
  }, [])

  const sendMessage = useCallback((text: string, to?: string, channel?: number) => {
    const ws = wsRef.current
    if (!ws || ws.readyState !== WebSocket.OPEN) return
    ws.send(JSON.stringify({ action: 'send', text, to, channel: channel ?? 0 }))

    // Show own message immediately (device doesn't echo back to sender)
    const myId = status?.myInfo?.myNodeNum
    const outMsg: MeshMessage = {
      type: 'message',
      ts: Date.now() / 1000,
      from: myId ? `!${myId.toString(16)}` : 'me',
      fromName: 'You',
      to: to || 'broadcast',
      portnum: 'TEXT_MESSAGE_APP',
      text,
      raw: {},
    }
    setMessages((prev) => [...prev.slice(-499), outMsg])
  }, [status])

  const refreshNodes = useCallback(() => {
    fetch('/api/nodes')
      .then((r) => r.json())
      .then((d) => setNodes(d.nodes))
      .catch(() => {})
  }, [])

  return { connected, wsConnected, nodes, messages, status, sendMessage, refreshNodes }
}
