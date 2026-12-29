// Local viewer checks. Run with an existing Playwright and Chromium installation.
const {chromium}=require(process.env.PW||'/tmp/rsi-playwright/package');
const kind=process.argv[2];
(async()=>{
 const b=await chromium.launch({executablePath:process.env.CHROME||'/tmp/rsi-binary/chrome',headless:true,args:['--no-sandbox','--disable-dev-shm-usage','--no-zygote','--disable-gpu','--use-gl=disabled','--disable-vulkan','--disable-software-rasterizer']});
 try{
  const p=await b.newPage({viewport:{width:1440,height:965}});p.setDefaultTimeout(30000);
  const errors=[];p.on('pageerror',e=>{console.log(String(e));errors.push(String(e))});p.on('requestfailed',r=>{console.log('request failed',r.url().slice(0,80))});
  await p.goto('file://'+process.cwd()+(kind==='offline'?'/EvoRecoveryNav_M192_Memory20.html':'/site/index.html'));
  await p.waitForFunction(()=>typeof c!=='undefined'&&!!media[c.key]&&document.querySelector('#front').naturalWidth>0);
  const shot=async name=>{
    await p.evaluate(async()=>{await document.fonts.ready;await Promise.all(Array.from(document.images).map(img=>img.decode().catch(()=>null)))});
    await p.screenshot({path:name+'.png',fullPage:true})
  };
  if(kind==='offline'){
   console.log(await p.evaluate(async()=>{setCase(19);seek(last());await $('front').decode();return [Object.keys(EMBED).length, c.key,frame,$('front').naturalWidth,document.querySelectorAll('.pin').length]}))
  }else if(kind==='preview'){
   await p.locator('.pin').first().click();await shot('fork');await p.keyboard.press('Escape');
   await p.setViewportSize({width:390,height:844});await shot('phone')
  }else{
   const res=await p.evaluate(async(skip)=>{
    const assert=(is,reason)=>{if(!is)throw Error(reason)};
    const wait=ms=>new Promise(ok=>setTimeout(ok,ms));let counts=[0,0,0,0];
    const press=(go,within=document)=>within.querySelector('[data-go="'+go+'"]').click();
    for(let i=0;i<(skip?0:20);i++){
     setCase(i);
     for(let n=0;n<180&&!media[c.key];n++)await wait(50);
     assert(media[c.key]?.length===last()+1,'case asset '+i);
     await $('front').decode();counts[0]+=1;
     const remember=frame;press('en');assert(frame===remember&&ix===i&&$('overview').textContent.includes(c.instruction),'case language '+i);press('zh');
     seek(0);assert(!document.querySelector('.pin,.task')&&!row,'premature state');
     for(const r of c.rows){
      seek(r.end);assert(ri>=0&&row===r&&document.querySelectorAll('.task.done').length===row.proof.length,'progress '+i);
      assert(document.querySelectorAll('.pin').length===forks.length,'pins '+i);
      assert(!document.querySelector('main').textContent.includes('undefined'),'missing');
      counts[1]++
     }
     assert(frame===last()&&row.stop&&$('decision').textContent.includes('STOP'),'stop');
     await $('front').decode();counts[2]+=forks.length;counts[3]+=media[c.key].length
    }
    setCase(0);$('forkcheck').click();assert(!document.querySelector('.pin'),'toggle off');$('forkcheck').click();
    document.querySelector('.pin').click();assert($('dialog').open&&$('dialog').querySelectorAll('img').length===2,'comparison');
    press('en',$('dialog'));assert(!document.querySelector('#dialog .modalbody').textContent.match(/[\u4e00-\u9fa5]/),'english');
    press('close');press('zh');document.querySelector('#progress .task .chip').click();assert($('dialog').open,'proof');press('close');
    const el=document.querySelector('#decision [data-rate=yes]');el.click();assert(Object.keys(labels).length===1,'mark');
    press('ratings');assert($('dialog').textContent.includes('100.0%'),'accuracy');press('close');document.querySelector('#decision [data-rate=yes]').click();assert(!Object.keys(labels).length,'retaining');
    press('cases');press('filter:stop');assert($('caseGrid').children.length===6,'stop group');press('close');
    press('stats');assert($('dialog').textContent.includes('73.3%'),'total');press('close');
    return counts
   },kind==='controls');
   console.log(JSON.stringify(res),JSON.stringify(errors));
   await p.setViewportSize({width:375,height:750});await p.evaluate(()=>{en=true;setCase(14)});
   console.log('mobile width',await p.evaluate(()=>document.documentElement.scrollWidth));
   if(errors.length)throw Error('Page errors')
  }
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
