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
let visibleMarks=[]
function showMarks() {
  const marks=$('marks')
  const cues=row.feature && excerpts[row.feature].cues
  visibleMarks=row.feature?cues.map(([tick,label])=>[Math.round((row.start+tick/30)/frame),label]):
    checkpoints.filter(([n])=>frameTime(n)>=row.start && frameTime(n)<end)
  marks.hidden=!visibleMarks.length
  marks.replaceChildren()
  for(const [index,[n,label]] of visibleMarks.entries()) {
    const button=document.createElement('button')
    const time=document.createElement('time')
    time.textContent=stamp(row.feature?cues[index][0]/30:n*frame)
    button.title='Quadro '+n+' · '+label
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
  history.replaceState(null,'','#'+row.id+'@'+n)
}
function jump(direction) {
  const list=direction>0?visibleMarks:visibleMarks.slice().reverse()
  const next=list.find(([n])=>(frameTime(n)-ref.currentTime)*direction>.002)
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
function capture(src,name) {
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
}
function sync(force=false) {
  if (!linked || !row) return
  const t=ref.currentTime-row.start+(localURL?+$('offset').value:row.offset)
  for(const video of [ps,stock]){
    if(!video.readyState || (video===stock && !stock.getAttribute('src')))continue
    const outside=t<-.001 || t>=video.duration+(row.feature ? .05 : 0)
    if(video===ps)$('outside').hidden=!outside
    const play=running && !buffering && !outside && !ref.seeking && !ref.paused
    if(!play)video.pause()
    const target=clamp(t,0,Math.max(0,video.duration-.001))
    if(force || (!video.seeking && Math.abs(video.currentTime-target)>.075))video.currentTime=target
    if(play && video.paused)video.play().catch(e=>{if(e.name!=='AbortError')pause()})
  }
}
function display(t) {
  if(row.feature)displayPads(t-row.start)
  if(row.recorded)displayMetrics(t-row.start)
  const current=Math.floor(t/frame)
  // Show the frame timestamp while parked at a checkpoint.
  const shown=Math.abs(t-frameTime(current))<.00001 ? current*frame : t
  const selected=row.feature?(visibleMarks.findLast(([n])=>n<=current)??visibleMarks[0])[0]:current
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
  ref.currentTime=t
  display(t)
  sync(true)
}
function pause() {
  running=false
  buffering=false
  cancelAnimationFrame(anim)
  ref.pause()
  ps.pause()
  stock.pause()
  symbol('play','play','Reproduzir')
}
function tick() {
  if (!running) return
  if (ref.currentTime>=end || ref.ended) {
    if (!loop) {
      pause()
      seek(end)
      return
    }
    seek(row.start)
    if (ref.paused) playReference()
  }
  display(clamp(ref.currentTime,row.start,end))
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
  if (ref.currentTime>=end-.001) seek(row.start)
  running=true
  symbol('play','pause','Pausar')
  playReference()
  tick()
}
function step(n) { pause(); seek(ref.currentTime+n*frame) }
ref.onwaiting=()=>{buffering=true;ps.pause();stock.pause()}
ref.onplaying=()=>{buffering=false;sync(true)}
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
$('audio').onclick=()=>{
  ref.muted=!ref.muted
  symbol('audio',ref.muted?'muted':'audio',(ref.muted?'Ativar':'Silenciar')+' áudio da referência')
}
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
  '<p>L · Repetir alvo</p><p>O · Alternar sobreposição</p><p>Esc · Fechar janela</p>')
document.addEventListener('keydown',e=>{
  if (showingTakes() || !row || dialog.open || e.ctrlKey || e.altKey || e.metaKey ||
      e.target.matches('input:not(#timeline),select,textarea')) return
  const actions={' ':toggle,',':()=>step(-1),'.':()=>step(1),ArrowLeft:()=>{pause();seek(ref.currentTime-1)},
    ArrowRight:()=>{pause();seek(ref.currentTime+1)},ArrowUp:()=>move(-1),ArrowDown:()=>move(1),
    '[':()=>jump(-1),']':()=>jump(1),
    l:()=>$('loop').click(),o:()=>{if(linked)mode($('blend').hidden)}}
  const action=actions[e.key]
  if(action){e.preventDefault(); action()}
})
const player=$('player')
let takes=[], take, takeTag='', fetchingTakes=false, lastCompare='#intro'
const showingTakes=()=>location.hash==='#footage' || location.hash.startsWith('#footage/')
let review,featureAt=0
// Both drawings read the same signed stick samples sent to the PS1 replay.
// A command is held until the next sample. OBS also carries actual PC inputs.
function drawPad(id,xbox){
  const host=$(id)
  const shape=xbox?
    'M15 39 Q20 8 40 9 L64 12 Q80 6 96 12 L120 9 Q140 8 145 39 C154 69 155 91 141 92 Q133 93 113 69 Q80 62 47 69 Q27 93 19 92 C5 91 6 69 15 39Z':
    'M19 25 Q21 10 39 12 L121 12 Q139 10 141 25 L155 78 Q158 92 147 94 Q139 96 133 86 L116 66 Q105 76 94 64 L66 64 Q55 76 44 66 L27 86 Q21 96 13 94 Q2 92 5 78Z'
  const sticks=xbox?[[37,33],[101,55]]:[[55,58],[105,58]]
  const dpad=xbox?'56 55':'36 35'
  const button=(i,color,glyph)=>{
    const [x,y]=[[0,-11],[11,0],[0,11],[-11,0]][i]
    return '<g '+(!xbox && i===2?'class="crossButton" ':'')+'transform="translate('+x+' '+y+')"><circle r="5.3" fill="#14171d" stroke="#545762"/>'+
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
    '<path d="M59 31h7v4h-7z M93 30l8 3-8 3z" fill="#1b1d24"/>'+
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
      const direction=Math.round(Math.atan2(x,y)*4/Math.PI)
      const headings=['Frente','Frente dir.','Direita','Trás dir.','Trás','Trás esq.','Esquerda','Frente esq.']
      const looking=['Cima','Cima dir.','Direita','Baixo dir.','Baixo','Baixo esq.','Esquerda','Cima esq.']
      labels[i].textContent=x||y?(i?looking:headings)[(direction+8)%8]:(i?'Fixa':'Parado')
    }
  }
}
const controllers=[drawPad('xboxPad',true),drawPad('dualPad',false),drawPad('stockPad',false)]
const dualPads=[$('dualPad'),$('stockPad')]
const pcKeys=document.createElement('div')
pcKeys.className='pcKeys'
pcKeys.hidden=true
pcKeys.innerHTML='<div class="wasd"><kbd>W</kbd><kbd>A</kbd><kbd>S</kbd><kbd>D</kbd></div>'+
  '<div class="mouseKeys"><i></i><i></i><b></b></div>'
$('xboxPad').prepend(pcKeys)
const pcSwitches=pcKeys.querySelectorAll('kbd,i')
function controllerMode(obs){
  for(const pad of dualPads){
    pad.querySelector('.crossButton').classList.remove('held')
    pad.querySelector('.l2Button').classList.remove('held')
    pad.querySelector('.r2Button').classList.remove('held')
    pad.querySelector('span').textContent=obs?'Eixos convertidos a 30 Hz':'Comandos reproduzidos'
  }
  pcKeys.hidden=!obs
  $('xboxPad').querySelector('.padArt').style.display=obs?'none':''
  $('xboxPad').querySelector('strong').textContent=obs?'Teclado e mouse':'Xbox 360'
  $('xboxPad').querySelector('span').textContent=obs?'Entrada gravada no PC':'Entrada estimada'
  lastAxes=undefined
}
let lastAxes,lastGameplay
function displayPads(elapsed){
  const {pad,gameplay}=excerpts[row.feature]
  const tick=Math.max(0,Math.floor(elapsed*30+1e-5))
  const axes=pad.findLast(sample=>sample[0]<=tick)
  const active=gameplay && tick>=gameplay[0] && tick<gameplay[1]
  if(lastAxes===axes && active===lastGameplay)return
  lastAxes=axes
  lastGameplay=active
  for(const draw of controllers)draw(axes)
  if(row.recorded){
    const [,x,y,,,buttons,dx,dy]=axes
    const held=[y>0,x<0,y<0,x>0,buttons&16,buttons&32]
    pcSwitches.forEach((button,i)=>button.classList.toggle('down',!!held[i]))
    const dot=pcKeys.querySelector('b')
    dot.style.transform='translate('+clamp(dx*.25,-12,12)+'px,'+clamp(dy*.25,-12,12)+'px)'
    const cross=active && !!(buttons&1)
    // A left click normally maps to R2. The fork uses screen sides instead:
    // the Xbox shows LT under Combat on the left and RT under Training.
    const choosing=row.feature==='steps' && tick>=gameplay[0]+496 && tick<gameplay[0]+550
    const aim=active && !!(buttons&(choosing?16:32))
    const fire=active && !!(buttons&(choosing?32:16))
    // The OBS keyboard track uses full stick travel. Show the requested gait
    // even while the animation blends or the character touches a wall.
    let gait='Eixos convertidos a 30 Hz'
    if(choosing)gait=aim?'Combate · L2':fire?'Treinamento · R2':'L2 Combate · R2 Treinamento'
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
  const cpu=fast?.metrics?.cpu??(/-obs-(steps|passage)800/.test(fast?.key)?800:400)
  $('psProfile').textContent=fast?'PS1 · '+cpu+'% · 8 MiB':'PS1'
  counters.forEach((host,i)=>{
    host.track=(i?normal:fast)?.metrics?.samples
    host.hidden=!host.track?.length
    host.sample=null
  })
  if(fast)displayMetrics(ref.currentTime-row.start)
}
function featureTake(){
  // The library is newest first. Skip raw, diagnostic and free-play takes.
  const options=$('takeChoice')
  const matches=[...options.options].map(option=>{
    const suffix=option.value==='walk-clean'?'-clean':''
    const obs=row.recorded
    const name=row.feature==='steps'?'obs-steps800'+suffix:
      row.feature==='passage'?'obs-passage(400|800)'+suffix:
      obs?(suffix?'obs-clean':'obs-replay'):'walk-'+row.feature+suffix
    const test=new RegExp('Z-'+name+'-[a-f0-9]{12}\\.mp4$')
    // Audio checks and raw uploads can finish before the verified take and
    // its metrics. Keep the previous complete recording until both arrive.
    const hit=takes.find(t=>!t.diagnostic && t.key.startsWith(obs?'obs/':'walk/') &&
      (row.feature!=='steps'||t.metrics?.scene?.startsWith('steps-')) && test.test(t.key))
    option.disabled=!hit
    return hit
  })
  const item=matches[options.selectedIndex]||matches.find(Boolean)
  if(item)options.selectedIndex=matches.indexOf(item)
  const src=item?'/footage/'+item.key:''
  if((ps.getAttribute('src')||'')!==src || !row.clip){
    row.clip=item?.key||''
    capture(src,row.clip)
  }
  $('openTake').hidden=!item
  $('dualPad').hidden=!item
  if(item)$('openTake').href='#footage/'+item.key
  const stockName=row.feature==='steps'?'steps100':row.feature==='passage'?'passage100':'cpu100'
  const stockPattern=new RegExp('Z-obs-'+stockName+(options.value==='walk-clean'?'-clean':'')+'-[a-f0-9]{12}\\.mp4$')
  if(row.recorded && item)stockView(item,takes.find(t=>!t.diagnostic && t.key.startsWith('obs/') &&
    t.metrics?.scene===item.metrics?.scene && t.metrics?.track===item.metrics?.track && stockPattern.test(t.key)))
  else stockView(null,null)
}
function featureLayout(on){
  if(!on)stockView(null,null)
  $('compareView').classList.toggle('feature',on)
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
      if(excerpts.steps && !$('referenceChoice').querySelector('[value="steps"]'))
        $('referenceChoice').prepend(new Option('OBS · Abertura e primeiros passos','steps'))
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
  const choice=excerpts.steps && (id==='features/steps'||(id==='features' && !num))?'steps':
    id==='features/passage' && excerpts.passage?'passage':
    id==='features/portao'?'portao':id==='features/passarela'||!excerpts.obs?'passarela':'obs'
  const {start,video,duration}=excerpts[choice]
  const obs=!!video
  if(row?.feature && row.feature!==choice)featureAt=0
  frame=obs?1/60:longplayFrame
  row={feature:choice,id:'features/'+choice,start,offset:0,recorded:obs}
  end=start+(duration??20.7)
  $('sourceName').textContent=obs?'Gears · PC':'Longplay'
  $('referenceChoice').setAttribute('aria-label','Gravação de referência')
  $('featureHint').textContent=choice==='steps'?
    'O controle volta aos 54,77 s. Na escolha do Dom, LT vira L2 para Combate e RT vira R2 para Treinamento. A gravação completa do PC está em Footage.':
    choice==='passage'?
    'Trecho de 1:38 a 2:08 do OBS. O PS1 mantém a sala durante a escolha da rota. O vídeo completo está em Footage.':obs?
    'Use Mira L2 ou Disparo R2 para ir direto à ação. Update e Draw mostram o tempo médio de CPU por quadro em cada trecho de meio segundo.':
    'O PS1 reproduz os comandos estimados pela imagem do longplay. A gravação do Xbox não inclui dados do controle.'
  controllerMode(obs)
  $('referenceChoice').value=choice
  $('title').textContent=choice==='steps'?'Abertura e primeiros passos':choice==='passage'?'Prisão · Segunda sala':'Marcus · Movimentação e Câmera'
  bar.min=start
  bar.max=end
  $('start').textContent=stamp(0)
  $('end').textContent=stamp(end-start)
  showMarks()
  featureTake()
  const n=Number(num)
  const marked=Number.isSafeInteger(n) && frameTime(n)>=start && frameTime(n)<end
  const at=marked?frameTime(n):start+clamp(featureAt,0,end-start)
  reference(obs?'/footage/'+video:'/media/reference.mp4',at)
  seek(at)
  if(marked)history.replaceState(null,'','#'+row.id+'@'+n)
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
  location.hash='#features/'+value
}
$('takeChoice').onchange=featureTake
const groups={intro:'Abertura da prisão',wretch:'Wretch',walk:'Locomoção',lancer:'Marcus + Lancer',marcus:'Marcus',menu:'Menu',dev8:'Movimento e cobertura',retail:'Bastião',raw:'Brutos',cuts:'Recortes',preview:'Prévia'}
const namesOfTakes={marcus:'Marcus · 7 animações',clean:'Marcus · Sem HUD',idle:'Em repouso',walk:'Caminhada',
  run:'Corrida',roadie:'Corrida baixa',kick:'Chute',rise:'Levantar',headset:'Comunicador',
  title:'Título',campaign:'Campanha',newgame:'Novo jogo',difficulty:'Dificuldade',loading:'Carregamento',menu:'Menu',dev8:'Movimento e cobertura'}
function takeName(item) {
  const [group,file]=item.key.split('/')
  const name=file.slice(17,-17)
  if(group==='intro')return 'Abertura da prisão · PS1'+(name.endsWith('-clean')?' · Sem painel':'')
  if(group==='wretch')return 'Wretch · Abertura da prisão'+(name.endsWith('-clean')?' · Sem painel':'')
  if(group==='obs')return ({
    'obs-pc':'Gears para PC · Gravação do OBS',
    'obs-steps-pc':'Abertura e primeiros passos · PC',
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
  const latest=shown.find(t=>/Z-(obs-steps800|intro-opening|wretch|marcus|lancer|walk|walk-run|walk-gaits|walk-aim|walk-passarela|walk-portao|obs-replay)-[a-f0-9]{12}\.mp4$/.test(t.key))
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
    if(showingFeatures() && row?.feature)featureTake()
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
    if(row?.feature)featureAt=ref.currentTime-row.start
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
