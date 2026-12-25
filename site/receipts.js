'use strict';
// Receipt claim and accounting posting views. Server is authoritative for all actions.
let postingMode='pending',receiptSeq=0;
const receiptPreviewUrls=new Set();
function clearReceiptPreviews(){for(const url of receiptPreviewUrls)URL.revokeObjectURL(url);receiptPreviewUrls.clear()}
function receiptDuplicates(r){if(!isReceipt(r))return [];const hashes=new Set((r.receipts||[]).map(x=>x.photo.digest).filter(Boolean));return scoped().filter(x=>x.id!==r.id&&isReceipt(x)&&x.stage!=='returned'&&(x.receipts||[]).some(y=>hashes.has(y.photo.digest))).map(x=>x.id);}
function receiptDuplicateHint(r){const matches=receiptDuplicates(r);return matches.length&&role!=='foreman'?'<div class="notice duplicate-warning">Однакове фото є також у заявках '+matches.map(x=>'№'+x).join(', ')+'. Перевірте, чи чек не відшкодовано двічі.</div>':''}
function receiptShortcuts(){
 const labels={materials:'Матеріали',car:'Заправка авто',generator:'Генератор'};
 return Object.keys(RECEIPT_TYPES).map(type=>'<button class="shortcut receipt-shortcut receipt-'+type+'" data-act="newReceipt" data-receipt-type="'+type+'"><span class="shortcut-icon">₴</span><strong>'+labels[type]+'</strong><small>Відшкодування за чеками</small></button>').join('');
}
function fileUrl(r,file,inline=false){return '/api/file?id='+r.id+'&amp;key='+encodeURIComponent(file.key)+(inline?'&amp;inline=1':'')}
function photoLink(r,photo,label='Відкрити фото'){
 const preview=['image/jpeg','image/png','image/webp','image/avif','image/heic'].includes(photo.imageType);
 return '<a class="photo-view" href="'+fileUrl(r,photo,preview)+'" target="_blank" rel="noopener">'+(preview?'<img loading="lazy" data-private="'+fileUrl(r,photo,true)+'" alt="'+esc(label)+'">':'<span class="photo-placeholder">Фото</span>')+'<span>'+esc(label)+'</span></a>';
}
function receiptDetails(r,compact=false){
 return '<section class="receipt-detail">'+receiptDuplicateHint(r)+'<div class="receipt-detail-title"><h3>'+esc(receiptLabel(r))+' · '+(r.receipts||[]).length+' чеків</h3><b>'+money(r.amount)+'</b></div><div class="receipt-photo-grid'+(compact?' compact-photos':'')+'">'+(r.receipts||[]).map((x,i)=>'<article class="receipt-photo-card"><div class="receipt-photo-caption"><span>Чек №'+(i+1)+'</span><strong>'+money(x.amount)+'</strong></div>'+photoLink(r,x.photo,'Переглянути чек №'+(i+1))+'</article>').join('')+'</div></section>';
}
function receiptRow(index,existing,r){
 return '<div class="receipt-edit-row" data-receipt-row="'+index+'" data-existing="'+esc(existing?.photo?.key||'')+'"><div class="receipt-row-top"><b>Чек <span class="receipt-row-num"></span></b><button type="button" class="btn mini danger" data-remove-receipt="'+index+'">Видалити</button></div><label class="receipt-amount">Сума чека, грн<input type="number" step="0.01" min="0.01" inputmode="decimal" name="receiptAmount'+index+'" value="'+esc(existing?.amount??'')+'" placeholder="0,00" required></label>'+photoControls()+'<small class="error" role="status" data-photo-status></small><div class="receipt-file-state '+(existing?'has-file':'')+'" id="receiptFile'+index+'">'+(existing?photoLink(r,existing.photo,'Фото чека'):'Фото ще не додано')+'</div><button type="button" class="btn mini danger" data-clear-photo '+(existing?'':'hidden style="display:none"')+'>Видалити фото</button></div>';
}
function receiptForm(r=null,type='materials'){
 if(role!=='foreman'||r&&(r.kind!=='receipt'||!canForemanEdit(r)))return;
 if(!projectChoices(r).length){notify('ПТО або головний інженер має спочатку закріпити об’єкт за вашою командою.');return}
 if(r)type=r.receiptType||'legacy';
 if(type!=='legacy'&&!Object.hasOwn(RECEIPT_TYPES,type)){notify('Оберіть категорію відшкодування.');return}
 if(!r&&type==='legacy')return;
 receiptSeq=0;const originals=r?.receipts||[],clientId=crypto.randomUUID(),label=receiptLabel({receiptType:type});
 openModal(r?label+' · №'+esc(requestNo(r)):label,form('<div class="compact-op"><b>'+esc(people.foreman)+'</b> · '+esc(currentUser?.engineer||'')+'</div>'+selectField('Об’єкт','project',projectChoices(r),r?.project)+(r?.note?'<div class="foreman-return"><b>❗ Коментар ПТО</b><p>'+esc(r.note)+'</p></div>':'')+'<p class="receipt-instruction">Вкажіть суму кожного чека та додайте його фото.</p><div id="receiptRows">'+(originals.length?originals.map(x=>receiptRow(++receiptSeq,x,r)).join(''):receiptRow(++receiptSeq,null,r))+'</div><button type="button" class="btn" id="addReceipt">＋ Додати чек</button><div class="receipt-total"><span>Усього до відшкодування</span><strong id="receiptTotal">0,00 ₴</strong></div><details class="optional-details"><summary>Коментар (необов’язково)</summary>'+textField('Коментар','description',r?.description||'')+'</details><p class="muted receipt-limit">До 15 чеків, одне фото на чек; загалом до 30 МБ.</p>',r?(r.stage==='returned'?'Подати повторно':'Зберегти зміни'):'Подати чеки'),true);
 const box=$('#receiptRows'),f=$('#actionForm');
 const rows=()=>Array.from(box.querySelectorAll('[data-receipt-row]'));
 const refresh=()=>{let sum=0;rows().forEach((el,i)=>{el.querySelector('.receipt-row-num').textContent=i+1;el.querySelector('[data-remove-receipt]').disabled=rows().length===1;const a=Number(el.querySelector('input[type="number"]').value);if(Number.isFinite(a)&&a>0)sum+=Math.round(a*100)});$('#receiptTotal').textContent=money(sum/100);$('#addReceipt').disabled=rows().length>=15};
 $('#addReceipt').addEventListener('click',()=>{if(rows().length>=15)return;box.insertAdjacentHTML('beforeend',receiptRow(++receiptSeq,null,r));refresh()});
 box.addEventListener('click',e=>{const b=e.target.closest('[data-remove-receipt]');if(!b||rows().length<=1)return;const row=b.closest('[data-receipt-row]');const old=row.querySelector('.receipt-file-state').dataset.preview;if(old){URL.revokeObjectURL(old);receiptPreviewUrls.delete(old)}row.remove();refresh()});
 box.addEventListener('click',e=>{
  const clear=e.target.closest('[data-clear-photo]');if(!clear)return;
  const row=clear.closest('[data-receipt-row]'),state=row.querySelector('.receipt-file-state');
  if(state.dataset.preview){URL.revokeObjectURL(state.dataset.preview);receiptPreviewUrls.delete(state.dataset.preview);delete state.dataset.preview}
  row.dataset.existing='';row.photo=null;
  for(const input of row.querySelectorAll('input[type="file"]'))input.value='';
  state.classList.remove('has-file');state.textContent='Додайте нове фото або видаліть цей чек.';
  clear.hidden=true;clear.style.display='none';
 });
 box.addEventListener('input',refresh);
 attachForm(async fd=>{
  const receiptItems=[],uploads=new FormData();let count=0,totalBytes=0;
  for(const [i,row] of rows().entries()){
   const id=row.dataset.receiptRow,amount=round(Number(fd.get('receiptAmount'+id))),file=row.photo;
   if(!Number.isFinite(amount)||amount<=0)throw Error('Вкажіть суму чека №'+(i+1)+'.');
   const item={amount};
   if(file){if(file.size>8000000)throw Error('Фото чека №'+(i+1)+' перевищує 8 МБ.');totalBytes+=file.size;item.fileIndex=count++;uploads.append('files',file)}
   else if(row.dataset.existing)item.photoKey=row.dataset.existing;
   else throw Error('Додайте фото чека №'+(i+1)+'.');
   receiptItems.push(item);
  }
  if(totalBytes>30000000)throw Error('Сумарний розмір фото перевищує 30 МБ.');
  await perform('/api/operation',requestPayload(r?'editReceipt':'newReceipt',r,{clientId,project:fd.get('project'),receiptType:type==='legacy'?undefined:type,receiptItems,description:fd.get('description'),due:r?.due||today()}),uploads,'Чеки передано в ПТО.',true);
 });
 refresh();
}
function postingBadge(r){
 const a=postingEntries(r);if(!a.length)return '';
 const n=a.filter(x=>x.posting).length;
 return '<span class="posting-status '+(n===a.length?'posted':'waiting')+'">'+(n===a.length?'1С: проведено':n?'1С: '+n+'/'+a.length:'1С: очікує')+'</span>';
}
function postingCard(r,p,review=false){
 const isCheck=r.kind==='receipt',id=isCheck?'receipt':p.id,amt=isCheck?r.approved:p.amount,docCount=isCheck?(r.receipts||[]).length:(p.attachments||[]).length,docLabel=p.summaryOnly?'Зведена сума (без дати)':isCheck?'Чеки: '+docCount:'Документи: '+docCount;
 const status=review?'<span class="badge report">На перевірці</span>':p.posting?'<span class="posting-status posted">Проведено в 1С</span>':'<span class="posting-status waiting">Очікує 1С</span>';
 return '<article class="posting-card"><div class="posting-main"><div class="posting-line"><button class="link-button" data-open="'+r.id+'">№'+esc(requestNo(r))+'</button>'+status+'</div><h3>'+esc(r.project)+'</h3><p>'+esc(r.person)+' · '+esc(engineerOf(r))+' · '+(isCheck?esc(receiptLabel(r)):'Звіт за роботи')+'</p><p class="muted">'+dateFmt(isCheck?r.review:p.review||p.date)+' · '+docLabel+(p.posting?' · '+esc(p.posting.actor)+' '+timeFmt(p.posting.date):'')+'</p>'+(p.posting?.reference?'<p class="muted">Документ 1С: '+esc(p.posting.reference)+'</p>':'')+'</div><div class="posting-side"><strong>'+money(amt)+'</strong><div class="posting-actions"><button class="btn mini" data-act="postingDetail" data-id="'+r.id+'" data-report="'+esc(id)+'">'+(isCheck?'Переглянути чеки':'Деталі звіту')+'</button>'+(review&&hasRole('pto')?'<button class="btn primary mini" data-act="acceptReport" data-id="'+r.id+'" data-report="'+esc(id)+'">Погодити</button><button class="btn danger mini" data-act="rejectReport" data-id="'+r.id+'" data-report="'+esc(id)+'">Повернути</button>':!review&&hasRole('accountant')&&!p.posting?'<button class="btn primary mini" data-act="post1c" data-id="'+r.id+'" data-report="'+esc(id)+'">Проведено в 1С</button>':'')+'</div></div></article>';
}
function correctionPanel(arr){
 const cs=arr.flatMap(r=>(r.corrections||[]).map(c=>({r,c}))).sort((a,b)=>b.c.date.localeCompare(a.c.date));if(!cs.length)return '';
 return '<section class="panel"><div class="table-top"><h2>Коригування в 1С</h2><b>'+cs.filter(x=>!x.c.posting).length+' до проведення</b></div>'+cs.map(({r,c})=>'<div class="entry"><div class="row"><b>'+esc(c.kind)+' · №'+esc(requestNo(r))+'</b><span class="posting-status '+(c.posting?'posted':'waiting')+'">'+(c.posting?'Проведено':'Потрібно коригувати')+'</span></div><p>'+esc(c.detail)+'</p><p class="muted">'+esc(c.reason)+' · '+esc(c.actor)+' · '+dateFmt(c.date)+'</p>'+(hasRole('accountant')&&!c.posting?'<button class="btn primary mini" data-act="correct1c" data-id="'+r.id+'" data-report="'+esc(c.id)+'">Підтвердити коригування в 1С</button>':'')+'</div>').join('')+'</section>';
}
function postingPage(arr){
 const all=arr.flatMap(r=>postingEntries(r).map(p=>({r,p}))),pending=all.filter(x=>!x.p.posting),done=all.filter(x=>x.p.posting);
 const selected=postingMode==='done'?done:postingMode==='all'?all:pending;
 return heading('Звіти · 1С','Погоджені ПТО звіти та чеки. Бухгалтер проводить їх у 1С і підтверджує тут.')+correctionPanel(arr)+'<section class="panel posting-panel"><div class="posting-toolbar"><button class="btn '+(postingMode==='pending'?'primary':'')+'" data-posting-mode="pending" id="postPending">До проведення ('+pending.length+')</button><button class="btn '+(postingMode==='done'?'primary':'')+'" data-posting-mode="done" id="postDone">Проведено ('+done.length+')</button><button class="btn '+(postingMode==='all'?'primary':'')+'" data-posting-mode="all" id="postAll">Усі ('+all.length+')</button><strong id="postTotal">'+money(sum(selected.map(x=>x.r.kind==='receipt'?x.r.approved:x.p.amount)))+'</strong></div>'+filters()+'<div id="rows">'+postingGroups(selected)+'</div></section>';
}
function refreshPostingRows(arr){const all=arr.flatMap(r=>postingEntries(r).map(p=>({r,p}))),pending=all.filter(x=>!x.p.posting),done=all.filter(x=>x.p.posting),selected=postingMode==='done'?done:postingMode==='all'?all:pending;$('#postPending').textContent='До проведення ('+pending.length+')';$('#postDone').textContent='Проведено ('+done.length+')';$('#postAll').textContent='Усі ('+all.length+')';$('#postTotal').textContent=money(sum(selected.map(x=>isReceipt(x.r)?x.r.approved:x.p.amount)));$('#rows').innerHTML=postingGroups(selected)}
function postingGroups(items,review=false){
 if(!items.length)return '<div class="empty">'+(review?'Немає звітів на погодженні.':'Немає записів за вибраними умовами.')+'</div>';
 return [...ENGINEERS,'Не призначено'].map(e=>{const group=items.filter(x=>engineerOf(x.r)===e).sort((a,b)=>requestNumberSort(a.r,b.r));return group.length?'<section class="posting-group '+teamClass(e)+'"><div class="engineer-heading"><h3>'+esc(e)+'</h3><b>'+money(sum(group.map(x=>x.r.kind==='receipt'?x.r.approved:x.p.amount)))+'</b></div>'+group.map(({r,p})=>postingCard(r,p,review)).join('')+'</section>':''}).join('');
}
function ptoReportsPage(arr){const items=arr.flatMap(r=>r.reports.filter(p=>p.state==='pending').map(p=>({r,p})));return heading('Погодження звітів','Перегляньте суму та документи, погодьте або поверніть прорабу.')+'<section class="panel posting-panel">'+filters()+'<div id="rows">'+postingGroups(items,true)+'</div></section>'}
function postingDetail(r,id){
 const isCheck=r.kind==='receipt',p=isCheck?r:r.reports.find(x=>x.id===id);if(!p)return;
 const docs=isCheck?receiptDetails(r,true):'<section class="receipt-detail"><h3>Документи звіту</h3>'+((p.attachments||[]).length?p.attachments.map(x=>'<a class="btn" href="'+fileUrl(r,x)+'">'+esc(x.name)+'</a>').join(' '):'<p class="muted">Немає прикріплених документів.</p>')+(p.note?'<p>'+esc(p.note)+'</p>':'')+'</section>';
 openModal(isCheck?receiptLabel(r)+' · №'+esc(requestNo(r)):'Звіт за заявкою №'+esc(requestNo(r)),'<div class="compact-op"><b>'+esc(r.project)+'</b> · '+esc(r.person)+'<p class="compact-post-amount">'+money(isCheck?r.amount:p.amount)+'</p></div><div class="action-list posting-modal-actions">'+(hasRole('accountant')&&!p.posting&&(isCheck?r.stage==='approved':p.state==='accepted')?'<button class="btn primary" data-act="post1c" data-id="'+r.id+'" data-report="'+esc(id)+'">Проведено в 1С</button>':hasRole('pto')&&!isCheck&&p.state==='pending'?'<button class="btn primary" data-act="acceptReport" data-id="'+r.id+'" data-report="'+esc(id)+'">Погодити звіт</button><button class="btn danger" data-act="rejectReport" data-id="'+r.id+'" data-report="'+esc(id)+'">Повернути</button>':'')+(p.posting?'<span class="posting-status posted">Проведено в 1С · '+esc(p.posting.actor)+'</span>':'')+'</div>'+docs,true);
}
function confirmPosting(r,id){
 if(!hasRole('accountant'))return;
 const p=r.kind==='receipt'&&id==='receipt'?r:r.reports.find(x=>x.id===id);
 if(!p||p.posting||(r.kind==='receipt'?r.stage!=='approved':p.state!=='accepted'))return;
 openModal('Підтвердити проведення в 1С',form('<div class="compact-op"><b>№'+esc(requestNo(r))+' · '+esc(r.project)+'</b><p>'+esc(r.person)+' · '+money(r.kind==='receipt'?r.approved:p.amount)+'</p></div><p>Підтверджуйте лише після фактичного проведення в 1С.</p>'+field('Номер документа 1С *','reference','text','','required maxlength="120" pattern=".*\\S.*" placeholder="Якщо номера немає, введіть «нема»" title="Введіть номер документа 1С або «нема»"'),'Підтвердити проведення'));
 attachForm(f=>perform('/api/operation',requestPayload('post1c',r,{reportId:id,reference:f.get('reference').trim()}),null,'Проведення в 1С підтверджено.'));
}

// Copy gallery data while the picker still grants access. Never retain a device file handle.
function photoControls(multi=false){
 return '<div class="receipt-upload"><button type="button" class="btn photo-picker" data-camera>Зробити фото</button><input hidden style="display:none" type="file" data-native-camera accept="image/*" capture="environment"><label class="btn photo-picker">Вибрати з галереї<input type="file" data-gallery accept="image/*" '+(multi?'multiple':'')+'></label></div>'
}
function imageFromFrame(source,w,h){
 const canvas=document.createElement('canvas'),scale=Math.min(1,2400/Math.max(w,h));
 canvas.width=Math.round(w*scale);canvas.height=Math.round(h*scale);
 canvas.getContext('2d').drawImage(source,0,0,canvas.width,canvas.height);
 return new Promise((resolve,reject)=>canvas.toBlob(blob=>blob?resolve(new File([blob],'photo-'+Date.now()+'.jpg',{type:'image/jpeg'})):reject(Error('Не вдалося створити фото.')),'image/jpeg',.9));
}
async function copyPhoto(file){
 if(file.size>40000000)throw Error('Фото завелике. Виберіть менший знімок.');
 let copy;
 try{
  const bytes=await file.arrayBuffer();
  if(!bytes.byteLength)throw Error();
  copy=new File([bytes],file.name,{type:file.type});
 }catch{
  try{const bitmap=await createImageBitmap(file);try{return await imageFromFrame(bitmap,bitmap.width,bitmap.height)}finally{bitmap.close()}}
  catch{throw Error('Telegram не надав доступ до фото. Збережіть його на телефоні й виберіть знову або зробіть фото камерою.')}
 }
 if(copy.size<=8000000&&/^image\/(jpeg|webp|png|avif)$/.test(copy.type))return copy;
 try{
  const bitmap=await createImageBitmap(copy);
  try{return await imageFromFrame(bitmap,bitmap.width,bitmap.height)}finally{bitmap.close()}
 }catch{
  if(copy.size<=8000000&&/heic|heif/i.test(copy.type))return copy;
  throw Error('Не вдалося обробити фото. Виберіть JPG або PNG.')
 }
}
function drawUploads(box){
 const state=box.querySelector('[data-previews]');
 state.replaceChildren();
 for(const file of box.photos||[]){
  const tile=document.createElement('div'),image=document.createElement('img'),remove=document.createElement('button');
  image.src=URL.createObjectURL(file);receiptPreviewUrls.add(image.src);
  image.alt=file.name;image.style.cssText='max-width:100%;height:130px;object-fit:contain';
  remove.type='button';remove.className='btn mini danger';remove.textContent='Видалити фото';
  remove.onclick=()=>{box.photos=box.photos.filter(x=>x!==file);tile.remove();URL.revokeObjectURL(image.src);receiptPreviewUrls.delete(image.src)};
  tile.append(image,remove);state.append(tile);
 }
}
async function acceptPhotos(box,files){
 if(!files.length||box.reading)return;
 box.reading=true;
 const status=box.querySelector('[data-photo-status]');
 status.textContent='Обробка фото…';
 try{
  const receipt=box.hasAttribute('data-receipt-row'),copies=[];
  if(!receipt&&(box.photos||[]).length+files.length>5)throw Error('Дозволено до 5 фото.');
  for(const file of files)copies.push(await copyPhoto(file));
  if(!box.isConnected)return;
  if(receipt){
   const state=box.querySelector('.receipt-file-state'),clear=box.querySelector('[data-clear-photo]');
   const img=document.createElement('img'),url=URL.createObjectURL(copies[0]);
   if(state.dataset.preview){URL.revokeObjectURL(state.dataset.preview);receiptPreviewUrls.delete(state.dataset.preview)}
   receiptPreviewUrls.add(url);state.dataset.preview=url;
   img.alt='Фото чека';img.src=url;state.replaceChildren(img);state.classList.add('has-file');
   clear.hidden=false;clear.style.display='';box.photo=copies[0];box.dataset.existing='';
  }else{box.photos=[...(box.photos||[]),...copies];drawUploads(box)}
  status.textContent='';
 }catch(err){status.textContent=err.message}
 finally{box.reading=false}
}
async function startCamera(box){
 const native=box.querySelector('[data-native-camera]');
 if(!/Android/i.test(navigator.userAgent)){native.click();return}
 const status=box.querySelector('[data-photo-status]');
 const dlg=document.createElement('dialog');
 dlg.style.cssText='max-width:96vw;padding:12px;border:0;border-radius:14px';
 dlg.innerHTML='<video autoplay muted playsinline style="width:100%;max-height:68vh"></video><div class="receipt-upload"><button type="button" class="btn primary" disabled>Зняти</button><button type="button" class="btn">Скасувати</button></div>';
 document.body.append(dlg);
 const video=dlg.querySelector('video'),[snap,cancel]=dlg.querySelectorAll('button');
 let stream;
 const close=()=>{stream?.getTracks().forEach(t=>t.stop());video.srcObject=null;dlg.remove();window.removeEventListener('pagehide',close)};
 dlg.onclose=close;cancel.onclick=()=>dlg.close();window.addEventListener('pagehide',close);
 dlg.showModal();
 try{
  stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'environment'},width:{ideal:2400},height:{ideal:1800}},audio:false});
  if(!dlg.open||!dlg.isConnected){close();return}
  video.srcObject=stream;await video.play();
  snap.disabled=false;
  snap.onclick=async()=>{
   snap.disabled=true;
   try{const file=await imageFromFrame(video,video.videoWidth,video.videoHeight);if(dlg.open){dlg.close();await acceptPhotos(box,[file])}}
   catch(err){status.textContent=err.message;dlg.close()}
  }
 }catch{
  if(!dlg.open)return;
  dlg.close();
  status.textContent='Камера недоступна. Дозвольте Telegram доступ до камери або зробіть знімок на телефоні й виберіть його з галереї.';
 }
}
document.addEventListener('click',e=>{
 const button=e.target.closest?.('[data-camera]');
 if(button)startCamera(button.closest('[data-receipt-row],[data-photos]'));
});
document.addEventListener('change',e=>{
 const input=e.target;
 if(input.matches?.('[data-photos] input[name="files"]'))input.closest('[data-photos]').querySelector('[data-docnames]').textContent=Array.from(input.files).map(f=>f.name).join(', ');
 if(!input.matches?.('[data-native-camera],[data-gallery]'))return;
 const files=Array.from(input.files||[]);
 acceptPhotos(input.closest('[data-receipt-row],[data-photos]'),files).finally(()=>{input.value=''})
});
