// Read-only check against the shared library. Use private config like test_steps.js.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const path=require('node:path')
const fs=require('node:fs')

async function check(page){
  const config=path.resolve(__dirname,'../settings/review.local.json')
  const local=fs.existsSync(config)?JSON.parse(fs.readFileSync(config,'utf8').replace(/^\uFEFF/,'')):{}
  const base=process.env.ENGRENAGENS_REVIEW_URL||local.url||'http://localhost:8794/'
  const url=base+'?emulator=dolphin#features/steps'
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  await page.goto(url,{waitUntil:'domcontentloaded'})
  await page.waitForFunction(()=>row?.feature==='campaign' && row.logos && row.clock &&
    !sourceGap && [ps,ref].every(v=>v.readyState>=2 && !v.seeking))
  const info=await page.evaluate(()=>({clip:row.clip,time:ps.currentTime,first:row.clock[0][1],
    audio:$('mixAudio').options[1].textContent,logo:row.logos,preview:!!document.querySelector('.sessionPreview')}))
  console.log(info)
  assert.match(info.clip,/gamecube\/.*-campaign-/)
  assert.equal(info.preview,false)
  assert.ok(Math.abs(info.time-info.first)<.04)
  assert.equal(info.audio,'GameCube · 100%')
  assert.ok(await page.locator('#gcPad').isVisible())
  const probes=await page.evaluate(()=>{
    const {gameplay,pad}=excerpts.campaign
    const first=gameplay[0]
    const keys={}
    for(const [tick,x,y,rx,ry,buttons] of pad){
      if(tick<first || tick>=gameplay[1])continue
      const frame=4985+2*(tick-first)
      for(const [key,on] of Object.entries({X:buttons&2,Z:buttons&128,A:buttons&1,
        L:tick-first>=514 && tick-first<550 && buttons&16,main:x||y,c:rx||ry})){
        if(on && !keys[key])keys[key]=frame
      }
    }
    return keys
  })
  assert.ok(probes.L && probes.X && probes.main && probes.c)
  for(const [name,frame] of [['microsoft',-384],['confirm',463],['opening',1575],
    ...Object.entries(probes),['inspect',7177],['impact',7327],['release',7401],['return',7423],['door',9111]]){
    await page.evaluate(n=>goToFrame(n),frame)
    await page.waitForFunction(()=>!sourceGap && [ps,ref].every(v=>v.readyState>=2 && !v.seeking))
    const sample=await page.evaluate(()=>({clip:row.clip,time:ps.currentTime,
      target:campaignTime(row.clock,referenceTime()).time,
      keys:[...$('gcPad').querySelectorAll('.held')].map(k=>k.dataset.key),
      axes:[...$('gcPad').querySelectorAll('.gcAxis')].map(k=>k.classList.contains('active'))}))
    console.log(name,frame,sample.time,sample.keys,sample.axes)
    assert.equal(sample.clip,info.clip)
    assert.ok(Math.abs(sample.time-sample.target)<.045)
    if(name==='main' || name==='c')assert.ok(sample.axes[+(name==='c')])
    else if(['inspect','impact'].includes(name))assert.ok(sample.keys.includes('Y'))
    else if(name==='confirm')assert.ok(sample.keys.includes('A'))
    else if(name.length===1)assert.ok(sample.keys.includes(name))
    else assert.ok(!sample.keys.includes('Y'))
  }
  const hash=info.clip.slice(-16,-4)
  const pinned=base+'?emulator=dolphin&take='+hash+'#features/steps'
  await page.goto(pinned+'@7177',{waitUntil:'domcontentloaded'})
  await page.waitForFunction(id=>row?.clock && !sourceGap && !ps.seeking && ps.readyState>=2 &&
    $('campaignChoice').value===id && $('gcPad').querySelector('[data-key="Y"].held'),hash)
  assert.equal(await page.evaluate(()=>row.clip),info.clip)
  await page.goto(pinned+'@7327',{waitUntil:'domcontentloaded'})
  await page.waitForFunction(()=>!sourceGap && !ps.seeking && ps.readyState>=2 && $('gcPad').querySelector('[data-key="Y"].held'))
  await page.locator('#play').click()
  await page.waitForFunction(()=>!ref.paused && !ps.paused && referenceTime()>7327/60+.2)
  await page.locator('#play').click()
  const raw=await page.evaluate(()=>takes.find(t=>campaignAttempt(t,'dolphin') &&
    t.key.includes('-gamecube-campaign-') && !campaignTake(t,'dolphin'))?.key)
  if(raw){
    await page.selectOption('#campaignChoice',raw.slice(-16,-4))
    await page.waitForFunction(()=>!row.clock && $('gcPad').hasAttribute('hidden') &&
      document.querySelector('.sessionPreview video')?.readyState>=2)
    await page.selectOption('#campaignChoice','')
    await page.waitForFunction(()=>row.clock && !$('gcPad').hasAttribute('hidden') && ps.readyState>=2)
    assert.equal(await page.evaluate(()=>row.clip),info.clip)
  }
  assert.deepEqual(errors,[])
}

async function main(){
  const browser=await chromium.launch({headless:true,channel:'chrome',args:['--no-proxy-server']})
  try{await check(await browser.newPage({viewport:{width:1440,height:920}}))}
  finally{await browser.close()}
}
main().catch(error=>{console.error(error);process.exitCode=1})
