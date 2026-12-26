function enablePhotoZoom(pane, img) {
  const points = new Map();
  let zoom = 1,
    x = 0,
    y = 0,
    tap = null;
  img.draggable = false;
  function draw() {
    const w = pane.clientWidth,
      h = pane.clientHeight;
    const fit = Math.min(w / img.naturalWidth, h / img.naturalHeight);
    const bound = (v, limit) => Math.max(-limit, Math.min(limit, v));
    x = bound(x, Math.max(0, (img.naturalWidth * fit * zoom - w) / 2));
    y = bound(y, Math.max(0, (img.naturalHeight * fit * zoom - h) / 2));
    img.style.transform = 'translate(' + x + 'px,' + y + 'px) scale(' + zoom + ')';
    pane.classList.toggle('zoom', zoom > 1);
  }
  function gesture() {
    const [a, b] = points.values(),
      rect = pane.getBoundingClientRect();
    return {
      x: (a.x + b.x) / 2 - rect.left - rect.width / 2,
      y: (a.y + b.y) / 2 - rect.top - rect.height / 2,
      d: Math.max(1, Math.hypot(a.x - b.x, a.y - b.y))
    };
  }
  function scaleAt(from, to, next) {
    next = Math.max(1, Math.min(6, next));
    x = to.x + (x - from.x) * next / zoom;
    y = to.y + (y - from.y) * next / zoom;
    zoom = next;
    draw();
  }
  pane.onpointerdown = e => {
    if (e.button !== 0 || points.size >= 2) return;
    pane.setPointerCapture(e.pointerId);
    const p = {
      x: e.clientX,
      y: e.clientY
    };
    points.set(e.pointerId, p);
    tap = points.size === 1 ? p : null;
  };
  pane.onpointermove = e => {
    const old = points.get(e.pointerId);
    if (!old) return;
    const before = points.size === 2 ? gesture() : null;
    const p = {
      x: e.clientX,
      y: e.clientY
    };
    points.set(e.pointerId, p);
    if (tap && Math.hypot(p.x - tap.x, p.y - tap.y) > 6) tap = null;
    if (before) {
      const after = gesture();
      scaleAt(before, after, zoom * after.d / before.d);
    } else if (zoom > 1) {
      x += p.x - old.x;
      y += p.y - old.y;
      draw();
    }
  };
  pane.onpointerup = pane.onpointercancel = pane.onlostpointercapture = e => {
    if (!points.delete(e.pointerId)) return;
    if (tap && e.type === 'pointerup') {
      const rect = pane.getBoundingClientRect();
      const center = {
        x: tap.x - rect.left - rect.width / 2,
        y: tap.y - rect.top - rect.height / 2
      };
      scaleAt(center, center, zoom > 1 ? 1 : 2);
    }
    tap = null;
  };
  if (typeof ResizeObserver !== 'undefined') {
    const observer = new ResizeObserver(draw);
    observer.observe(pane);
    pane.closest('dialog').addEventListener('close', () => observer.disconnect(), {
      once: true
    });
  }
}

export { enablePhotoZoom };
