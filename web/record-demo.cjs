// Capture real browser states from the local simulated fleet. Creates one incident.
const {chromium, expect} = require('@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const frames = [];
const base = process.env.WEB_URL || 'http://127.0.0.1:3017';
const password = process.env.DEMO_PASSWORD || 'VoltDemo!42';
const button = (page, name) => page.getByRole('button', {name, exact:true});
const panel = page => page.getByRole('dialog');
async function login(browser, username) {
  const page = await browser.newPage({viewport:{width:1440,height:960},reducedMotion:'reduce'});
  page.setDefaultTimeout(180000);
  await page.goto(base, {waitUntil:'domcontentloaded'});
  await expect(button(page,'Sign in')).toBeEnabled({timeout:180000});
  await page.getByLabel('Username').fill(username);
  await page.getByLabel('Password').fill(password);
  const response = page.waitForResponse(r=>r.url().endsWith('/login') && r.request().method()==='POST');
  await button(page,'Sign in').click();
  const res = await response;
  const {token} = await res.json();
  if (!token) throw Error('Login failed');
  await button(page,'Incidents').waitFor();
  const state = async () => {
    const r = await page.request.get(new URL('/state',res.url()).href,{headers:{Authorization:'Bearer '+token}});
    if(!r.ok()) throw Error('State unavailable');
    return r.json();
  };
  return {page,state};
}
async function frame(page, title, description) {
  await page.waitForTimeout(700);
  const data = await page.screenshot({type:'jpeg', quality:85, animations:'disabled'});
  frames.push({title,description,image:data.toString('base64')});
  console.log(frames.length,title);
}
async function action(page, name, suffix) {
  const reply = page.waitForResponse(r=>r.url().endsWith('/'+suffix) && r.request().method()==='POST');
  await button(page,name).click();
  const response=await reply;
  if(!response.ok()) throw Error(name+' failed '+response.status());
  return response.json();
}
async function open(page,id) {
  await button(page,'Incidents').click();
  await button(page,'Open incident '+id).click();
  await panel(page).waitFor();
}
async function run(browser) {
  const {page:admin,state}=await login(browser,'admin');
  const site=(await state()).stations.find(s=>s.online && s.batteries>0);
  if(!site) throw Error('Requires an available site');
  await admin.getByRole('button',{name:/Open incident/}).first().waitFor();
  await frame(admin,'Pune network','The administrator sees station availability, inventory and open incidents.');
  const {page:partner}=await login(browser,'partner');
  await button(partner,'Simulate fault').click();
  await panel(partner).getByRole('combobox',{name:'Station',exact:true}).selectOption(String(site.id));
  await panel(partner).getByRole('combobox',{name:'Fault',exact:true}).selectOption('overheating');
  await frame(partner,'First report','The station partner reports a simulated overheating fault at '+site.name+'.');
  const {id}=await action(partner,'Report fault','report');
  await button(partner,'Confirm checks').waitFor();
  await frame(partner,'Evidence and safety','The diagnostic graph evaluates the thermal reading. Only approved remote checks reach the partner.');
  await action(partner,'Confirm checks','check');
  await partner.close();
  const {page:driver}=await login(browser,'driver');
  await open(driver,id);
  await panel(driver).getByText('Nearby alternatives',{exact:true}).scrollIntoViewIfNeeded();
  await frame(driver,'Driver alternatives','The affected station is unavailable. Nearby alternatives account for distance and battery stock.');
  await driver.close();
  await open(admin,id);
  await panel(admin).getByRole('combobox',{name:'Technician',exact:true}).selectOption('tech1');
  await button(admin,'Assign technician').scrollIntoViewIfNeeded();
  await frame(admin,'Human dispatch','An administrator selects the technician responsible for this incident.');
  await action(admin,'Assign technician','assign');
  const {page:tech}=await login(browser,'tech1');
  await open(tech,id);
  await action(tech,'Start repair','start');
  await tech.getByLabel('Repair evidence',{exact:true}).fill('Simulated cooling inspection and thermal load test completed.');
  await frame(tech,'Repair evidence','The assigned technician documents the simulated inspection. The station remains unavailable.');
  await action(tech,'Record repair','repair');
  for (const [index,reading] of ['healthy','overheating','healthy','healthy'].entries()) {
    await panel(tech).getByRole('combobox',{name:'Sample',exact:true}).selectOption(reading);
    const r=await action(tech,'Capture sample','sample');
    if(r.status!==(index===3?'verified':'repaired')) throw Error('Unexpected verification result');
    await expect(panel(tech)).toContainText((index+1)+' samples',{timeout:60000});
    if(index===1) await frame(tech,'Relapse detected','A second thermal fault interrupts the healthy sequence. Closure stays blocked.');
  }
  await frame(tech,'Recovery verified','Two consecutive healthy samples now support the repair evidence. Administrative approval is still required.');
  await tech.close();
  await button(admin,'Close incident').scrollIntoViewIfNeeded();
  await frame(admin,'Return to service','The administrator reviews the evidence and readings before authorizing reopening.');
  await action(admin,'Close incident','close');
  await expect(panel(admin).getByText('Closed',{exact:true}).first()).toBeVisible({timeout:60000});
  if(!(await state()).stations.find(s=>s.id===site.id).online) throw Error('Station still offline');
  await button(admin,'Close panel').click();
  await button(admin,'Analytics').click();
  await button(admin,'Download report').waitFor();
  await frame(admin,'Recovery report','The station is online. Analytics records downtime and provides a downloadable recovery report.');
  const html = `<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
  <title>VoltGuardian AI | Recovery walkthrough</title>
  <style>*{box-sizing:border-box}body{margin:0;background:#101e27;color:#f6f9fa;font:16px system-ui}main{max-width:1240px;margin:auto;padding:2vh 3vw}header,nav{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}b{color:#b8f55e}small{color:#b7c9d0}h1{font-size:clamp(21px,3vw,32px);margin:12px 0 5px}p{margin:0 0 12px;color:#d2e0e6}img{display:block;width:100%;max-height:66vh;object-fit:contain;margin:0 auto 12px}button{border:1px solid #53717e;background:#1b323e;color:white;border-radius:9px;padding:10px 16px;font:inherit;cursor:pointer}#auto{background:#b8f55e;color:#101e27}button:disabled{opacity:.4}progress{accent-color:#b8f55e;width:100%;height:6px}a{color:white}</style>
  <main><header><b>VoltGuardian AI</b><small>HACKSMART 2.0 &nbsp; / &nbsp; TRACK 3 &nbsp; · &nbsp; RECORDED SIMULATION</small></header>
  <progress id="bar"></progress><section aria-live="polite"><h1></h1><p></p></section><a id="zoom" target="_blank" rel="noopener"><img alt=""></a>
  <nav><button id="prev">← Back</button><span id="count"></span><button id="auto">Play</button><button id="next">Next →</button></nav></main>
  <script>const frames=${JSON.stringify(frames).replaceAll('<','\\u003c')};let i=0,t;
  const q=s=>document.querySelector(s);function show(n){i=Math.max(0,Math.min(frames.length-1,n));const f=frames[i];q('h1').textContent=f.title;q('p').textContent=f.description;q('img').alt=f.title;q('img').src='data:image/jpeg;base64,'+f.image;q('#zoom').href=URL.createObjectURL(new Blob([Uint8Array.from(atob(f.image),c=>c.charCodeAt(0))],{type:'image/jpeg'}));q('#count').textContent=(i+1)+' / '+frames.length;q('#bar').value=(i+1)/frames.length;q('#prev').disabled=i===0;q('#next').disabled=i===frames.length-1;if(i===frames.length-1)stopPlay()}
  function stopPlay(){clearInterval(t);t=null;q('#auto').textContent='Play'}q('#prev').onclick=()=>show(i-1);q('#next').onclick=()=>show(i+1);q('#auto').onclick=()=>{if(t)return stopPlay();if(i===frames.length-1)show(0);q('#auto').textContent='Pause';t=setInterval(()=>show(i+1),6500)};onkeydown=e=>{if(e.key==='ArrowLeft')show(i-1);if(e.key==='ArrowRight')show(i+1)};show(0)</script></html>`;
  fs.writeFileSync(path.resolve(__dirname,'../VoltGuardian-Demo.html'),html);
}
(async()=>{const browser=await chromium.launch({timeout:420000});try{await run(browser)}finally{await browser.close()}})().catch(err=>{console.error(err);process.exitCode=1});


