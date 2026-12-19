const preferences = {
 get(key){try{return localStorage.getItem(key)}catch{return null}},
 set(key,value){try{localStorage.setItem(key,value)}catch{}}
}
const modal=document.getElementById('modal')
const guides = [
 ['Rotacja zewnętrzna', 'rotacja-zewnetrzna-guma'],
 ['Rotacja wewnętrzna', 'rotacja-wewnetrzna-guma'],
 ['Unoszenie T', 'unoszenie-t'],
 ['Przysiad bułgarski', 'przysiad-bulgarski'],
 ['Most biodrowy', 'most-biodrowy'],
 ['Dead bug', 'dead-bug'],
 ['Unoszenie Y', 'unoszenie-y']
]
let voice=preferences.get('seriaVoice')==='1'
const order=[0,1,2,6,3,4,5]
function guide(i){
 const [name,file]=guides[i]
 modal.querySelector('video')?.pause()
 modal.className='player'
 modal.innerHTML=`<div class="row"><h2>${name}</h2><button class="close" aria-label="Zamknij" onclick="modal.close()">×</button></div>
 ${i===2||i===6?`<div class="row"><button aria-pressed="${i===2}" onclick="guide(2)">Wariant T</button><button aria-pressed="${i===6}" onclick="guide(6)">Wariant Y</button></div>`:''}
 <video controls playsinline loop aria-label="${name}" src="/static/seria/${file}.mp4"></video>
 <div class="row"><button class="sound"></button><button class="restart">Od początku</button></div><small hidden>Nie udało się odtworzyć animacji.</small>`
 const clip=modal.querySelector('video'),sound=modal.querySelector('.sound')
 function refresh(){
  voice=!clip.muted && clip.volume>0
  preferences.set('seriaVoice',voice?'1':'0')
  sound.setAttribute('aria-pressed',String(voice))
  sound.textContent=voice?'Wyłącz lektora':'Włącz lektora'
 }
 clip.muted=!voice
 clip.onvolumechange=()=>{if(clip.isConnected)refresh()}
 clip.onerror=()=>{if(clip.isConnected)modal.querySelector('small').hidden=false}
 const play=()=>clip.play().catch(()=>{})
 sound.onclick=()=>{clip.muted=voice;if(!clip.volume)clip.volume=1;refresh();play()}
 modal.querySelector('.restart').onclick=()=>{clip.currentTime=0;play()}
 refresh()
 if(!modal.open)modal.showModal()
 play()
}
modal.onclose=()=>{modal.querySelector('video')?.pause();modal.replaceChildren()}
const indices={'unoszenie-t':2,'unoszenie-y':6,'rotacja-zewnetrzna-guma':0,'rotacja-wewnetrzna-guma':1,'unoszenie-yt-lezac':2,'przysiad-bulgarski':3,'most-biodrowy':4,'dead-bug':5}
document.querySelectorAll('[data-pokaz]').forEach(button=>{
 const i=indices[button.dataset.pokaz]
 if(typeof i!=='number')return
 button.hidden=false
 button.onclick=()=>guide(i)
})
function library(){
 modal.className='player'
 modal.innerHTML='<div class="row"><h2>Ćwiczenia</h2><button class="close" aria-label="Zamknij" onclick="modal.close()">×</button></div>'+order.map(i=>`<button class="pozycja" onclick="guide(${i})">▷　${guides[i][0]}</button>`).join('')
 modal.showModal()
}
document.querySelectorAll('.planowana input[name=repetitions],.planowana input[name=duration_seconds]').forEach(input=>{
 const field=input.closest('.wejscie')
 field.classList.add('krok')
 for(const delta of [-1,1]){
  const b=document.createElement('button')
  b.type='button'; b.textContent=delta<0?'−':'+'
  b.setAttribute('aria-label',delta<0?'Odejmij':'Dodaj')
  b.onclick=e=>{
   e.preventDefault()
   input.value=Math.max(1,Number(input.value)+delta)
   input.dispatchEvent(new Event('input',{bubbles:true}))
  }
  if(delta<0)field.prepend(b);else field.append(b)
 }
})
const cards=Array.from(document.querySelectorAll('.cwiczenie'))
function openNext(card){
 const pending=cards.filter(c=>!c.classList.contains('ukonczone')&&c!==card)
 const target=pending.find(c=>cards.indexOf(c)>cards.indexOf(card))||pending[0]
 if(!target){card.querySelector('.przelacznik-otwarcia').checked=false;document.querySelector('.zamkniecie').scrollIntoView();return}
 target.querySelector('.przelacznik-otwarcia').checked=true
 target.scrollIntoView({block:'start'})
}
for(const card of cards){
 const skip=card.querySelector('.pomin')
 if(skip)skip.onclick=()=>openNext(card)
}

// Minutnik działa wyłącznie w widoku, nigdy nie wysyła formularza.
for (const button of document.querySelectorAll('.timer')) {
  const field = button.form.elements.duration_seconds
  let clock
  function reset(label) {
    clearInterval(clock)
    clock = null
    button.textContent = label
    button.setAttribute('aria-pressed', 'false')
  }
  field.addEventListener('input', () => reset('Odliczaj'))
  button.onclick = () => {
    if (clock) return reset('Odliczaj')
    if (!field.reportValidity() || field.valueAsNumber <= 0 || !field.value) return
    const end = Date.now() + field.valueAsNumber * 1000
    function tick() {
      const remaining = Math.ceil((end - Date.now()) / 1000)
      if (remaining <= 0) return reset('Gotowe ✓')
      button.textContent = remaining + ' s · Stop'
    }
    clock = setInterval(tick, 200)
    button.setAttribute('aria-pressed', 'true')
    tick()
  }
}

for (const picker of document.querySelectorAll('.places')) {
  const select = picker.previousElementSibling
  const summary = picker.querySelector('summary')
  const options = [...picker.querySelectorAll('[data-place]')]
  function syncPlace() {
    for (const option of options) {
      const current = option.dataset.place === select.value
      option.setAttribute('aria-pressed', String(current))
      if (current) {
        summary.querySelector('span').replaceChildren(option.querySelector('svg').cloneNode(true), option.textContent)
        summary.setAttribute('aria-label', 'Miejsce treningu: ' + option.textContent)
      }
    }
  }
  for (const option of options) option.onclick = () => {
    select.value = option.dataset.place
    select.dispatchEvent(new Event('change', {bubbles:true}))
    picker.open = false
    summary.focus()
  }
  select.addEventListener('change', syncPlace)
  window.addEventListener('pageshow', syncPlace)
  document.addEventListener('click', e => { if (!picker.contains(e.target)) picker.open = false })
  picker.addEventListener('keydown', e => {
    if (e.key === 'Escape') { picker.open = false; summary.focus() }
  })
  syncPlace()
  select.hidden = true
  picker.hidden = false
}
for (const item of document.querySelectorAll('.tabs > *')) {
  item.addEventListener('click', () => {
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches)
      item.querySelector('svg').animate([{transform:'scale(.78)'},{transform:'scale(1.2) rotate(-8deg)'},{transform:'scale(1)'}], {duration:300})
  })
}
