// Where each answer comes from, so answers can be synced and replayed without
// being counted twice (see backend/services/migrations/0009_attempt_events.py).
// device_id and the seq counter stay in this browser; session_id is new on each start.

const DEVICE_KEY = 'arcx-device-id'
const SEQ_KEY = 'arcx-seq'

// crypto.randomUUID only works over HTTPS or on localhost, and hub tablets use
// plain http://192.168..., so build a version 4 UUID from getRandomValues instead.
export function uuid4() {
  const b = crypto.getRandomValues(new Uint8Array(16))
  b[6] = (b[6] & 0x0f) | 0x40
  b[8] = (b[8] & 0x3f) | 0x80
  const hex = [...b].map((x) => x.toString(16).padStart(2, '0')).join('')
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`
}

const sessionId = uuid4()

function deviceId() {
  let id = localStorage.getItem(DEVICE_KEY)
  if (!id) {
    id = uuid4()
    localStorage.setItem(DEVICE_KEY, id)
  }
  return id
}

// The fields every answer carries. Each call uses the next seq number.
export function attemptSource() {
  const seq = Number(localStorage.getItem(SEQ_KEY) ?? 0) + 1
  localStorage.setItem(SEQ_KEY, String(seq))
  return { device_id: deviceId(), session_id: sessionId, seq }
}
