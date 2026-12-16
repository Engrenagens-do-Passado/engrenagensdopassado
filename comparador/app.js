'use strict'
const $ = id => document.getElementById(id)
const paths = {
  search:'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0m-2 5 6 6',
  link:'M10 13a4 4 0 0 0 6 0l4-4a4.24 4.24 0 0 0-6-6l-2 2m2 6a4 4 0 0 0-6 0l-4 4a4.24 4.24 0 1 0 6 6l2-2',
  keyboard:'M2 5h20v14H2zM6 9h.1m4 0h.1m4 0h.1m4 0h.1M6 12h.1m4 0h.1m4 0h.1m4 0h.1M8 15h8',
  prev:'M15 5l-7 7 7 7', next:'M9 5l7 7-7 7',
  edit:'M4 16 17 3l4 4L8 20l-5 1zM14 6l4 4',
  pair:'M2 4h8v16H2zM14 4h8v16h-8z',layers:'M2 8 12 3l10 5-10 5zM2 12l10 5 10-5M2 16l10 5 10-5',
  film:'M2 4h20v16H2zM7 4v16M17 4v16M2 9h5m10 0h5M2 15h5m10 0h5M7 12h10',
  play:'M6 4v16l14-8z',pause:'M6 5h4v14H6zM14 5h4v14h-4z',
  back:'M5 5v14M19 5v14L9 12z',forward:'M19 5v14M5 5v14l10-7z',
  repeat:'M17 2l4 4-4 4m4-4H7a4 4 0 0 0-4 4m4 12-4-4 4-4m-4 4h14a4 4 0 0 0 4-4',
  reset:'M3 4v6h6M3 10a9 9 0 1 1 2 8',plus:'M12 4v16M4 12h16',minus:'M4 12h16',
  muted:'M3 9h4l5-5v16l-5-5H3zM16 9l6 6m0-6-6 6',
  audio:'M3 9h4l5-5v16l-5-5H3zM16 8q4 4 0 8m3-11q7 7 0 14',
  folder:'M2 19V5h8l3 3h9v11zM2 11h20',
  cut:'M9 6a3 3 0 1 1-6 0 3 3 0 0 1 6 0M9 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0M8 8l13 13M8 16l13-13',
  note:'M5 3h14v13l-5 5H5zM14 21v-5h5M9 8h6m-6 4h6',
  close:'M5 5l14 14M5 19 19 5'
}
function icon(name) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg','svg')
  for (const [k,v] of Object.entries({width:18,height:18,viewBox:'0 0 24 24',fill:'none',stroke:'currentColor',
    'stroke-width':1.75,'stroke-linecap':'round','stroke-linejoin':'round','aria-hidden':'true'})) svg.setAttribute(k,v)
  const path = document.createElementNS(svg.namespaceURI,'path')
  path.setAttribute('d',paths[name])
  svg.append(path)
  return svg
}
document.querySelectorAll('[data-icon]').forEach(el=>{
  if (!el.textContent && el.title) el.setAttribute('aria-label',el.title)
  el.prepend(icon(el.dataset.icon))
})
function symbol(id,name,label) {
  $(id).title = label
  $(id).setAttribute('aria-label',label)
  $(id).replaceChildren(icon(name))
}
const ref=$('ref'), ps=$('ps1'), stock=$('stock'), bar=$('timeline'), dialog=$('dialog')
const longplayFrame=1001/30000
let frame=longplayFrame
function reference(src,t){
  if(ref.getAttribute('src')?.split('#')[0]!==src){
    ref.src=src+'#t='+t
    ref.defaultPlaybackRate=ref.playbackRate=+$('speed').value
  }
}
// Absolute zero-based frames of the reference. Edits and splits only change
// which target contains a given frame. Seek slightly inside its display time.
const checkpoints=[
  [945,'Título'],[1012,'Entrada do menu'],[1014,'Caveira'],[1031,'Menu estável'],[1055,'Clarão'],
  [1093,'Faísca'],[1100,'Rastro'],[1130,'Campanha'],
  [1151,'Faísca'],[1157,'Rastro'],[1170,'Novo jogo'],
  [1201,'Clarão'],[1207,'Entrada do painel'],[1230,'Casual'],[1260,'Hardcore'],
  [1276,'Insane'],[1282,'Volta a Casual'],[1294,'Começo da carga'],[1300,'Engrenagem'],
  [1570,'Tela preta'],[1647,'Plano inicial'],[1724,'Título do ato'],
  [1955,'Grades'],[2203,'Clarão'],[2340,'Porta'],[2559,'Chão'],
  [2623,'Entrada'],[2827,'Giro de câmera'],[3090,'Diálogo'],
  [3217,'Escurecimento'],[3284,'Retorno ao jogo']
]
const frameTime=n=>n*frame+.001
// Independent longplay excerpts. The route is timed by tools/capture.py.
let excerpts
const featureRoute=hash=>/^#features(?:\/|@|$)/.test(hash)
const showingFeatures=()=>featureRoute(location.hash)
const clockTime=t=>row?.feature?Math.max(0,t-row.start):t
// The previous OBS take supplies the studio films. The campaign clock keeps
// the original menu, opening, keyboard and gameplay frame numbers.
function referenceTime(){
  return row?.logos?row.start+ref.currentTime-studios.epic/60:ref.currentTime
}
let visibleMarks=[]
// Keep both clocks in source frames. Half-open ranges prevent a pause or
// a loading screen from shifting every subsequent input, cue and sample.
function sourceSegments(source){
  let clip=0
  return source.ranges.map(([first,stop])=>{
    const segment={first,stop,clip}
    clip+=stop-first
    return segment
  })
}
function referenceFrame(clip){
  const segment=row.segments?.findLast(s=>s.clip<=clip)
  return segment?segment.first+clip-segment.clip:clip
}
function replayTime(t,segments=row.segments){
  if(!segments)return t-row.start
  const n=t*60
  const segment=segments.find(s=>n>=s.first && n<s.stop)
  return segment?(segment.clip+n-segment.first)/60:null
}
function coverage(){
  const track=$('coverage')
  track.replaceChildren()
  const segments=row.campaignRange||row.replaySegments||row.segments
  track.hidden=!segments || row.clip===''
  for(const {first,stop} of segments||[]){
    const button=document.createElement('button')
    button.title=(row.replaySegments||row.campaignRange?row.consoleName:'PS1')+' · '+stamp(clockTime(first/60))+' – '+stamp(clockTime(stop/60))
    button.setAttribute('aria-label',button.title)
    const origin=row.campaignRange?row.start:0
    button.style.left=100*(first/60-origin)/(end-origin)+'%'
    button.style.width=100*(stop-first)/60/(end-origin)+'%'
    button.onclick=()=>goToFrame(first)
    track.append(button)
  }
}
function showMarks() {
  const marks=$('marks')
  const cues=row.feature && excerpts[row.feature].cues
  coverage()
  visibleMarks=row.feature?cues.map(([tick,label])=>[referenceFrame(Math.round((row.start+tick/30)/frame)),label]):
    checkpoints.filter(([n])=>frameTime(n)>=row.start && frameTime(n)<end)
  marks.hidden=!visibleMarks.length
  marks.replaceChildren()
  for(const [n,label] of visibleMarks) {
    const button=document.createElement('button')
    const time=document.createElement('time')
    time.textContent=stamp(clockTime(n*frame))
    button.title=n<0?label:'Quadro '+n+' · '+label
    button.dataset.frame=n
    button.append(time,label)
    button.onclick=()=>goToFrame(n)
    marks.append(button)
  }
  if(row.id==='intro'||row.id==='control'){
    const steps=document.createElement('button')
    steps.textContent='Abertura e primeiros passos · PC e PS1'
    steps.onclick=()=>{location.hash='#features/steps@0'}
    marks.append(steps)
    marks.hidden=false
  }
}
function goToFrame(n) {
  pause()
  seek(frameTime(n))
  const anchor=row.feature==='campaign' && n===studios.first?'epic':
    row.feature==='campaign' && n===studios.second?'microsoft':n
  history.replaceState(null,'','#'+row.id+'@'+anchor)
}
function jump(direction) {
  const list=direction>0?visibleMarks:visibleMarks.slice().reverse()
  const next=list.find(([n])=>(frameTime(n)-referenceTime())*direction>.002)
  if(next) goToFrame(next[0])
}
function openLink() {
  const [id,num]=location.hash.slice(1).split('@')
  const n=Number(num)
  // Frame links stay valid even if another reviewer has divided the target.
  if(Number.isSafeInteger(n) && frameTime(n)>=doc.rows[0].start && frameTime(n)<doc.duration) {
    const target=doc.rows.findLast(r=>r.start<=frameTime(n))
    if(row?.id!==target.id) select(target.id,frameTime(n))
    goToFrame(n)
  } else select(id||doc.rows[0].id)
}
let doc, row, end, running=false, buffering=false, loop=true, linked=false
let localURL='', onlyLinked=false, timer, anim, busy=false
const clamp=(n,a,b)=>Math.min(b,Math.max(a,n))
const pressed=(id,value)=>$(id).setAttribute('aria-pressed',String(value))
const stamp=(t,ms=true)=>{
  const n=Math.round(t*1000)
  const part=v=>String(Math.floor(v)).padStart(2,'0')
  return (n>=3600000?part(n/3600000)+':':'')+part(n/60000%60)+':'+part(n/1000%60)+(ms?'.'+String(n%1000).padStart(3,'0'):'')
}
function notice(s) {
  $('notice').textContent=s
  $('notice').hidden=false
  clearTimeout(timer)
  timer=setTimeout(()=>$('notice').hidden=true,4500)
}
function connection(s,ok=true) {
  $('connection').textContent=s
  $('connection').classList.toggle('ok',ok)
}
function renderList(scroll=false) {
  const nav=$('list'), fragment=document.createDocumentFragment()
  const norm=s=>s.toLowerCase().normalize('NFD').replace(/\p{Diacritic}/gu,'')
  const search=norm($('search').value.trim())
  let group='',count=0,selected
  for (const r of doc.rows) {
    if (onlyLinked && !r.clip || !norm(r.title+' '+r.group+' '+stamp(r.start)).includes(search)) continue
    if (group!==r.group) {
      const h=document.createElement('h3')
      h.textContent=group=r.group
      fragment.append(h)
    }
    const btn=document.createElement('button'), img=new Image(), title=document.createElement('span')
    img.alt=''
    img.loading='lazy'
    img.src='/thumbs/'+r.thumb+'.jpg'
    title.textContent=r.title
    const time=document.createElement('time')
    time.textContent=stamp(r.start)
    title.append(time)
    btn.append(img,title)
    btn.title=r.title+(r.clip?' · '+r.clip:'')
    btn.dataset.id=r.id
    if (r.clip) btn.append(icon('link'))
    if (r.id===row.id) {
      btn.setAttribute('aria-current','true')
      selected=btn
    }
    btn.onclick=()=>select(r.id)
    fragment.append(btn)
    count++
  }
  if (!count) {
    const msg=document.createElement('p')
    msg.textContent='Nenhum alvo encontrado.'
    fragment.append(msg)
  }
  $('count').textContent=count
  nav.replaceChildren(fragment)
  if (selected && scroll) {
    const box=selected.getBoundingClientRect(), pane=nav.getBoundingClientRect()
    if (box.top<pane.top || box.bottom>pane.bottom) nav.scrollTop+=box.top-pane.top-40
  }
}
function renderTarget(i,scroll) {
  row=doc.rows[i]
  end=doc.rows[i+1]?.start??doc.duration
  $('title').textContent=row.title
  $('note').textContent=row.note
  $('prev').disabled=i===0
  $('next').disabled=i===doc.rows.length-1
  bar.min=row.start
  bar.max=end
  $('start').textContent=stamp(row.start)
  $('end').textContent=stamp(end)
  renderList(scroll)
  showMarks()
}
function clipURL(data,name) {
  if (!name || !data.clips.includes(name)) return ''
  const version=data.clipVersions?.[name]
  return '/media/'+encodeURIComponent(name)+(version?'?v='+encodeURIComponent(version):'')
}
function select(id,at) {
  pause()
  renderTarget(Math.max(0,doc.rows.findIndex(r=>r.id===id)),true)
  history.replaceState(null,'','#'+row.id)
  capture(clipURL(doc,row.clip),row.clip)
  // Park after the transition. Reset still replays it from the original cut.
  const stable={menu:1031,campaign:1130,newgame:1170,difficulty:1230,loading:1300}
  const parked=frameTime(stable[row.id])
  const initial=at??(parked>=row.start && parked<end ? parked : row.start)
  // Load at the requested frame, including on a cold start before metadata.
  reference('/media/reference.mp4',initial)
  seek(initial)
  if (innerWidth<=860) window.scrollTo(0,0)
}
function move(delta) {
  if(row.feature)return
  const next=doc.rows[doc.rows.indexOf(row)+delta]
  if (next) select(next.id)
}
function mode(over) {
  $('stage').classList.toggle('over',over)
  pressed('pair',!over)
  pressed('overlay',over)
  $('blend').hidden=!over
  ps.style.opacity=over?$('mix').value/100:1
}
const technical=name=>/^dev8(?:-[a-f0-9]{16})?\.mp4$/.test(name)
function clearSession(){
  const preview=ps.parentElement.querySelector('.sessionPreview')
  if(preview){
    preview.querySelector('video').pause()
    preview.remove()
  }
}
function capture(src,name) {
  clearSession()
  if (localURL && localURL!==src) URL.revokeObjectURL(localURL)
  localURL=src.startsWith('blob:')?src:''
  linked=!!src
  ps.pause()
  if (linked) ps.src=src
  else ps.removeAttribute('src')
  ps.load()
  ps.playbackRate=ref.playbackRate
  ps.hidden=!linked
  $('empty').hidden=linked
  $('empty').querySelector('strong').textContent=row?.feature?'Sem gravação de locomoção':'Sem captura de PS1'
  $('outside').hidden=true
  $('details').textContent=localURL?'Prévia local':!linked?'Pendente':technical(name)?'Teste técnico · 8 MiB · 60 fps':'Captura'
  $('clipname').textContent=!localURL && technical(name)?name+' · Teste técnico':name
  $('overlay').disabled=!linked
  $('overlay').title=linked?'Sobrepor os vídeos':'Vincule uma captura para sobrepor'
  if (!linked) mode(false)
  for (const id of ['offset','plus','minus']) $(id).disabled=!linked
  $('offset').value=(row?.offset??0).toFixed(3)
  syncAudio()
}
let holding=false, pendingTakes=false
function sync(force=false) {
  if(!row)return
  // The reference, marks and controls retain their original OBS clock.
  const segments=row.campaignRange||row.replaySegments||row.segments
  const now=referenceTime()
  const clock=row.clock && campaignTime(row.clock,now)
  const elapsed=clock?clock.time:replayTime(now,segments)
  const gap=linked && elapsed===null
  const next=gap && segments?.find(s=>s.first>now*60)
  if(gap!==sourceGap){
    sourceGap=gap
    $('stage').classList.toggle('gap',gap)
    for(const id of ['outside','stockOutside'])$(id).hidden=!gap
    $('outside').textContent='Fora da captura'
    syncAudio()
  }
  if(gap){
    const platform=row.consoleName||'PS1'
    const message=next?platform+' a partir de '+stamp(clockTime(next.first/60)):'Fim da captura do '+platform
    for(const id of ['outside','stockOutside']){
      $(id).hidden=false
      if($(id).textContent!==message)$(id).textContent=message
    }
  }
  // Wake the muted PS1 decoders under the last part of the OBS gap. This
  // absorbs audio device startup time before the first visible scanout.
  const preroll=next && next.clip>0 && running && next.first/60-now<=1
  const t=preroll?next.clip/60-(next.first/60-now):
    elapsed+(localURL?+$('offset').value:row.offset)
  const followers=[]
  let hold=false
  for(const video of [ps,stock]){
    if(!linked || !video.getAttribute('src'))continue
    if(gap && !preroll){
      video.pause()
      const parked=next && Math.max(0,next.clip/60-1)
      if(next && video.readyState && !video.seeking && Math.abs(video.currentTime-parked)>.001)
        video.currentTime=parked
      continue
    }
    if(!video.readyState)continue
    const outside=t<-.001 || t>=video.duration+(row.feature ? .05 : 0)
    if(video===ps && !gap)$('outside').hidden=!outside
    const target=clamp(t,0,Math.max(0,video.duration-.001))
    const error=target-video.currentTime
    const drift=Math.abs(error)
    const limit=running && row.recorded ? .25 : .09
    if((force && drift>.0005) || (!video.seeking && drift>limit))video.currentTime=target
    if(outside){video.pause();continue}
    // A slow seek must not send the other two videos racing ahead.
    if(!gap && row.recorded && (video.seeking || video.readyState<3 && !video.paused))hold=true
    const correction=running && !video.seeking && row.recorded && drift>.012 ?
      clamp(error*4,preroll ? -.25 : -.09,preroll ? .25 : .09) : 0
    const rate=ref.playbackRate*(clock?.rate??1)*(1+Math.round(correction*100)/100)
    if(Math.abs(video.playbackRate-rate)>.001)video.playbackRate=rate
    followers.push(video)
  }
  if(running && hold && !ref.seeking){
    holding=true
    ref.pause()
  }else if(running && holding && !hold){
    holding=false
    playReference()
  }
  for(const video of followers){
    if(!running || buffering || ref.seeking || ref.paused || hold)video.pause()
    else if(video.paused)video.play().catch(e=>{if(e.name!=='AbortError')pause()})
  }
}
function display(t) {
  const elapsed=replayTime(t)
  if(row.feature && elapsed!==null)displayPads(elapsed)
  if(row.feature && excerpts[row.feature]?.keyboard){
    const frame=Math.floor(t*60+1e-5)
    const mask=row.logos?0:excerpts[row.feature].keyboard.findLast(([at])=>at<=frame)?.[1]??0
    pcSwitches.forEach((key,i)=>key.classList.toggle('down',!!(mask&(1<<i))))
    if(elapsed===null)pcKeys.querySelector('b').style.transform=''
  }
  if(row.recorded)displayMetrics(elapsed??-1)
  const current=Math.floor(t/frame)
  // Show the frame timestamp while parked at a checkpoint.
  const shown=Math.abs(t-frameTime(current))<.00001 ? current*frame : t
  const selected=row.feature?(elapsed===null?null:visibleMarks.findLast(([n])=>n<=current)?.[0]):current
  for (const button of $('marks').children) {
    const active=Number(button.dataset.frame)===selected
    if (active!==button.hasAttribute('aria-current')) {
      if (active) button.setAttribute('aria-current','true')
      else button.removeAttribute('aria-current')
    }
  }
  bar.value=t
  bar.style.setProperty('--fill',100*(t-row.start)/(end-row.start)+'%')
  $('now').textContent=stamp(clockTime(shown))
  bar.setAttribute('aria-valuetext',stamp(clockTime(shown)))
  $('split').disabled=t<row.start+.1 || t>end-.1
}
function seek(t) {
  if(location.hash.includes('@')) history.replaceState(null,'','#'+row.id)
  t=clamp(t,row.start,end)
  if(row.feature==='campaign'){
    const logos=t<studios.menu/60
    const changed=logos!==row.logos
    row.logos=logos
    const at=logos?studios.epic/60+t-row.start:t
    if(changed)reference('/footage/'+(logos?studios.pc:excerpts.campaign.video),at)
    ref.currentTime=at
    if(changed)showCampaign()
  }else ref.currentTime=t
  display(t)
  sync(true)
}
function pause() {
  running=false
  buffering=false
  holding=false
  cancelAnimationFrame(anim)
  ref.pause()
  ps.pause()
  stock.pause()
  symbol('play','play','Reproduzir')
  if(pendingTakes && showingFeatures() && row?.feature)featureTake()
}
function tick() {
  if (!running) return
  if(row.logos && referenceTime()>=studios.menu/60){
    seek(studios.menu/60)
    playReference()
  }else if (referenceTime()>=end || ref.ended) {
    if (!loop) {
      pause()
      seek(end)
      return
    }
    seek(row.start)
    if (ref.paused) playReference()
  }
  display(clamp(referenceTime(),row.start,end))
  sync()
  anim=requestAnimationFrame(tick)
}
function playReference() {
  ref.play().catch(e=>{
    if (e.name!=='AbortError') {
      pause()
      notice('Não foi possível reproduzir a referência.')
    }
  })
}
function toggle() {
  if (running) { pause(); sync(true); return }
  if(location.hash.includes('@')) history.replaceState(null,'','#'+row.id)
  if (referenceTime()>=end-.001) seek(row.start)
  running=true
  symbol('play','pause','Pausar')
  playReference()
  tick()
}
function step(n) {
  pause()
  const next=Math.floor(referenceTime()/frame+1e-6)+n
  seek(row.recorded?frameTime(next):referenceTime()+n*frame)
}
ref.onwaiting=()=>{buffering=true;ps.pause();stock.pause()}
ref.onplaying=()=>{buffering=false;sync()}
ref.onseeked=()=>{if(row) sync(true)}
ref.onerror=()=>notice('Falha ao abrir a referência. Confira a conexão com o Linux.')
ps.onloadedmetadata=()=>sync(true)
stock.onloadedmetadata=()=>sync(true)
stock.onerror=()=>{if(stock.getAttribute('src')){stockView(null,null);notice('Captura de 100% indisponível.')}}
ps.onerror=()=>{if(linked){pause();notice('Captura indisponível. Escolha um MP4 compatível.');capture('','')}}
$('pair').onclick=()=>mode(false)
$('overlay').onclick=()=>mode(true)
$('mix').oninput=()=>{
  const val=$('mix').value+'%'
  $('mix').style.setProperty('--fill',val)
  document.querySelector('output').textContent=val
  mode(true)
}
$('mix').style.setProperty('--fill','50%')
bar.oninput=()=>{pause();seek(+bar.value)}
$('play').onclick=toggle
$('back').onclick=()=>step(-1)
$('forward').onclick=()=>step(1)
$('reset').onclick=()=>{pause();seek(row.start)}
$('prev').onclick=()=>move(-1)
$('next').onclick=()=>move(1)
let soundOn=false,sourceGap=false
const sourceAudio=$('mixAudio')
const stockAudio=new Option('PS1 · 100%','stock')
function consoleLabels(name,cpu){
  sourceAudio.options[1].textContent=name+(cpu!=null?' · '+cpu+'%':'')
  const opacity='Opacidade do '+name
  $('blend').querySelector('label').textContent=opacity
  $('mix').setAttribute('aria-label',opacity)
}
function syncAudio(){
  const steps=['steps','campaign','door'].includes(row?.feature) && linked && !row.replaySegments
  sourceAudio.hidden=!steps
  if(stock.hasAttribute('src')){
    if(!stockAudio.parentNode)sourceAudio.append(stockAudio)
  }else if(stockAudio.parentNode){
    if(sourceAudio.value==='stock')sourceAudio.value='ps'
    stockAudio.remove()
  }
  const current=steps && !sourceGap?{ref,ps,stock}[sourceAudio.value]:ref
  for(const v of [ref,ps,stock])v.muted=!soundOn||v!==current
  const name=steps && !sourceGap?sourceAudio.selectedOptions[0].textContent:'referência'
  symbol('audio',soundOn?'audio':'muted',(soundOn?'Silenciar':'Ativar')+' áudio · '+name)
}
$('audio').onclick=()=>{soundOn=!soundOn;syncAudio()}
sourceAudio.onchange=()=>{soundOn=true;syncAudio()}
$('speed').onchange=()=>ref.playbackRate=ps.playbackRate=stock.playbackRate=+$('speed').value
$('loop').onclick=()=>pressed('loop',loop=!loop)
$('search').oninput=()=>renderList()
$('filter').onclick=()=>{pressed('filter',onlyLinked=!onlyLinked);renderList(true)}

async function save(action,data) {
  if (busy || row.feature) return
  busy=true
  const id=row.id, at=ref.currentTime
  $('save').disabled=true
  connection('Salvando…',false)
  try {
    const res=await fetch('/api/targets',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({revision:doc.revision,id,action,...data})})
    if (!res.ok) throw Error(res.status===409?'Outro dispositivo alterou os alvos. Feche a edição para atualizar.':
      'Confira os limites e os campos do alvo.')
    doc=await res.json()
    etag=''
    if (dialog.open && !$('save').hidden) dialog.close()
    if (id!==row.id) select(row.id,ref.currentTime)
    else if (action==='offset' || action==='note') {
      row=doc.rows.find(r=>r.id===id)
      $('note').textContent=row.note
      $('offset').value=row.offset.toFixed(3)
      sync(true)
    } else select(doc.selected,action==='split'?undefined:at)
    connection('Salvo no Linux')
  } catch(e) {
    connection('Não salvo',false)
    const msg=e instanceof TypeError?'Sem conexão com o Linux. Tente de novo.':e.message
    if (dialog.open) $('problem').textContent=msg
    else notice(msg)
    $('offset').value=row.offset.toFixed(3)
  } finally {
    busy=false
    $('save').disabled=false
  }
}
function offset(n) {
  if (!linked || !Number.isFinite(n)) return
  n=+clamp(n,-86400,86400).toFixed(3)
  if (localURL) {
    $('offset').value=n.toFixed(3)
    sync(true)
  } else save('offset',{offset:n})
}
$('minus').onclick=()=>offset(+$('offset').value-frame)
$('plus').onclick=()=>offset(+$('offset').value+frame)
$('offset').onchange=()=>offset(+$('offset').value)
function modal(title,html,submit,label='Salvar') {
  pause()
  sync(true)
  $('dialogtitle').textContent=title
  $('fields').innerHTML=html
  $('problem').textContent=''
  $('save').hidden=!submit
  $('save').textContent=label
  $('form').onsubmit=e=>{e.preventDefault();submit?.()}
  dialog.showModal()
}
$('close').onclick=()=>dialog.close()
$('notes').onclick=()=>{
  modal('Notas do alvo','<label>Observações<textarea id="memo" rows="6" maxlength="3000"></textarea></label>',
    ()=>save('note',{note:$('memo').value.trim()}))
  $('memo').value=row.note
  $('memo').focus()
}
$('edit').onclick=()=>{
  modal('Editar alvo','<label>Nome<input id="name" required maxlength="100"></label>'+
    '<label>Início em segundos<input type="number" id="from" required step=".001"></label>'+
    '<label>Fim em segundos<input type="number" id="to" required step=".001"></label>'+
    '<p>Os limites também ajustam os alvos vizinhos para manter a sequência contínua.</p>',
    ()=>save('edit',{title:$('name').value,start:+$('from').value,end:+$('to').value}))
  $('name').value=row.title
  $('from').value=row.start
  $('to').value=end
  $('from').disabled=row===doc.rows[0]
  $('to').disabled=end===doc.duration
}
$('split').onclick=()=>{
  const start=+ref.currentTime.toFixed(3)
  modal('Dividir alvo','<p>O novo trecho começa em '+stamp(start)+' e termina em '+stamp(end)+'. A captura atual fica no primeiro trecho.</p>'+
    '<label>Nome do novo alvo<input required maxlength="100" id="name"></label>',
    ()=>save('split',{title:$('name').value,start}),'Dividir')
  $('name').focus()
}
function clipOptions(names,selected) {
  const input=$('clips')
  input.dataset.inventory=JSON.stringify(names)
  input.replaceChildren(new Option('Sem captura',''))
  for(const name of names) input.add(new Option(technical(name)?name+' · Teste técnico · 8 MiB':name,name))
  if (selected && !names.includes(selected)) input.add(new Option(selected+' (indisponível)',selected))
  input.value=selected
}
$('change').onclick=$('link').onclick=()=>{
  modal('Vincular captura','<label>Arquivo no Linux<select id="clips"></select></label>'+
    '<p>O vínculo fica disponível na rede. Novos MP4 na pasta media do comparador aparecem aqui automaticamente.</p>'+
    '<label>Ou testar um MP4 deste dispositivo<input type="file" accept="video/mp4" id="file"></label>'+
    '<p>A prévia local e seu ajuste valem até trocar de alvo ou recarregar.</p>',()=>{
      const file=$('file').files[0]
      if (!file) return save('clip',{clip:$('clips').value})
      dialog.close()
      capture(URL.createObjectURL(file),file.name)
      $('offset').value='0.000'
    },'Aplicar')
  clipOptions(doc.clips,row.clip)
}
$('help').onclick=()=>modal('Atalhos de teclado',
  '<p>Espaço · Reproduzir ou pausar</p><p>← / → · Voltar ou avançar 1 segundo</p>'+
  '<p>Vírgula / ponto · Quadro anterior ou próximo</p>'+(row?.feature?'':'<p>↑ / ↓ · Alvo anterior ou próximo</p>')+
  '<p>[ / ] · Ponto anterior ou próximo</p>'+
  '<p>L · Repetir alvo</p>'+(row.feature?'':'<p>O · Alternar sobreposição</p>')+'<p>Esc · Fechar janela</p>')
document.addEventListener('keydown',e=>{
  if (showingTakes() || !row || dialog.open || e.ctrlKey || e.altKey || e.metaKey ||
      e.target.matches('input:not(#timeline),select,textarea') ||
      (e.target.matches('[role=tab]') && e.key===' ')) return
  const actions={' ':toggle,',':()=>step(-1),'.':()=>step(1),ArrowLeft:()=>{pause();seek(referenceTime()-1)},
    ArrowRight:()=>{pause();seek(referenceTime()+1)},ArrowUp:()=>move(-1),ArrowDown:()=>move(1),
    '[':()=>jump(-1),']':()=>jump(1),
    l:()=>$('loop').click(),o:()=>{if(linked && !row.feature)mode($('blend').hidden)}}
  const action=actions[e.key]
  if(action){e.preventDefault(); action()}
})
const player=$('player')
let takes=[], take, takeTag='', fetchingTakes=false, lastCompare='#intro'
const showingTakes=()=>location.hash==='#footage' || location.hash.startsWith('#footage/')
let review,featureAt=0
// A command is held until the next sample. OBS also carries actual PC inputs.
function axisName(x,y,camera){
  if(!x && !y)return camera?'Fixa':'Parado'
  const direction=Math.round(Math.atan2(x,y)*4/Math.PI)
  const headings=['Frente','Frente dir.','Direita','Trás dir.','Trás','Trás esq.','Esquerda','Frente esq.']
  const looking=['Cima','Cima dir.','Direita','Baixo dir.','Baixo','Baixo esq.','Esquerda','Cima esq.']
  return (camera?looking:headings)[(direction+8)%8]
}
function drawPad(id,xbox){
  const host=$(id)
  const shape=xbox?
    'M15 39 Q20 8 40 9 L64 12 Q80 6 96 12 L120 9 Q140 8 145 39 C154 69 155 91 141 92 Q133 93 113 69 Q80 62 47 69 Q27 93 19 92 C5 91 6 69 15 39Z':
    'M19 25 Q21 10 39 12 L121 12 Q139 10 141 25 L155 78 Q158 92 147 94 Q139 96 133 86 L116 66 Q105 76 94 64 L66 64 Q55 76 44 66 L27 86 Q21 96 13 94 Q2 92 5 78Z'
  const sticks=xbox?[[37,33],[101,55]]:[[55,58],[105,58]]
  const dpad=xbox?'56 55':'36 35'
  const button=(i,color,glyph)=>{
    const [x,y]=[[0,-11],[11,0],[0,11],[-11,0]][i]
    return '<g '+(!xbox && i===2?'class="crossButton" ':!xbox && i===3?'class="squareButton" ':'')+'transform="translate('+x+' '+y+')"><circle r="5.3" fill="#14171d" stroke="#545762"/>'+
      (xbox?'<text text-anchor="middle" y="2.8" fill="'+color+'" font-size="8" font-weight="700">'+glyph+'</text>':
      '<path d="'+glyph+'" fill="none" stroke="'+color+'" stroke-width="1.3"/>')+'</g>'
  }
  const faces=xbox?
    [['#f4ca56','Y'],['#ef765e','B'],['#90cb83','A'],['#7cbdfa','X']]:
    [['#75ccbf','M0 -3L3 2H-3Z'],['#ed7775','M-3 0a3 3 0 1 1 6 0a3 3 0 1 1 -6 0'],['#8ab0e8','M-2.5 -2.5L2.5 2.5M-2.5 2.5L2.5 -2.5'],['#eeb0cd','M-2.5 -2.5h5v5h-5Z']]
  host.innerHTML='<svg class="padArt" viewBox="0 0 160 100" aria-hidden="true">'+
    '<path d="M23 20L29 5Q40 1 50 6L52 18 M108 18L110 6Q120 1 131 5L137 20" fill="#434852" stroke="#747881"/>'+
    (xbox?'':'<g class="l2Button"><path d="M26 16L29 5Q40 1 50 6L51 14Z"/><text x="40" y="11" text-anchor="middle" font-size="8" font-weight="700">L2</text></g>')+
    (xbox?'':'<g class="r2Button"><path d="M134 16L131 5Q120 1 110 6L109 14Z"/><text x="120" y="11" text-anchor="middle" font-size="8" font-weight="700">R2</text></g>')+
    '<path d="'+shape+'" stroke="'+(xbox?'#ecece4':'#858894')+'" stroke-width="1.3" fill="'+(xbox?'#cbcdd0':'#464951')+'"/>'+
    '<g transform="translate('+dpad+')"><circle r="14" fill="#252932"/><path d="M-4 -11H4V-4H11V4H4V11H-4V4H-11V-4H-4Z" fill="#666c75" stroke="#888d96"/></g>'+
    '<g transform="translate(123 34)">'+faces.map(([c,g],i)=>button(i,c,g)).join('')+'</g>'+
    '<path class="selectButton" d="M59 31h7v4h-7z" fill="#1b1d24"/><path d="M93 30l8 3-8 3z" fill="#1b1d24"/>'+
    (xbox?'<circle cx="80" cy="29" r="8" fill="#525860" stroke="#f0f1ec"/><circle cx="80" cy="29" r="4" fill="#a0b694"/>':
      '<path d="M73 26h14v5H73zM73 45h14v5H73z" fill="#23262a"/><circle cx="80" cy="53" r="1.5" fill="#cb6765"/>')+
    sticks.map(([x,y])=>'<g transform="translate('+x+' '+y+')"><circle r="13.6" fill="#101216" stroke="#888b93"/>'+
      '<g class="stick"><circle r="9" stroke-width="1.7"/><circle r="5.8" fill="none" stroke="currentColor" opacity=".42"/></g></g>').join('')+
    '</svg><div class="padInfo"><strong>'+(xbox?'Xbox 360':'DualShock')+'</strong><span>'+(xbox?'Entrada estimada':'Comandos reproduzidos')+'</span>'+
    '<div>Movimento <b></b></div><div>Câmera <b></b></div></div>'
  const caps=host.querySelectorAll('.stick'), labels=host.querySelectorAll('b')
  return axes=>{
    for(let i=0;i<2;i++){
      const x=axes[1+2*i],y=axes[2+2*i]
      const cap=caps[i]
      cap.setAttribute('transform','translate('+(x*6/127)+' '+(-y*6/127)+')')
      cap.classList.toggle('active',!!(x||y))
      labels[i].textContent=axisName(x,y,i)
    }
  }
}
const controllers=[drawPad('xboxPad',true),drawPad('dualPad',false),drawPad('stockPad',false)]
const dualPads=[$('dualPad'),$('stockPad')]
const pcKeys=document.createElement('div')
pcKeys.className='pcKeys'
pcKeys.hidden=true
pcKeys.innerHTML='<div class="wasd"><kbd>Q</kbd><kbd>W</kbd><kbd>E</kbd><kbd>R</kbd>'+
  '<kbd>A</kbd><kbd>S</kbd><kbd>D</kbd><kbd>G</kbd><kbd>Shift</kbd><kbd>Espaço</kbd></div>'+
  '<div class="mouseKeys"><i></i><i></i><b></b></div>'
$('xboxPad').prepend(pcKeys)
const pcSwitches=pcKeys.querySelectorAll('kbd,i')
function controllerMode(obs){
  pcSwitches.forEach(key=>key.classList.remove('down'))
  for(const pad of dualPads){
    pad.querySelector('.crossButton').classList.remove('held')
    pad.querySelector('.l2Button').classList.remove('held')
    pad.querySelector('.r2Button').classList.remove('held')
    pad.querySelectorAll('.held').forEach(node=>node.classList.remove('held'))
    pad.querySelector('span').textContent=obs?'Eixos convertidos a 30 Hz':'Comandos reproduzidos'
  }
  pcKeys.hidden=!obs
  $('xboxPad').querySelector('.padArt').style.display=obs?'none':''
  $('xboxPad').querySelector('strong').textContent=obs?'Teclado e mouse':'Xbox 360'
  $('xboxPad').querySelector('span').textContent=obs?'Entrada gravada no PC':'Entrada estimada'
  lastAxes=undefined
}
const n64Stick=$('n64Pad').querySelector('.stick')
const n64Keys=$('n64Pad').querySelectorAll('[data-key]')
let lastAxes,lastGameplay,lastPhase,lastMenuButton
function dreamcastView(on){
  $('dcPad').toggleAttribute('hidden',!on)
  if(!on)return
  $('replayPad').hidden=false
  $('replayPad').querySelector('strong').textContent='Dreamcast'
  $('n64Buttons').hidden=false
  $('replayCount').hidden=true
  lastAxes=undefined
  displayPads(replayTime(referenceTime())??0)
}
function drawDreamcast(axes,active,elapsed,n){
  const pad=$('dcPad'),time=elapsed+row.start
  const at=campaignTime(row.clock,time).time
  const menu=row.menuButtons?.find(([t])=>at!==null && at>=t && at<t+1/30)?.[1]
  const [,x,y,rx,ry,keys]=active?axes:[0,0,0,0,0,0]
  const choice=n>=514 && n<550
  const held={A:menu==='A'||keys&1,X:keys&2,Y:keys&64,B:keys&128,
    L:keys&(choice?16:32),R:keys&(choice?32:16),'←':rx<0,'→':rx>0,'↑':ry>0,'↓':menu==='DOWN'||ry<0}
  pad.querySelectorAll('[data-key]').forEach(k=>k.classList.toggle('held',!!held[k.dataset.key]))
  const stick=pad.querySelector('.dcAxis'),scale=6/Math.max(127,Math.hypot(x,y))
  stick.setAttribute('transform','translate('+x*scale+' '+(-y*scale)+')')
  stick.classList.toggle('active',!!(x||y))
  $('n64Buttons').querySelector('b').textContent=Object.keys(held).filter(k=>held[k]).join(' + ')||'—'
  $('replayMove').textContent=active?axisName(x,y,false):'—'
  $('replayLook').textContent=active?axisName(rx,ry,true):'—'
  $('replayPhase').textContent=at===null?'Sem comandos':active?
    (choice?'Escolha · L / R':held.Y?'Inspecionar · Y':held.X?'Interagir · X':held.B?'Objetivos · B':'Replay · 30 Hz'):
    time<5?'Vinhetas':time<1158/60?'Menu':time<1567/60?'Carregamento':'Abertura'
}
function gameCubeView(on){
  $('gcPad').toggleAttribute('hidden',!on)
  if(!on)return
  $('replayPad').hidden=false
  $('replayPad').querySelector('strong').textContent='GameCube'
  $('n64Buttons').hidden=false
  $('replayCount').hidden=true
  lastAxes=undefined
  displayPads(replayTime(referenceTime())??0)
}
function drawGameCube(axes,active,elapsed,choosing){
  const pad=$('gcPad'), time=elapsed+row.start
  const [,x,y,rx,ry,buttons]=active?axes:[0,0,0,0,0,0]
  const at=campaignTime(row.clock,time).time
  const key=row.menuButtons?.find(([t])=>at!==null && at>=t && at<t+1/30)?.[1]
  const down={A:key==='A'||buttons&1,'↓':key==='DOWN',X:buttons&2,Y:buttons&64,Z:buttons&128,
    L:buttons&(choosing?16:32),R:buttons&(choosing?32:16)}
  pad.querySelectorAll('[data-key]').forEach(k=>k.classList.toggle('held',!!down[k.dataset.key]))
  pad.querySelectorAll('.gcAxis').forEach((stick,i)=>{
    const [a,b]=i?[rx,ry]:[x,y]
    const scale=(i?6:8)/Math.max(127,Math.hypot(a,b))
    stick.setAttribute('transform','translate('+a*scale+' '+(-b*scale)+')')
    stick.classList.toggle('active',!!(a||b))
  })
  $('n64Buttons').querySelector('b').textContent=Object.keys(down).filter(k=>down[k]).join(' + ')||'—'
  $('replayPhase').textContent=at===null?'Sem comandos':active?
    (choosing?'Escolha · L / R':down.Y?'Inspecionar · Y':down.X?'Interagir · X':down.Z?'Objetivos · Z':'Replay · 30 Hz'):
    time<5?'Vinhetas':time<1158/60?'Menu':time<1575/60?'Carregamento':'Abertura'
  $('replayMove').textContent=active?axisName(x,y,false):'—'
  $('replayLook').textContent=active?axisName(rx,ry,true):'—'
}
function n64View(on){
  dreamcastView(false)
  gameCubeView(false)
  const campaign=on && row.feature==='campaign'
  $('stage').classList.toggle('n64Campaign',campaign)
  $('n64Pad').toggleAttribute('hidden',!on)
  $('n64Buttons').hidden=!on
  $('replayCount').hidden=campaign
  if(!on)return
  $('replayPad').hidden=false
  $('replayPad').querySelector('strong').textContent=campaign?'Nintendo 64':'Replay · Nintendo 64'
  lastAxes=undefined
  displayPads(replayTime(referenceTime())??0)
}
// The harness records logical axes and actions, not physical N64 button events.
// Visualize the OBS conversion without implying input during a cutscene.
function drawN64(axes,active,phase,actions){
  const [,x,y,rx,ry]=active?axes:[0,0,0,0,0]
  const scale=8/Math.max(127,Math.hypot(x,y))
  n64Stick.setAttribute('transform','translate('+x*scale+' '+(-y*scale)+')')
  n64Stick.classList.toggle('active',!!(x||y))
  const down={...actions,'C←':rx<0,'C→':rx>0,'C↑':ry>0,'C↓':ry<0}
  for(const key of n64Keys)key.classList.toggle('held',active && !!down[key.dataset.key])
  $('n64Buttons').querySelector('b').textContent=active && Object.keys(down).filter(k=>down[k]).join(' + ') || '—'
  if(row.feature==='campaign'){
    $('replayPhase').textContent=phase
    $('replayMove').textContent=active?axisName(x,y,false):'—'
    $('replayLook').textContent=active?axisName(rx,ry,true):'—'
  }
}
function displayPads(elapsed){
  const {pad,gameplay}=excerpts[row.feature]
  const tick=Math.max(0,Math.floor(elapsed*30+1e-5))
  const axes=pad.findLast(sample=>sample[0]<=tick)
  const active=gameplay && tick>=gameplay[0] && tick<gameplay[1]
  if(row.replaySegments && active){
    const n=tick-gameplay[0]
    $('replayTick').textContent=(n+1)+' / '+(gameplay[1]-gameplay[0])
    $('replayPhase').textContent=n<202?'Primeiros passos':n<496?'Encontro':n<542?'Escolha da rota':n<745?'Combate':'Saída para o salão'
    $('replayMove').textContent=axes[1]+' / '+axes[2]
    $('replayLook').textContent=axes[3]+' / '+axes[4]
  }
  if(!$('dcPad').hasAttribute('hidden'))drawDreamcast(axes,active,elapsed,tick-gameplay[0])
  if(!$('gcPad').hasAttribute('hidden')){
    const n=tick-gameplay[0]
    drawGameCube(axes,active,elapsed,active && n>=514 && n<550)
  }
  const n64=!$('n64Pad').hasAttribute('hidden')
  const menu=n64 && row.feature==='campaign' && !row.logos && row.menuButtons &&
    elapsed+row.start>=studios.menu/60-1e-6 && elapsed+row.start<excerpts.campaign.opening/60
  const menuTime=menu?campaignTime(row.clock,elapsed+row.start).time:null
  const menuButton=menu && row.menuButtons.find(([t])=>menuTime>=t && menuTime<t+1/30)?.[1]
  const replayLabel=row.n64Replay && elapsed+row.start<row.clock.at(-1)[0]?
    'Campanha · N64 · 30 Hz':'Prévia do PC · 30 Hz'
  const phase=n64 && row.feature==='campaign'?
    (active?replayLabel:menu?'Menu · replay do N64':row.logos && elapsed+row.start>=row.clock[0][0]-1e-6 &&
      elapsed+row.start<row.clock.at(-1)[0]?'Vinhetas · sem comandos':
      row.logos || elapsed+row.start<row.clock[0][0]-1e-6?'Antes da abertura':
      row.campaignRange && elapsed+row.start<row.clock.at(-1)[0]?'Abertura · sem comandos':'Sem comandos'):''
  if(lastAxes===axes && active===lastGameplay && phase===lastPhase && lastMenuButton===menuButton)return
  lastMenuButton=menuButton
  lastAxes=axes
  lastGameplay=active
  lastPhase=phase
  for(const draw of controllers)draw(axes)
  if(row.recorded){
    const [,x,y,,,buttons,dx,dy]=axes
    const door=active && (row.feature==='door'||row.feature==='campaign')
    const look=door && !!(buttons&64), objectives=door && !!(buttons&128), use=door && !!(buttons&2)
    if(!excerpts[row.feature].keyboard){
      const held=[buttons&64,y>0,buttons&2,buttons&4,x<0,y<0,x>0,buttons&128,buttons&8,buttons&1,buttons&16,buttons&32]
      pcSwitches.forEach((button,i)=>button.classList.toggle('down',!!held[i]))
    }
    const dot=pcKeys.querySelector('b')
    dot.style.transform='translate('+clamp(dx*.25,-12,12)+'px,'+clamp(dy*.25,-12,12)+'px)'
    const cross=active && !!(buttons&1)
    // A left click normally maps to R2. The fork uses screen sides instead:
    // the Xbox shows LT under Combat on the left and RT under Training.
    const choosing=(row.feature==='steps'||door) && tick>=gameplay[0]+(door?514:496) && tick<gameplay[0]+550
    const aim=active && !!(buttons&(choosing?16:32))
    const fire=active && !!(buttons&(choosing?32:16))
    if(menu)drawN64([0,0,0,0,0],!!menuButton,phase,{A:menuButton==='A','↓':menuButton==='DOWN'})
    else if(n64)drawN64(axes,active,phase,{A:cross,B:use,L:buttons&8,Z:aim,R:fire,'↑':objectives,'↓':look})
    // The OBS keyboard track uses full stick travel. Show the requested gait
    // even while the animation blends or the character touches a wall.
    let gait='Eixos convertidos a 30 Hz'
    if(choosing)gait=aim?'Combate · L2':fire?'Treinamento · R2':'L2 Combate · R2 Treinamento'
    else if(use)gait='Abrir porta · Quadrado'
    else if(objectives)gait='Objetivo · Select'
    else if(look)gait='Olhar · R3'
    else if(fire)gait=aim?'Disparo · L2 + R2':'Disparo · R2'
    else if(aim)gait=(x||y)?'Caminhada em mira · L2':'Mira · L2'
    else if(active && (x||y)){
      if(cross)gait='Corrida abaixada · X'
      else gait=buttons&8?'Caminhada · L1':'Corrida normal'
    }
    for(const pad of dualPads){
      pad.querySelector('.crossButton').classList.toggle('held',cross)
      pad.querySelector('.l2Button').classList.toggle('held',aim)
      pad.querySelector('.r2Button').classList.toggle('held',fire)
      pad.querySelector('.squareButton').classList.toggle('held',use)
      pad.querySelector('.selectButton').classList.toggle('held',objectives)
      pad.querySelectorAll('.stick')[1].classList.toggle('held',look)
      pad.querySelector('span').textContent=gait
    }
    const label=$('xboxPad').querySelectorAll('.padInfo b')[1]
    if(!active)label.textContent='—'
  }
}
const counters=[$('metrics400'),$('metrics100')]
for(const host of counters){
  for(const title of ['FPS','RAM · KiB','Update · ms','Draw · ms']){
    const field=document.createElement('div')
    field.append(title,document.createElement('b'))
    host.append(field)
  }
}
function displayMetrics(seconds){
  for(const host of counters){
    if(host.hidden)continue
    const sample=host.track.findLast(v=>v[0]<=seconds*1000)
    if(host.sample===sample)continue
    host.sample=sample
    const ms=us=>(us/1000).toFixed(2).replace('.',',')
    const values=sample?[(sample[1]/10).toFixed(1).replace('.',','),sample[2],ms(sample[3]),ms(sample[4])]:Array(4).fill('—')
    host.querySelectorAll('b').forEach((cell,i)=>cell.textContent=values[i])
  }
}
function stockView(fast,normal){
  // A second capture may still be uploading. Never match the previous room
  // to the new one merely because their controller input hashes are equal.
  if(fast?.metrics?.track!==normal?.metrics?.track ||
     fast?.metrics?.scene!==normal?.metrics?.scene)normal=null
  const src=normal?'/footage/'+normal.key:''
  if((stock.getAttribute('src')||'')!==src){
    stock.pause()
    if(src)stock.src=src
    else stock.removeAttribute('src')
    stock.load()
    stock.playbackRate=ref.playbackRate
  }
  if(normal)$('stockTake').href='#footage/'+normal.key
  for(const id of ['stockCaption','stockScreen','stockPad'])$(id).hidden=!normal
  $('stage').classList.toggle('triple',!!normal)
  const cpu=fast?.metrics?.cpu??(/-obs-(steps|passage|door)800/.test(fast?.key)?800:400)
  const ram='8 MiB'
  if(fast)consoleLabels('PS1',cpu)
  $('psProfile').textContent=fast?'PS1 · '+cpu+'% · '+ram:'PS1'
  $('stockProfile').textContent='PS1 · 100% · '+ram
  stock.setAttribute('aria-label','DuckStation a 100%, '+ram)
  counters.forEach((host,i)=>{
    host.track=(i?normal:fast)?.metrics?.samples
    host.hidden=!host.track?.length
    host.sample=null
  })
  syncAudio()
  if(fast)displayMetrics(replayTime(ref.currentTime)??-1)
}
// A tab is a console/emulator pair. Panel variants belong to the emulator.
const platforms=[
  ['duckstation','PS1','DuckStation'],
  ['gopher64','Nintendo 64','Gopher64'],
  ['flycast','Dreamcast','Flycast'],
  ['dolphin','GameCube','Dolphin']
]
const platformTabs=$('platformTabs')
for(const [id,consoleName,emulator] of platforms){
  const tab=document.createElement('button')
  tab.type='button'
  tab.id='tab-'+id
  tab.value=id
  tab.setAttribute('role','tab')
  tab.setAttribute('aria-controls','stage')
  tab.setAttribute('aria-label',consoleName+' · '+emulator)
  const name=document.createElement('span')
  name.textContent=emulator
  const logo=document.createElement('img')
  logo.src='/logos/'+({duckstation:'ps1',gopher64:'n64',flycast:'dc',dolphin:'gc'})[id]+'.svg'
  logo.alt=''
  logo.width=logo.height=28
  const title=document.createElement('strong')
  title.textContent=consoleName
  tab.append(logo,title,name)
  tab.onclick=()=>{
    const url=new URL(location.href)
    url.searchParams.delete('ram')
    url.searchParams.delete('emulator')
    if(id!=='duckstation')url.searchParams.set('emulator',id)
    history.replaceState(null,'',url)
    featureTake()
    sync(true)
  }
  platformTabs.append(tab)
}
platformTabs.onkeydown=e=>{
  if(e.altKey || e.ctrlKey || e.metaKey)return
  const tabs=[...platformTabs.children]
  const i=tabs.indexOf(e.target)
  const next={Home:0,End:tabs.length-1,ArrowRight:(i+1)%tabs.length,
    ArrowLeft:(i+tabs.length-1)%tabs.length}[e.key]
  if(!Number.isInteger(next))return
  e.preventDefault()
  e.stopPropagation()
  const tab=tabs[next]
  tab.focus()
  tab.click()
}
const gameCubeTake=t=>/^gamecube\/\d{8}-\d{6}Z-gamecube-bastiao-\d{19}-[a-f0-9]{12}\.mp4$/.test(t.key)
function selectPlatform(available){
  const params=new URLSearchParams(location.search)
  const requested=params.get('emulator') || 'duckstation'
  if(params.get('ram')==='32'||requested==='psoxide'){
    const legacy=new URL(location.href)
    legacy.searchParams.delete('ram')
    if(requested==='psoxide')legacy.searchParams.delete('emulator')
    history.replaceState(null,'',legacy)
  }
  const tabs=[...platformTabs.children]
  const current=tabs.find(tab=>tab.value===requested) || tabs[0]
  for(const tab of tabs){
    const selected=tab===current
    tab.tabIndex=selected?0:-1
    tab.setAttribute('aria-selected',String(selected))
    const status=available[tab.value]?'Com gravação':'Sem gravação deste trecho'
    tab.title=tab.getAttribute('aria-label')+' · '+status
    tab.classList.toggle('pending',!available[tab.value])
    tab.setAttribute('aria-description',status)
  }
  if(platformTabs.scrollWidth>platformTabs.clientWidth){
    const area=platformTabs.getBoundingClientRect()
    const selected=current.getBoundingClientRect()
    platformTabs.scrollLeft+=Math.min(0,selected.left-area.left)+Math.max(0,selected.right-area.right)
  }
  $('stage').setAttribute('aria-labelledby',current.id)
  row.consoleName=platforms.find(p=>p[0]===current.value)[1]
  return current
}
// A console may cover only the playable part of the reference. The runner
// issues the sidecar after checking both the rendered scene and the replay.
const excerptGroups={gopher64:'n64',flycast:'dc',dolphin:'gamecube'}
function playableTake(t,emulator){
  const m=t.metrics
  return !t.diagnostic && t.key.startsWith(excerptGroups[emulator]+'/') &&
    m?.emulator===emulator && m.scene==='steps-100872-1986-116-Dom-480-41-10-723-105' &&
    m.track==='2216468728' && m.state==='3067241926' && m.ticks===840 && m.key===t.key &&
    m.cpu===100 && Number.isInteger(m.ram) && m.ram>0
}
function excerptView(tab,item){
  const on=!!(tab && excerptGroups[tab.value] && item)
  $('replayPad').hidden=!on
  if(on){
    $('replayPad').querySelector('strong').textContent='Replay · '+row.consoleName
    const [first,stop]=excerpts.steps.gameplay
    const start=referenceFrame(first*2)
    row.replaySegments=[{first:start,stop:start+(stop-first)*2,clip:0}]
    $('featureNote').textContent='Primeiros passos na prisão. Comandos do OBS a 30 Hz, áudio do PC. A faixa cobre os 28 s de controle.'
  }else if(row?.replaySegments){
    delete row.replaySegments
    $('featureNote').textContent=row.note
  }
  n64View(on && tab.value==='gopher64')
}
// Both archived films run through the title. The uninterrupted menu-to-door
// takes start at OBS frame 463. No recompilation or concatenation of videos.
const studios={
  pc:'obs/20261216-145049Z-obs-pc-fd6bc7fb1dd6.mp4',
  epic:612,microsoft:965,menu:463,
  get first(){return this.menu-20*60},
  get second(){return this.first+this.microsoft-this.epic}
}
function campaignProfile(door){
  const {first:origin,second,menu}=studios
  const opening=1567, gameplay=4985, start=origin/60
  const first=(gameplay-origin)/2
  const delta=first-door.gameplay[0]
  return {video:door.video,start,opening,duration:(door.source.frames-origin)/60,
    gameplay:[first,door.gameplay[1]+delta],keyboard:door.keyboard,
    pad:door.pad.map(([t,...axes])=>[t?t+delta:0,...axes]),
    cues:[[0,'Epic Games'],[(second-origin)/2,'Microsoft Game Studios'],[(menu-origin)/2,'Menu'],
      [(opening-origin)/2,'Abertura'],...door.cues.slice(1).map(([t,name])=>[t+delta,name])]}
}
// Each take has its own strictly increasing pairs of OBS and console times.
function campaignTime(points,t){
  // HTMLMediaElement can round a 60 Hz boundary down to whole microseconds.
  if(t+1e-6<points[0][0]||t>=points.at(-1)[0])return {time:null,rate:1}
  const i=Math.max(1,points.findIndex(p=>p[0]>t))
  const [a,x]=points[i-1], [b,y]=points[i]
  const rate=(y-x)/(b-a)
  return {time:Math.max(0,x+(t-a)*rate),rate}
}
function campaignTake(item,emulator){
  const m=item.metrics
  return !item.diagnostic && m?.kind==='campaign' && m.key===item.key && m.emulator===emulator &&
    m.reference===excerpts.campaign.video && m.clock?.length>=2 &&
    (m.clock[0][1]===0 || (['dolphin','flycast'].includes(emulator) && m.studios===studios.pc &&
      Math.round(m.clock[0][0]*60)===studios.first && m.clock[0][1]>0)) &&
    m.clock.every(([x,y],i)=>Number.isFinite(x)&&Number.isFinite(y)&&
      (!i||(x>m.clock[i-1][0]&&y>m.clock[i-1][1])))
}
const campaignChoice=$('campaignChoice')
function studioTake(t,id,profile){
  const m=t.metrics
  return !t.diagnostic && m?.kind==='campaign' && m.key===t.key && m.emulator===id &&
    (id!=='duckstation'||m.panelFrames>0) &&
    m.segment==='studios' && m.reference===studios.pc && m.ram===profile.ram && m.cpu===profile.cpu &&
    m.clock?.length===3 && Math.round(m.clock[0][0]*60)===studios.epic &&
    Math.round(m.clock[1][0]*60)===studios.microsoft && m.clock[0][1]>=0 &&
    m.clock.every(([x,y],i)=>Number.isFinite(x)&&Number.isFinite(y)&&
      (!i||(x>m.clock[i-1][0]&&y>m.clock[i-1][1])))
}
function testSession(t,id){
  return !t.diagnostic && ((id==='flycast' && /^dc\/\d{8}-\d{6}Z-dc-bastiao-[\w-]+-[a-f0-9]{12}\.mp4$/.test(t.key)) ||
    (id==='dolphin' && gameCubeTake(t)))
}
function sessionPreview(item,title){
  const old=ps.parentElement.querySelector('.sessionPreview')
  if(old?.dataset.key===item.key)return
  clearSession()
  const preview=document.createElement('div')
  preview.className='sessionPreview'
  preview.dataset.key=item.key
  const video=document.createElement('video')
  video.src='/footage/'+item.key
  video.controls=video.playsInline=true
  video.preload='auto'
  video.setAttribute('aria-label',title+' · '+row.consoleName)
  video.onplay=()=>{if(running)pause()}
  const info=document.createElement('div')
  const label=document.createElement('span')
  label.textContent=row.consoleName+' · Teste'
  const name=document.createElement('h2')
  name.textContent=title
  const time=document.createElement('small')
  time.textContent=takeDate(item)
  const link=document.createElement('a')
  link.href='#footage/'+item.key
  link.textContent='Abrir em Footage'
  info.append(label,name,time,'Reprodução independente do OBS.',link)
  preview.append(video,info)
  ps.parentElement.append(preview)
  $('empty').hidden=true
}
function campaignAttempt(t,id){
  if(id==='dolphin' && /^(?:gamecube|raw)\/\d{8}-\d{6}Z-gamecube-(?:campaign|capture)-\d{19}-[a-f0-9]{12}\.mp4$/.test(t.key))return true
  if(id==='flycast' && /^dc\/\d{8}-\d{6}Z-dc-campaign-\d{19}(?:-sync\d*)?-[a-f0-9]{12}\.mp4$/.test(t.key))return true
  if(testSession(t,id))return true
  if(id==='gopher64' && /^n64\/\d{8}-\d{6}Z-n64-opening-(?:raw-)?\d{19}-[a-f0-9]{12}\.mp4$/.test(t.key))return true
  return campaignTake(t,id) || (id==='duckstation' &&
    /^menu\/\d{8}-\d{6}Z-menu-(?:continuous-)?(?:retail-)?campaign-\d{8}-\d{6}-\d{3}-\d+-[\w-]+-[a-f0-9]{12}\.mp4$/.test(t.key))
}
campaignChoice.onchange=()=>{
  pause()
  const url=new URL(location.href)
  if(campaignChoice.value)url.searchParams.set('take',campaignChoice.value)
  else url.searchParams.delete('take')
  history.replaceState(null,'',url)
  showCampaign()
}
function standardPs1(t){
  const ram=new URLSearchParams(location.search).get('ram')==='8'?8:2
  return t?.metrics?.emulator==='duckstation' && t.metrics.cpu===100 && t.metrics.ram===ram
}
function defaultCampaign(id,library=takes){
  const synced=library.filter(t=>campaignTake(t,id))
  if(id==='gopher64'){
    const playable=synced.find(t=>t.metrics.segment==='campaign' && t.metrics.gameplay?.interest?.returned)
    if(playable)return playable
  }
  if(id==='flycast' || id==='dolphin')return synced.find(t=>t.metrics.studios===studios.pc && t.metrics.audio) ||
    synced[0] || library.find(t=>campaignAttempt(t,id) && !testSession(t,id)) || library.find(t=>testSession(t,id))
  const standard=id==='duckstation' && synced.filter(standardPs1)
  return (standard && (standard.find(t=>!t.metrics.cameraTrace) || standard[0])) ||
    synced.find(t=>id==='duckstation' && t.metrics.cpu===100 && !t.metrics.cameraTrace) ||
    synced[0] || library.find(t=>campaignAttempt(t,id))
}
function showCampaign(){
  const available=Object.fromEntries(platforms.map(([id])=>[id,defaultCampaign(id)]))
  const tab=selectPlatform(available)
  const historyItems=takes.filter(t=>campaignAttempt(t,tab.value))
  const digest=t=>t.key.slice(-16,-4)
  const requested=new URLSearchParams(location.search).get('take')
  const pinned=historyItems.find(t=>digest(t)===requested)
  const item=pinned || available[tab.value]
  const synced=item && campaignTake(item,tab.value)
  const groups=['Sincronizadas','Testes e brutos'].map(label=>Object.assign(document.createElement('optgroup'),{label}))
  for(const t of historyItems){
    const ready=campaignTake(t,tab.value)
    const name=testSession(t,tab.value)?'Bastião':ready?(t.metrics.cameraTrace?'Diagnóstico de câmera':t.metrics.segment?'Abertura':'Campanha')+' · '+t.metrics.cpu+'%'+
      (tab.value==='duckstation'?' · '+t.metrics.ram+' MiB':''):
      tab.value==='dolphin'?'Teste sem validação':t.key.includes('-review-')?'Teste':'Bruto'
    groups[+!ready].append(new Option(takeDate(t)+' · '+name,digest(t)))
  }
  const latest=item && campaignTake(available[tab.value],tab.value)?
    (standardPs1(available[tab.value])?'Última · 100% · '+available[tab.value].metrics.ram+' MiB':'Última sincronizada'):'Última tentativa'
  campaignChoice.replaceChildren(new Option(latest,''),...groups.filter(g=>g.children.length))
  campaignChoice.value=pinned?requested:''
  campaignChoice.hidden=!item
  consoleLabels(row.consoleName,synced?item.metrics.cpu:null)
  // The PS1 log timestamps are relative to MediaCapture start. Never show
  // its films as footage of another machine or an unsynchronised raw take.
  const recording=synced && !item.metrics.studios && takes.find(t=>studioTake(t,tab.value,item.metrics))
  const filmClock=recording?recording.metrics.clock.map(([x,y])=>[row.start+(x-studios.epic/60),y]):null
  const films=row.logos && filmClock
  const clip=films?recording.key:item?.key
  let clock=synced?item.metrics.clock:null
  // Earlier PS1 takes included an encoder flush after the last input.
  // Keep the sync marker in Footage, outside the playable interval.
  if(clock && tab.value==='duckstation' && Math.round(clock.at(-2)[0]*60)===9113 &&
      clock.at(-1)[0]-clock.at(-2)[0]<1)clock=clock.slice(0,-1)
  row.clock=films?filmClock:clock
  row.menuButtons=synced && item.metrics.menu?.buttons
  row.n64Replay=synced && tab.value==='gopher64' && !!item.metrics.gameplay?.interest
  row.campaignRange=null
  if(synced){
    const first=Math.round(clock[0][0]*60),stop=Math.min(Math.round(clock.at(-1)[0]*60),Math.round(end*60))
    row.campaignRange=[{first,stop,clip:0}]
    if(filmClock)row.campaignRange.unshift({first:studios.first,stop:Math.round(filmClock.at(-1)[0]*60),clip:0})
  }
  const src=synced?'/footage/'+clip:''
  if(row.clip!==(clip||'') || (ps.getAttribute('src')||'')!==src){
    row.clip=clip||''
    capture(src,row.clip)
  }
  excerptView()
  stockView(null,null)
  $('psProfile').textContent=tab.getAttribute('aria-label')+(synced?' · '+item.metrics.cpu+'% · '+item.metrics.ram+' MiB':'')
  $('takeChoice').hidden=true
  $('openTake').hidden=!item
  $('dualPad').hidden=!synced || tab.value!=='duckstation'
  if(synced && tab.value==='gopher64')n64View(true)
  if(synced && tab.value==='flycast')dreamcastView(true)
  if(synced && tab.value==='dolphin' && item.metrics.studios)gameCubeView(true)
  $('stage').classList.toggle('reserved',!synced)
  if(item && !synced)sessionPreview(item,testSession(item,tab.value)?'Bastião':'Gravação de teste')
  $('featureNote').hidden=false
  $('featureNote').textContent=films?'Vinhetas da Epic Games e da Microsoft Game Studios. No menu começa a gravação contínua selecionada.':
    !item?'Referência do PC desde as vinhetas dos estúdios.':
    synced?'Gravação contínua até '+item.metrics.until+'. Depois, o vídeo do PC continua.':
    'Tentativa de '+takeDate(item)+' · Sem sincronização com o OBS. Pode estar incompleta.'
  if(films && recording){
    const m=recording.metrics
    const next=m.emulator==='duckstation' || row.menuButtons?'ao menu':'à abertura da prisão'
    $('featureNote').textContent='Epic Games e Microsoft Game Studios · '+m.presented+' de '+m.ticks+' quadros apresentados. A segunda faixa leva '+next+'.'
  }else if(row.n64Replay){
    const play=item.metrics.gameplay
    $('featureNote').textContent='Campanha até o retorno da câmera · '+play.presented+' de '+play.ticks+
      ' quadros de jogo. No quadro 7177, ↓ no direcional corresponde a Q no PC.'
  }else if(synced && item.metrics.segment==='opening'){
    $('featureNote').textContent='Prévia da abertura da prisão · '+item.metrics.presented+' de '+item.metrics.ticks+' quadros apresentados. Clique na faixa amarela para ir até a cena.'
  }
  if(synced && !item.metrics.segment && !films)
    $('featureNote').textContent+=' A faixa amarela indica os trechos gravados.'
  if(item && !synced)$('featureNote').textContent='Sem trecho sincronizado da campanha. Use os controles do vídeo de '+row.consoleName+'.'
  if(item)$('openTake').href='#footage/'+clip
  else{
    $('openTake').removeAttribute('href')
    $('empty').querySelector('strong').textContent='Sem gravação contínua para '+row.consoleName
  }
  coverage()
  sync(true)
}
function featureTake(){
  campaignChoice.hidden=true
  pendingTakes=false
  if(row.feature==='campaign')return showCampaign()
  clearSession()
  // The library is newest first. Skip raw, diagnostic and free-play takes.
  const options=$('takeChoice')
  const duck=[...options.options].map(option=>{
    const suffix=option.value==='walk-clean'?'-clean':''
    const obs=row.recorded
    const name=row.feature==='door'?'obs-door800'+suffix:
      row.feature==='steps'?'obs-steps800'+suffix:
      row.feature==='passage'?'obs-passage(400|800)'+suffix:
      obs?(suffix?'obs-clean':'obs-replay'):'walk-'+row.feature+suffix
    const test=new RegExp('Z-'+name+'-[a-f0-9]{12}\\.mp4$')
    // Audio checks and raw uploads can finish before the verified take and
    // its metrics. Keep the previous complete recording until both arrive.
    const hit=takes.find(t=>!t.diagnostic && t.key.startsWith(obs?'obs/':'walk/') &&
      (!['door','steps'].includes(row.feature)||t.metrics?.scene?.startsWith('steps-')) && test.test(t.key))
    option.disabled=!hit
    return hit
  })
  const available={
    duckstation:duck[options.selectedIndex]||duck.find(Boolean)
  }
  if(row.feature==='steps'){
    for(const id of Object.keys(excerptGroups))available[id]=takes.find(t=>playableTake(t,id))
  }
  const tab=selectPlatform(available)
  const item=available[tab.value]
  consoleLabels(row.consoleName,item?.metrics?.cpu)
  excerptView(tab,item)
  options.hidden=tab.value!=='duckstation' || !item
  if(!options.hidden)options.selectedIndex=duck.indexOf(item)
  const src=item?'/footage/'+item.key:''
  if((ps.getAttribute('src')||'')!==src || row.clip===undefined){
    row.clip=item?.key||''
    capture(src,row.clip)
  }
  $('openTake').hidden=!item
  $('dualPad').hidden=!item || !!row.replaySegments
  coverage()
  $('featureNote').hidden=!item
  $('stage').classList.toggle('reserved',!item)
  if(item)$('openTake').href='#footage/'+item.key
  else $('openTake').removeAttribute('href')
  const stockName=row.feature==='door'?'door100':row.feature==='steps'?'steps100':row.feature==='passage'?'passage100':'cpu100'
  const stockPattern=new RegExp('Z-obs-'+stockName+(options.value==='walk-clean'?'-clean':'')+'-[a-f0-9]{12}\\.mp4$')
  if(row.replaySegments){
    stockView(null,null)
    $('psProfile').textContent=tab.getAttribute('aria-label')+' · '+item.metrics.ram+' MiB'
    const time=replayTime(ref.currentTime)
    if(time!==null)displayPads(time)
  }else if(row.recorded && item)stockView(item,takes.find(t=>!t.diagnostic && t.key.startsWith('obs/') &&
    t.metrics?.scene===item.metrics?.scene && t.metrics?.track===item.metrics?.track && stockPattern.test(t.key)))
  else stockView(null,null)
  if(!item){
    $('psProfile').textContent=tab.getAttribute('aria-label')
    $('empty').querySelector('strong').textContent=takeTag?'Sem gravação deste trecho':'Buscando gravações…'
    $('overlay').title='Sobreposição disponível com uma gravação'
  }
}
function featureLayout(on){
  campaignChoice.hidden=true
  if(!on){
    clearSession()
    consoleLabels('PS1')
    excerptView()
    stockView(null,null)
    $('stage').classList.remove('gap','reserved')
    $('stockOutside').hidden=true
    $('outside').textContent='Fora da captura'
    $('coverage').hidden=true
    sourceGap=false
  }
  $('compareView').classList.toggle('feature',on)
  document.querySelector('#compareView .heading').hidden=on
  $('platformTabs').hidden=!on
  if(on)$('stage').setAttribute('role','tabpanel')
  else{
    $('stage').removeAttribute('role')
    $('stage').removeAttribute('aria-labelledby')
  }
  $('sourceName').textContent=on?'Longplay':'Referência'
  for(const id of ['referenceChoice','takeChoice','featureHint','xboxPad','dualPad'])$(id).hidden=!on
  for(const id of ['sourceDetail','details','change','link','prev','next','edit','split','note'])$(id).hidden=on
  $('marks').setAttribute('aria-label',on?'Movimentação e câmera':'Pontos de revisão')
  if(!on)$('openTake').hidden=true
}
async function openFeature(){
  pause()
  if(!excerpts){
    try{
      const response=await fetch('/api/motion',{cache:'no-store'})
      if(!response.ok)throw Error()
      excerpts=await response.json()
      if(excerpts.obs && !$('referenceChoice').querySelector('[value="obs"]'))
        $('referenceChoice').prepend(new Option('OBS · 2:00,05','obs'))
      if(excerpts.passage && !$('referenceChoice').querySelector('[value="passage"]'))
        $('referenceChoice').prepend(new Option('OBS · Segunda sala','passage'))
      if(excerpts.steps && !$('referenceChoice').querySelector('[value="steps-cut"]'))
        $('referenceChoice').prepend(new Option('OBS · Primeiros passos','steps-cut'))
      if(excerpts.steps?.source && !$('referenceChoice').querySelector('[value="steps-full"]'))
        $('referenceChoice').options[0].after(new Option('OBS · Gravação inteira','steps-full'))
      if(excerpts.door && !$('referenceChoice').querySelector('[value="door"]'))
        $('referenceChoice').prepend(new Option('OBS · Salão e porta emperrada','door'))
      if(excerpts.door){
        excerpts.campaign=campaignProfile(excerpts.door)
        $('referenceChoice').prepend(new Option('Campanha · Desde as vinhetas','steps'))
      }
    }catch{
      notice('Falha ao carregar os comandos. Recarregue a página.')
      return
    }
    if(!showingFeatures())return
  }
  if(!row?.feature){
    // Retain a local preview and its unsaved alignment between tabs.
    if(row)review={id:row.id,time:ref.currentTime,over:!$('blend').hidden,
      localURL,name:$('clipname').textContent,offset:$('offset').value}
    localURL=''
    mode(false)
    featureLayout(true)
  }
  const [id,num]=location.hash.slice(1).split('@')
  // Preserve previously shared frame links for the original two-minute recording.
  const campaign=!!excerpts.campaign && (id==='features/steps'||(id==='features' && !num))
  const door=!!excerpts.door && id==='features/door'
  const full=door || (id==='features/steps-full' && !!excerpts.steps?.source)
  const choice=campaign?'campaign':door?'door':excerpts.steps && (full||id==='features/steps-cut'||id==='features/steps'||(id==='features' && !num))?'steps':
    id==='features/passage' && excerpts.passage?'passage':
    id==='features/portao'?'portao':id==='features/passarela'||!excerpts.obs?'passarela':'obs'
  const {start,video,duration,source}=excerpts[choice]
  const key=campaign?'steps':door?'door':full?'steps-full':choice==='steps'?'steps-cut':choice
  const obs=!!video
  if(row?.feature && row.id!=='features/'+key)featureAt=0
  frame=obs?1/60:longplayFrame
  row={feature:choice,id:'features/'+key,start,offset:0,recorded:obs,segments:full?sourceSegments(source):null}
  end=full?source.frames/60:start+(duration??20.7)
  $('sourceName').textContent=obs?'Gears · PC':'Longplay'
  $('referenceChoice').setAttribute('aria-label','Gravação de referência')
  $('featureHint').replaceChildren($('featureNote'))
  $('featureNote').textContent=row.note=campaign?'Vinhetas, menu e abertura da prisão.':door?
    'A faixa amarela mostra onde há captura de PS1. Segure R3 para olhar, Select para consultar o objetivo e use Quadrado na porta.':full?
    'As faixas amarelas marcam os trechos com PS1. Fora deles, só o OBS continua, inclusive no áudio.':
    choice==='steps'?
    'O controle volta aos 54,77 s. Na escolha do Dom, L2 seleciona Combate e R2 seleciona Treinamento.':
    choice==='passage'?
    'Trecho de 1:38 a 2:08 do OBS. O PS1 mantém a sala durante a escolha da rota. O vídeo completo está em Footage.':obs?
    'Use Mira L2 ou Disparo R2 para ir direto à ação. Update e Draw mostram o tempo médio de CPU por quadro em cada trecho de meio segundo.':
    'O PS1 reproduz os comandos estimados pela imagem do longplay. A gravação do Xbox não inclui dados do controle.'
  controllerMode(obs)
  $('referenceChoice').value=key
  if(choice==='steps' && source){
    const switchCut=document.createElement('a')
    switchCut.textContent=full?'Ver só os trechos sincronizados':'Ver OBS inteiro'
    switchCut.href=full?'#features/steps-cut':'#features/steps-full'
    switchCut.onclick=event=>{
      event.preventDefault()
      $('referenceChoice').value=full?'steps-cut':'steps-full'
      $('referenceChoice').onchange()
    }
    $('featureHint').append(' ',switchCut)
  }
  $('title').textContent=door?'Salão e porta emperrada':choice==='steps'?'Abertura e primeiros passos':choice==='passage'?'Prisão · Segunda sala':'Marcus · Movimentação e Câmera'
  bar.min=start
  bar.max=end
  $('start').textContent=stamp(0)
  $('end').textContent=stamp(end-start)
  showMarks()
  const n=campaign && num==='epic'?studios.first:campaign && num==='microsoft'?studios.second:Number(num)
  const marked=Number.isSafeInteger(n) && frameTime(n)>=start && frameTime(n)<end
  // The plain link starts at Epic Games. The prison fade stays at @1571.
  const at=marked?frameTime(n):campaign?start:start+clamp(featureAt,0,end-start)
  if(campaign)pendingTakes=false
  else{
    featureTake()
    reference(obs?'/footage/'+(full?source.video:video):'/media/reference.mp4',at)
  }
  seek(at)
  if(marked)history.replaceState(null,'','#'+row.id+'@'+num)
  $('featuresTab').href=location.hash
  loadTakes()
}
function leaveFeature(){
  frame=longplayFrame
  featureLayout(false)
  pause()
  mode(false)
  row=undefined
  if(!review){
    capture('','')
    $('title').textContent='Carregando…'
    return false
  }
  const state=review
  review=undefined
  if(lastCompare!==location.hash){
    if(state.localURL)URL.revokeObjectURL(state.localURL)
    return false
  }
  renderTarget(Math.max(0,doc.rows.findIndex(r=>r.id===state.id)),true)
  capture(state.localURL||clipURL(doc,row.clip),state.localURL?state.name:row.clip)
  if(state.localURL)$('offset').value=state.offset
  mode(state.over && linked)
  reference('/media/reference.mp4',state.time)
  ref.currentTime=state.time
  display(state.time)
  sync(true)
  return true
}
$('referenceChoice').onchange=()=>{
  const value=$('referenceChoice').value
  let position=''
  if(row.feature==='steps' && (value==='steps-cut'||value==='steps-full')){
    const n=Math.floor(ref.currentTime*60+1e-6)
    const segments=sourceSegments(excerpts.steps.source)
    const segment=value==='steps-cut'?segments.find(s=>n<s.stop):segments.findLast(s=>s.clip<=n)
    const target=!segment?0:value==='steps-cut'?segment.clip+Math.max(0,n-segment.first):segment.first+n-segment.clip
    position='@'+target
  }
  location.hash='#features/'+value+position
}
$('takeChoice').onchange=featureTake
const groups={intro:'Abertura da prisão',wretch:'Wretch',walk:'Locomoção',lancer:'Marcus + Lancer',marcus:'Marcus',menu:'Menu',dev8:'Movimento e cobertura',retail:'Bastião',raw:'Brutos',cuts:'Recortes',preview:'Prévia'}
const namesOfTakes={marcus:'Marcus · 7 animações',clean:'Marcus · Sem HUD',idle:'Em repouso',walk:'Caminhada',
  run:'Corrida',roadie:'Corrida baixa',kick:'Chute',rise:'Levantar',headset:'Comunicador',
  title:'Título',campaign:'Campanha',newgame:'Novo jogo',difficulty:'Dificuldade',loading:'Carregamento',menu:'Menu',dev8:'Movimento e cobertura'}
function takeName(item) {
  const [group,file]=item.key.split('/')
  const name=file.slice(17,-17)
  const replay=platforms.find(([id])=>excerptGroups[id]===group && playableTake(item,id))
  if(replay)return 'Primeiros passos · '+replay[1]+' · '+replay[2]
  if(group==='n64')return item.diagnostic?'Nintendo 64 · Teste descartado da comparação':'Nintendo 64 · '+name
  if(group==='dc')return 'Dreamcast · '+name
  if(group==='gamecube')return gameCubeTake(item)?'Bastião · GameCube · Dolphin':'GameCube · '+name
  if(item.metrics?.kind==='campaign')return (item.metrics.segment?'Campanha · Prévia da abertura':'Campanha')+' · '+item.metrics.emulator+' · '+item.metrics.cpu+'%'
  if(group==='intro')return 'Abertura da prisão · PS1'+(name.endsWith('-clean')?' · Sem painel':'')
  if(group==='wretch')return 'Wretch · Abertura da prisão'+(name.endsWith('-clean')?' · Sem painel':'')
  if(group==='obs')return ({
    'obs-pc':'Gears para PC · Gravação do OBS',
    'obs-steps-pc':'Abertura e primeiros passos · PC',
    'obs-door800':'Salão e porta emperrada · PS1 · 800%',
    'obs-door100':'Salão e porta emperrada · PS1 · 100%',
    'obs-steps800':'Abertura e primeiros passos · PS1 · 800%',
    'obs-steps800-clean':'Abertura e primeiros passos · PS1 · 800% · Sem painel',
    'obs-steps100':'Abertura e primeiros passos · PS1 · 100%',
    'obs-steps100-clean':'Abertura e primeiros passos · PS1 · 100% · Sem painel',
    'obs-passage800':'Segunda sala · PS1 · 800%',
    'obs-passage800-clean':'Segunda sala · PS1 · 800% · Sem painel',
    'obs-passage400':'Segunda sala · PS1 · 400%',
    'obs-passage400-clean':'Segunda sala · PS1 · 400% · Sem painel',
    'obs-passage100':'Segunda sala · PS1 · 100%',
    'obs-passage100-clean':'Segunda sala · PS1 · 100% · Sem painel',
    'obs-hvid-preview':'PS1 · Prévia HVID · 74 s',
    'obs-replay':'PS1 · Replay de teclado e mouse',
    'obs-clean':'PS1 · Replay sem painel',
    'obs-stock':'PS1 · 100% · 2 MiB · Replay',
    'obs-stock-clean':'PS1 · 100% · 2 MiB · Sem painel',
    'obs-cpu100':'PS1 · 100% · 8 MiB · Replay',
    'obs-cpu100-clean':'PS1 · 100% · 8 MiB · Sem painel'
  })[name]||name
  if(group==='raw') return (groups[name.split('-')[0]]||name)+' · Bruto'
  if(group==='walk'){
    const steps=name.match(/^walk-blocksteps32-(100|800)(-raw)?$/)
    if(steps)return 'Abertura e primeiros passos · PSoXide · '+steps[1]+'% · 32 MiB'+(steps[2]?' · Bruto':'')
    const hall=name.match(/^walk-block32(?:-(100|800))?(-raw)?$/)
    if(hall)return 'Bloco de celas · PSoXide · '+(hall[1]||'100')+'% · 32 MiB'+(hall[2]?' · Bruto':'')
    if(name==='walk-passage'||name==='walk-passage-clean')
      return 'Prisão · Segunda sala'+(name.endsWith('-clean')?' · Sem painel':'')
    if(name==='walk-dom'||name==='walk-dom-clean')
      return 'Dom · Espera na porta'+(name.endsWith('-clean')?' · Sem painel':'')
    if(name==='walk-prison'||name==='walk-prison-clean')
      return 'Prisão · Sala inicial'+(name.endsWith('-clean')?' · Sem painel':'')
    if(name==='walk-aim'||name==='walk-aim-clean')
      return 'Marcus · Mira com L2'+(name.endsWith('-clean')?' · Sem painel':'')
    if(name==='walk-gaits'||name==='walk-gaits-clean')
      return 'Marcus · Caminhada e duas corridas'+(name.endsWith('-clean')?' · Sem painel':'')
    if(name==='walk-run'||name==='walk-run-clean')
      return 'Marcus · Corrida com X'+(name.endsWith('-clean')?' · Sem painel':'')
    const route=name.match(/^walk-(passarela|portao)(-clean)?$/)
    if(route)return 'Movimentação e Câmera · '+(route[1]==='portao'?'Portão':'Passarela')+(route[2]?' · Sem painel':'')
    if(name==='walk-session')return 'Locomoção · Sessão livre'
    return name==='walk-clean'?'Locomoção · Sem HUD':'Marcus · Analógico esquerdo'
  }
  if(group==='lancer'){
    if(name==='lancer')return 'Marcus + Lancer · 7 animações'
    const move=name.slice(7)
    return 'Lancer · '+(move==='clean'?'Sem HUD':namesOfTakes[move]||move)
  }
  if(group==='cuts') return namesOfTakes[name.split('-')[1]]||'Recorte'
  return namesOfTakes[name.replace(/^marcus-/,'')]||groups[group]||name
}
function takeDate(item) {
  const s=item.key.split('/')[1]
  const utc=s.slice(0,4)+'-'+s.slice(4,6)+'-'+s.slice(6,8)+'T'+s.slice(9,11)+':'+s.slice(11,13)+':'+s.slice(13,15)+'Z'
  return new Date(utc).toLocaleString('pt-BR',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit'})
}
function showInfo() {
  if(!take) return
  const duration=Number.isFinite(player.duration)?' · '+stamp(player.duration,false):''
  $('takeInfo').textContent=takeDate(take)+duration+' · '+(take.size/1048576).toFixed(1)+' MB · '+take.key.split('/')[1]
}
function chooseTake(item) {
  if (!item) return
  if(take?.key!==item.key){
    player.pause()
    take=item
    player.src='/footage/'+take.key
    player.hidden=false
    $('takeTitle').textContent=takeName(take)
    $('download').href=player.src
    $('download').download=take.key.split('/')[1]
    $('download').hidden=false
    showInfo()
  }
  const link='#footage/'+item.key
  history.replaceState(null,'',link)
  $('footageTab').href=link
  for (const button of $('takes').children) {
    if (button.dataset.key===item.key) button.setAttribute('aria-current','true')
    else button.removeAttribute('aria-current')
  }
}
function showTakes(selectFirst=false) {
  const list=$('takes'), filter=$('takeFilter').value
  const shown=takes.filter(t=>filter==='diagnostics'?t.diagnostic:!t.diagnostic && (!filter||t.key.startsWith(filter+'/')))
  $('takeCount').textContent=shown.length
  const fragment=document.createDocumentFragment()
  for(const item of shown) {
    const button=document.createElement('button'), img=new Image(), label=document.createElement('span')
    button.dataset.key=item.key
    img.alt=''
    img.loading='lazy'
    if (item.thumb) img.src='/poster/'+item.key
    label.textContent=takeName(item)
    const date=document.createElement('time')
    date.textContent=takeDate(item)
    label.append(date)
    button.append(img,label)
    button.title=takeName(item)+' · '+item.key.split('/')[1]
    button.onclick=()=>{chooseTake(item);if(innerWidth<=860)window.scrollTo(0,0)}
    fragment.append(button)
  }
  list.replaceChildren(fragment)
  if (!shown.length) {
    const msg=document.createElement('p')
    msg.textContent='Nenhuma gravação encontrada.'
    list.append(msg)
    if(!take)$('takeInfo').textContent='As gravações vão aparecer aqui quando estiverem disponíveis.'
    return
  }
  const key=location.hash.slice('#footage/'.length)
  const latest=shown.find(t=>/Z-(walk-block32-(?:100|800)|obs-steps800|intro-opening|wretch|marcus|lancer|walk|walk-run|walk-gaits|walk-aim|walk-passarela|walk-portao|obs-replay)-[a-f0-9]{12}\.mp4$/.test(t.key))
  const choice=(!selectFirst && shown.find(t=>t.key===key))||latest||shown[0]
  if (choice===latest && !selectFirst && !key) list.prepend(Array.from(list.children).find(b=>b.dataset.key===choice.key))
  chooseTake(choice)
}
async function loadTakes() {
  if(fetchingTakes || document.hidden) return
  fetchingTakes=true
  try{
    const res=await fetch('/api/footage',{cache:'no-store',signal:AbortSignal.timeout(8000),
      headers:takeTag?{'If-None-Match':takeTag}:{}})
    if(!showingTakes() && !showingFeatures())return
    if(!res.ok && res.status!==304)throw Error()
    connection('Linux conectado')
    if(res.status===304) return
    const videos=await res.json()
    if(!showingTakes() && !showingFeatures())return
    takes=videos
    takeTag=res.headers.get('ETag')||''
    // A new take may arrive while reviewing frame by frame. Never replace
    // a running decoder with one that starts at zero. Apply it on pause.
    if(showingFeatures() && row?.feature && running && linked)pendingTakes=true
    else if(showingFeatures() && row?.feature)featureTake()
    else if(showingFeatures())return
    else showTakes()
  }catch{
    if(showingTakes() || showingFeatures())connection('Reconectando…',false)
  }finally{fetchingTakes=false}
}
player.onloadedmetadata=showInfo
player.onerror=()=>{$('takeInfo').textContent='Não foi possível abrir este vídeo.'}
$('takeFilter').onchange=()=>showTakes(true)
function workspace(){
  const browse=showingTakes(), feature=showingFeatures()
  if(!feature)clearSession()
  const returning=!$('footageView').hidden
  $('compareView').hidden=browse
  $('footageView').hidden=!browse
  $('help').hidden=browse
  for(const id of ['compareTab','featuresTab','footageTab'])$(id).removeAttribute('aria-current')
  $(browse?'footageTab':feature?'featuresTab':'compareTab').setAttribute('aria-current','page')
  $('compareTab').href=lastCompare
  if(browse){
    pause()
    if(location.hash.startsWith('#footage/') && !location.hash.startsWith('#footage/'+$('takeFilter').value+'/'))
      $('takeFilter').value=''
    if(takes.length)showTakes()
    loadTakes()
  }else{
    player.pause()
    if(feature)return openFeature()
    const fromFeature=row?.feature
    const restored=fromFeature && leaveFeature()
    if(doc && !restored && (fromFeature || !returning || lastCompare!==location.hash))openLink()
    refresh()
  }
}
window.addEventListener('hashchange',e=>{
  const old=new URL(e.oldURL).hash
  if(featureRoute(old)){
    if(row?.feature)featureAt=referenceTime()-row.start
    $('featuresTab').href=old
  }else if(!old.startsWith('#footage'))lastCompare=old||'#title'
  workspace()
})
// Keep the reference clock and all playback controls intact during live updates.
function refreshTargets(data) {
  const previous=row, oldSrc=ps.getAttribute('src')||''
  const at=ref.currentTime
  const changed=data.revision!==doc.revision
  if (changed) {
    let i=data.rows.findIndex(r=>r.id===previous.id)
    const nextEnd=data.rows[i+1]?.start??data.duration
    // After a split follow the reviewed frame into its new target.
    if (i<0 || at<data.rows[i].start || (at>=nextEnd && nextEnd<end)) {
      i=Math.max(0,data.rows.findLastIndex(r=>r.start<=at))
      const mark=location.hash.split('@')[1]
      history.replaceState(null,'','#'+data.rows[i].id+(mark?'@'+mark:''))
    }
    doc=data
    renderTarget(i,false)
    display(at)
  } else {
    doc.clips=data.clips
    doc.clipVersions=data.clipVersions
  }
  if (localURL) {
    if (row.start!==previous.start) sync(true)
    return
  }
  const src=clipURL(doc,row.clip)
  if (oldSrc!==src) {
    capture(src,row.clip)
    notice(src?'Captura do PS1 atualizada.':'Captura do PS1 indisponível.')
  } else if (row.offset!==previous.offset || row.start!==previous.start) {
    $('offset').value=row.offset.toFixed(3)
    sync(true)
  }
}

let etag='', polling=false, retrying=false
async function refresh() {
  if (showingTakes() || showingFeatures()) return loadTakes()
  if (polling || busy || document.hidden) return
  const before=doc
  polling=true
  try {
    const res=await fetch('/api/targets',{cache:'no-store',signal:AbortSignal.timeout(8000),
      headers:etag?{'If-None-Match':etag}:{}})
    if (res.status!==304 && !res.ok) throw Error('HTTP '+res.status)
    const data=res.status===304?null:await res.json()
    if (busy || doc!==before || showingTakes() || showingFeatures()) return
    if (retrying || !doc) connection('Linux conectado')
    retrying=false
    if (!data) return
    // Never rebase an in-progress edit onto a revision the reviewer hasn't seen.
    const editingOffset=document.activeElement===$('offset') && !localURL && $('offset').value!==row?.offset.toFixed(3)
    if (dialog.open || editingOffset) {
      if (dialog.open && $('clips') && JSON.stringify(data.clips)!==$('clips').dataset.inventory)
        clipOptions(data.clips,$('clips').value)
      return
    }
    if (!doc) {
      doc=data
      openLink()
    } else refreshTargets(data)
    etag=res.headers.get('ETag')||''
  } catch {
    if (!busy && !retrying) connection('Reconectando…',false)
    retrying=true
  } finally {
    polling=false
  }
}
dialog.addEventListener('close',refresh)
document.addEventListener('visibilitychange',refresh)
window.addEventListener('online',refresh)
setInterval(refresh,2000)
workspace()
