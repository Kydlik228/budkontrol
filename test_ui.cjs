const fs=require('fs'),vm=require('vm'),els={};
global.document={querySelectorAll(){return []},querySelector(q){return els[q]??={classList:{toggle(){},remove(){},add(){}},querySelectorAll(){return []},close(){this.open=false},showModal(){this.open=true},style:{},addEventListener(){},dataset:{}}},body:{classList:{toggle(){},remove(){},add(){}},dataset:{}},addEventListener(){}}
global.sessionStorage={getItem(k){return k==='bkRole'?process.env.UI_ROLE:null}}
const orig=fetch;global.fetch=(url,opt)=>orig(process.argv[2]+url,opt)
vm.runInThisContext(fs.readFileSync('site/receipts.js','utf8')+'\n'+fs.readFileSync('site/app.js','utf8')+fs.readFileSync('site/backup.js','utf8')+`
(async()=>{for(const t of process.argv.slice(3)){
 view='dashboard';last='';token=t;await refresh(true);
 if(!process.env.V23 && !$('#content').innerHTML.includes('MiniWork'))throw Error('missing');
 for(const v of navItems()){view=v;render()}
 for(const r of scoped())detail(r);
 if(role==='foreman'){
   requestForm();if(!$('#modal').innerHTML.includes('price15'))throw Error('15 works')
   receiptForm(null,'car');if(!$('#modal').innerHTML.includes('receiptRows'))throw Error('receipt gallery')
 }
 if(role==='manager')createXlsx(backupSheets(snapshot()));
 console.log(role,requests.length)
 if(process.env.UI_ROLE==='administrator'){
  if(role!=='administrator'||!navItems().includes('teams'))throw Error('admin nav');
  view='teams';render();
  if(!$('#content').innerHTML.includes('Змінити доступ')||!$('#content').innerHTML.includes('Адміністратор'))throw Error('staff missing');
 }
}process.exit(0)})()`)
