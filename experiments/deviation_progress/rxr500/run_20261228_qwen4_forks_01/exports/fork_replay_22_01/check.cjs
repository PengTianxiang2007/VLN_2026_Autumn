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
 await page.goto(pathToFileURL(root+'/index.html').href,{timeout:60000});
 const ready=async()=>page.waitForFunction(()=>!!window.document.getElementById('rgb').dataset.frame&&$('rgb').dataset.frame===c.id+'/'+frame&&$('rgb').naturalWidth===(c.expert==='ASENA'?720:640),null,{timeout:5000});
 await ready();
 const snap=async n=>{if(process.argv.includes('--screens'))await page.screenshot({path:out+'/'+n+'.png',fullPage:true})};
 await snap('desktop');
 const ui=async()=>page.evaluate(()=>[c.id,frame,selected,lang,$('rgb').dataset.frame,$('markers').hidden,anchors.length,$('forks').checked]);
 console.log('Initial state',await ui());
 await page.locator('#forks').uncheck();
 assert((await ui())[5]&&(await ui())[6]===0);
 await snap('hidden');
 await page.click('#nextCase');await ready();
 assert((await ui())[5]&&!(await ui())[7]);
 await page.click('#prevCase');await ready();
 await page.locator('#forks').check();await page.click('#en');await ready();
 await snap('english');await page.click('#zh');
 await page.setViewportSize({width:390,height:844});await page.waitForTimeout(160);await snap('phone');
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 await page.setViewportSize({width:1280,height:760});await page.waitForTimeout(160);
 if(process.argv.includes('--fast')){assert(!errors.length);return}
 await suite(page,ready,errors);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
async function suite(page,ready,errors){
 const measure=await page.evaluate(async()=>{
  const totals={cases:0,markers:0,via:0,readbacks:0,languageChecks:0,multilevel:0,hidden:0};
  const require=(ok,what)=>{if(!ok)throw Error(c.id+' #'+(selected+1)+' F'+frame+' '+what)};
  const verify=async f=>{
    const key=c.id+'/'+f, start=performance.now();
    while($('rgb').dataset.frame!==key||!$('rgb').complete){
      if(performance.now()-start>5000)throw Error('image '+key);
      await new Promise(r=>setTimeout(r,6))
    }
    require(frame===f&&Number($('seek').value)===f&&$('rgb').getAttribute('src')===c.rgb[f],'frame');
    require($('rgb').naturalHeight===(c.expert==='ASENA'?720:480)&&$('map').width>0,'dimensions');
  };
  for(const q of cases){
   pick(q.id);await verify(q.events[0].at);totals.cases++;
   require(anchors.length===q.events.length&&$('forks').checked,'count');
   const withMarkers=$('map').toDataURL();
   $('forks').click();require(!anchors.length&&$('markers').hidden&&$('map').toDataURL()!==withMarkers,'toggle');
   $('forks').click();totals.hidden++;
   if(q.map.grid.length>1){
    $('level').click();$('level').click();$('level').click();require(manual===-1,'floor');totals.multilevel++;
   }
   for(const [i,e] of q.events.entries()){
    const marker=$('markers').children[i];
    const b=marker.getBoundingClientRect();
    require(document.elementFromPoint(b.x+b.width/2,b.y+b.height/2)===marker,'marker covered '+i);
    marker.click();await verify(e.at);totals.markers++;
    require(selected===i&&anchors[i].at===e.at&&Number($('eventSeek').value)===i,'marker target');
    require($('thumbs').children.length===e.views.length,'input frame count');
    const raw=JSON.parse($('json').textContent);
    require(raw.at===e.at&&raw.choice===e.choice&&raw.via===e.via&&raw.exits.join('|')===e.exits[1].join('|'),'JSON');
    for(const langIndex of [1,0]){
     $(langIndex?'en':'zh').click();await verify(e.at);
     require(selected===i&&$('review').textContent.includes(e.note[langIndex]),'review');
     require($('instruction').textContent===q.instruction[langIndex],'instruction');
     require(e.exits[langIndex].every(x=>$('exits').textContent.includes(x)),'exits');
     require(document.querySelectorAll('#exits .chosen').length===Number(!!e.choice),'choice');
     totals.languageChecks++;
    }
    if(e.via){$('entry').lastElementChild.click();await verify(e.via);require(selected===i,'via changed event');totals.via++}
    for(const [j,r] of e.reads.entries()){
     $('reads').querySelectorAll('button')[j].click();await verify(r[1]);require(selected===i,'readback changed event');totals.readbacks++;
    }
   }
   seek(0);await verify(0);seek(c.rgb.length-1);await verify(c.rgb.length-1);
  }
  pick('open_asena-1139');return totals;
 });
 console.log('Entries',measure);
 assert(measure.cases===22&&measure.markers===59&&measure.languageChecks===118&&measure.hidden===22&&measure.multilevel===2);
 await page.locator('#markers button').nth(2).click();await ready();assert(await page.evaluate(()=>frame===36&&selected===2));
 await page.click('#forward');await ready();await page.keyboard.press('ArrowLeft');await ready();assert(await page.evaluate(()=>frame===36));
 const b=await page.locator('#seek').boundingBox();
 await page.mouse.move(b.x+b.width*.7,b.y+b.height/2);await page.mouse.down();
 await page.mouse.move(b.x+b.width*.18,b.y+b.height/2,{steps:5});await page.mouse.up();await ready();
 const before=await page.evaluate(()=>frame);assert(before<14);
 await page.click('#play');await page.waitForTimeout(1080);await page.click('#play');await ready();assert(await page.evaluate(()=>frame)>before);
 await page.click('#plus');assert(await page.evaluate(()=>zoom>1));await page.click('#reset');assert(await page.evaluate(()=>zoom===1));
 await page.click('#reference');await page.click('#path');await page.click('#checks');
 await page.selectOption('#filter','1');assert.strictEqual(await page.locator('#cases option').count(),3);
 await page.selectOption('#filter','2');assert.strictEqual(await page.locator('#cases option').count(),13);
 await page.selectOption('#filter','3');assert.strictEqual(await page.locator('#cases option').count(),6);
 await page.selectOption('#filter','0');
 for(const width of [390,768,1024,1280,1440]){
  await page.setViewportSize({width,height:920});
  await page.evaluate(()=>new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(ok))));
  const layouts=await page.evaluate(()=>{
   const problems=[];
   for(const q of cases){
    pick(q.id);drawMap();
    const area=$('map').getBoundingClientRect();
    const buttons=Array.from($('markers').children,b=>b.getBoundingClientRect());
    buttons.forEach((b,i)=>{
     if(b.left<area.left||b.right>area.right||b.top<area.top||b.bottom>area.bottom||buttons.some((v,j)=>j!==i&&Math.hypot(v.x-b.x,v.y-b.y)<27))problems.push([q.id,'overlap',i]);
    });
    if(document.documentElement.scrollWidth>innerWidth)problems.push([q.id,'overflow']);
   }
   return problems
  });
  assert.deepStrictEqual(layouts,[],'Responsive layout '+width+' '+JSON.stringify(layouts));
 }
 assert.deepStrictEqual(errors,[]);
 fs.writeFileSync(out+'/browser.json',JSON.stringify({...measure,widths:[390,768,1024,1280,1440],errors},null,2)+'\n');
 console.log('Playback, keyboard, zoom, filters, responsive layouts passed.');
}
