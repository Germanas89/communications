import { useState, type FormEvent } from 'react'

interface Props {
  onSend: (text: string) => void
  disabled: boolean
  target: string | null
  onClearTarget: () => void
}

export function SendForm({ onSend, disabled, target, onClearTarget }: Props) {
  const [text, setText] = useState('')

  function handleSubmit(e: FormEvent) {
    e.preventDefault()
    const trimmed = text.trim()
    if (!trimmed) return
    onSend(trimmed)
    setText('')
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="px-4 py-3 border-t border-gray-800 bg-gray-900/50"
    >
      {target && (
        <div className="flex items-center gap-2 mb-2 text-xs">
          <span className="text-blue-400">DM → {target}</span>
          <button
            type="button"
            onClick={onClearTarget}
            className="text-gray-500 hover:text-gray-300 transition-colors"
          >
            ✕ broadcast instead
          </button>
        </div>
      )}
      <div className="flex gap-2">
        <input
          type="text"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={target ? `Message ${target}…` : 'Broadcast to all nodes…'}
          disabled={disabled}
          className="flex-1 bg-gray-950 border border-gray-700 rounded-lg px-4 py-2.5
                     text-sm text-gray-100 placeholder:text-gray-600
                     focus:outline-none focus:border-blue-500 transition-colors
                     disabled:opacity-40"
          autoComplete="off"
        />
        <button
          type="submit"
          disabled={disabled || !text.trim()}
          className="px-5 py-2.5 bg-blue-600 hover:bg-blue-500 text-white text-sm font-semibold
                     rounded-lg transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
        >
          Send
        </button>
      </div>
    </form>
  )
}
