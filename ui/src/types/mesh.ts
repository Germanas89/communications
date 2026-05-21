export interface MeshNode {
  id: string
  longName: string | null
  shortName: string | null
  hwModel: string | null
  battery: number | null
  voltage: number | null
  lastHeard: number | null
  online: boolean
  snr: number | null
  hopsAway: number | null
  latitude: number | null
  longitude: number | null
  altitude: number | null
  airUtilTx: number | null
  channelUtil: number | null
  uptimeSeconds: number | null
}

export interface MeshMessage {
  type: 'message' | 'alert'
  ts: number
  from: string
  fromName: string
  to: string
  channel?: number
  channelName?: string
  portnum: string
  text: string | null
  isAlert?: boolean
  snr?: number
  rssi?: number
  raw: Record<string, unknown>
}

export interface StatusEvent {
  type: 'status'
  connected: boolean
}

export type WsEvent = MeshMessage | StatusEvent

export interface DeviceStatus {
  connected: boolean
  port: string | null
  myInfo: {
    myNodeNum: number
    minAppVersion: number
    deviceId: string
    pioEnv: string
  } | null
  metadata: {
    firmwareVersion: string
    hwModel: string
    hasBluetooth: boolean
    hasPKC: boolean
    [key: string]: unknown
  } | null
}
