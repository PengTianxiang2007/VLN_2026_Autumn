const {chromium}=require(process.env.PLAYWRIGHT_PATH||'/tmp/rsi-playwright/package'),path=require('path'),{pathToFileURL}=require('url'),assert=require('assert');
const root=path.resolve(process.argv[2]),url=pathToFileURL(root+'/site/index.html').href;
(async()=>{
const browser=await chromium.launch({executablePath:process.env.CHROME_BIN||'/tmp/rsi-binary/chrome',headless:true,args:['--no-sandbox','--disable-dev-shm-usage','--no-zygote','--disable-gpu','--use-gl=disabled','--disable-vulkan','--disable-software-rasterizer']})
try{
 const page=await browser.newPage({viewport:{width:1440,height:900}}),errors=[];
 page.on('pageerror',e=>{console.error(e);errors.push(String(e))});
 await page.goto(url);
 await page.waitForFunction(()=>typeof c!=='undefined'&&c&&$('busy').hidden,null,{timeout:8000});
 await page.screenshot({path:root+'/desktop.png'});
 const snap=()=>page.evaluate(()=>[c.uid,mode,f,canvas.width,document.documentElement.scrollWidth]);
 let first=await snap();console.log('first',first);
 await page.click('#en');assert.deepStrictEqual(await snap(),first);await page.click('#native');assert((await snap())[1]===1);
 await page.click('#v3b');await page.click('#events [data-k="0"]');await page.click('#play');await page.waitForTimeout(670);await page.click('#play');assert((await snap())[2]>first[2]);
 await page.click('#zh');await page.click('#layers');await page.click('#options [data-l="6"]');await page.click('#layers');
 await page.selectOption('#expert','a');await page.selectOption('#dataset','r');await page.selectOption('#type','takeover');await page.selectOption('#result','gain');
 await page.waitForFunction(()=>!loading&&c.uid.startsWith('ar-')&&c.events.some(e=>e.kind==='takeover')&&c.outcome.join('')==='10',null,{timeout:4000});
 console.log('filtered',await snap());await page.click('#clear');
 await page.setViewportSize({width:390,height:844});await page.waitForTimeout(100);
 await page.screenshot({path:root+'/phone.png'});assert((await snap())[4]===390);assert(await page.evaluate(()=>canvas.getBoundingClientRect().right<=innerWidth));
 await page.click('#menu');await page.waitForTimeout(200);await page.click('#list .case:first-child');await page.waitForFunction(()=>!loading&&!document.body.classList.contains('open'));
 await page.setViewportSize({width:1280,height:720});
 if(process.argv.includes('--ui')){assert(!errors.length);console.log('UI passed');return}
 const stats=await page.evaluate(async()=>{
  let count=0,checks=0,events=0;
  for(const r of catalog){
   await openCase(r.uid);if(!c||c.uid!==r.uid||!$('busy').hidden||!canvas.width)throw Error(r.uid);
   count++;events+=c.events.length;
   for(const m of [0,1]){
    jump(c.steps[m],m);if(+ $('seek').value!==c.steps[m])throw Error(r.uid+' endpoint');
    checks++
   }
  }
  return {count,checks,events}
 });
 assert(stats.count===200&&stats.events===256);assert(!errors.length);console.log('passed',stats)
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
