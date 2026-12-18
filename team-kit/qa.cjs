const {chromium}=require('playwright'), fs=require('fs'),path=require('path'),assert=require('assert/strict'),{pathToFileURL}=require('url');
const dir=path.join(__dirname,'qa');fs.mkdirSync(dir,{recursive:true});
const root=process.env.TEST_ROOT||path.join(__dirname,'work'),url=s=>pathToFileURL(path.join(root,s)).href;
const shot=(page,name)=>page.screenshot({path:path.join(dir,name+'.png'),fullPage:true});
(async()=>{
const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true,args:['--mute-audio']});
try{
 const p=await browser.newPage({viewport:{width:1160,height:870},acceptDownloads:true});p.setDefaultTimeout(7000);
 const errors=[];p.on('pageerror',e=>{errors.push(e.message);console.log('ERR',e.message)});
 p.on('dialog',async d=>await d.accept());p.on('requestfailed',req=>{if(req.failure().errorText!='net::ERR_ABORTED')console.log('Network error',req.url(),req.failure())});
 async function dl(id,f){let [d]=await Promise.all([p.waitForEvent('download'),p.click('#'+id)]);await d.saveAs(path.join(dir,f));console.log('downloaded',d.suggestedFilename())}
 let mode=process.argv[2]||'blind';
 if(mode==='blind'||mode==='short'){
 await p.goto(url('01_Listening/index.html'));await shot(p,'intro');await p.fill('#who','QA1');await p.selectOption('#device','headphones');await p.selectOption('#seen','no');await p.click('button[type=submit]');
 const seen=new Set();
 for(let i=0;i<24;i++){
   const kind=await p.textContent('#title');console.log(i,kind);let nodes=await p.locator('[data-n]').count();
   if(!seen.has(kind)){await shot(p,'q'+nodes);await p.setViewportSize({width:378,height:800});await shot(p,'mobile'+nodes);assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));await p.setViewportSize({width:1160,height:870});seen.add(kind)}
   assert(await p.isDisabled('#next'));assert(await p.isDisabled('[data-n="1"]'));
   for(let j=0;j<nodes;j++){
     await p.click('[data-n="'+j+'"]');
     if(j===0)await p.waitForSelector('[data-n="1"]:enabled');
     else{
       await p.waitForFunction(j=>document.querySelector('[data-n="'+j+'"]').textContent.includes('✓'),j);
       if(nodes==8)await p.locator('.row').nth(j-1).locator('[data-score="'+(1+(j%5))+'"]').click();
       if(nodes==7)await p.locator('.row').nth(j-1).locator('input[type=number]').fill(String((j-1)*20))
     }
   }
   if(nodes===3)await p.click('[data-choice="'+['A','B','tie'][i%3]+'"]');
   if(i===0){
     await p.locator('#notes summary').click();await p.fill('#memo','"B", 尾音比較短，測試紀錄');
     await dl('backup','resume.json');await p.reload();await p.click('#resume');assert(!await p.isDisabled('#next'));await p.click('#home');await p.setInputFiles('#load',path.join(dir,'resume.json'));await p.waitForSelector('#next:enabled');
   }
   await p.click('#next');
   if(mode==='short'&&i===0)break;
 }
 if(mode==='blind'){
 await p.waitForSelector('#send');await shot(p,'finish');await dl('send','simulated.csv');await p.reload();await p.click('#resume');await dl('send','again.csv');
 assert(fs.readFileSync(path.join(dir,'simulated.csv')).equals(fs.readFileSync(path.join(dir,'again.csv'))));
 }
 }else if(mode==='lab'){
   await p.goto(url('03_Lab/index.html'));await p.waitForSelector('button[data-model]');await shot(p,'lab');await p.click('#ref');await p.waitForFunction(()=>document.querySelector('audio').currentTime>0);
   await p.click('button[data-model="A2"]');await p.waitForFunction(()=>document.querySelector('audio').currentTime>0.12&&document.querySelector('audio').src.includes('A2.wav'));await p.click('button[data-model="N24"]');await p.waitForFunction(()=>document.querySelector('audio').currentTime>0.12&&document.querySelector('audio').src.includes('N24.wav'));await p.fill('#notes','QA lab');await p.click('#next');await p.click('#prev');assert.equal(await p.inputValue('#notes'),'QA lab');await dl('save','lab.csv');
   await p.setViewportSize({width:375,height:800});await shot(p,'labmob');assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 }else if(mode==='analysis'){await require('./check-results.cjs')({p,dir,url,shot,dl})}
 assert.deepEqual(errors,[]);console.log('PASS',mode)
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
