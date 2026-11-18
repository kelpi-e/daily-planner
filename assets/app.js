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
if(search) search.onsubmit=e=>{
  if(!e.submitter?.name){
    const active=search.querySelector('.chosen');
    if(active.value){
      const input=document.createElement('input');
      input.type='hidden';input.name='status';input.value=active.value;search.append(input);
    }
  }
};
