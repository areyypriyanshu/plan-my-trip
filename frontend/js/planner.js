const form=document.querySelector('#trip-form'); const msg=document.querySelector('.form-message');
const startDate=document.querySelector('#start-date'); const endDate=document.querySelector('#end-date');
const isoDate=date=>`${date.getFullYear()}-${String(date.getMonth()+1).padStart(2,'0')}-${String(date.getDate()).padStart(2,'0')}`;
const today=isoDate(new Date()); startDate.min=today;
const setReturnMinimum=()=>{const minimumDate=new Date(`${(startDate.value||today)}T00:00:00`);minimumDate.setDate(minimumDate.getDate()+1);endDate.min=isoDate(minimumDate);if(endDate.value&&endDate.value<endDate.min)endDate.value=''};
setReturnMinimum(); startDate.addEventListener('change',setReturnMinimum);
form.addEventListener('submit', e=>{e.preventDefault(); const interests=[...document.querySelectorAll('.interests input:checked')].map(i=>i.value); if(!interests.length){msg.textContent='Choose at least one interest so your days feel personal.';return} const d=Object.fromEntries(new FormData(form)); if(d.end_date<=d.start_date){msg.textContent='Your return date needs to be after your departure date.';return} sessionStorage.removeItem('trip_plan');sessionStorage.setItem('trip_request',JSON.stringify({...d,interests})); location='/results.html?planning=1'});

const budgetInput=document.querySelector('#budget-input');
const budgetChips=[...document.querySelectorAll('.budget-chips button')];
const syncBudgetChips=()=>budgetChips.forEach(c=>c.classList.toggle('on',Number(c.dataset.budget)===Number(budgetInput.value)));
budgetChips.forEach(c=>c.addEventListener('click',()=>{budgetInput.value=c.dataset.budget;syncBudgetChips()}));
budgetInput.addEventListener('input',syncBudgetChips); syncBudgetChips();
