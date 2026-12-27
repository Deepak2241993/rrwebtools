(() => {
const $ = id => document.getElementById(id);
const form = $('brokenLinkForm'), base = form.action;
let sid = sessionStorage.getItem('rrinfoBrokenScan'), rows = [], offset = 0, busy = false, active = false, timer;
const url = suffix => `${base}/${encodeURIComponent(sid)}${suffix || ''}`;
async function api(endpoint, body) {
    const response = await fetch(endpoint, {credentials:'same-origin', cache:'no-store', ...(body === undefined ? {} : {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})});
    const contentType = response.headers.get('content-type') || '';
    if (!contentType.includes('application/json')) {
        throw new Error('Server returned an unexpected response (HTTP ' + response.status + '). Check the Flask server logs and service availability.');
    }
    const result = await response.json();
    if (!response.ok || !result.status) throw new Error(result.message || 'Request failed');
    return result.data;
}
function controls() {
    form.querySelectorAll('button[type=submit]').forEach(b => b.disabled = busy || active);
    $('stopScan').disabled = busy || !active;
    $('newScan').disabled = busy || active;
    $('websiteUrl').readOnly = Boolean(sid);
}
function renderRows() {
    const status=$('statusFilter').value, search=$('searchLink').value.toLowerCase();
    const fragment=document.createDocumentFragment();
    for (const row of rows) {
        if (status!=='all' && row.status!==status) continue;
        if (!`${row.url} ${row.anchor_text || ''}`.toLowerCase().includes(search)) continue;
        const tr=document.createElement('tr');
        for (const value of [row.url,row.anchor_text,row.type,row.status_code,row.status,row.redirect_url || row.error,row.response_time_ms]) {
            const td=document.createElement('td'); td.textContent=value ?? '—'; tr.append(td);
        }
        tr.cells[4].className=row.status==='Working'?'scan-good':row.status==='Broken'?'scan-bad':'scan-other'; fragment.append(tr);
    }
    $('linkTableBody').replaceChildren(fragment);
}
function render(s) {
    active=['queued','running','stopping'].includes(s.status);
    $('websiteUrl').value=s.url;
    const c=s.counts || {}, values={'Total links':s.total_links,'Checked':s.checked,'Remaining in scan':s.available-s.checked,'Outside scan limit':s.total_links-s.available,'Working':c.Working||0,'Broken':c.Broken||0,'Redirect':c.Redirect||0,'Other':s.checked-(c.Working||0)-(c.Broken||0)-(c.Redirect||0)};
    $('scanCards').replaceChildren();
    for(const [label,value] of Object.entries(values)) {const card=document.createElement('div'), number=document.createElement('strong'), text=document.createElement('span'); number.textContent=value;text.textContent=label;card.append(number,text);$('scanCards').append(card);}
    const pct=s.available?100*s.checked/s.available:s.initialized?100:0;
    $('scanProgress').value=pct; $('scanProgressText').textContent=`${s.checked} / ${s.available} selected links (${pct.toFixed(1)}%)`;
    $('scanStatus').textContent=`Status: ${s.status}${s.error?' — '+s.error:''}`;
    $('csvDownload').hidden=!s.checked; $('csvDownload').href=url('/csv');
    controls();
}
async function poll() {
    clearTimeout(timer); if(!sid || busy) return;
    busy=true; controls();
    try {
        const s=await api(url()); render(s);
        while(offset<s.checked) {const page=await api(url(`/results?offset=${offset}`)); if(!page.links.length) break; rows.push(...page.links);offset=page.next_offset;}
        renderRows(); $('scanError').textContent='';
    } catch(e) {$('scanError').textContent=e.message;}
    finally {busy=false;controls(); if(sid) timer=setTimeout(poll,active?1500:5000);}
}
form.addEventListener('submit',async e=>{
    e.preventDefault(); if(busy||active)return; busy=true;controls();clearTimeout(timer);
    try {const mode=e.submitter?.value || 'next'; const result=sid?await api(url('/resume'),{mode}):await api(base,{url:$('websiteUrl').value.trim(),mode});sid=result.scan_id;sessionStorage.setItem('rrinfoBrokenScan',sid);active=true;$('scanError').textContent='';}
    catch(e){$('scanError').textContent=e.message;}
    finally{busy=false;controls();poll();}
});
$('stopScan').addEventListener('click',async()=>{if(!sid||busy)return;busy=true;controls();try{await api(url('/stop'),{});}catch(e){$('scanError').textContent=e.message;}finally{busy=false;controls();poll();}});
$('newScan').addEventListener('click',()=>{if(active||busy)return;clearTimeout(timer);sid=null;sessionStorage.removeItem('rrinfoBrokenScan');rows=[];offset=0;form.reset();$('scanCards').replaceChildren();$('scanStatus').textContent='';$('scanError').textContent='';$('scanProgress').value=0;$('scanProgressText').textContent='';$('csvDownload').hidden=true;renderRows();controls();});
$('statusFilter').addEventListener('change',renderRows);$('searchLink').addEventListener('input',renderRows);controls();poll();
})();
