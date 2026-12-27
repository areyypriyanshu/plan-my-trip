const list=document.querySelector('#trip-list');
const { escapeHtml, money } = Wayfinder;
async function load(){if(!await Wayfinder.requireSession())return;let r=await Wayfinder.authFetch('/api/trips');if(!r.ok)return;let trips=await r.json();list.innerHTML=trips.length?trips.map(t=>`<article class="trip-item"><div><h2>${escapeHtml(t.destination)}</h2><p>${escapeHtml(t.start_date)} — ${escapeHtml(t.end_date)} · Budget ${money(t.budget)} · Estimate ${money(t.total)}</p></div><button class="link-button" data-open="${Number(t.id)}">View →</button><button class="link-button" data-remove="${Number(t.id)}">Remove</button></article>`).join(''):'<div class="panel empty-panel"><img src="/images/journey.webp" alt="Halftone artwork of a camel and fort under a large sun"><div><h2>Your travel file is empty.</h2><p>Start with a destination and we’ll make it feel real.</p><a class="button" href="/planner.html">Plan a trip →</a></div></div>';
list.querySelectorAll('[data-open]').forEach(b=>b.addEventListener('click',()=>openTrip(Number(b.dataset.open))));
list.querySelectorAll('[data-remove]').forEach(b=>b.addEventListener('click',()=>removeTrip(Number(b.dataset.remove))));}
async function openTrip(id){let r=await Wayfinder.authFetch('/api/trips/'+id);sessionStorage.setItem('trip_plan',JSON.stringify(await r.json()));location='/results.html'}
async function removeTrip(id){await Wayfinder.authFetch('/api/trips/'+id,{method:'DELETE'});load()}
load();
