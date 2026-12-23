const dialog=document.querySelector('dialog');
document.querySelector('#add')?.addEventListener('click',()=>dialog.showModal());
document.querySelector('#close')?.addEventListener('click',()=>dialog.close());
document.querySelector('.remove')?.addEventListener('submit',e=>{
  if(!confirm('Удалить запись без возможности восстановления?')) e.preventDefault();
});
const start=document.querySelector('#id_starts_at'),end=document.querySelector('#id_ends_at');
if(start && end){
  const check=()=>end.setCustomValidity(end.valueAsNumber<=start.valueAsNumber?'Окончание должно быть позже начала':'');
  start.oninput=end.oninput=check;
  check();
}
const title=document.querySelector('#id_title');
if(title) title.oninput=()=>title.setCustomValidity(title.value.trim()?'':'Введите название');
document.querySelectorAll('textarea').forEach(t=>t.onkeydown=e=>{
  if(e.ctrlKey && e.key==='Enter') t.form.requestSubmit();
});
const search=document.querySelector('.search');
function confirmTask(value){
  return confirm(value==='done'?'Отметить задачу как выполненную?':'Вернуть задачу в работу?');
}
const statusField=document.querySelector('#id_status');
if(statusField && location.pathname.startsWith('/edit/')){
  const original=statusField.querySelector('[selected]')?.value || statusField.value;
  statusField.form.addEventListener('submit',e=>{
    if(statusField.value!==original && !confirmTask(statusField.value)) e.preventDefault();
  });
}
document.querySelectorAll('.dates').forEach(box=>{
  const first=box.querySelector('[name=start]'),last=box.querySelector('[name=end]');
  const check=()=>last.setCustomValidity(last.value && last.value<first.value?'Выберите дату не раньше начала периода':'');
  for(const field of [first,last]){
    field.oninput=check;
    field.onclick=()=>field.showPicker?.();
  }
  check();
});
if(search){
  const {q,scope,kind}=search.elements;
  const dates=search.querySelector('.dates'),results=document.querySelector('#results');
  let timer,controller;
  function params(){
    const data=new URLSearchParams(new FormData(search));
    const status=search.querySelector('.chosen')?.value;
    if(status && !['event','note'].includes(kind.value)) data.set('status',status);
    return data;
  }
  function stop(){
    clearTimeout(timer);
    controller?.abort();
  }
  function apply(){
    stop();
    if(search.reportValidity()) location.search=params().toString();
  }
  kind.onchange=apply;
  scope.onchange=()=>{
    stop();
    dates.hidden=dates.disabled=scope.value!=='range';
    if(dates.hidden) apply();
    else dates.querySelector('input').focus();
  };
  search.onsubmit=e=>{
    stop();
    if(e.submitter?.value==='overdue' && !scope.value && search.elements.day.value===e.submitter.dataset.today){
      scope.value='all';
    }
    if(!e.submitter?.name){
      e.preventDefault();
      apply();
    }
  };
  q.onkeydown=e=>{
    if(e.key==="Enter" && !e.isComposing){ e.preventDefault(); apply(); }
  };
  q.oninput=()=>{
    stop();
    timer=setTimeout(async()=>{
      if(!search.checkValidity()) return;
      const data=params();
      if(['scope','start','end'].some(key=>(data.get(key)||'')!==(new URLSearchParams(location.search).get(key)||''))){
        apply();
        return;
      }
      controller=new AbortController();
      const {signal}=controller;
      try{
        const response=await fetch('?'+data+'&partial=1',{signal});
        if(!response.ok || response.redirected) throw Error();
        const html=await response.text();
        if(signal.aborted) return;
        results.innerHTML=html;
        history.replaceState(null,'','?'+data);
      }catch(error){
        if(!signal.aborted) results.textContent='Не удалось загрузить записи. Повторите поиск.';
      }
    },250);
  };
  results.addEventListener('submit',e=>{
    if(!confirmTask(e.submitter.value)) return e.preventDefault();
    const back=document.createElement('input');
    back.type='hidden';
    back.name='return_query';
    back.value=location.search.slice(1);
    e.target.append(back);
    if(location.pathname==='/calendar/') e.target.action+='?calendar=1';
  });
}
const monitor=document.querySelector('#monitor');
if(monitor){
  const health=document.querySelector('#health');
  async function refresh(){
    try{
      const data=await (await fetch('/admin/?metrics=1',{cache:'no-store'})).json();
      monitor.querySelectorAll('[data-key]').forEach(el=>el.textContent=data[el.dataset.key]);
      health.textContent='';
    }catch{
      health.textContent='Данные устарели. Повторяем подключение.';
    }
    setTimeout(refresh,5000);
  }
  setTimeout(refresh,5000);
}

const picker=document.querySelector('#picker');
if(picker){
  const {start,end}=picker.closest('form').elements;
  const grid=picker.querySelector('.grid');
  const label=picker.querySelector('small');
  let month=start.valueAsDate, choosingEnd=false;
  month.setUTCDate(1);
  function paint(){
    picker.querySelector('h3').textContent=month.toLocaleDateString('ru',{month:'long',year:'numeric',timeZone:'UTC'});
    label.textContent=choosingEnd?'Выберите конец периода':'Выберите начало периода';
    grid.replaceChildren();
    for(const text of ['Пн','Вт','Ср','Чт','Пт','Сб','Вс']){
      const day=document.createElement('small');
      day.textContent=text;
      grid.append(day);
    }
    const cursor=new Date(month);
    while(cursor.getUTCMonth()===month.getUTCMonth()){
      const date=cursor.toISOString().slice(0,10);
      const button=document.createElement('button');
      button.type='button';
      button.textContent=cursor.getUTCDate();
      button.setAttribute('aria-label',date);
      if(cursor.getUTCDate()===1) button.style.gridColumn=(cursor.getUTCDay()+6)%7+1;
      if(date===start.value || date===end.value) button.className='selected';
      else if(date>start.value && date<end.value) button.className='between';
      button.onclick=()=>{
        if(!choosingEnd) start.value=end.value=date;
        else if(date<start.value){
          end.value=start.value;
          start.value=date;
        }else end.value=date;
        choosingEnd=!choosingEnd;
        end.setCustomValidity('');
        paint();
      };
      grid.append(button);
      cursor.setUTCDate(cursor.getUTCDate()+1);
    }
  }
  picker.querySelectorAll('header button').forEach((button,i)=>button.onclick=()=>{
    const next=new Date(month);
    next.setUTCMonth(next.getUTCMonth()+(i?1:-1));
    if(next.getUTCFullYear()>1 && next.getUTCFullYear()<9999) month=next;
    paint();
  });
  for(const field of [start,end]) field.onchange=()=>{
    if(!field.valueAsDate) return;
    month=field.valueAsDate;
    month.setUTCDate(1);
    choosingEnd=false;
    paint();
  };
  picker.hidden=false;
  paint();
}
