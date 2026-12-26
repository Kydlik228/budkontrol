const {chromium}=require('playwright');
const assert=require('node:assert');
(async()=>{
const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH,args:['--no-sandbox']});
try {
 const page=await browser.newPage({viewport:{width:390,height:844}});
 page.setDefaultTimeout(4500);
 const errors=[];
 page.on('pageerror',e=>{errors.push(e.message);console.log('JS error',e.message)});
 await page.goto(process.argv[2]);
 await page.fill('#loginName',process.env.BK_LOCAL_LOGIN);await page.fill('#loginPassword',process.env.BK_LOCAL_PASSWORD);await page.click('#login button');
 await page.waitForSelector('[data-act=newWorks]');
 await page.click('[data-act=newWorks]');assert.equal(await page.locator('#actionForm [name^=title]').count(),15);await page.keyboard.press('Escape');
 await page.click('[data-receipt-type=materials]');
 await page.fill('[name^=receiptAmount]','250');
 await page.setInputFiles('[name^=receiptGallery]',{name:'example.png',mimeType:'image/png',buffer:Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=','base64')});
 await page.click('#actionForm [type=submit]');
 await page.waitForSelector('.photo-view img[src^="blob:"]');
 await page.keyboard.press('Escape');
 for(const role of ['pto','accountant','engineerS','engineerO','manager','administrator','foreman']){
  await page.selectOption('#role',role);
  await page.waitForSelector('body[data-role="'+role+'"]');
  await page.evaluate(()=>{for(const v of navItems()){go(v)} go('dashboard')});
  if(role==='administrator')await page.setViewportSize({width:1340,height:840});
  console.log('view',role);
 }
 assert.deepEqual(errors,[]);
}finally{await browser.close()}
})().catch(err=>{console.error(err.message);process.exit(1)})
