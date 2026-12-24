const $ = id => document.getElementById(id);
const esc = x => String(x ?? "").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const num = x => typeof x === "number" ? x.toLocaleString("en-IN",{maximumFractionDigits:1}) : String(x ?? "—");
const money = x => "₹" + num(x);
const colors = ["#405e49","#b27842","#819975","#6c7869","#c3a567","#546f83","#a46a5e","#8d825a"];
let meta, section = "trends", requestId = 0;
const sections = {
  trends:["VISITOR ANALYTICS","Tourism trends","Compare arrivals and explore seasonal patterns across destinations."],
  hotels:["STAY ANALYTICS","Hotel value","Filter sample hotels and adjust the weights used to rank their value."],
  sentiment:["GUEST INSIGHTS","Review sentiment","Explore sentiment scores, recurring themes and sample guest reviews."],
  forecast:["TIME SERIES","Demand forecast","Review historical demand, forecast intervals and backtest accuracy."],
  revenue:["WHAT-IF ANALYSIS","Revenue scenarios","Explore the effects of room pricing, elasticity and occupancy limits."],
  audit:["TRANSPARENCY","Data & methodology","Review dataset coverage, cleaning steps and model assumptions."]
};
const opts = (values, selected) => values.map(v=>'<option value="'+esc(v)+'" '+(String(v)===String(selected)?"selected":"")+'>'+esc(v)+'</option>').join("");
const select = (id,label,values,selected) => '<label>'+esc(label)+'<select id="'+id+'">'+opts(values,selected)+'</select></label>';
const slider = (id,label,min,max,step,value) => '<label>'+esc(label)+' <output id="'+id+'-value">'+value+'</output><input type="range" id="'+id+'" min="'+min+'" max="'+max+'" step="'+step+'" value="'+value+'"></label>';
const grid = s => '<div class="control-grid">'+s+'</div>';
const checks = (id,label,values,selected) => '<div class="control-label">'+esc(label)+'<div class="check-list" id="'+id+'">'+values.map(v=>'<label><input type="checkbox" value="'+esc(v)+'" '+(selected.includes(v)?"checked":"")+'> '+esc(v)+'</label>').join("")+'</div></div>';
const checked = id => [...($(id)?.querySelectorAll("input:checked") || [])].map(x=>x.value);
const val = (id, fallback) => $(id)?.value ?? fallback;
function controls() {
  const d = val("analytics-destination",meta.destinations[0]);
  let html = "";
  if (section === "trends") html = grid(
    select("segment","Visitor segment",["Total","Domestic","International"],"Total")+
    select("from","From year",meta.years,meta.years[0])+
    select("to","To year",meta.years,meta.years.at(-1))
  ) + checks("compare","Compare destinations",meta.destinations,[d,...meta.destinations.filter(x=>x!==d).slice(0,2)]);
  if (section === "hotels") html = grid(
    slider("rating","Minimum rating",1,5,.1,3)+
    '<label>Maximum nightly price (₹)<input id="price" type="number" min="0" max="1000000" value="100000"></label>'+
    slider("distance","Maximum distance (km)",0,100,.5,100)
  ) + checks("stars","Star categories",["1","2","3","4","5"],["1","2","3","4","5"]) +
  checks("facilities","Required facilities",meta.facilities,[]) +
  '<div class="control-label">Value score weights</div>' +
  grid(Object.entries(meta.weights).map(([k,v])=>slider("weight-"+k,k,0,100,1,Math.round(v*100))).join(""));
  if (section === "sentiment") html = grid(select("hotel","Hotel scope",["All Hotels",...(meta.hotels[d] || [])],"All Hotels"));
  if (section === "forecast") html = grid(
    select("target","Forecast target",["Room demand","Visitors"],"Room demand")+
    select("model","Seasonal model",["Holt-Winters","Seasonal Regression"],"Holt-Winters")+
    select("horizon","Horizon (months)",[6,9,12,15,18,21,24],12)
  );
  if (section === "revenue") html = grid(
    select("season","Target season",["All Seasons","Peak","Shoulder","Off-Peak"],"All Seasons")+
    slider("price-change","Room price change (%)",-25,40,5,5)+
    slider("elasticity","Price elasticity",-1.5,-.1,.1,-.6)+
    slider("cap","Occupancy cap (%)",60,98,2,90)
  );
  $("section-controls").innerHTML = html;
  $("section-controls").querySelectorAll('input[type="range"]').forEach(el=>{
    el.oninput=()=>{$(el.id+"-value").textContent=el.value;};
  });
  $("filters").hidden = section==="audit";
}
function payload() {
  const p = {section,destination:val("analytics-destination",meta.destinations[0])};
  if(section==="trends") Object.assign(p,{compare:checked("compare"),segment:val("segment","Total"),from:+val("from",0),to:+val("to",9999)});
  if(section==="hotels") Object.assign(p,{rating:+val("rating",0),price:+val("price",100000),distance:+val("distance",100),stars:checked("stars"),facilities:checked("facilities"),
    weights:Object.fromEntries(Object.keys(meta.weights).map(k=>[k,+val("weight-"+k,0)]))});
  if(section==="sentiment") p.hotel=val("hotel","All Hotels");
  if(section==="forecast") Object.assign(p,{target:val("target","Room demand")==="Visitors"?"visitors":"rooms",
    model:val("model","Holt-Winters"),horizon:+val("horizon",12)});
  if(section==="revenue") Object.assign(p,{season:val("season","All Seasons"),price:+val("price-change",5),
    elasticity:+val("elasticity",-.6),cap:+val("cap",90)});
  return p;
}
function metric(items) {
  return '<div class="metrics">'+items.map(([label,value])=>'<div class="metric-card"><span>'+esc(label)+'</span><strong>'+esc(num(value))+'</strong></div>').join("")+'</div>';
}
function panel(title,content) { return '<section class="panel"><h3>'+esc(title)+'</h3>'+content+'</section>'; }
function chart(id) {return '<div class="chart" id="'+id+'"></div>';}
function table(rows, cols) {
  if(!rows.length) return '<p class="muted">No matching records.</p>';
  return '<div class="table-wrap"><table><thead><tr>'+cols.map(([label])=>'<th>'+esc(label)+'</th>').join("")+
    '</tr></thead><tbody>'+rows.map(r=>'<tr>'+cols.map(([,key,format])=>'<td>'+esc(format?format(r[key]):num(r[key]))+'</td>').join("")+'</tr>').join("")+
    '</tbody></table></div>';
}
function plot(id,traces,extra={}) {
  if(!$(id) || !window.Plotly) return;
  const layout={paper_bgcolor:"rgba(0,0,0,0)",plot_bgcolor:"rgba(0,0,0,0)",font:{family:"Arial, sans-serif",color:"#405047",size:12},
    colorway:colors,margin:{l:55,r:15,t:18,b:48},legend:{orientation:"h",y:-.2},xaxis:{gridcolor:"#e4e5da"},
    yaxis:{gridcolor:"#e4e5da",automargin:true},...extra};
  Plotly.newPlot($(id),traces,layout,{responsive:true,displayModeBar:false});
}
function line(name,x,y,more={}) {return {name,x,y,type:"scatter",mode:"lines",line:{width:2.5},...more};}
function renderTrends(r) {
  const months=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
  $("analytics-output").innerHTML=metric(r.metrics)+panel("Visitor arrivals",chart("trend-chart"))+
    panel("Seasonal index",chart("season-chart")+'<p class="muted">An index of 1 represents the destination average.</p>');
  const dests=[...new Set(r.series.map(x=>x.destination))];
  plot("trend-chart",dests.map(d=>{const a=r.series.filter(x=>x.destination===d);return line(d,a.map(x=>x.month),a.map(x=>x[r.metric]));}));
  plot("season-chart",[{type:"bar",x:r.seasonality.map(x=>months[x.month_num-1]),y:r.seasonality.map(x=>x.seasonal_index),
    marker:{color:r.seasonality.map(x=>x.season_type==="Peak"?colors[0]:x.season_type==="Off-Peak"?colors[1]:colors[2])}}]);
}
function renderHotels(r) {
  $("analytics-output").innerHTML=panel("Ranked hotel listings",table(r.rows,[["Hotel","name"],["Value score","value_score"],["Nightly price","price_per_night_inr",money],
    ["Rating","rating"],["Distance km","distance_to_center_km"],["Reviews","review_count"],["Facilities","facilities"]]))+
    panel("Compare up to three hotels",'<div id="hotel-picks" class="check-list"></div><div id="hotel-compare"></div>');
  const picks=$("hotel-picks");
  r.rows.forEach((h,i)=>{const label=document.createElement("label");const input=document.createElement("input");input.type="checkbox";input.value=i;input.checked=i<3;
    label.append(input,document.createTextNode(h.name));picks.append(label);});
  const compare=()=>{
    const chosen=checked("hotel-picks").map(i=>r.rows[+i]);
    $("hotel-compare").innerHTML=table(chosen,[["Hotel","name"],["Value","value_score"],["Rating","rating"],["Price","price_per_night_inr",money],
      ["Rating score","norm_rating",x=>num(x*100)],["Price score","norm_price",x=>num(x*100)],["Distance score","norm_distance",x=>num(x*100)]]);
    if(chosen.length) {const axes=["Rating","Price","Distance","Reviews","Facilities","Rating"];
      $("hotel-compare").innerHTML+='<div class="chart" id="radar"></div>';
      plot("radar",chosen.map(h=>({type:"scatterpolar",fill:"toself",name:h.name,theta:axes,
        r:[h.norm_rating,h.norm_price,h.norm_distance,h.norm_reviews,h.norm_facilities,h.norm_rating].map(x=>x*100)})),
        {polar:{radialaxis:{range:[0,100]},bgcolor:"rgba(0,0,0,0)"},margin:{l:35,r:35,t:25,b:40}});
    }
  };
  picks.onchange=e=>{if(checked("hotel-picks").length>3)e.target.checked=false;compare();};compare();
  if(r.rows.length) {$("analytics-output").insertAdjacentHTML("afterbegin",panel("Price and value",chart("hotel-chart")));
    plot("hotel-chart",[{type:"scatter",mode:"markers",x:r.rows.map(h=>h.price_per_night_inr),y:r.rows.map(h=>h.value_score),
      text:r.rows.map(h=>h.name),marker:{size:r.rows.map(h=>8+h.rating*2),color:colors[0]},hovertemplate:"%{text}<br>₹%{x}<br>Value %{y}<extra></extra>"}],
      {xaxis:{title:"Nightly price (INR)"},yaxis:{title:"Value score",range:[0,100]}});}
}
function renderSentiment(r) {
  $("analytics-output").innerHTML=metric(r.metrics)+'<div class="chart-grid">'+panel("Sentiment mix",chart("mix"))+
    panel("Monthly sentiment",chart("sent-trend"))+'</div>'+panel("Recurring topics",chart("topics"))+
    panel("Extracted themes",table(r.themes,[["Theme","Topic ID"],["Keywords","Top Keywords"],["Reviews","Matched Reviews"]]))+
    panel("Recent sample reviews",'<div class="review-list">'+r.reviews.map(x=>'<article class="review"><strong>'+esc(x.hotel)+
      '</strong> <small>· '+esc(x.sentiment_label)+' · '+esc(x.rating)+' / 5</small><p>'+esc(x.review_text)+'</p></article>').join("")+'</div>');
  plot("mix",[{type:"pie",labels:["Positive","Neutral","Negative"],values:r.distribution,hole:.55,marker:{colors:[colors[0],colors[2],colors[1]]}}],{margin:{l:10,r:10,t:15,b:45}});
  plot("sent-trend",[line("Sentiment index",r.monthly.map(x=>x.year_month),r.monthly.map(x=>x.sentiment_score_100))],{yaxis:{range:[0,100]}});
  plot("topics",[{type:"bar",x:r.topics.map(x=>x.Topic),y:r.topics.map(x=>x.Mentions),marker:{color:colors[0]}}]);
}
function renderForecast(r) {
  $("analytics-output").innerHTML=metric(r.metrics)+panel("Historical demand and forecast",'<p class="muted">'+esc(r.model)+'</p>'+chart("forecast-chart"))+
    panel("Forecast intervals",table(r.forecast,[["Month","month",x=>x.slice(0,7)],["Forecast","forecast"],["Lower 95%","lower_95"],["Upper 95%","upper_95"]]))+
    panel("Backtest",table(r.backtest,[["Month","month",x=>x.slice(0,7)],["Actual","actual"],["Predicted","predicted"]]));
  const x=r.forecast.map(v=>v.month);
  plot("forecast-chart",[
    line("Historical",r.history.map(v=>v.month),r.history.map(v=>v.actual)),
    line("Lower 95%",x,r.forecast.map(v=>v.lower_95),{line:{width:0},showlegend:false}),
    line("95% interval",x,r.forecast.map(v=>v.upper_95),{line:{width:0},fill:"tonexty",fillcolor:"rgba(129,153,117,.25)"}),
    line("Forecast",x,r.forecast.map(v=>v.forecast),{line:{color:colors[1],width:3}}),
    line("Backtest",r.backtest.map(v=>v.month),r.backtest.map(v=>v.predicted),{line:{dash:"dot",color:colors[2]}})
  ]);
}
function renderRevenue(r) {
  $("analytics-output").innerHTML=panel("Scenario comparison",table(r.rows,[["Scenario","Scenario"],["Room price","Avg Room Price (INR)",money],
    ["Demand","Projected Demand (Room-Nights)"],["Occupancy %","Projected Occupancy (%)"],["Revenue","Estimated Monthly Revenue (INR)",money],
    ["Change %","vs Current Baseline (%)"]]))+panel("Price sensitivity",chart("sensitivity"));
  plot("sensitivity",[...new Set(r.curve.map(x=>x.Scenario))].map(s=>{const a=r.curve.filter(x=>x.Scenario===s);
    return line(s,a.map(x=>x["Price Change (%)"]),a.map(x=>x["Estimated Revenue (INR)"]));}),
    {xaxis:{title:"Room price change (%)"},yaxis:{title:"Estimated monthly revenue (INR)"}});
}
function renderAudit(r) {
  $("analytics-output").innerHTML=panel("Data quality audit",table(r.quality,[["Dataset","dataset"],["Raw","raw_rows"],["Clean","clean_rows"],
    ["Duplicates removed","duplicates_removed"],["Missing before","missing_before"],["Missing after","missing_after"],["Cleaning","actions_taken"]]))+
    panel("Assumptions",'<ul>'+r.assumptions.map(x=>'<li>'+esc(x)+'</li>').join("")+'</ul>')+
    panel("Model notes","<p>Hotel scores use weighted normalized criteria. Sentiment uses VADER and recurring themes use TF-IDF and NMF. Forecasts use seasonal smoothing or regression. Revenue scenarios apply price elasticity and an occupancy cap.</p>");
}
async function update() {
  const id=++requestId; $("analytics-error").hidden=true;
  $("analytics-output").innerHTML='<p class="muted">Loading analytics…</p>';
  try {
    const response=await fetch("/api/analytics",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload())});
    const r=await response.json(); if(!response.ok)throw Error(r.error || "Could not load analytics.");
    if(id!==requestId)return;
    ({trends:renderTrends,hotels:renderHotels,sentiment:renderSentiment,forecast:renderForecast,revenue:renderRevenue,audit:renderAudit}[section])(r);
  } catch(e) {if(id!==requestId)return;$("analytics-output").replaceChildren();$("analytics-error").textContent=e.message;$("analytics-error").hidden=false;}
}
function changeSection(next) {
  section=next;
  document.querySelectorAll("#sections button").forEach(b=>b.classList.toggle("selected",b.dataset.section===next));
  const [k,t,desc]=sections[next];$("section-kicker").textContent=k;$("section-title").textContent=t;$("section-description").textContent=desc;
  controls(); update();
}
$("filters").onsubmit=e=>{e.preventDefault();update();};
$("sections").onclick=e=>{const b=e.target.closest("button[data-section]");if(b)changeSection(b.dataset.section);};
$("analytics-destination").onchange=()=>{controls();update();};
(async()=>{try {const r=await fetch("/api/analytics/catalog");if(!r.ok)throw Error("Could not load analytics.");meta=await r.json();
  $("analytics-destination").innerHTML=opts(meta.destinations,meta.destinations[0]);changeSection("trends");
} catch(e){$("analytics-error").textContent=e.message;$("analytics-error").hidden=false;}})();
