const {chromium}=require('/tmp/rsi-playwright/package'),path=require('path'),{pathToFileURL}=require('url'),assert=require('assert');
const root=path.resolve(process.argv[2]),url=pathToFileURL(root+'/site/index.html').href;
(async()=>{
const browser=await chromium.launch({executablePath:'/tmp/rsi-binary/chrome',headless:true,args:['--no-sandbox','--disable-dev-shm-usage','--no-zygote','--disable-gpu','--use-gl=disabled','--disable-vulkan','--disable-software-rasterizer']})
try{
const page=await browser.newPage({viewport:{width:1440,height:920}});
page.on('console',m=>{if(m.type()==='error')console.log(m.text().slice(0,140))});let errors=[];page.on('pageerror',e=>{console.error(e);errors.push(String(e))});
await page.goto(url);
const ready=async()=>page.waitForFunction(()=>document.getElementById('rgb').dataset.frame===c.id+'/'+mode+'/'+f&&document.getElementById('rgb').naturalWidth===640,null,{timeout:15000});
await ready();await page.screenshot({path:root+'/desktop.png'});
const snap=()=>page.evaluate(()=>[c.id,mode,f,document.getElementById('rgb').dataset.frame,document.getElementById('map').toDataURL().slice(-2000)]);
let a=await snap();console.log(a.slice(0,4));
const bb=await page.locator('#seek').boundingBox();await page.mouse.move(bb.x+bb.width*.71,bb.y+12);await page.mouse.down();await page.mouse.move(bb.x+bb.width*.2,bb.y+13,{steps:9});await page.mouse.up();await ready();let b=await snap();assert(b[2]<40&&a[4]!==b[4]);console.log('drag',b.slice(0,4));
await page.click('#en');await ready();assert((await snap())[2]===b[2]);await page.click('#native');await ready();assert((await snap())[1]===1);await page.click('#v3b');await ready();
await page.click('#events button.EC');await ready();await page.click('#detail [data-frame="59"]');await ready();assert((await snap())[2]===59);
await page.click('#play');await page.waitForTimeout(680);await page.click('#play');assert((await snap())[2]>59);await page.click('#zh');
await page.setViewportSize({width:390,height:844});await page.waitForTimeout(200);await page.screenshot({path:root+'/phone.png'});
console.log('mobile',await page.evaluate(()=>[document.documentElement.scrollWidth,innerWidth]));
if(process.argv.includes('--all')){
 await page.setViewportSize({width:1280,height:720});
 const stats=await page.evaluate(async()=>{
  let seen=0,visits=0,anchors=0;
  const verify=async()=>{
    const target=c.id+'/'+mode+'/'+f;
    const start=performance.now();
    while($('rgb').dataset.frame!==target||!$('rgb').complete){
     if(performance.now()-start>15000)throw new Error('Load '+target);
     await new Promise(ok=>setTimeout(ok,8))
    }
    if($('rgb').naturalWidth!==640||$('rgb').naturalHeight!==480||Number($('seek').value)!==f||!$('map').width)throw Error('Alignment '+target);
    visits++;
  };
  for(const r of cases){
    pick(r.id);seen++;
    if(c.map.grid.length>1){$('level').click();$('level').click();$('level').click()}
    for(const [ix,e] of r.events.entries()){
      jump(e.a,0);await verify();anchors++;
      if(!$('original').textContent.includes(r.zh[r.id])||!$('detail').textContent.includes(r.zh[e.id+'r'])||!($('detail').textContent.includes(r.zh[e.id])))throw Error(e.id);
      $('en').click();
      if(f!==e.a||!$('original').textContent.includes(r.eng[r.id])||!$('detail').textContent.includes(r.eng[e.id+'r'])||!$('detail').textContent.includes(r.eng[e.id]))throw Error(e.id+' translation');
      $('zh').click();jump(e.b);await verify();
    }
    jump(c.steps[0],0);await verify();jump(0,1);await verify();jump(c.steps[1],1);await verify()
  }
  $('type').value='EC';listing();if($('list').children.length!==15)throw Error('EC');
  $('type').value='C';listing();if($('list').children.length!==23)throw Error('C');
  $('loss').click();await verify();if($('list').children.length!==8||c.outcome[0])throw Error('Failure filter');
  $('win').click();await verify();if($('list').children.length!==22||!c.outcome[0])throw Error('Success filter');
  return {seen,anchors,visits}
 }); console.log('all',stats)
}
assert(!errors.length);console.log('passed')
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
