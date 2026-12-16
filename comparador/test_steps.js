// Read-only integration test against the LAN library. Requires Chrome and playwright-core.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const fs=require('node:fs')
const path=require('node:path')

function reviewUrl(){
  const config=path.resolve(__dirname,'../settings/review.local.json')
  const explicit=process.argv[2]||process.env.ENGRENAGENS_REVIEW_URL
  if(explicit) return explicit
  const local=fs.existsSync(config)?JSON.parse(fs.readFileSync(config,'utf8').replace(/^\uFEFF/,'')):{}
  return local.url||'http://127.0.0.1:8794/'
}

async function review(page){
  const errors=[]
  page.on('pageerror',error=>errors.push(error.message))
  const url=reviewUrl()
  await page.goto(url+'#features/steps',{waitUntil:'domcontentloaded'})
  await page.waitForFunction(()=>row?.feature==='campaign' && row.clock?.length &&
    [ref,ps].every(v=>v.readyState>=2 && !v.seeking))
  assert.ok(await page.evaluate(()=>row.logos && !sourceGap && !campaignChoice.hidden &&
    ref.src.includes('fd6bc7fb1dd6') && ps.src.endsWith(row.clip) &&
    takes.some(t=>t.key===row.clip && standardPs1(t) && t.metrics.segment==='studios' && t.metrics.panelFrames>0) &&
    Math.abs(ref.currentTime-612/60)<.002 && Math.abs(ps.currentTime-row.clock[0][1])<.002 &&
    $('now').textContent==='00:00.000' && $('openTake').hash==='#footage/'+row.clip))
  await page.locator('#marks button').filter({hasText:'Microsoft Game Studios'}).click()
  await page.waitForFunction(()=>!ref.seeking && !ps.seeking && location.hash==='#features/steps@microsoft')
  assert.ok(await page.evaluate(()=>Math.abs(ref.currentTime-965/60)<.002 &&
    Math.abs(ps.currentTime-row.clock[1][1])<.002))
  await page.evaluate(()=>seek(row.start+19.65))
  await page.locator('#play').click()
  await page.waitForFunction(()=>!row.logos && ref.currentTime>8 && [ref,ps].every(v=>!v.paused))
  await page.locator('#play').click()
  assert.ok(await page.evaluate(()=>ref.src.includes('f4b3c5228738') && ps.src.includes('continuous-retail-campaign') &&
    $('openTake').hash==='#footage/'+row.clip && Math.abs(ps.currentTime-campaignTime(row.clock,ref.currentTime).time)<.08))
  await page.locator('#reset').click()
  await page.waitForFunction(()=>row.logos && !ref.seeking && !ps.seeking && Math.abs(ref.currentTime-612/60)<.002)
  await page.evaluate(()=>goToFrame(463))
  await page.waitForFunction(()=>!sourceGap && [ps,ref].every(v=>v.readyState>=2 && !v.seeking) && ps.currentTime<.002 &&
    Math.abs(ref.currentTime-463/60)<.002)
  await page.evaluate(()=>goToFrame(1571))
  await page.waitForFunction(()=>!sourceGap && !ref.seeking && !ps.seeking)
  assert.ok(await page.evaluate(()=>!row.logos && !sourceGap && !campaignChoice.hidden &&
    Math.abs(ref.currentTime-1571/60)<.002 &&
    Math.abs(ps.currentTime-campaignTime(row.clock,1571/60).time)<.08))
  assert.ok(await page.evaluate(()=>{
    const fast=takes.find(t=>campaignTake(t,'duckstation') && t.metrics.cpu===800)
    const standard=takes.find(t=>t.key===row.clip)
    const trace={...standard,metrics:{...standard.metrics,cameraTrace:true}}
    const expanded=takes.find(t=>campaignTake(t,'duckstation') && t.metrics.cpu===100 && t.metrics.ram===8)
    return standardPs1(standard) && standard.metrics.ram===2 && !standard.metrics.cameraTrace &&
      expanded && defaultCampaign('duckstation',[expanded,standard])===standard &&
      defaultCampaign('duckstation',[fast,expanded])===expanded &&
      defaultCampaign('duckstation',[trace,standard])===standard &&
      !!fast && defaultCampaign('duckstation',[fast,standard])===standard &&
      defaultCampaign('duckstation',[fast])===fast && campaignChoice.value===''
  }))
  const fastKey=await page.evaluate(()=>takes.find(t=>campaignTake(t,'duckstation') && t.metrics.cpu===800).key)
  await page.selectOption('#campaignChoice',fastKey.slice(-16,-4))
  await page.waitForFunction(key=>row.clip===key && !ps.seeking,fastKey)
  await page.evaluate(()=>goToFrame(studios.first))
  await page.waitForFunction(()=>row.logos && !ps.seeking && !ref.seeking && ps.readyState>=2)
  assert.ok(await page.evaluate(()=>takes.some(t=>t.key===row.clip && t.metrics.cpu===800 &&
    t.metrics.segment==='studios' && t.metrics.panelFrames>0)))
  await page.evaluate(()=>goToFrame(1571))
  await page.waitForFunction(key=>row.clip===key && !ps.seeking && !ref.seeking,fastKey)
  await page.selectOption('#campaignChoice','')
  await page.waitForFunction(()=>standardPs1(takes.find(t=>t.key===row.clip)) && !ps.seeking)
  assert.ok(await page.evaluate(()=>campaignTime(row.clock,9112/60).time!==null &&
    campaignTime(row.clock,9113/60).time===null))
  const coverage=await page.evaluate(()=>row.campaignRange.map(s=>s.first))
  assert.ok(coverage.includes(463))
  assert.equal(await page.locator('#coverage button').count(),coverage.length)
  for(const id of ['flycast','dolphin']){
    if(!await page.evaluate(id=>takes.some(t=>testSession(t,id)) && !takes.some(t=>campaignTake(t,id)),id))continue
    await page.locator('#tab-'+id).click()
    await page.waitForFunction(()=>document.querySelector('.sessionPreview video')?.readyState>=2)
    assert.ok(await page.evaluate(async()=>{
      const video=document.querySelector('.sessionPreview video')
      const before=ref.currentTime
      video.muted=true
      await video.play()
      await new Promise(resolve=>setTimeout(resolve,180))
      return ref.paused && ref.currentTime===before && video.currentTime>0 && $('coverage').hidden && !linked
    }))
  }
  await page.locator('#tab-duckstation').click()
  await page.waitForFunction(()=>!document.querySelector('.sessionPreview') && !sourceGap && !ps.seeking && ps.readyState>=2)
  const audioOptions=()=>page.locator('#mixAudio option').allTextContents()
  const psCpu=await page.evaluate(()=>takes.find(t=>t.key===row.clip).metrics.cpu)
  assert.deepEqual(await audioOptions(),['PC','PS1 · '+psCpu+'%'])
  const other=await page.evaluate(()=>campaignChoice.querySelector('optgroup[label="Testes e brutos"] option')?.value)
  if(other){
    await page.selectOption('#campaignChoice',other)
    assert.ok(await page.evaluate(()=>!row.clock && $('dualPad').hidden && location.search.includes('take=')))
    assert.deepEqual(await audioOptions(),['PC','PS1'])
    await page.selectOption('#campaignChoice','')
    assert.ok(await page.evaluate(()=>row.clock && !location.search.includes('take=')))
  }
  if(await page.evaluate(()=>takes.some(t=>campaignTake(t,'gopher64') && t.metrics.segment==='opening'))){
    await page.goto(url+'?emulator=gopher64#features/steps',{waitUntil:'domcontentloaded'})
    await page.waitForFunction(()=>row?.campaignRange && row.logos &&
      [ref,ps].every(v=>v.readyState>=2 && !v.seeking))
    assert.ok(await page.evaluate(()=>Math.abs(ref.currentTime-612/60)<.002 &&
      row.clip.startsWith('n64/') && row.clip.includes('-studios-') && !sourceGap &&
      Math.abs(ps.currentTime-row.clock[0][1])<.002 && $('openTake').hash==='#footage/'+row.clip))
    await page.locator('#marks button').filter({hasText:'Microsoft Game Studios'}).click()
    await page.waitForFunction(()=>!ref.seeking && !ps.seeking && !sourceGap)
    assert.ok(await page.evaluate(()=>Math.abs(ps.currentTime-row.clock[1][1])<.002))
    await page.evaluate(()=>goToFrame(463))
    await page.waitForFunction(()=>!row.logos && !ref.seeking && (row.menuButtons?!sourceGap && !ps.seeking:sourceGap))
    assert.deepEqual(await audioOptions(),['PC','Nintendo 64 · 100%'])
    assert.equal(await page.locator('#mix').getAttribute('aria-label'),'Opacidade do Nintendo 64')
    const controller=page.locator('#n64Pad')
    assert.ok(await controller.isVisible())
    if(await page.evaluate(()=>!!row.menuButtons)){
      assert.equal(await page.locator('#replayPhase').textContent(),'Menu · replay do N64')
      assert.ok(await page.evaluate(()=>row.clock[0][0]===463/60 && Math.abs(ps.currentTime)<.08))
      await page.evaluate(()=>goToFrame(830))
      await page.waitForFunction(()=>!ref.seeking && !ps.seeking && !sourceGap)
      assert.ok(await page.evaluate(()=>Math.abs(ps.currentTime-campaignTime(row.clock,830/60).time)<.08))
    }else assert.equal(await page.locator('#replayPhase').textContent(),'Antes da abertura')
    await page.evaluate(()=>goToFrame(2250))
    await page.waitForFunction(()=>row?.campaignRange && !sourceGap && ps.readyState>=2 && !ps.seeking)
    assert.equal(await page.locator('#audio').getAttribute('title'),'Ativar áudio · Nintendo 64 · 100%')
    assert.equal(await page.locator('#coverage button').count(),2)
    assert.ok(await controller.isVisible())
    assert.equal(await page.locator('#replayPhase').textContent(),'Abertura · sem comandos')
    assert.equal(await controller.locator('.active,.held').count(),0)
    assert.ok(await page.evaluate(()=>{
      const take=takes.find(t=>t.key===row.clip)
      const opening={...take,metrics:{...take.metrics,gameplay:null,segment:'opening'}}
      const full={...take,metrics:{...take.metrics,gameplay:{interest:{returned:1219}},segment:'campaign'}}
      return defaultCampaign('gopher64',[opening,full])===full
    }))
    assert.ok(await page.evaluate(()=>row.clip.startsWith('n64/') &&
      Math.abs(ps.currentTime-campaignTime(row.clock,ref.currentTime).time)<.1))
    await page.evaluate(()=>goToFrame(row.campaignRange.at(-1).stop))
    await page.waitForFunction(()=>sourceGap)
    // The first diagonal and a simultaneous mouse movement on the OBS track.
    await page.evaluate(()=>goToFrame(5119))
    assert.ok(await controller.isVisible())
    assert.ok(await controller.locator('.stick.active').count())
    assert.ok(await controller.locator('[data-key="C→"].held').count())
    const full=await page.evaluate(()=>!!row.n64Replay)
    assert.equal(await page.locator('#replayPhase').textContent(),full?'Campanha · N64 · 30 Hz':'Prévia do PC · 30 Hz')
    await page.evaluate(()=>goToFrame(5217))
    assert.ok(await controller.locator('[data-key="Z"].held').count())
    if(full){
      for(const [frame,held] of [[7175,false],[7177,true],[7327,true],[7401,false],[7423,false],[7504,false]]){
        await page.evaluate(n=>goToFrame(n),frame)
        await page.waitForFunction(()=>!sourceGap && !ref.seeking && !ps.seeking && ps.readyState>=2)
        assert.equal(!!await controller.locator('[data-key="↓"].held').count(),held,'N64 '+frame)
        assert.ok(await page.evaluate(n=>Math.abs(ps.currentTime-campaignTime(row.clock,n/60).time)<.1,frame))
      }
    }
    await page.locator('#tab-duckstation').click()
    assert.deepEqual(await audioOptions(),['PC','PS1 · '+psCpu+'%'])
    assert.ok(await controller.isHidden())
    assert.ok(await page.locator('#dualPad').isVisible())
    await page.locator('#tab-gopher64').click()
    assert.deepEqual(await audioOptions(),['PC','Nintendo 64 · 100%'])
    assert.ok(await controller.isVisible())
    await page.locator('#coverage button').last().click()
    await page.waitForFunction(()=>!sourceGap && ps.currentTime<.1)
    assert.equal(await controller.locator('.active,.held').count(),0)
  }
  if(await page.evaluate(()=>defaultCampaign('flycast')?.metrics?.studios===studios.pc)){
    await page.goto(url+'?emulator=flycast#features/steps',{waitUntil:'domcontentloaded'})
    await page.waitForFunction(()=>row?.campaignRange && row.logos &&
      [ref,ps].every(v=>v.readyState>=2 && !v.seeking))
    const controller=page.locator('#dcPad')
    assert.ok(await controller.isVisible())
    const clip=await page.evaluate(()=>row.clip)
    assert.match(clip,/^dc\/.*-dc-campaign-/)
    assert.ok(await page.evaluate(()=>Math.abs(ps.currentTime-row.clock[0][1])<.002 && !sourceGap &&
      !document.querySelector('.sessionPreview') && takes.find(t=>t.key===row.clip).metrics.audio))
    for(const [frame,key] of [[463,'A'],[6029,'L'],[7175,null],[7177,'Y'],[7327,'Y'],
                               [7401,null],[7423,null],[9112,null]]){
      await page.evaluate(n=>goToFrame(n),frame)
      await page.waitForFunction(()=>!sourceGap && !ref.seeking && !ps.seeking && ps.readyState>=2)
      assert.equal(await page.evaluate(()=>row.clip),clip)
      assert.equal(!!await controller.locator('[data-key="Y"].held').count(),key==='Y','Dreamcast '+frame)
      if(key)assert.ok(await controller.locator('[data-key="'+key+'"].held').count(),key+' '+frame)
      assert.ok(await page.evaluate(n=>Math.abs(ps.currentTime-campaignTime(row.clock,n/60).time)<.05,frame))
    }
    await page.locator('#tab-duckstation').click()
    assert.ok(await controller.isHidden())
  }
  await page.goto(url+'#features/steps-full@6562',{waitUntil:'domcontentloaded'})
  const ready=()=>page.waitForFunction(()=>row?.feature==='steps' &&
    [ref,ps,stock].every(v=>v.readyState>=2 && !v.seeking))
  await ready()
  assert.deepEqual(await audioOptions(),['PC','PS1 · 800%','PS1 · 100%'])
  assert.equal(await page.locator('#coverage button').count(),3)
  // Both sides of each half-open interval, including odd source frame 527.
  for(const [n,paired] of [[0,null],[3013,null],[3014,0],[3540,526],[3541,null],
    [3669,null],[3670,527],[6428,3285],[6429,null],[6561,null],[6562,3286],
    [8241,4965],[8242,null],[20656,null]]){
    await page.evaluate(n=>goToFrame(n),n)
    await ready()
    const state=await page.evaluate(()=>({
      time:ref.currentTime,followers:[ps,stock].map(v=>v.currentTime),
      gap:[ps,stock].every(v=>v.paused && getComputedStyle(v).visibility==='hidden')
    }))
    assert.ok(Math.abs(state.time-n/60)<.002,'OBS '+n)
    assert.equal(state.gap,paired===null,'Coverage '+n)
    if(paired!==null)assert.ok(state.followers.every(t=>Math.abs(t-paired/60)<.002),'PS1 '+n)
  }
  await page.locator('#audio').click()
  const muted=()=>page.evaluate(()=>[ref,ps,stock].map(v=>v.muted))
  assert.deepEqual(await muted(),[false,true,true])
  await page.locator('#marks button').filter({hasText:'Combate'}).click()
  await ready()
  assert.deepEqual(await muted(),[true,false,true])
  assert.ok(await page.locator('#dualPad .l2Button.held').count())
  await page.locator('#featureHint a').click()
  await page.waitForFunction(()=>location.hash==='#features/steps-cut@4370' && !row.segments)
  await ready()
  await page.selectOption('#referenceChoice','steps-full')
  await page.waitForFunction(()=>location.hash==='#features/steps-full@7646' && row.segments)
  await ready()
  for(const [speed,n,stop] of [['1',3500,3740],['2',6390,6730],['.5',6562,6622]]){
    await page.selectOption('#speed',speed)
    await page.evaluate(n=>goToFrame(n),n)
    await ready()
    await page.locator('#play').click()
    await page.waitForFunction(n=>ref.currentTime*60>=n,stop)
    await page.locator('#play').click()
    await ready()
    assert.ok(await page.evaluate(()=>[ps,stock].every(v=>Math.abs(v.currentTime-replayTime(ref.currentTime))<.002)))
  }
  assert.equal(await page.getByRole('tab').count(),4)
  assert.equal(await page.locator('#tab-psoxide').count(),0)
  assert.equal(await page.locator('[role=tab][aria-selected=true]').getAttribute('id'),'tab-duckstation')
  assert.ok(await page.locator('#title').isHidden())
  assert.ok(await page.locator('#pair').isHidden())
  assert.ok(await page.locator('#overlay').isHidden())
  assert.ok(await page.evaluate(()=>[...document.querySelectorAll('#platformTabs img')].every(img=>img.naturalWidth>0)))
  await page.keyboard.press('o')
  assert.ok(await page.locator('#blend').isHidden())
  await page.locator('#forward').click()
  await ready()
  assert.ok(await page.evaluate(()=>[ps,stock].every(v=>Math.abs(v.currentTime-replayTime(ref.currentTime))<.002)))
  await page.goto(url+'?ram=32#features/steps-cut@4728',{waitUntil:'domcontentloaded'})
  await ready()
  const selected=()=>page.locator('[role=tab][aria-selected=true]').getAttribute('id')
  const atDoor=()=>page.evaluate(()=>Math.abs(ref.currentTime-78.8)<.002)
  assert.equal(await selected(),'tab-duckstation')
  assert.equal(new URL(page.url()).search,'')
  assert.ok(await atDoor())
  assert.ok(await page.locator('#takeChoice').isVisible())
  await page.locator('#tab-duckstation').focus()
  for(const id of ['gopher64','flycast','dolphin']){
    await page.keyboard.press('ArrowRight')
    assert.equal(await selected(),'tab-'+id)
    assert.equal(new URL(page.url()).searchParams.get('emulator'),id)
    assert.ok(await atDoor())
    if(await page.evaluate(()=>!!row.replaySegments)){
      await page.waitForFunction(()=>ps.getAttribute('src')==='/footage/'+row.clip && ps.readyState>=2 && !ps.seeking)
      assert.ok(await page.evaluate(()=>!stock.hasAttribute('src') && $('dualPad').hidden &&
        !$('replayPad').hidden && !$('overlay').disabled && $('mixAudio').hidden &&
        Math.abs(ps.currentTime-721/30)<.002 && $('replayTick').textContent==='722 / 840'))
      continue
    }else{
      assert.ok(await page.locator('#empty').isVisible())
    }
    assert.ok(await page.evaluate(()=>!ps.hasAttribute('src') && !stock.hasAttribute('src') &&
      $('dualPad').hidden && $('stockPad').hidden && $('overlay').disabled && $('mixAudio').hidden))
  }
  await page.reload({waitUntil:'domcontentloaded'})
  await page.waitForFunction(()=>row?.feature==='steps' && takes.length && ref.readyState>=2 && !ref.seeking)
  assert.equal(await selected(),'tab-dolphin')
  assert.ok(await atDoor())
  await page.locator('#tab-dolphin').press('Home')
  await ready()
  assert.equal(await selected(),'tab-duckstation')
  assert.equal(new URL(page.url()).search,'')
  await page.selectOption('#takeChoice','walk-clean')
  await page.waitForFunction(()=>[ps,stock].every(v=>v.src.includes('-clean-') && v.readyState>=2 && !v.seeking))
  await page.locator('#tab-dolphin').click()
  await page.locator('#tab-duckstation').click()
  await ready()
  assert.ok(await atDoor())
  assert.equal(await page.locator('#takeChoice').inputValue(),'walk-clean')
  await page.evaluate(()=>seek(65))
  await page.locator('#play').click()
  await page.waitForFunction(()=>ref.currentTime>65.2)
  await page.waitForFunction(()=>ref.currentTime>65.6 && [ps,stock].every(v=>v.src.includes('-clean-')&&!v.paused))
  await page.locator('#play').click()
  await ready()
  assert.ok(await page.evaluate(()=>[ps,stock].every(v=>Math.abs(v.currentTime-ref.currentTime)<.002)))
  // An input-only diagnostic or the withdrawn scene must never unlock a tab.
  assert.ok(await page.evaluate(()=>takes.every(t=>!t.key.includes('Z-n64-steps-v1-') ||
    (t.diagnostic && !playableTake(t,'gopher64')))))
  assert.ok(await page.evaluate(()=>Object.entries(excerptGroups).every(([emulator,group])=>{
    const key=group+'/20261216-181854Z-'+group+'-steps-1234-123456789abc.mp4'
    const metrics={key,emulator,scene:'steps-100872-1986-116-Dom-480-41-10-723-105',
      track:'2216468728',state:'3067241926',ticks:840,cpu:100,ram:4}
    return playableTake({key,metrics},emulator) &&
      !playableTake({key},emulator) && !playableTake({key,metrics,diagnostic:true},emulator) &&
      !playableTake({key,metrics:{...metrics,scene:'retail'}},emulator)
  })))
  if(await page.evaluate(()=>takes.some(t=>playableTake(t,'gopher64'))))await checkNintendo64(page,url)
  assert.deepEqual(errors,[])
  console.log('OBS and platform tabs · boundaries, controls, audio, speed, tabs and clocks passed')
}

async function checkNintendo64(page,url){
  await page.goto(url+'?emulator=gopher64#features/steps-cut@4728',{waitUntil:'domcontentloaded'})
  const ready=()=>page.waitForFunction(()=>row?.replaySegments &&
    [ref,ps].every(v=>v.readyState>=2 && !v.seeking))
  await ready()
  assert.ok(await page.evaluate(()=>playableTake(takes.find(t=>t.key===row.clip),'gopher64') && ps.duration===28 &&
    Math.abs(ps.currentTime-721/30)<.002 && $('openTake').hash==='#footage/'+row.clip))
  assert.ok(await page.locator('#n64Pad').isVisible())
  assert.ok(await page.locator('#replayCount').isVisible())
  await page.locator('#audio').click()
  assert.ok(await page.evaluate(()=>!ref.muted && ps.muted && $('mixAudio').hidden))
  assert.ok(await page.locator('#overlay').isHidden())
  const checkFrame=async(n,target)=>{
    await page.evaluate(n=>goToFrame(n),n)
    await ready()
    const state=await page.evaluate(()=>({
      absent:sourceGap && ps.paused && getComputedStyle(ps).visibility==='hidden',
      time:ps.currentTime
    }))
    assert.equal(state.absent,target===null,'N64 coverage '+n)
    if(target!==null)assert.ok(Math.abs(state.time-target/60)<.002,'N64 time '+n)
  }
  await checkFrame(3285,null)
  await checkFrame(3286,0)
  await checkFrame(4965,1679)
  await checkFrame(4728,1442)
  await page.selectOption('#referenceChoice','steps-full')
  await page.waitForFunction(()=>location.hash==='#features/steps-full@8004' && row.segments)
  await ready()
  assert.equal(await page.locator('#coverage button').count(),1)
  await checkFrame(6561,null)
  await checkFrame(6562,0)
  await checkFrame(8241,1679)
  await checkFrame(8242,null)
  await checkFrame(8004,1442)
  await page.locator('#tab-duckstation').click()
  await ready()
  assert.equal(await page.locator('#coverage button').count(),3)
  assert.ok(await page.evaluate(()=>$('replayPad').hidden && !$('dualPad').hidden &&
    !$('mixAudio').hidden && Math.abs(ps.currentTime-78.8)<.002))
}

async function main(){
  const browser=await chromium.launch({headless:true,channel:'chrome',args:['--no-proxy-server']})
  try{await review(await browser.newPage({viewport:{width:1440,height:920}}))}
  finally{await browser.close()}
}
main().catch(error=>{console.error(error);process.exitCode=1})
