interface Point {
  x: number
  y: number
}

const MAX_ZOOM = 6
const TAP_DISTANCE = 6

const clamp = (value: number, limit: number) => Math.max(-limit, Math.min(limit, value))

// Масштаб двома пальцями, перетягування і подвійний розмір за дотиком. Повертає функцію очищення.
export function enablePhotoZoom(pane: HTMLElement, img: HTMLImageElement) {
  const points = new Map<number, Point>()
  let zoom = 1
  let x = 0
  let y = 0
  let tap: Point | null = null

  function draw() {
    const { clientWidth: width, clientHeight: height } = pane
    const fit = Math.min(width / img.naturalWidth, height / img.naturalHeight)
    x = clamp(x, Math.max(0, (img.naturalWidth * fit * zoom - width) / 2))
    y = clamp(y, Math.max(0, (img.naturalHeight * fit * zoom - height) / 2))
    img.style.transform = `translate(${x}px,${y}px) scale(${zoom})`
    img.style.cursor = zoom > 1 ? 'zoom-out' : 'zoom-in'
  }

  function fromCenter(point: Point): Point {
    const rect = pane.getBoundingClientRect()
    return { x: point.x - rect.left - rect.width / 2, y: point.y - rect.top - rect.height / 2 }
  }

  function gesture() {
    const [a, b] = [...points.values()]
    const center = fromCenter({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 })
    return { ...center, distance: Math.max(1, Math.hypot(a.x - b.x, a.y - b.y)) }
  }

  function scaleAt(from: Point, to: Point, value: number) {
    const next = Math.max(1, Math.min(MAX_ZOOM, value))
    x = to.x + ((x - from.x) * next) / zoom
    y = to.y + ((y - from.y) * next) / zoom
    zoom = next
    draw()
  }

  function down(event: PointerEvent) {
    if (event.button !== 0 || points.size >= 2) return
    pane.setPointerCapture(event.pointerId)
    const point = { x: event.clientX, y: event.clientY }
    points.set(event.pointerId, point)
    tap = points.size === 1 ? point : null
  }

  function move(event: PointerEvent) {
    const old = points.get(event.pointerId)
    if (!old) return
    const before = points.size === 2 ? gesture() : null
    const point = { x: event.clientX, y: event.clientY }
    points.set(event.pointerId, point)
    if (tap && Math.hypot(point.x - tap.x, point.y - tap.y) > TAP_DISTANCE) tap = null
    if (before) {
      const after = gesture()
      scaleAt(before, after, (zoom * after.distance) / before.distance)
    } else if (zoom > 1) {
      x += point.x - old.x
      y += point.y - old.y
      draw()
    }
  }

  function up(event: PointerEvent) {
    if (!points.delete(event.pointerId)) return
    if (tap && event.type === 'pointerup') {
      const center = fromCenter(tap)
      scaleAt(center, center, zoom > 1 ? 1 : 2)
    }
    tap = null
  }

  const stop = new AbortController()
  const { signal } = stop
  pane.addEventListener('pointerdown', down, { signal })
  pane.addEventListener('pointermove', move, { signal })
  for (const name of ['pointerup', 'pointercancel', 'lostpointercapture'] as const) pane.addEventListener(name, up, { signal })
  const observer = new ResizeObserver(draw)
  observer.observe(pane)

  return () => {
    stop.abort()
    observer.disconnect()
  }
}
