const ROLE={administrator:'Адміністратор',foreman:'Прораб',pto:'ПТО',accountant:'Бухгалтерія',manager:'Керуючий (ГІП)',engineerS:'Гол. інженер · Саша',engineerO:'Гол. інженер · Олег'};
const teams=['Саша','Олег'], money=n=>new Intl.NumberFormat('uk-UA',{maximumFractionDigits:2}).format(n)+' ₴', now=()=>new Date().toISOString();
const today=()=>new Date().toLocaleDateString('sv-SE',{timeZone:'Europe/Kyiv'});
class Fail extends Error{constructor(status,message){super(message);this.status=status}}
const fail=(s,m)=>{throw new Fail(s,m)};
const ok=(v,status=200)=>new Response(JSON.stringify(v),{status,headers:{'content-type':'application/json; charset=utf-8','cache-control':'no-store','x-content-type-options':'nosniff'}});
const str=(v,max=1000,required=false)=>{if(typeof v!=='string')v='';v=v.trim();if(v.length>max||required&&!v)fail(400,'Перевірте заповнення полів.');return v};
const normEmail=v=>str(v,254,true).toLowerCase();
const cents=v=>{if(typeof v!=='number'||!Number.isFinite(v)||v<0||v>1000000000||Math.abs(v*100-Math.round(v*100))>0.00001)fail(400,'Некоректна грошова сума.');return Math.round(v*100)};
const total=(a)=>a.reduce((s,x)=>s+cents(x.amount),0);
const amount=(r,max)=>{let n=cents(r);if(n<=0||n>max)fail(400,'Сума перевищує допустимий залишок або дорівнює нулю.');return n/100};
const date=v=>{if(typeof v!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(v)||!Number.isFinite(Date.parse(v))||new Date(v).toISOString().slice(0,10)!==v)fail(400,'Некоректна дата.');return v};
const all=async(q)=>(await q.all()).results;
const decode=row=>({...JSON.parse(row.record),id:row.id,version:row.version});
const canManage=u=>['administrator','manager','pto'].includes(u.role);
const canProjects=u=>canManage(u)||['engineerS','engineerO'].includes(u.role);
const engineer=u=>u.role==='engineerS'?'Саша':u.role==='engineerO'?'Олег':null;
const canRead=(u,row)=>u.role==='foreman'?row.creator_email===u.email:engineer(u)?row.engineer===engineer(u):true;
const actorName=u=>u.ownerMode?(u.role==='foreman'?'Керівник (від імені прораба '+u.name+')':'Керівник (режим '+ROLE[u.role]+')'):u.name;
const isReceipt=r=>r?.kind==='receipt';
const RECEIPT_TYPES=Object.freeze({materials:'Відшкодування матеріалів',car:'Відшкодування заправки авто',generator:'Відшкодування витрат на генератор'});
const receiptLabel=r=>Object.hasOwn(RECEIPT_TYPES,r?.receiptType)?RECEIPT_TYPES[r.receiptType]:'Відшкодування чеків';
const worksOf=r=>isReceipt(r)?[]:Array.isArray(r?.workItems)&&r.workItems.length?r.workItems:r?.title?[{title:r.title,unit:r.unit||'',quantity:r.quantity??null,price:null}]:[];
function checkWorks(items){
 if(!Array.isArray(items)||items.length<1||items.length>15)fail(400,'Додайте від 1 до 15 робіт.');
 let sum=0;const workItems=items.map(w=>{const title=str(w?.title,160,true),unit=str(w?.unit,30,true),quantity=w?.quantity,price=cents(w?.price);
 if(typeof quantity!=='number'||!Number.isFinite(quantity)||quantity<=0||quantity>100000000)fail(400,'Некоректна кількість.');
 const value=Math.round(quantity*price);if(!Number.isSafeInteger(value)||value<0||value>100000000000)fail(400,'Перевірте суму робіт.');sum+=value;
 return {title,unit,quantity,price:price/100};});
 if(sum<=0||sum>100000000000)fail(400,'Загальна сума має бути більшою за нуль і не перевищувати 1 млрд грн.');
 return {workItems,amount:sum/100,title:workItems[0].title+(workItems.length>1?' (+ ще '+(workItems.length-1)+')':''),unit:workItems.length===1?workItems[0].unit:'',quantity:workItems.length===1?workItems[0].quantity:null};
}
async function projectFor(env,u,value,previous=null){
 const name=str(value,160,true),project=env.projects.find(x=>x.name===name);
 if(!project||!(project.engineer===u.engineer||project.engineer==='Обидва'||previous?.project===project.name))fail(400,'Оберіть об’єкт, закріплений за вашим головним інженером.');
 return project.name;
}
async function applyFields(env,u,p,previous=null){const project=await projectFor(env,u,p.project,previous);return {...checkWorks(p.workItems),project,executor:str(p.executor,100,true),description:str(p.description,2000),due:date(p.due),category:'Роботи',engineer:u.engineer}}
async function applyReceiptFields(env,u,p,uploads,previous=null){
 const receiptType=previous?(previous.receiptType||null):p.receiptType;
 if((!previous||receiptType!==null)&&!Object.hasOwn(RECEIPT_TYPES,receiptType))fail(400,'Оберіть категорію відшкодування: матеріали, заправка авто або генератор.');
 if(previous&&p.receiptType!==undefined&&p.receiptType!==receiptType)fail(400,'Категорію поданої заявки не можна змінювати.');
 const label=receiptLabel({receiptType});
 const project=await projectFor(env,u,p.project,previous);
 const items=p.receiptItems;if(!Array.isArray(items)||items.length<1||items.length>15)fail(400,'Додайте від 1 до 15 чеків.');
 let sum=0;const used=new Set(),hashes=new Set(),receipts=items.map((item,i)=>{
  const val=amount(item?.amount,100000000000);sum+=cents(val);
  let photo;
  if(Number.isSafeInteger(item.fileIndex)&&item.fileIndex>=0&&item.fileIndex<uploads.length){photo=uploads[item.fileIndex];if(used.has(item.fileIndex))fail(400,'Кожен чек повинен мати окреме фото.');used.add(item.fileIndex);}
  else if(previous&&typeof item.photoKey==='string')photo=(previous.receipts||[]).find(x=>x.photo.key===item.photoKey)?.photo;
  if(!photo||!photo.imageType)fail(400,'Додайте фото чека №'+(i+1)+'.');
  if(hashes.has(photo.digest||photo.key))fail(400,'Одне фото не можна додати до двох чеків.');hashes.add(photo.digest||photo.key);
  return {amount:val,note:str(item.note,160),photo};
 });
 if(used.size!==uploads.length||sum>100000000000)fail(400,'Перевірте фото та підсумкову суму.');
 return {kind:'receipt',receiptType,category:label,title:label,project,engineer:u.engineer,executor:'',description:str(p.description,2000),due:date(p.due),amount:sum/100,receipts,workItems:[],unit:'',quantity:null,files:receipts.map(x=>x.photo.name),attachments:receipts.map(x=>x.photo)};
}
function reviewWorkFlags(r,p,note){
 const positions=p.workFlags===undefined?[]:p.workFlags;
 const items=worksOf(r);
 if(!Array.isArray(positions)||positions.length>15||positions.some(i=>!Number.isSafeInteger(i)||i<1||i>items.length)||new Set(positions).size!==positions.length)fail(400,'Позначте лише наявні рядки робіт.');
 if(positions.length&&!note)fail(400,'Додайте коментар ПТО до позначених робіт.');
 r.workFlags=positions.slice().sort((a,b)=>a-b);
 return r.workFlags.length?' · Зауваження до рядків: '+r.workFlags.map(i=>'№'+i+' '+items[i-1].title).join('; '):'';
}
function audit(r,u,action){if(r.history.length>1500)fail(409,'Ліміт операцій заявки. Зверніться до адміністратора.');r.history.push({date:now(),actor:actorName(u),role:ROLE[u.role],action})}
function readBalances(r){const paid=total(r.payments);if(r.legacy){const l=r.legacy,reported=cents(l.sourceReported)+Math.round((l.reportAdjustment||0)*100)+total(r.reports.filter(x=>x.state==='accepted'&&!x.historical)),pending=total(r.reports.filter(x=>x.state==='pending')),refund=total(r.refunds),due=Math.round((l.sourceDue+(l.approvalAdjustment||0))*100)+cents(l.sourcePaid)-paid,outstanding=Math.round(l.sourceOutstanding*100)+paid-cents(l.sourcePaid)-(reported-cents(l.sourceReported))-refund,exempt=Math.max(0,cents(l.sourcePaid)-cents(l.sourceReported)-Math.round(l.sourceOutstanding*100));return {due,reportAvailable:l.missingRequired?0:Math.max(0,Math.max(cents(r.approved),paid)-reported-pending-refund-exempt),refundAvailable:l.missingRequired?0:Math.max(0,outstanding-pending),outstanding};}if(r.kind==='receipt')return {due:cents(r.approved)-paid,reportAvailable:0,refundAvailable:0,outstanding:0};const reported=total(r.reports.filter(x=>x.state==='accepted')),pending=total(r.reports.filter(x=>x.state==='pending')),refund=total(r.refunds);return {due:cents(r.approved)-paid,reportAvailable:r.stage==='approved'?Math.max(0,cents(r.approved)-reported-pending-refund):0,refundAvailable:Math.max(0,paid-reported-pending-refund),outstanding:Math.max(0,paid-reported-refund)}}
const noOf=(r,id)=>r.legacy?.sourceNumber?r.legacy.sourceNumber+' · Excel':String(id);
const correction=(r,u,kind,reason,detail)=>{const c={id:crypto.randomUUID(),date:now(),actor:actorName(u),kind,reason,detail,posting:null};(r.corrections??=[]).push(c);audit(r,u,'Завдання бухгалтерії · '+kind+': '+detail+' · Причина: '+reason);return c};
function adjustLegacyReport(r,p,delta){if(r.legacy&&p.historical){const l=r.legacy;l.reportAdjustment=Math.round(((l.reportAdjustment||0)+delta)*100)/100;if(l.sourceReported+l.reportAdjustment<0)fail(400,'Сума перевищує зведений історичний звіт. Спочатку звірте дані.');}}
async function transferReport(env,u,row,r,p){
 if(!['administrator','pto'].includes(u.role))fail(403,'Лише ПТО переносить розписки.');
 const source=r.reports.find(x=>x.id===p.reportId&&['accepted','pending'].includes(x.state));
 if(!source||r.kind==='receipt')fail(400,'Оберіть активну розписку за роботи.');
 const reason=str(p.reason,2000,true);
 if(!Array.isArray(p.targets)||p.targets.length<1||p.targets.length>10)fail(400,'Виберіть від 1 до 10 заявок.');
 const ids=new Set(),alloc=p.targets.map(x=>{if(!Number.isSafeInteger(x.id)||!Number.isSafeInteger(x.version)||x.id===row.id||ids.has(x.id))fail(400,'Оберіть різні інші заявки.');ids.add(x.id);return {...x,amount:amount(x.amount,cents(source.amount))}});
 if(total(alloc)!==cents(source.amount))fail(400,'Сума всіх частин має точно дорівнювати сумі розписки.');
 const rows=[{row,record:r}],original={...source},label=noOf(r,row.id);
 for(const a of alloc){
  const dst=env.rows.find(x=>x.id===a.id);
  if(!dst||dst.version!==a.version)fail(409,'Одна із заявок змінилась. Оновіть та повторіть.');
  const t=JSON.parse(dst.record);
  if(t.kind==='receipt'||t.stage!=='approved'||t.legacy?.missingRequired)fail(400,'Переносити можна лише на погоджені заявки за роботи, включно із закритими.');
  if(dst.creator_email!==row.creator_email&&!p.crossForeman)fail(400,'Підтвердіть перенесення документів до заявки іншого прораба.');
  rows.push({row:dst,record:t,allocation:a});
 }
 const details='Розписка '+money(source.amount)+' із №'+label+' → '+rows.slice(1).map(({row,record,allocation})=>'№'+noOf(record,row.id)+' ('+record.project+'): '+money(allocation.amount)).join('; ');
 const c=correction(r,u,'Перенесення розписки',reason,details+(source.posting?' · Виправити попереднє проведення 1С.':' · У 1С провести за новими заявками; не дублювати проведення.'));
 c.original={reportId:source.id,amount:source.amount,date:source.date,posting:source.posting||null,sourceNo:label,targets:alloc.map(a=>({id:a.id,amount:a.amount}))};
 if(source.state==='accepted')adjustLegacyReport(r,source,-source.amount);
 source.state='moved';source.movedTo=alloc.map(a=>({id:a.id,amount:a.amount}));source.correctionId=c.id;source.movedAt=now();
 for(const {row:dst,record:t,allocation:a} of rows.slice(1)){
  const imported={...original,id:crypto.randomUUID(),amount:a.amount,historical:false,summaryOnly:false,state:original.state,transferredFrom:{id:row.id,number:label,reportId:original.id,correctionId:c.id},date:original.date,note:original.note||'',files:[...(original.files||[])],attachments:[...(original.attachments||[])]};
  delete imported.movedTo;delete imported.movedAt;delete imported.correctionId;
  t.reports.push(imported);audit(t,u,'Перенесено розписку з №'+label+' на '+money(a.amount)+' · '+reason+' · Коригування '+c.id);
 }
 env.changes=rows.map(({row,record})=>({id:row.id,creator:row.creator_email,record}));
 return {id:row.id};
}
async function editPtoRequest(env,u,r,p){
 if(!['administrator','pto'].includes(u.role))fail(403,'Редагування доступне тільки ПТО.');
 const reason=str(p.reason,2000,true), before={project:r.project,person:r.person,executor:r.executor,created:r.created,due:r.due,title:r.title,amount:r.amount,approved:r.approved,description:r.description,workItems:r.workItems,receipts:r.receipts,receiptType:r.receiptType,note:r.note};
 const project=str(p.project,160,true);if(project!==r.project&&!env.projects.some(x=>x.name===project))fail(400,'Оберіть існуючий об’єкт.');
 r.project=project;r.executor=str(p.executor,100);r.created=p.created&&p.created!==String(r.created||'').slice(0,10)?date(p.created):r.created;r.due=p.due?date(p.due):'';r.description=str(p.description,2000);r.note=str(p.note,2000);
 if(r.kind==='receipt'){
  if(!Array.isArray(p.receipts)||p.receipts.length!==r.receipts.length)fail(400,'Кількість фото не можна змінювати цією операцією.');
  r.receipts=r.receipts.map((x,i)=>({...x,amount:amount(p.receipts[i].amount,100000000000),note:str(p.receipts[i].note,160)}));
  r.amount=total(r.receipts)/100;if(!Object.hasOwn(RECEIPT_TYPES,p.receiptType))fail(400,'Оберіть категорію чеків.');
  r.receiptType=p.receiptType;r.title=r.category=receiptLabel(r);
 }else if(Array.isArray(p.workItems)&&p.workItems.length){Object.assign(r,checkWorks(p.workItems));r.workFlags=[];}
 else if(r.legacy){r.title=str(p.title,2000,true);r.amount=amount(p.amount,100000000000);}
 else fail(400,'Вкажіть роботи.');
 if(r.stage==='approved'){r.approved=r.kind==='receipt'?r.amount:amount(p.approved,cents(r.amount));if(r.legacy)r.legacy.approvalAdjustment=Math.round(((r.legacy.approvalAdjustment||0)+r.approved-before.approved)*100)/100;}
 if(r.legacy?.missingRequired&&r.project!=='Не вказано'&&r.person!=='Не вказано'&&r.amount>0)r.legacy.missingRequired=false;
 (r.revisions??=[]).push({date:now(),actor:actorName(u),reason,before});
 audit(r,u,'Редагування заявки: '+reason+' · Сума '+money(before.amount)+' → '+money(r.amount)+' · Об’єкт '+before.project+' → '+r.project);
 if(r.stage==='approved')correction(r,u,'Редагування заявки',reason,'№'+(r.legacy?.sourceNumber||'')+' · '+before.project+' → '+r.project+'; сума '+money(before.amount)+' → '+money(r.amount)+'; погоджено '+money(before.approved)+' → '+money(r.approved)+'. Звірити облік, не дублювати оплату або звіт.');
}
async function operation(env,u,p,uploads){
 const a=p.action;
 if(a==='new'||a==='newReceipt'){
  if(u.role!=='foreman'||!teams.includes(u.engineer))fail(403,'Лише призначений прораб подає заявки.');
  str(p.clientId,80,true);
  const fields=a==='newReceipt'?await applyReceiptFields(env,u,p,uploads):await applyFields(env,u,p),r={...fields,person:u.name,created:now(),stage:'new',approved:0,note:'',review:null,payments:[],reports:[],refunds:[],history:[],files:fields.files||uploads.map(f=>f.name),attachments:fields.attachments||uploads};
  audit(r,u,(r.kind==='receipt'?'Подано відшкодування чеків на ':'Подано заявку на ')+money(r.amount));
  env.changes=[{id:env.next,creator:u.email,record:r}]; return {id:env.next};
 }
 if(!Number.isSafeInteger(p.id)||!Number.isSafeInteger(p.version))fail(400,'Некоректний номер версії.');
 const row=env.rows.find(x=>x.id===p.id);
 if(!row||!canRead(u,row))fail(404,'Заявку не знайдено.');
 if(row.version!==p.version)fail(409,'Заявку вже змінив інший працівник. Оновіть та перевірте її перед повторною операцією.');
 const r=JSON.parse(row.record),b=readBalances(r),owned=u.role==='foreman'&&row.creator_email===u.email, note=str(p.note,2000);
 if(r.stage==='cancelled')fail(409,'Заявку відкликано. Вона доступна лише в історії.');
 const editableDraft=owned&&['new','returned'].includes(r.stage)&&r.approved===0&&!r.payments.length&&!r.reports.length&&!r.refunds.length&&!r.posting;
 if(a==='transferReport')return await transferReport(env,u,row,r,p);
 if(r.legacy?.missingRequired&&!['ptoEdit','correct1c','cancelRequest'].includes(a))fail(409,'В історичній заявці бракує вихідних даних. Потрібна звірка з ПТО.');
 if(a==='cancelRequest'&&(editableDraft||['pto','administrator'].includes(u.role))){
  r.stage='cancelled';r.cancelledAt=now();r.cancelledBy=actorName(u);audit(r,u,editableDraft?'Прораб відкликав заявку до погодження ПТО':'Заявку видалено з робочого реєстру');
 }else if(a==='ptoEdit'&&['administrator','pto'].includes(u.role)){
  const previous=r.person;await editPtoRequest(env,u,r,p);
  if(p.person&&p.person!==previous){const m=env.members.find(x=>x.name===str(p.person,100,true));if(!m||!teams.includes(m.engineer))fail(400,'Оберіть активного прораба з призначеною командою.');r.person=m.name;r.engineer=m.engineer;row.creator_email=m.email;audit(r,u,'Змінено прораба: '+previous+' → '+r.person);if(r.stage==='approved'&&r.corrections?.length)r.corrections.at(-1).detail+=' · Прораб: '+previous+' → '+r.person;if(r.legacy?.missingRequired&&r.project!=='Не вказано'&&r.amount>0)r.legacy.missingRequired=false;}

 }else if(a==='editReport'&&['administrator','pto'].includes(u.role)){
  const x=r.reports.find(x=>x.id===p.reportId&&x.state!=='moved');if(!x)fail(404,'Розписку не знайдено.');
  const reason=str(p.reason,2000,true),before={amount:x.amount,date:x.date,note:x.note,posting:x.posting||null};
  x.amount=amount(p.amount,100000000000);x.date=p.date&&p.date!==String(x.date||'').slice(0,10)?date(p.date):x.date;x.note=str(p.note,2000);
  if(x.state==='accepted')adjustLegacyReport(r,x,x.amount-before.amount);
  (x.revisions??=[]).push({date:now(),actor:actorName(u),reason,before});
  audit(r,u,'Виправлено розписку: '+money(before.amount)+' → '+money(x.amount)+' · '+reason);
  if(x.state==='accepted')correction(r,u,'Виправлення розписки',reason,'№'+noOf(r,row.id)+' · '+money(before.amount)+' → '+money(x.amount)+' · '+(x.posting?'Виправити попереднє проведення 1С.':'Звірити перед проведенням; не дублювати.'));
 }else if(a==='correct1c'&&['administrator','accountant'].includes(u.role)){
  const c=(r.corrections||[]).find(x=>x.id===p.correctionId&&!x.posting);if(!c)fail(409,'Коригування вже проведено або не знайдено.');
  c.posting={date:now(),actor:actorName(u),reference:str(p.reference,120)};audit(r,u,'Коригування в 1С підтверджено: '+c.detail);
 }else if(a==='editReceipt'&&editableDraft&&r.kind==='receipt'){
  const wasReturned=r.stage==='returned',oldAmount=r.amount;const fields=await applyReceiptFields(env,u,p,uploads,r),archive=[...(r.archivedAttachments||[]),...(r.attachments||[]).filter(f=>!fields.attachments.some(x=>x.key===f.key))];(r.revisions??=[]).push({date:now(),actor:actorName(u),reason:'Редагування прорабом до погодження',before:{project:r.project,amount:r.amount,description:r.description,receipts:r.receipts,receiptType:r.receiptType,note:r.note}});Object.assign(r,fields,{stage:'new',note:'',archivedAttachments:archive});audit(r,u,(wasReturned?'Повторно подано відшкодування чеків на ':'Відшкодування відредаговано до погодження: '+money(oldAmount)+' → ')+money(r.amount));
 }else if(a==='edit'&&editableDraft&&r.kind!=='receipt'){
  const keys=p.removePhotos??[],prior=r.attachments||[];
  if(!Array.isArray(keys)||keys.some(k=>!prior.some(f=>f.imageType&&f.key===k)))fail(400,'Перевірте фото для видалення.');
  const removed=prior.filter(f=>keys.includes(f.key));
  if(removed.length){
   r.archivedAttachments=[...(r.archivedAttachments||[]),...removed];
   r.attachments=prior.filter(f=>!keys.includes(f.key));
   r.files=r.files.filter(name=>!removed.some(f=>f.name===name)||r.attachments.some(f=>f.name===name));
   audit(r,u,'Вилучено фото із заявки: '+removed.length);
  }
  const wasReturned=r.stage==='returned',oldAmount=r.amount,fields=await applyFields(env,u,p,r);(r.revisions??=[]).push({date:now(),actor:actorName(u),reason:'Редагування прорабом до погодження',before:{project:r.project,amount:r.amount,workItems:r.workItems,executor:r.executor,description:r.description,due:r.due,note:r.note,workFlags:r.workFlags}});Object.assign(r,fields,{stage:'new',note:'',workFlags:[],files:[...r.files,...uploads.map(x=>x.name)],attachments:[...(r.attachments||[]),...uploads]});audit(r,u,wasReturned?'Повторно подано заявку':'Заявку відредаговано до погодження: '+money(oldAmount)+' → '+money(r.amount));
 }else if(a==='approve'&&['administrator','pto'].includes(u.role)&&r.stage==='new'){
  r.approved=amount(p.amount,cents(r.amount));if(r.kind==='receipt'&&r.approved!==r.amount)fail(400,'Відшкодування погоджується на повну суму чеків. Якщо суми не збігаються, поверніть заявку.');const flags=reviewWorkFlags(r,p,note);r.stage='approved';r.review=now();r.note=note;audit(r,u,'Погоджено '+money(r.approved)+flags+(note?' · Коментар: '+note:''));if(r.kind==='receipt')audit(r,u,'Автоматично відзвітовано '+money(r.approved)+' за чеками; передано в бухгалтерію для проведення в 1С.');
 }else if(a==='return'&&['administrator','pto'].includes(u.role)&&r.stage==='new'){
  r.note=str(p.note,2000,true);const flags=reviewWorkFlags(r,p,r.note);r.stage='returned';audit(r,u,'Повернуто на доопрацювання: '+r.note+flags);
 }else if(a==='pay'&&['administrator','accountant'].includes(u.role)&&r.stage==='approved'){
  const val=amount(p.amount,b.due),d=date(p.date);if(d>today())fail(400,'Дата оплати не може бути в майбутньому.');const method=p.method;if(!['Безготівково','Готівка','Не вказано'].includes(method))fail(400,'Оберіть спосіб оплати.');
  r.payments.push({amount:val,date:d,method,note,actor:actorName(u)});audit(r,u,'Зафіксовано оплату '+money(val));
 }else if(a==='report'&&owned&&r.kind!=='receipt'&&r.stage==='approved'){
  const val=amount(p.amount,b.reportAvailable);
  r.reports.push({id:crypto.randomUUID(),amount:val,date:now(),note,state:'pending',files:uploads.map(x=>x.name),attachments:uploads});audit(r,u,'Подано звіт '+money(val));
 }else if(['acceptReport','rejectReport'].includes(a)&&['administrator','pto'].includes(u.role)){
  const report=r.reports.find(x=>x.id===p.reportId&&x.state==='pending');if(!report)fail(409,'Звіт вже оброблено.');
  report.state=a==='acceptReport'?'accepted':'rejected';report.comment=a==='rejectReport'?str(p.note,2000,true):note;report.review=now();audit(r,u,(a==='acceptReport'?'Погоджено звіт ':'Повернуто звіт ')+money(report.amount));
 }else if(a==='post1c'&&['administrator','accountant'].includes(u.role)){
  const target=r.kind==='receipt'?(r.stage==='approved'&&p.reportId==='receipt'?r:null):r.reports.find(x=>x.id===p.reportId&&x.state==='accepted');
  if(!target)fail(409,'Спочатку ПТО має погодити звіт або відшкодування.');
  if(target.posting)fail(409,'Операцію вже проведено в 1С.');
  if(typeof p.reference!=='string'||!p.reference.trim())fail(400,'Введіть номер документа 1С або «нема».');
  target.posting={date:now(),actor:actorName(u),reference:str(p.reference,120,true)};
  audit(r,u,'Підтверджено проведення в 1С: '+money(r.kind==='receipt'?r.approved:target.amount)+(target.posting.reference?' · '+target.posting.reference:''));
 }else if(a==='refund'&&['administrator','accountant'].includes(u.role)&&r.kind!=='receipt'&&r.stage==='approved'){
  const val=amount(p.amount,b.refundAvailable),d=date(p.date);if(d>today())fail(400,'Дата не може бути в майбутньому.');
  r.refunds.push({amount:val,date:d,note:str(p.note,2000,true),actor:actorName(u)});audit(r,u,'Повернення залишку '+money(val));
 }else fail(403,'Дія недоступна для вашої ролі або поточного статусу.');
 if(JSON.stringify(r).length>600000)fail(409,'Заявка досягла ліміту розміру.');
 env.changes=[{id:row.id,creator:row.creator_email,record:r}];
 return {id:row.id};
}
import {readFileSync} from 'node:fs';
const env=JSON.parse(readFileSync(0,'utf8'));
try {
 const result=await operation(env,env.user,env.payload,env.uploads);
 for(const {record:r} of env.changes){
   if(JSON.stringify(r).length>600000)fail(409,'Заявка досягла ліміту розміру.');
   if(['transferReport','editReport','ptoEdit'].includes(env.payload.action)&&r.stage==='approved'&&
     (total(r.payments)>cents(r.approved)||total(r.refunds)+total(r.reports.filter(x=>['accepted','pending'].includes(x.state)))>cents(r.approved)))
      fail(400,'Перевищено погоджену суму. Перевірте оплату та звіти.');
 }
 console.log(JSON.stringify({result,changes:env.changes}));
} catch(e) {
 if(!(e instanceof Fail))throw e;
 console.log(JSON.stringify({error:e.message,status:e.status}));
}
