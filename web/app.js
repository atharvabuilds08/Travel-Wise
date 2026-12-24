const $ = id => document.getElementById(id);
const money = n => "₹" + Number(n).toLocaleString("en-IN", {maximumFractionDigits:0});
const icons = {"Return travel":"train","Local transport":"pin","Accommodation":"bed","Food & dining":"food","Sightseeing":"mountain"};
let latest = null;
const icon = name => '<svg class="icon" aria-hidden="true"><use href="#i-' + name + '"/></svg>';
function showEntry(scrollTo = null) {
  $("entry").hidden = false; $("results").hidden = true;
  document.title = "TravelWise · Trip planner";
  requestAnimationFrame(() => {
    if (scrollTo) $(scrollTo).scrollIntoView({behavior:"smooth",block:"start"});
    else window.scrollTo({top:0,behavior:"instant"});
  });
}
function edit() {
  if (!$("results").hidden && history.state?.result) history.back();
  else showEntry();
}
function option(select, value, text) {
  const el = document.createElement("option"); el.value = value; el.textContent = text; select.append(el);
}
async function loadCatalog() {
  const response = await fetch("/api/catalog");
  if (!response.ok) throw new Error("Could not load destinations. Please refresh.");
  const catalog = await response.json();
  catalog.origins.forEach(x => option($("origin"),x,x));
  $("origin").value = "Delhi";
  catalog.destinations.forEach(x => option($("destination"),x.name,x.name + " · " + x.country));
  $("destination").value = "Goa";
  const featured = ["Goa","Jaipur","Kerala","Manali","Mumbai","Bali","Dubai","Singapore"];
  featured.forEach(name => {
    const item = catalog.destinations.find(x => x.name === name);
    if (!item) return;
    const card = document.createElement("button"); card.type = "button"; card.className = "destination-card";
    const image = document.createElement("img"); image.src = item.photo; image.alt = ""; image.loading = "lazy";
    const label = document.createElement("span"); label.className = "card-text";
    const title = document.createElement("strong"); title.textContent = name;
    const tag = document.createElement("small"); tag.textContent = item.tag + " · " + item.country;
    label.append(title,tag); card.append(image,label);
    card.addEventListener("click",() => { $("destination").value = name; showEntry("trip-form"); });
    $("destination-cards").append(card);
  });
}
function renderResult(r) {
  latest = r;
  $("result-title").textContent = r.destination;
  $("result-meta").textContent = r.origin + " → " + r.destination + " · " + r.travelers + " traveler(s) · " + r.nights + " nights · " + r.style;
  $("result-hero").style.backgroundImage = "linear-gradient(90deg,rgba(22,39,27,.88),rgba(22,39,27,.35)),url('" + r.photo + "')";
  $("total").textContent = money(r.total);
  $("range").textContent = "Planning range " + money(r.low) + " – " + money(r.high);
  $("per-person").textContent = money(r.per_person);
  $("breakdown").replaceChildren();
  r.breakdown.forEach(item => {
    const row = document.createElement("div"); row.className = "cost-row";
    const top = document.createElement("div"); top.className = "cost-top";
    const name = document.createElement("span"); name.className = "cost-name";
    name.innerHTML = icon(icons[item.name]); name.append(document.createTextNode(item.name));
    const amount = document.createElement("strong"); amount.textContent = money(item.amount);
    top.append(name,amount);
    const detail = document.createElement("small"); detail.textContent = item.detail;
    const bar = document.createElement("div"); bar.className = "bar";
    const fill = document.createElement("i"); fill.style.width = Math.min(100,100*item.amount/Math.max(1,r.total)) + "%";
    bar.append(fill); row.append(top,detail,bar); $("breakdown").append(row);
  });
  $("basis").textContent = r.transport_basis;
  $("room-basis").textContent = r.room_basis;
  $("source-links").replaceChildren();
  [["Transport reference",r.transport_source],["Room reference",r.room_source],["Rail fares",r.rail_source],["Fare revision",r.rail_update]].forEach(([label,url]) => {
    if (!url) return;
    const a = document.createElement("a"); a.textContent = label + " ↗"; a.href = url; a.target = "_blank"; a.rel = "noopener"; $("source-links").append(a);
  });
  $("sights").replaceChildren();
  if (!r.sights.length) {
    const p = document.createElement("p"); p.textContent = "Explore the official destination guide for places to visit."; $("sights").append(p);
  }
  r.sights.forEach(s => {
    const row = document.createElement("div"); row.className = "sight-row";
    const a = document.createElement("a"); a.href = s.url; a.target = "_blank"; a.rel = "noopener"; a.textContent = s.name + " ↗";
    const note = document.createElement("small"); note.textContent = s.note;
    row.append(a,note); $("sights").append(row);
  });
  $("guide").href = r.guide;
  $("entry").hidden = true; $("results").hidden = false;
  document.title = r.destination + " budget · TravelWise";
  window.scrollTo({top:0,behavior:"instant"});
}
const today = new Date(); today.setDate(today.getDate()+21);
$("date").value = [today.getFullYear(),String(today.getMonth()+1).padStart(2,"0"),String(today.getDate()).padStart(2,"0")].join("-");
$("trip-form").addEventListener("submit",async e => {
  e.preventDefault(); $("error").hidden = true; $("submit").disabled = true;
  const payload = {origin:$("origin").value,destination:$("destination").value,travelers:Number($("travelers").value),
    nights:Number($("nights").value),date:$("date").value,style:document.querySelector('input[name="style"]:checked').value};
  try {
    const response = await fetch("/api/estimate",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "Could not calculate the budget.");
    history.pushState({result:true},"", "/Trip_Budget_Planner");
    renderResult(result);
  } catch (err) { $("error").textContent = err.message; $("error").hidden = false; }
  finally { $("submit").disabled = false; }
});
window.addEventListener("popstate",() => { if (!history.state?.result) showEntry(); else if (latest) renderResult(latest); });
$("edit-top").onclick = edit; $("edit-bottom").onclick = edit;
function navigateEntry(target) {
  if (history.state?.result) history.replaceState(null,"","/");
  showEntry(target);
}
$("nav-plan").onclick = () => navigateEntry("trip-form");
$("nav-explore").onclick = () => navigateEntry("discover");
$("brand").onclick = e => {e.preventDefault(); if(history.state?.result) history.replaceState(null,"","/"); showEntry();};
$("nav-how").onclick = () => $("how-dialog").showModal();
$("close-how").onclick = () => $("how-dialog").close();
$("download").onclick = () => {
  if (!latest) return;
  const csv = ["Category,Estimated INR",...latest.breakdown.map(x => '"' + x.name + '",' + x.amount),'"Total",' + latest.total].join("\n");
  const url = URL.createObjectURL(new Blob(["\ufeff" + csv],{type:"text/csv;charset=utf-8"}));
  const a = document.createElement("a"); a.href = url; a.download = "travelwise-budget.csv"; a.click(); URL.revokeObjectURL(url);
};
loadCatalog().catch(err => { $("error").textContent = err.message; $("error").hidden = false; });
