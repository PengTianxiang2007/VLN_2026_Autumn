const {chromium}=require(process.env.PLAYWRIGHT_DIR||'/tmp/rsi-playwright/package');
const path=require('path'),{pathToFileURL}=require('url'),assert=require('assert'),fs=require('fs');
const root=path.resolve(process.argv[2]),out=path.resolve(process.argv[3]||root);
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_BIN||'/tmp/rsi-binary/chrome',headless:true,args:['--no-sandbox','--disable-dev-shm-usage','--no-zygote','--disable-gpu','--use-gl=disabled','--disable-vulkan','--disable-software-rasterizer']});
 try{
 const page=await browser.newPage({viewport:{width:1440,height:920}});
 const errors=[];
 page.on('pageerror',e=>{console.error(e);errors.push(String(e))});
 page.on('requestfailed',r=>{if(!r.failure().errorText.includes('ABORTED'))errors.push(r.url().slice(0,120))});
 await page.goto(pathToFileURL(root+'/index.html').href,{timeout:90000});
 const ready=async()=>page.waitForFunction(()=>window.document.getElementById('rgb').dataset.frame&&$('rgb').dataset.frame===c.id+'/'+frame&&$('rgb').naturalWidth>0&&Array.from(document.querySelectorAll('#thumbs img,#extras img')).every(im=>im.complete&&im.naturalWidth>0),null,{timeout:15000});
 const snap=async n=>{if(process.argv.includes('--screens'))await page.screenshot({path:out+'/'+n+'.png',fullPage:true})};
 await ready();
 await snap('desktop');
 console.log('Initial screen',await page.evaluate(()=>[frame,wi,lang,anchors.length]));
 const click=async id=>{await page.locator('#'+id).click();await ready()};
 await page.locator('#forks').uncheck();assert(await page.evaluate(()=>$('markers').hidden&&anchors.length===0));
 await page.locator('#forks').check();assert(await page.evaluate(()=>!$('markers').hidden&&anchors.length===15));
 await page.locator('#markers button').first().click({timeout:2000});await ready();
 assert(await page.evaluate(()=>frame===0&&selected===0&&wi===0&&$('entry').innerText.includes('F0')));
 await click('alarmJump');await click('en');await snap('english');
 assert(await page.evaluate(()=>frame===20&&lang===1&&$('fact').textContent===c.fact));
 await click('zh');
 await page.selectOption('#filter','2');await ready();
 assert(await page.evaluate(()=>c.n===31&&anchors.length===0&&$('cases').length===10&&$('verified').textContent==='全程无记录'));
 await snap('empty');await click('nextCase');await click('prevCase');await click('lastCheck');
 await page.locator('#thumbs button').first().click();await ready();
 assert(await page.evaluate(()=>wi===0&&frame===c.checks[0].views[0]));
 await click('alarmJump');await click('back');await click('forward');await click('play');await page.waitForTimeout(700);await click('play');
 assert(await page.evaluate(()=>frame>c.first&&!timer));
 await page.selectOption('#filter','3');await ready();
 assert(await page.evaluate(()=>c.n===12&&$('cases').length===2&&!c.through&&c.events[0].saved>c.first));
 await page.selectOption('#filter','0');
 const counts=await page.evaluate(async()=>{
  let marks=0,empty=0,extra=0,windows=0,overlaps=[];
  for(const q of cases){
   pick(q);
   const must=(b,m)=>{if(!b)throw Error(q.n+' '+m)};
   must(frame===q.first&&wi===q.fi&&q.checks[wi].alarm,'alarm');
   must($('instruction').textContent===q.instructionZh&&q.instructionZh.length>0,'Chinese instruction');
   must(!q.fact||$('fact').textContent===q.factZh&&q.factZh.length>0,'Chinese fact');
   must(anchors.length===q.events.length&&$('tabs').children.length===q.events.length,'counts');
   if(!q.events.length)empty++;
   for(let i=0;i<anchors.length;i++){
    const a=anchors[i];
    if(anchors.slice(0,i).some(b=>Math.hypot(b.nx-a.nx,b.ny-a.ny)<26))overlaps.push([q.n,i+1]);
    must(a.at===q.events[i].at,'map anchor');
   }
   $('en').click();
   must(c===q&&frame===q.first&&$('instruction').textContent===q.instruction&&(!q.fact||$('fact').textContent===q.fact),'English');
   $('zh').click();
   for(let j=0;j<q.events.length;j++){
    $('markers').children[j].click();
    must(selected===j&&frame===q.events[j].at&&wi===q.events[j].check,'jump');
    must(c.checks[wi].marks.includes(frame)&&$('entry').innerText.includes('F'+q.events[j].saved),'save');
    marks++;
   }
   for(const w of q.checks){must(w.views.every(f=>media[q.rgb[f]])&&w.approach.every(f=>media[q.rgb[f]]),'inputs');windows++;if(w.approach.length)extra++}
   await new Promise(resolve=>setTimeout(resolve,1));
  }
  return {marks,empty,extra,windows,overlaps}
 });
 console.log('Data and interaction checks',JSON.stringify(counts));
 assert.equal(counts.marks,153);assert.equal(counts.empty,10);assert.equal(counts.windows,594);
 await page.evaluate(()=>pick(cases[3]));await ready();await snap('stop');
 await page.setViewportSize({width:390,height:844});await page.evaluate(()=>pick(cases[32]));await ready();
 await snap('mobile');
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1&&!$('expand').hidden));
 await click('expand');assert(await page.evaluate(()=>expanded&&$('instruction').scrollHeight<=$('instruction').clientHeight+1));
 await page.evaluate(()=>pick(cases[0]));await ready();await snap('mobile01');
 await click('en');await snap('mobileEn');
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
 assert.deepStrictEqual(errors,[]);
 console.log('All checks passed');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
