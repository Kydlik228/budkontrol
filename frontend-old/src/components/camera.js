import { receiptPreviewUrls } from '../dialogs/receipts.js';

// Copy gallery data while the picker still grants access. Never retain a device file handle.
function photoControls(multi = false) {
  return '<div class="receipt-upload"><button type="button" class="btn photo-picker" data-camera>Зробити фото</button><input hidden style="display:none" type="file" data-native-camera accept="image/*" capture="environment"><label class="btn photo-picker">Вибрати з галереї<input type="file" data-gallery accept="image/*" ' + (multi ? 'multiple' : '') +
    '></label></div>';
}

function imageFromFrame(source, w, h) {
  const canvas = document.createElement('canvas'),
    scale = Math.min(1, 2400 / Math.max(w, h));
  canvas.width = Math.round(w * scale);
  canvas.height = Math.round(h * scale);
  canvas.getContext('2d').drawImage(source, 0, 0, canvas.width, canvas.height);
  return new Promise((resolve, reject) => canvas.toBlob(blob => blob ? resolve(new File([blob], 'photo-' + Date.now() + '.jpg', {
    type: 'image/jpeg'
  })) : reject(Error('Не вдалося створити фото.')), 'image/jpeg', .9));
}

async function copyPhoto(file) {
  if (file.size > 40000000) throw Error('Фото завелике. Виберіть менший знімок.');
  let copy;
  try {
    const bytes = await file.arrayBuffer();
    if (!bytes.byteLength) throw Error();
    copy = new File([bytes], file.name, {
      type: file.type
    });
  } catch {
    try {
      const bitmap = await createImageBitmap(file);
      try {
        return await imageFromFrame(bitmap, bitmap.width, bitmap.height);
      } finally {
        bitmap.close();
      }
    } catch {
      throw Error('Telegram не надав доступ до фото. Збережіть його на телефоні й виберіть знову або зробіть фото камерою.');
    }
  }
  if (copy.size <= 8000000 && /^image\/(jpeg|webp|png|avif)$/.test(copy.type)) return copy;
  try {
    const bitmap = await createImageBitmap(copy);
    try {
      return await imageFromFrame(bitmap, bitmap.width, bitmap.height);
    } finally {
      bitmap.close();
    }
  } catch {
    if (copy.size <= 8000000 && /heic|heif/i.test(copy.type)) return copy;
    throw Error('Не вдалося обробити фото. Виберіть JPG або PNG.');
  }
}

function drawUploads(box) {
  const state = box.querySelector('[data-previews]');
  state.replaceChildren();
  for (const file of box.photos || []) {
    const tile = document.createElement('div'),
      image = document.createElement('img'),
      remove = document.createElement('button');
    image.src = URL.createObjectURL(file);
    receiptPreviewUrls.add(image.src);
    image.alt = file.name;
    image.style.cssText = 'max-width:100%;height:130px;object-fit:contain';
    remove.type = 'button';
    remove.className = 'btn mini danger';
    remove.textContent = 'Видалити фото';
    remove.onclick = () => {
      box.photos = box.photos.filter(x => x !== file);
      tile.remove();
      URL.revokeObjectURL(image.src);
      receiptPreviewUrls.delete(image.src);
    };
    tile.append(image, remove);
    state.append(tile);
  }
}

async function acceptPhotos(box, files) {
  if (!files.length || box.reading) return;
  box.reading = true;
  const status = box.querySelector('[data-photo-status]');
  status.textContent = 'Обробка фото…';
  try {
    const receipt = box.hasAttribute('data-receipt-row'),
      copies = [];
    if (!receipt && (box.photos || []).length + files.length > 5) throw Error('Дозволено до 5 фото.');
    for (const file of files) copies.push(await copyPhoto(file));
    if (!box.isConnected) return;
    if (receipt) {
      const state = box.querySelector('.receipt-file-state'),
        clear = box.querySelector('[data-clear-photo]');
      const img = document.createElement('img'),
        url = URL.createObjectURL(copies[0]);
      if (state.dataset.preview) {
        URL.revokeObjectURL(state.dataset.preview);
        receiptPreviewUrls.delete(state.dataset.preview);
      }
      receiptPreviewUrls.add(url);
      state.dataset.preview = url;
      img.alt = 'Фото чека';
      img.src = url;
      state.replaceChildren(img);
      state.classList.add('has-file');
      clear.hidden = false;
      clear.style.display = '';
      box.photo = copies[0];
      box.dataset.existing = '';
    } else {
      box.photos = [...(box.photos || []), ...copies];
      drawUploads(box);
    }
    status.textContent = '';
  } catch (err) {
    status.textContent = err.message;
  } finally {
    box.reading = false;
  }
}

async function startCamera(box) {
  const native = box.querySelector('[data-native-camera]');
  if (!/Android/i.test(navigator.userAgent)) {
    native.click();
    return;
  }
  const status = box.querySelector('[data-photo-status]');
  const dlg = document.createElement('dialog');
  dlg.style.cssText = 'max-width:96vw;padding:12px;border:0;border-radius:14px';
  dlg.innerHTML = '<video autoplay muted playsinline style="width:100%;max-height:68vh"></video><div class="receipt-upload"><button type="button" class="btn primary" disabled>Зняти</button><button type="button" class="btn">Скасувати</button></div>';
  document.body.append(dlg);
  const video = dlg.querySelector('video'),
    [snap, cancel] = dlg.querySelectorAll('button');
  let stream;
  const close = () => {
    stream?.getTracks().forEach(t => t.stop());
    video.srcObject = null;
    dlg.remove();
    window.removeEventListener('pagehide', close);
  };
  dlg.onclose = close;
  cancel.onclick = () => dlg.close();
  window.addEventListener('pagehide', close);
  dlg.showModal();
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: {
        facingMode: {
          ideal: 'environment'
        },
        width: {
          ideal: 2400
        },
        height: {
          ideal: 1800
        }
      },
      audio: false
    });
    if (!dlg.open || !dlg.isConnected) {
      close();
      return;
    }
    video.srcObject = stream;
    await video.play();
    snap.disabled = false;
    snap.onclick = async () => {
      snap.disabled = true;
      try {
        const file = await imageFromFrame(video, video.videoWidth, video.videoHeight);
        if (dlg.open) {
          dlg.close();
          await acceptPhotos(box, [file]);
        }
      } catch (err) {
        status.textContent = err.message;
        dlg.close();
      }
    };
  } catch {
    if (!dlg.open) return;
    dlg.close();
    status.textContent = 'Камера недоступна. Дозвольте Telegram доступ до камери або зробіть знімок на телефоні й виберіть його з галереї.';
  }
}

export { acceptPhotos, photoControls, startCamera };
