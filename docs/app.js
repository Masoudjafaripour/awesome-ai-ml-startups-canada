/* Independent vanilla-JS explorer. No code from the inspiration directory. */
'use strict';

const REGIONS = {
  AB:'Alberta', BC:'British Columbia', MB:'Manitoba', NB:'New Brunswick', NL:'Newfoundland and Labrador',
  NT:'Northwest Territories', NS:'Nova Scotia', NU:'Nunavut', ON:'Ontario', PE:'Prince Edward Island',
  QC:'Québec', SK:'Saskatchewan', YT:'Yukon'
};
const REPO='https://github.com/Masoudjafaripour/awesome-ai-ml-startups-canada';
// Each field has a colour, used for its label and for initials when there is no logo.
const FIELD_COLOURS={'LLMs & Agents':'#5b3fa8','Robotics':'#b3401f','Computer Vision':'#0f6b7d','ML Infrastructure':'#3d4a8f','Healthcare & Bio':'#a82f5c','Climate & Energy':'#2c7040','Enterprise AI':'#2559a8','Fintech':'#7a5600','Geospatial':'#0d6e62','AgTech':'#55701a','Media & Creative':'#963a91','Mobility & Transport':'#9a4b0c','Cybersecurity':'#3b4654','Industrial AI':'#74503a'};
const PAGE=24;
const SIZES=['1–10','11–50','51–200','201–500','501–1,000','1,000+'];
const sizeRank=c=>c.size?SIZES.indexOf(c.size.range):-1;
const sizeText=c=>c.size?`${c.size.range} people${c.size.type.startsWith('estimate')?' (est.)':''}`:'Size unknown';
const SOURCE_LABELS={'government listing':'Gov. sourced','official company website':'Company sourced','municipal business directory':'Municipal sourced','news report':'Media sourced'};
const SUPPORT_LABELS={identity:'identity',location:'location',ai_activity:'AI activity'};
const TOPICS=['LLM','Agents','Robotics','Computer vision','Generative AI','Image generation','Video generation','Fine-tuning','Healthcare','Automation','Geospatial','Autonomous driving','Gaming','Forecasting',...Object.keys(AtlasCore.FINANCE_FILTERS)];
const el=(id)=>document.getElementById(id);
const html=(s)=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const safeUrl=(s)=>{try{const u=new URL(s);return ['https:','http:'].includes(u.protocol)?u.href:null;}catch{return null;}};
const place=(c)=>`${c.city}, ${c.province}`;
const params=new URLSearchParams(location.search);
const state={companies:[],filtered:[],province:params.get('province')||'',city:params.get('city')||'',category:params.get('category')||'',company:'',search:params.get('q')||'',topic:params.get('topic')||'',sort:'name',limit:PAGE,savedOnly:false,early:params.get('early')==='1',saved:new Set(),map:null,markers:null,regions:null};
if(!REGIONS[state.province])state.province='';
try{const initial=JSON.parse(localStorage.getItem('caai-saved')||'[]');state.saved=new Set(Array.isArray(initial)?initial:[]);}catch{}

function start(){
  for(const [code,name] of Object.entries(REGIONS)){
    el('provinceSelect').add(new Option(`${name} (${code})`,code));
    el('suggestProvince').add(new Option(`${name} (${code})`,code));
  }
  el('search').value=state.search;
  el('provinceSelect').value=state.province;
  el('heroSearch').addEventListener('submit',e=>{
    e.preventDefault();resetFilters();state.search=el('heroQuery').value;el('search').value=state.search;update(true);
    el('explore').scrollIntoView();
  });
  el('search').addEventListener('input',e=>{state.search=e.target.value;state.limit=PAGE;update(true);});
  el('provinceSelect').addEventListener('change',e=>{state.province=e.target.value;state.city='';state.limit=PAGE;updateCities();update(true);});
  el('citySelect').addEventListener('change',e=>{state.city=e.target.value;state.limit=PAGE;update(true);});
  el('categorySelect').addEventListener('change',e=>{state.category=e.target.value;state.limit=PAGE;update(true);});
  el('sortSelect').addEventListener('change',e=>{state.sort=e.target.value;update(false);});
  const showResults=()=>el('results').scrollIntoView();
  el('searchBtn').addEventListener('click',showResults);
  el('search').addEventListener('keydown',e=>{if(e.key==='Enter')showResults();});
  el('resetBtn').addEventListener('click',resetFilters);
  el('savedBtn').addEventListener('click',()=>{state.savedOnly=!state.savedOnly;state.limit=PAGE;update(true);});
  el('earlyBtn').addEventListener('click',()=>{state.early=!state.early;update(false);});
  el('loadMore').addEventListener('click',()=>{state.limit+=PAGE;renderCards();});
  el('exportBtn').addEventListener('click',exportCSV);
  for(const id of ['suggestBtn','sidebarSuggest','footerSuggest']) el(id).addEventListener('click',()=>el('suggestDialog').showModal());
  el('closeSuggest').addEventListener('click',()=>el('suggestDialog').close());
  el('closeCompany').addEventListener('click',()=>el('companyDialog').close());
  el('companyDialog').addEventListener('close',()=>{state.company='';syncURL();});
  el('suggestForm').addEventListener('submit',suggest);
  for(const dlg of [el('companyDialog'),el('suggestDialog')])dlg.addEventListener('click',e=>{if(e.target===dlg)dlg.close();});
  document.addEventListener('keydown',e=>{if(e.key==='/'&&!['INPUT','TEXTAREA','SELECT'].includes(document.activeElement.tagName)&&!e.ctrlKey&&!e.metaKey){e.preventDefault();el('search').focus();}});
  el('topicChips').innerHTML=TOPICS.map(t=>`<button class="topic-chip" data-topic="${html(t)}" type="button">${html(t)}</button>`).join('');
  el('topicChips').addEventListener('click',e=>{const b=e.target.closest('[data-topic]');if(!b)return;const t=b.dataset.topic;state.topic=state.topic===t?'':t;state.limit=PAGE;update(true);});
  fetch('./data/companies.json',{cache:'no-cache'}).then(r=>{if(!r.ok)throw Error(`HTTP ${r.status}`);return r.json();}).then(data=>{
    if(!Array.isArray(data))throw Error('Invalid company dataset');
    state.companies=data;state.phrases=AtlasCore.phrases(data);
    el('searchTerms').innerHTML=[...new Set(data.flatMap(c=>Object.keys(c.keywords||{})))].sort((a,b)=>a.localeCompare(b)).map(k=>`<option value="${html(k)}"></option>`).join('');
    for(const c of data){c.financeFilters=AtlasCore.financeFilters(c);c.searchText=AtlasCore.fold([...c.financeFilters,c.name,c.legal_name,c.hq,c.city,c.municipality,REGIONS[c.province],c.province,c.category,c.description,...(c.tags||[]),...Object.keys(c.keywords||{})].join(' | '));}
    const main=data.filter(c=>!AtlasCore.isEarly(c));
    el('companyStat').textContent=main.length;
    el('cityStat').textContent=new Set(main.map(c=>`${c.city}/${c.province}`)).size;
    const cats=[...new Set(data.map(c=>c.category))].sort((a,b)=>a.localeCompare(b));
    cats.forEach(x=>el('categorySelect').add(new Option(x,x)));
    if(!cats.includes(state.category))state.category='';
    el('categorySelect').value=state.category;
    updateCities();initMap();update(true);
    if(params.get('company'))showCompany(params.get('company'));
  }).catch(err=>{el('cards').innerHTML=`<div class="empty"><strong>Could not load the directory.</strong>Run <code>python3 -m http.server 8000 -d docs</code>, then open <code>http://localhost:8000</code>.<br/>${html(err.message)}</div>`;});
}
function updateCities(){
  const names=[...new Set(state.companies.filter(c=>!state.province||c.province===state.province).map(c=>c.city))].sort((a,b)=>a.localeCompare(b));
  const sel=el('citySelect');sel.replaceChildren(new Option('All cities',''));
  names.forEach(n=>sel.add(new Option(n,n)));
  if(!names.includes(state.city))state.city='';sel.value=state.city;
}
function filterCompany(c){
  if(state.province&&c.province!==state.province)return false;
  if(state.city&&c.city!==state.city)return false;
  if(state.category&&c.category!==state.category)return false;
  if(state.savedOnly&&!state.saved.has(c.id))return false;
  if(!AtlasCore.matchesQuery(c.searchText,state.search,state.phrases))return false;
  return Object.hasOwn(AtlasCore.FINANCE_FILTERS,state.topic)?c.financeFilters.includes(state.topic):AtlasCore.matchesQuery(c.searchText,state.topic,state.phrases);
}
function update(zoomMap){
  const matches=state.companies.filter(filterCompany),early=matches.filter(AtlasCore.isEarly).length;
  // Saved companies always show, whatever their sources.
  state.filtered=state.early||state.savedOnly?matches:matches.filter(c=>!AtlasCore.isEarly(c));
  el('earlyWrap').hidden=!early||state.savedOnly;
  el('earlyBtn').textContent=state.early?`Hide ${early} early ${early===1?'listing':'listings'}`:`Show ${early} early ${early===1?'listing':'listings'}`;
  el('earlyBtn').setAttribute('aria-pressed',String(state.early));
  const comparators={size:(a,b)=>sizeRank(b)-sizeRank(a)||a.name.localeCompare(b.name),name:(a,b)=>a.name.localeCompare(b.name),city:(a,b)=>a.city.localeCompare(b.city)||a.name.localeCompare(b.name),category:(a,b)=>a.category.localeCompare(b.category)||a.name.localeCompare(b.name)};
  state.filtered.sort(comparators[state.sort]);
  el('resultCount').textContent=state.filtered.length;
  el('matchCount').textContent=`${state.filtered.length} ${state.filtered.length===1?'company':'companies'} found`;
  const where=[state.city|| (state.province?REGIONS[state.province]:'across Canada')];
  if(state.category)where.push(state.category);
  if(state.topic)where.push(state.topic);
  if(state.savedOnly)where.push('saved');
  el('filterSummary').textContent=where.join(' · ');
  el('savedBtn').setAttribute('aria-pressed',String(state.savedOnly));
  el('savedBtn').innerHTML=`${state.savedOnly?'★':'☆'} Saved <span id="savedCount">${state.saved.size}</span>`;
  for(const b of el('topicChips').querySelectorAll('[data-topic]')){b.classList.toggle('selected',b.dataset.topic===state.topic);b.setAttribute('aria-pressed',String(b.dataset.topic===state.topic));}
  syncURL();
  renderCards();renderMap(zoomMap);
}
// Keep filters and the open company in the address, so any view can be shared.
function syncURL(){
  const q=new URLSearchParams();for(const k of ['province','city','category'])if(state[k])q.set(k,state[k]);
  if(state.search.trim())q.set('q',state.search.trim());if(state.topic)q.set('topic',state.topic);if(state.early)q.set('early','1');if(state.company)q.set('company',state.company);
  try{history.replaceState(null,'',location.pathname+(q.toString()?'?'+q.toString():'')+location.hash);}catch{}
}
function logo(c){
  return c.logo?`<span class="logo"><img src="./${html(c.logo)}" alt="" width="40" height="40" loading="lazy" /></span>`:`<span class="logo logo-initial" aria-hidden="true">${html(c.name.slice(0,1).toUpperCase())}</span>`;
}
// A star marks companies whose head office is in another country.
function nameHtml(c){
  return html(c.name)+(c.hq?` <span class="hq-mark" role="img" aria-label="Headquartered outside Canada" title="Headquarters: ${html(c.hq)}">*</span>`:'');
}
const nameText=c=>c.name+(c.hq?' *':'');
function card(c){
  const kind=c.evidence?.[0]?.type||'supporting source';
  return `<article class="company-card" data-id="${html(c.id)}" style="--field:${FIELD_COLOURS[c.category]||'#3b4654'}">
  <div class="card-top">${logo(c)}<div class="card-heading"><h4>${nameHtml(c)}</h4><span>${html(place(c))}</span><span class="size">${html(sizeText(c))}</span></div><button class="favorite ${state.saved.has(c.id)?'active':''}" data-fave="${html(c.id)}" aria-label="${state.saved.has(c.id)?'Remove':'Save'} ${html(c.name)}" title="Save company">${state.saved.has(c.id)?'★':'☆'}</button></div>
  <p>${html(c.description)}</p><div class="card-tags"><span class="field-tag">${html(c.category)}</span> ${html((c.tags||[]).slice(0,2).join(", "))}</div>
  <div class="card-footer"><span class="source-type">${html(SOURCE_LABELS[kind]||'Sourced')}</span><div class="card-actions">${safeUrl(c.website)?`<a href="${html(safeUrl(c.website))}" target="_blank" rel="noopener noreferrer">Website</a>`:''}<button type="button" data-details="${html(c.id)}">Details</button></div></div></article>`;
}
function renderCards(){
  const root=el('cards');
  root.innerHTML=state.filtered.length?state.filtered.slice(0,state.limit).map(card).join(''):'<div class="empty"><strong>No matches found.</strong>Try another city or category, or suggest a missing company.</div>';
  el('loadMore').hidden=state.filtered.length<=state.limit;
  root.querySelectorAll('[data-fave]').forEach(b=>b.addEventListener('click',()=>toggleFavorite(b.dataset.fave)));
  root.querySelectorAll('[data-details]').forEach(b=>b.addEventListener('click',()=>showCompany(b.dataset.details)));
}
function toggleFavorite(id){if(state.saved.has(id))state.saved.delete(id);else state.saved.add(id);try{localStorage.setItem('caai-saved',JSON.stringify([...state.saved]));}catch{}
  update(false);
  // Cards are re-rendered, so return keyboard focus to the same button.
  (document.querySelector(`[data-fave="${CSS.escape(id)}"]`)||el('savedBtn')).focus({preventScroll:true});
}
function showCompany(id){
  const c=state.companies.find(x=>x.id===id);if(!c)return;
  const topics=AtlasCore.topics(c);
  const official=safeUrl(c.website),careers=safeUrl(c.careers),github=safeUrl(c.github);
  const links=[[official,'Visit website'],[careers,'Careers'],[github,'GitHub']].filter(([u])=>u);
  el('companyDetail').innerHTML=`<div class="detail-type">${html(c.category)}</div><h2>${nameHtml(c)}</h2><p class="detail-place">${html(place(c))}, Canada${c.municipality?` · part of ${html(c.municipality)}`:''}</p>${c.hq?`<p class="detail-hq">* Headquarters: ${html(c.hq)}</p>`:''}${c.legal_name&&c.legal_name!==c.name?`<p class="detail-legal">Listed in the source as ${html(c.legal_name)}</p>`:''}<p class="detail-short">${html(c.description)}</p>${c.about?`<h3>What they do</h3><p class="detail-about">${html(c.about)}</p>`:''}<h3>Topics</h3><div class="detail-chips">${topics.map(t=>`<span>${html(t)}</span>`).join('')}</div><dl class="detail-people"><div><dt>People</dt><dd>${c.size?html(sizeText(c).replace(' people','')):'Not found'}</dd></div><div><dt>AI/ML team</dt><dd>${c.ai_team?`${html(c.ai_team.count)} <small>${html(c.ai_team.role)}</small>`:'Not found'}</dd></div></dl><div class="detail-links">${links.map(([u,t])=>`<a href="${html(u)}" target="_blank" rel="noopener noreferrer">${t}</a>`).join('')}</div><div class="evidence-box"><h3>Sources</h3>${(c.evidence||[]).map(e=>`<p>${html(e.type)} · checked ${html(e.checked_on)}${e.supports?` · supports ${html(e.supports.map(s=>SUPPORT_LABELS[s]||s).join(', '))}`:''}<br/><a href="${html(safeUrl(e.url)||'#')}" target="_blank" rel="noopener noreferrer">${html(e.url)}</a></p>`).join('')}${c.review_note?`<p class="review-note"><strong>Needs another look:</strong> ${html(c.review_note)}</p>`:''}${c.size?`<p>Company size: ${html(c.size.range)} people. ${html(c.size.type)}, checked ${html(c.size.checked_on)}.<br/><a href="${html(safeUrl(c.size.url)||'#')}" target="_blank" rel="noopener noreferrer">${html(c.size.url)}</a></p>`:''}${c.ai_team?`<p>AI/ML team: ${html(c.ai_team.count)} ${html(c.ai_team.role)}. Checked ${html(c.ai_team.checked_on)}.<br/><a href="${html(safeUrl(c.ai_team.url)||'#')}" target="_blank" rel="noopener noreferrer">${html(c.ai_team.url)}</a></p>`:''}<p>${c.location?`Map position: ${c.location.precision==='area'?'approximate area':'postal code'}, from <a href="${html(safeUrl(c.location.url)||'#')}" target="_blank" rel="noopener noreferrer">this source</a>.`:'No address found, so it has no pin on the city map.'} Startup status, hiring and company ownership may have changed.</p></div>`;
  if(!el('companyDialog').open)el('companyDialog').showModal();
  state.company=id;syncURL();
}
function resetFilters(){Object.assign(state,{search:'',province:'',city:'',category:'',topic:'',savedOnly:false,early:false,limit:PAGE});el('search').value='';el('provinceSelect').value='';el('categorySelect').value='';updateCities();update(true);}
const MAP_HOME=[[41,-141],[71,-52]];
// From this zoom level the map shows streets and one pin per company.
const STREET_ZOOM=10,PIN_GROUP=12;
// Where each province name sits, and the cities named on the national map, largest first.
const REGION_LABELS={BC:[55.2,-125],AB:[56.8,-114.8],SK:[55.6,-105.8],MB:[56,-97.5],ON:[52.6,-87.5],QC:[53.5,-72.5],NL:[53.8,-61.2],NB:[46.6,-66.4],NS:[44.6,-63.8],PE:[46.4,-63.3],YT:[64,-136],NT:[65,-120],NU:[65.5,-97]};
const ELSEWHERE=[['United States',41.5,-100],['Alaska',64.5,-151],['Greenland',69,-42],['Pacific Ocean',46.5,-140],['Atlantic Ocean',43,-48],['Hudson Bay',59.5,-85.5]];
const CITY_LABELS=[['Toronto',43.65,-79.38],['Montréal',45.5,-73.57],['Vancouver',49.28,-123.12],['Calgary',51.05,-114.07],['Edmonton',53.55,-113.49],['Ottawa',45.42,-75.7],['Winnipeg',49.9,-97.14],['Québec City',46.81,-71.21],['Halifax',44.65,-63.57],["St. John's",47.56,-52.71],['Saskatoon',52.13,-106.67],['Regina',50.45,-104.62],['Victoria',48.43,-123.37],['Whitehorse',60.72,-135.06],['Yellowknife',62.45,-114.37],['Iqaluit',63.75,-68.52],['Fredericton',45.96,-66.64],['Charlottetown',46.24,-63.13],['Thunder Bay',48.38,-89.25],['Kelowna',49.89,-119.5],['London',42.98,-81.25],['Waterloo',43.47,-80.52],['Windsor',42.31,-83.04],['Sudbury',46.49,-81],['Moncton',46.09,-64.77],['Saguenay',48.43,-71.07],['Prince George',53.92,-122.75],['Kingston',44.23,-76.49],['Sherbrooke',45.4,-71.89],['Lethbridge',49.69,-112.83]];
function initMap(){
  if(!window.L){renderSketchMap();return;}
  el('map').innerHTML='';
  state.map=L.map('map',{scrollWheelZoom:false,minZoom:2,maxZoom:18,zoomSnap:.25,maxBounds:[[30,-175],[86,-20]]}).fitBounds(MAP_HOME);
  state.map.attributionControl.setPrefix('<a href="https://leafletjs.com">Leaflet</a>');
  state.markers=L.layerGroup().addTo(state.map);
  state.labels=L.layerGroup().addTo(state.map);
  const Fit=L.Control.extend({options:{position:'topleft'},onAdd(){
    const box=L.DomUtil.create('div','leaflet-bar'),b=L.DomUtil.create('button','fit-button',box);
    b.type='button';b.id='fitBtn';b.title='Fit map to selection';b.setAttribute('aria-label',b.title);
    b.innerHTML='<svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true"><path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5" fill="none" stroke="currentColor" stroke-width="2.4"/></svg>';
    L.DomEvent.disableClickPropagation(box);b.addEventListener('click',()=>renderMap(true));return box;
  }});
  new Fit().addTo(state.map);
  state.streets=L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,className:'street-tiles',attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'});
  for(const id of ['map','mapCaption'])el(id).addEventListener('click',e=>{const b=e.target.closest('[data-open]');if(b)showCompany(b.dataset.open);});
  state.map.on('zoomend',()=>renderMap(false));state.map.on('moveend',renderLabels);
  fetch('./data/neighbours.geojson').then(r=>r.ok?r.json():Promise.reject(Error(`HTTP ${r.status}`))).then(data=>{
    state.neighbours=L.geoJSON(data,{interactive:false,style:{color:'#b9c3b4',weight:.8,fillColor:'#e6e8da',fillOpacity:1}});renderMap(false);
  }).catch(err=>console.warn('Neighbouring land unavailable:',err.message));
  fetch('./data/canada.geojson').then(r=>{if(!r.ok)throw Error(`HTTP ${r.status}`);return r.json();}).then(data=>{
    state.regions=L.geoJSON(data,{attribution:'Natural Earth',style:regionStyle,onEachFeature:(f,layer)=>{
      layer.bindTooltip(f.properties.name,{sticky:true});
      layer.on('click',()=>setPlace(state.province===f.properties.code?'':f.properties.code,''));
    }});
    renderMap(Boolean(state.province||state.city));
  }).catch(err=>console.warn('Province outlines unavailable:',err.message));
}
function regionStyle(f){
  const on=f.properties.code===state.province;
  return {color:'#1d2421',weight:on?2:.9,fillColor:on?'#f0b98d':'#fbf6ec',fillOpacity:1};
}
function setPlace(province,city){state.province=province;state.city=city;state.limit=PAGE;el('provinceSelect').value=province;updateCities();update(true);}
function citiesInView(){
  const byCity=new Map();
  for(const c of state.filtered){const key=`${c.province}:${c.city}`;if(!byCity.has(key))byCity.set(key,{province:c.province,city:c.city,lat:c.lat,lng:c.lng,count:0});byCity.get(key).count++;}
  return [...byCity.values()];
}
function renderMap(zoom){
  if(!state.map){renderSketchMap();return;}
  const cities=citiesInView();
  if(zoom){
    // Moving first keeps clusters correct for the new zoom level.
    // A province shows its whole outline; a city zooms in a little from that.
    const city=state.city&&state.companies.find(c=>c.city===state.city&&(!state.province||c.province===state.province));
    const code=state.province||city?.province;
    const region=code&&state.regions?.getLayers().find(l=>l.feature.properties.code===code);
    const view=region?region.getBounds():MAP_HOME,padding=region?[20,20]:[0,0];
    if(city)showCity(city);
    else state.map.fitBounds(view,{padding,animate:false});
  }
  const streets=state.map.getZoom()>=STREET_ZOOM;
  const show=(layer,on)=>{if(layer&&state.map.hasLayer(layer)!==on)on?layer.addTo(state.map):layer.remove();};
  show(state.streets,streets);show(state.regions,!streets);show(state.neighbours,!streets);state.neighbours?.bringToBack();
  el('mapCaption').textContent=streets?'Pins mark each company’s postal code area, not its exact door. Where pins are crowded, a line leads to the real spot. Select one for details.':'Select a province or a marker to filter. Select a city for its street map.';
  const missing=streets&&state.city?state.filtered.filter(c=>!c.location):[];
  if(missing.length)el('mapCaption').insertAdjacentHTML('beforeend',` No address found, so shown at the city centre: ${missing.map(c=>`<button type="button" class="text-button" data-open="${html(c.id)}">${nameHtml(c)}</button>`).join(', ')}.`);
  state.markers.clearLayers();state.labels.clearLayers();
  if(streets){renderCompanyPins();return;}
  if(state.regions)state.regions.setStyle(regionStyle);
  const points=cities.map(c=>({...c,...(({x,y})=>({x,y}))(state.map.latLngToLayerPoint([c.lat,c.lng]))}));
  const groups=AtlasCore.clusterPoints(points,30);
  state.groups=groups;renderLabels();
  for(const group of groups){
    const n=group.count,main=group.members[0],size=Math.min(44,26+n);
    const single=group.members.length===1;
    const label=`${single?place(main):`${place(main)} and ${group.members.length-1} nearby`}: ${n} organization${n===1?'':'s'}`;
    const icon=L.divIcon({className:'',html:`<div class="atlas-pin" style="width:${size}px;height:${size}px">${n}</div>`,iconSize:[size,size]});
    const marker=L.marker([main.lat,main.lng],{icon,riseOnHover:true}).bindTooltip(html(label)).on('click keypress',e=>{
      if(e.type==='keypress'&&e.originalEvent.key!=='Enter')return;
      if(single)setPlace(main.province,main.city);
      else state.map.fitBounds(group.members.map(m=>[m.lat,m.lng]),{padding:[60,60],maxZoom:STREET_ZOOM-1});
    }).addTo(state.markers);
    // Leaflet only applies `alt` to image icons, so name these buttons explicitly.
    marker.getElement()?.setAttribute('aria-label',label);
  }
}
function renderLabels(){
  state.labels.clearLayers();
  if(state.map.getZoom()>=STREET_ZOOM)return;
  const groups=state.groups||[],size=state.map.getSize(),small=size.x<600&&state.map.getZoom()<4;
  const at=(lat,lng)=>state.map.latLngToLayerPoint([lat,lng]),o=state.map.containerPointToLayerPoint([0,0]),radius=g=>Math.min(44,26+g.count)/2;
  const taken=[[o.x,o.y,o.x+50,o.y+122],...groups.map(g=>{const r=radius(g)+2;return [g.x-r,g.y-r,g.x+r,g.y+r];})];
  const named=new Set(),cities=[];
  for(const [name,lat,lng] of CITY_LABELS){
    const p=at(lat,lng),near=groups.find(g=>Math.hypot(g.x-p.x,g.y-p.y)<radius(g)+4);
    // A marker covering several cities carries only the largest one's name.
    if(near&&named.has(near))continue;
    if(near)named.add(near);
    cities.push({name,x:near?near.x:p.x,y:near?near.y:p.y,gap:near?radius(near)+4:6,w:name.length*6.6+4,h:15,dot:!near});
  }
  const regions=Object.entries(REGION_LABELS).map(([code,[lat,lng]])=>{
    const p=at(lat,lng),lines={BC:['British','Columbia'],NL:['Newfoundland','and Labrador'],NT:['Northwest','Territories'],NB:['New','Brunswick'],NS:['Nova','Scotia']}[code]||[REGIONS[code]];
    const box=l=>({name:l.join('\n'),w:Math.max(...l.map(x=>x.length))*8.4+4,h:l.length*16});
    return {...(small||(code==='SK'&&state.map.getZoom()<4)?box([code]):box(lines)),short:box([code]),x:p.x,y:p.y,centred:true,region:true};
  });
  const main=small?3:7,elsewhere=small?[]:ELSEWHERE.map(([name,lat,lng])=>{const p=at(lat,lng);return {name,x:p.x,y:p.y,w:name.length*8.4,h:16,centred:true,region:true,far:true};});
  for(const l of AtlasCore.placeLabels([...cities.slice(0,main),...regions,...cities.slice(main),...elsewhere],taken,[o.x,o.y,o.x+size.x,o.y+size.y])){
    L.marker(state.map.layerPointToLatLng([l.left,l.top]),{interactive:false,keyboard:false,zIndexOffset:-1000,icon:L.divIcon({className:`map-label${l.region?' region':''}${l.far?' far':''}`,html:html(l.name),iconSize:[l.w,l.h],iconAnchor:[0,0]})}).addTo(state.labels);
    if(l.dot)L.circleMarker(state.map.layerPointToLatLng([l.x,l.y]),{radius:2.5,weight:0,fillColor:'#1d2421',fillOpacity:1,interactive:false}).addTo(state.labels);
  }
}
function showCity(city){
  // Filtered: frame every match. Otherwise leave out a few distant companies only where they would shrink a busy city.
  const inCity=list=>list.filter(c=>c.city===city.city&&c.province===city.province&&c.location),matching=inCity(state.filtered),all=inCity(state.companies),filtered=matching.length>0&&matching.length<all.length;
  const here=(filtered?matching:all).map(c=>L.latLng(c.location.lat,c.location.lng));
  const centre=L.latLng(city.lat,city.lng),near=here.filter(p=>p.distanceTo(centre)<15000),points=!filtered&&near.length>=10&&here.length-near.length<=near.length*.05?[...near]:[...here];
  if((filtered?state.filtered:state.companies).some(c=>c.city===city.city&&c.province===city.province&&!c.location))points.push(centre);
  if(points.length<2&&!here.length){state.map.setView(centre,12,{animate:false});return;}
  const bounds=L.latLngBounds(points),zoom=Math.floor(state.map.getBoundsZoom(bounds,false,L.point(80,80)));
  state.map.setView(bounds.getCenter(),Math.max(STREET_ZOOM,Math.min(zoom,14)),{animate:false});
}
function renderCompanyPins(){
  const at=(lat,lng,rest)=>({lat,lng,count:1,...rest,...(({x,y})=>({x,y}))(state.map.latLngToLayerPoint([lat,lng]))});
  const list=companies=>`<ul class="pin-list">${companies.map(c=>`<li><button type="button" class="text-button" data-open="${html(c.id)}">${nameHtml(c)}</button><span>${html(c.category)}</span></li>`).join('')}</ul>`;
  const add=(point,icon,label,popup,click)=>{
    const marker=L.marker([point.lat,point.lng],{icon,riseOnHover:true}).bindTooltip(html(label)).addTo(state.markers);
    if(popup)marker.bindPopup(popup,{maxHeight:240});
    if(click)marker.on('click keypress',e=>{if(e.type!=='keypress'||e.originalEvent.key==='Enter')click();});
    marker.getElement()?.setAttribute('aria-label',label);
  };
  const badge=n=>{const size=Math.min(44,28+n);return L.divIcon({className:'',html:`<div class="atlas-pin" style="width:${size}px;height:${size}px">${n}</div>`,iconSize:[size,size]});};
  const located=state.filtered.filter(c=>c.location).map(c=>at(c.location.lat,c.location.lng,{company:c}));
  // Small groups are spread into separate pins; only crowded spots become a number.
  const pins=[],crowds=[];
  for(const group of AtlasCore.clusterPoints(located,32)){
    if(group.members.length<=PIN_GROUP)pins.push(...group.members);else crowds.push({...group.members[0],fixed:true,members:group.members});
  }
  // Companies with no known address share one marker at the city centre, so none is left off the map.
  const unplaced=new Map();
  for(const c of state.filtered.filter(c=>!c.location)){const key=`${c.province}:${c.city}`;if(!unplaced.has(key))unplaced.set(key,[]);unplaced.get(key).push(c);}
  for(const companies of unplaced.values())pins.push({...at(companies[0].lat,companies[0].lng),unplaced:companies});
  for(const pin of AtlasCore.spreadPoints([...crowds,...pins],40)){
    if(pin.unplaced){
      const n=pin.unplaced.length;
      add(state.map.layerPointToLatLng([pin.x,pin.y]),L.divIcon({className:'',html:`<div class="company-pin unplaced">${n}</div>`,iconSize:[36,36]}),
        `${n} ${n===1?'company':'companies'} in ${pin.unplaced[0].city} with no address found`,`<p class="pin-note">No address found. Shown at the city centre.</p>${list(pin.unplaced)}`);
      continue;
    }
    if(pin.members){
      const companies=pin.members.map(m=>m.company),bounds=L.latLngBounds(pin.members.map(m=>[m.lat,m.lng]));
      const together=bounds.getNorthEast().equals(bounds.getSouthWest())||state.map.getZoom()>=state.map.getMaxZoom();
      add(pin,badge(companies.length),`${companies.length} companies: ${companies.slice(0,3).map(nameText).join(', ')}…`,
        together&&list(companies),together?null:()=>state.map.fitBounds(bounds,{padding:[60,60],maxZoom:state.map.getMaxZoom()}));
      continue;
    }
    const c=pin.company,spot=[pin.lat,pin.lng],shown=state.map.layerPointToLatLng([pin.x,pin.y]);
    if(state.map.latLngToLayerPoint(spot).distanceTo([pin.x,pin.y])>10){
      L.polyline([spot,shown],{color:'#1d2421',weight:1.5,interactive:false}).addTo(state.markers);
      L.circleMarker(spot,{radius:3,color:'#1d2421',fillColor:'#1d2421',fillOpacity:1,interactive:false}).addTo(state.markers);
    }
    const inner=c.logo?`<img src="./${html(c.logo)}" alt="" />`:html(c.name[0]);
    add(shown,L.divIcon({className:'',html:`<div class="company-pin">${inner}</div>${c.hq?'<span class="pin-star" aria-hidden="true">*</span>':''}`,iconSize:[36,36]}),c.hq?`${c.name} * (headquarters: ${c.hq})`:c.name,list([c]));
  }
}
function renderSketchMap(){
  // Offline fallback: longitude/latitude scatter plot, not a street map or provincial boundaries.
  // The same click-to-filter interaction works without tile/JavaScript CDNs.
  const w=920,h=300,px=55,py=28;
  const x=lng=>px+(lng+142)/93*(w-px*2);
  const y=lat=>py+(80-lat)/42*(h-py*2);
  const grid=[-135,-120,-105,-90,-75,-60].map(n=>`<line x1="${x(n)}" y1="0" x2="${x(n)}" y2="${h}" stroke="#9db9b6" stroke-width="0.8" stroke-dasharray="2 7"/>`).join('')+
      [45,55,65,75].map(n=>`<line y1="${y(n)}" x1="0" y2="${y(n)}" x2="${w}" stroke="#9db9b6" stroke-width="0.8" stroke-dasharray="2 7"/>`).join('');
  const cities=new Map();for(const c of state.filtered){const k=`${c.province}:${c.city}`;if(!cities.has(k))cities.set(k,{...c,count:0});cities.get(k).count++;}
  const dots=[...cities.values()].map(c=>`<g data-place="${html(c.province+':'+c.city)}" tabindex="0" role="button" aria-label="Filter ${html(place(c))} (${c.count} organizations)"><circle cx="${x(c.lng)}" cy="${y(c.lat)}" r="${Math.min(14,6+c.count/2)}" fill="#c23b22" fill-opacity=".24" stroke="#c23b22" stroke-width="1.5"/><circle cx="${x(c.lng)}" cy="${y(c.lat)}" r="2" fill="#c23b22"/><title>${html(place(c))}: ${c.count} organization(s)</title></g>`).join('');
  el('map').innerHTML=`<svg class="sketch-map" viewBox="0 0 ${w} ${h}" role="img" aria-label="Longitude and latitude plot of Canadian AI organizations"><defs><radialGradient id="sketchGrad"><stop offset="0" stop-color="#cfe3df"/><stop offset="1" stop-color="#cfe3df"/></radialGradient></defs><rect width="${w}" height="${h}" fill="url(#sketchGrad)"/>${grid}<text x="25" y="38" fill="#4b5b57" font-size="11" letter-spacing="2">PACIFIC</text><text x="725" y="42" fill="#4b5b57" font-size="11" letter-spacing="2">ARCTIC</text><text x="778" y="268" fill="#4b5b57" font-size="11" letter-spacing="2">ATLANTIC</text>${dots}<text x="28" y="${h-21}" fill="#4b5b57" font-size="11">CITY DISTRIBUTION · LONGITUDE / LATITUDE</text></svg>`;
  for(const node of el('map').querySelectorAll('[data-place]')){
    const choose=()=>{const [province,...part]=node.getAttribute('data-place').split(':');state.province=province;state.city=part.join(':');state.limit=PAGE;el('provinceSelect').value=province;updateCities();update(false);};
    node.addEventListener('click',choose);
    node.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();choose();}});
  }
}
function exportCSV(){
  const fields=['name','city','province','headquarters_if_outside_canada','category','description','company_size','company_size_source','website','source_url','last_checked'];
  const csv=[fields.join(','),...state.filtered.map(c=>[c.name,c.city,c.province,c.hq,c.category,c.description,c.size?.range,c.size?.type,c.website,c.evidence?.[0]?.url,c.last_checked].map(AtlasCore.csvCell).join(','))].join('\r\n');
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\uFEFF',csv],{type:'text/csv;charset=utf-8'}));a.download='canadian-ai-atlas-filtered.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}
async function suggest(e){
  e.preventDefault();const form=new FormData(e.target);const data={name:String(form.get('name')||'').trim(),city:String(form.get('city')||'').trim(),province:form.get('province'),category:'Needs review',description:String(form.get('description')||'').trim(),source_url:String(form.get('source')||'').trim(),review_status:'candidate'};
  const content=JSON.stringify(data,null,2);
  el('suggestOutput').value=content;el('suggestOutput').hidden=false;
  el('suggestIssue').href=`${REPO}/issues/new?${new URLSearchParams({title:`Add company: ${data.name}`,body:'```json\n'+content+'\n```'})}`;el('suggestIssue').hidden=false;
  try{await navigator.clipboard.writeText(content);el('suggestMessage').textContent='Copied! Paste this into a repository issue or pull request for review.';}
  catch{el('suggestMessage').textContent='Copy the JSON above and submit it through a repository issue or pull request.';}
}
document.addEventListener('DOMContentLoaded',start);
