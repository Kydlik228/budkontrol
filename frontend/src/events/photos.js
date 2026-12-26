import { documentBlob } from '../api/client.js';
import { acceptPhotos, startCamera } from '../components/camera.js';
import { enablePhotoZoom } from '../components/photos.js';
import { receiptPreviewUrls } from '../dialogs/receipts.js';
import { fileDownload } from '../lib/exports.js';

// Камера, вибір файлів і перегляд фото.
document.addEventListener('click', e => {
  const button = e.target.closest?.('[data-camera]');
  if (button) startCamera(button.closest('[data-receipt-row],[data-photos]'));
});

document.addEventListener('change', e => {
  const input = e.target;
  if (input.matches?.('[data-photos] input[name="files"]')) input.closest('[data-photos]').querySelector('[data-docnames]').textContent = Array.from(input.files).map(f => f.name).join(', ');
  if (!input.matches?.('[data-native-camera],[data-gallery]')) return;
  const files = Array.from(input.files || []);
  acceptPhotos(input.closest('[data-receipt-row],[data-photos]'), files).finally(() => {
    input.value = '';
  });
});

document.addEventListener('click', async e => {
  const link = e.target.closest('a[href^="/api/file?"]');
  const local = e.target.closest('[data-previews] img,.receipt-file-state img');
  if (!link && !local) return;
  e.preventDefault();
  const viewer = document.createElement('dialog');
  viewer.className = 'photo-screen';
  viewer.setAttribute('aria-label', 'Перегляд фото');
  viewer.innerHTML = '<div class="photo-canvas"><p role="status">Завантаження…</p></div><button type="button" autofocus><span aria-hidden="true">×</span> Закрити</button>';
  const pane = viewer.querySelector('.photo-canvas');
  let objectUrl;
  viewer.querySelector('button').onclick = () => viewer.close();
  viewer.onclose = () => {
    if (objectUrl) URL.revokeObjectURL(objectUrl);
    viewer.remove();
  };
  document.body.append(viewer);
  viewer.showModal();
  try {
    const blob = link ? await documentBlob(link.href) : null;
    if (!viewer.open) return;
    if (blob && !blob.type.startsWith('image/')) {
      viewer.close();
      fileDownload(blob, link.textContent.trim() || 'Документ');
      return;
    }
    const img = document.createElement('img');
    img.alt = 'Фото';
    img.onerror = () => {
      pane.textContent = 'Не вдалося відкрити фото.';
    };
    img.onload = () => {
      if (viewer.open) {
        pane.replaceChildren(img);
        enablePhotoZoom(pane, img);
      }
    };
    img.src = blob ? objectUrl = URL.createObjectURL(blob) : local.src;
  } catch (err) {
    if (viewer.open) pane.textContent = err.message;
  }
});

if (typeof MutationObserver !== 'undefined') new MutationObserver(() => {
  for (const img of document.querySelectorAll('img[data-private]')) {
    const path = img.dataset.private;
    delete img.dataset.private;
    documentBlob(path).then(blob => {
      if (!img.isConnected) return;
      img.src = URL.createObjectURL(blob);
      receiptPreviewUrls.add(img.src);
    }).catch(() => {
      img.alt = 'Фото недоступне';
    });
  }
}).observe(document.body, {
  childList: true,
  subtree: true
});
