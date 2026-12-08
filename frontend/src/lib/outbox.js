// Answers given while the hub can't be reached wait here, in this browser, and are
// sent in order when it's back. Each carries device_id and seq (lib/device.js), so
// the hub saves a resent answer only once (409 means "already saved").
//
// shortcut: localStorage, not IndexedDB: a queue of small answers fits easily and
// works the same in every browser and over plain http. Move to IndexedDB if a
// service worker ever needs to send answers in the background.

const KEY = 'arcx-outbox'
const RETRY_MS = 15_000

function read() {
  try {
    return JSON.parse(localStorage.getItem(KEY)) ?? []
  } catch {
    return []
  }
}

function write(items) {
  if (items.length) localStorage.setItem(KEY, JSON.stringify(items))
  else localStorage.removeItem(KEY)
}

export function enqueue(path, body) {
  write([...read(), { path, body }])
}

export function pending() {
  return read().length
}

let flushing = null

// Send waiting answers in order with send(path, body). Stops at the first one the
// hub can't take yet. Returns how many were delivered.
export function flush(send) {
  flushing ??= (async () => {
    let delivered = 0
    try {
      for (const item of read()) {
        try {
          await send(item.path, item.body)
        } catch (e) {
          // Can't reach the hub, or it's struggling: try again later, in order.
          if (e.status === 0 || e.status >= 500) break
          // 409: saved already. Other errors (problem gone): it can never be saved.
        }
        write(read().slice(1))
        delivered++
      }
    } finally {
      flushing = null
    }
    return delivered
  })()
  return flushing
}

// Keep trying: now, whenever the browser says it's online again, and every 15 s.
export function startOutbox(send) {
  const tryNow = () => pending() && flush(send)
  tryNow()
  window.addEventListener('online', tryNow)
  return setInterval(tryNow, RETRY_MS)
}
