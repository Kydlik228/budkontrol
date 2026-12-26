import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

// У jsdom вікна не відкриваються по-справжньому, тестам досить самої ознаки open.
HTMLDialogElement.prototype.showModal = function () {
  this.open = true
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  sessionStorage.clear()
  localStorage.clear()
})
