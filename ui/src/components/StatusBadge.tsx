interface Props {
  connected: boolean
  wsConnected: boolean
}

export function StatusBadge({ connected, wsConnected }: Props) {
  const label = !wsConnected
    ? 'No WS'
    : connected
      ? 'Connected'
      : 'Device offline'

  const color = !wsConnected
    ? 'bg-yellow-500'
    : connected
      ? 'bg-green-500'
      : 'bg-red-500'

  const textColor = !wsConnected
    ? 'text-yellow-400'
    : connected
      ? 'text-green-400'
      : 'text-red-400'

  return (
    <div className="flex items-center gap-2 text-sm">
      <span className={`h-2 w-2 rounded-full ${color}`} />
      <span className={textColor}>{label}</span>
    </div>
  )
}
