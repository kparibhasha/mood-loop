import serial
import json
import re
import threading
from datetime import datetime
from flask import Flask, render_template_string, jsonify, request, Response
from collections import defaultdict
import csv
import io

# ── config ──────────────────────────────────────────
PORT      = "COM10"   # change to your port e.g. COM4, /dev/ttyUSB0
BAUD      = 115200
DATA_FILE = "moods.json"
# ────────────────────────────────────────────────────

MOOD_PATTERN = re.compile(r"Mood selected: (\w+), Intensity: (\d+)%")
app = Flask(__name__)

def load_data():
    try:
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    except:
        return []

def save_entry(entry):
    data = load_data()
    data.append(entry)
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=2)

def serial_reader():
    print(f"Listening on {PORT}...")
    while True:
        try:
            with serial.Serial(PORT, BAUD, timeout=1) as ser:
                while True:
                    line = ser.readline().decode("utf-8").strip()
                    if not line:
                        continue
                    print(f"Received: {line}")
                    match = MOOD_PATTERN.search(line)
                    if match:
                        entry = {
                            "mood":      match.group(1),
                            "intensity": int(match.group(2)),
                            "timestamp": datetime.now().isoformat(),
                            "source":    "hardware"
                        }
                        save_entry(entry)
                        print(f"Saved: {entry}")
        except serial.SerialException as e:
            print(f"Serial error: {e} — retrying in 2s...")
            import time; time.sleep(2)
        except Exception as e:
            print(f"Error: {e}")

DASHBOARD_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>MoodLoop</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
<link href="https://fonts.googleapis.com/css2?family=Fraunces:ital,wght@0,300;0,400;0,600;1,300&family=DM+Sans:wght@300;400;500&display=swap" rel="stylesheet">
<style>
  :root {
    --bg-from:#c9b8f7; --bg-mid:#e8d5fb; --bg-to:#f5f0ff;
    --glass-bg:rgba(255,255,255,0.55); --glass-border:rgba(255,255,255,0.75);
    --glass-blur:18px; --glass-shadow:0 24px 60px rgba(80,50,140,0.15);
    --text-heading:#2e2050; --text-body:#5a4b7a; --text-muted:#8b7aaa;
    --color-happy:#4ade80; --color-sad:#60a5fa; --color-tired:#facc15; --color-angry:#f87171;
    --radius-card:22px; --radius-chip:40px;
    --font-display:'Fraunces',Georgia,serif; --font-body:'DM Sans',sans-serif;
  }
  *,*::before,*::after{box-sizing:border-box;margin:0;padding:0;}
  body{
    font-family:var(--font-body);min-height:100vh;display:flex;
    justify-content:center;align-items:flex-start;padding:40px 20px 60px;
    background:linear-gradient(135deg,var(--bg-from),var(--bg-mid),var(--bg-to));
    background-size:400% 400%;animation:gradientDrift 14s ease infinite;overflow-x:hidden;
  }
  @keyframes gradientDrift{0%{background-position:0% 50%;}50%{background-position:100% 50%;}100%{background-position:0% 50%;}}
  .card{
    width:100%;max-width:860px;background:var(--glass-bg);
    backdrop-filter:blur(var(--glass-blur));-webkit-backdrop-filter:blur(var(--glass-blur));
    border:1.5px solid var(--glass-border);border-radius:var(--radius-card);
    box-shadow:var(--glass-shadow);padding:44px 48px 52px;
    animation:cardIn 0.7s cubic-bezier(0.16,1,0.3,1) both;
  }
  @keyframes cardIn{from{opacity:0;transform:translateY(28px);}to{opacity:1;transform:translateY(0);}}
  .header{display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:32px;flex-wrap:wrap;gap:16px;}
  .header-left h1{font-family:var(--font-display);font-size:38px;font-weight:600;color:var(--text-heading);letter-spacing:-0.02em;line-height:1.1;}
  .header-left h1 em{font-style:italic;font-weight:300;color:var(--text-body);}
  .header-left .subtitle{font-size:14px;color:var(--text-muted);margin-top:6px;font-weight:400;letter-spacing:0.04em;text-transform:uppercase;}
  .live-dot{display:inline-block;width:8px;height:8px;border-radius:50%;background:#4ade80;margin-right:6px;animation:pulse 1.5s ease infinite;}
  @keyframes pulse{0%,100%{opacity:1;transform:scale(1);}50%{opacity:0.4;transform:scale(0.7);}}
  .chip-row{display:flex;gap:8px;flex-wrap:wrap;align-items:center;}
  .chip{display:flex;align-items:center;gap:6px;padding:7px 16px;border-radius:var(--radius-chip);border:1.5px solid transparent;font-size:13px;font-weight:500;background:rgba(255,255,255,0.5);color:var(--text-body);cursor:default;pointer-events:none;}
  .chip .dot{width:9px;height:9px;border-radius:50%;flex-shrink:0;}
  .chip[data-emotion="Happy"]{border-color:var(--color-happy);} .chip[data-emotion="Happy"] .dot{background:var(--color-happy);}
  .chip[data-emotion="Sad"]{border-color:var(--color-sad);}     .chip[data-emotion="Sad"] .dot{background:var(--color-sad);}
  .chip[data-emotion="Angry"]{border-color:var(--color-angry);} .chip[data-emotion="Angry"] .dot{background:var(--color-angry);}
  .chip[data-emotion="Tired"]{border-color:var(--color-tired);} .chip[data-emotion="Tired"] .dot{background:var(--color-tired);}
  .stat-row{display:flex;gap:14px;margin-bottom:32px;flex-wrap:wrap;}
  .stat-tile{background:rgba(255,255,255,0.55);border:1px solid rgba(255,255,255,0.8);border-radius:14px;padding:16px 24px;text-align:center;transition:transform 0.2s ease;min-width:130px;}
  .stat-tile:hover{transform:translateY(-2px);}
  .stat-tile .stat-label{font-size:11px;letter-spacing:0.08em;text-transform:uppercase;color:var(--text-muted);margin-bottom:6px;}
  .stat-tile .stat-value{font-family:var(--font-display);font-size:26px;font-weight:600;line-height:1;}
  .stat-tile .stat-sub{font-size:11px;color:var(--text-muted);margin-top:4px;}
  .chart-wrapper{position:relative;background:rgba(255,255,255,0.35);border-radius:14px;padding:16px;border:1px solid rgba(255,255,255,0.6);margin-bottom:28px;}
  .chart-title{font-size:12px;text-transform:uppercase;letter-spacing:0.08em;color:var(--text-muted);margin-bottom:12px;}
  .log-panel{display:grid;grid-template-columns:repeat(2,1fr);gap:16px;margin-bottom:28px;}
  .log-section h3{font-size:12px;text-transform:uppercase;letter-spacing:0.08em;color:var(--text-muted);margin-bottom:10px;}
  .log-list{display:flex;flex-direction:column;gap:6px;max-height:200px;overflow-y:auto;}
  .log-item{display:flex;align-items:center;gap:10px;background:rgba(255,255,255,0.5);border-radius:10px;padding:8px 12px;font-size:13px;color:var(--text-body);border:1px solid rgba(255,255,255,0.7);animation:fadeIn 0.3s ease;}
  @keyframes fadeIn{from{opacity:0;transform:translateX(-6px);}to{opacity:1;transform:translateX(0);}}
  .log-dot{width:8px;height:8px;border-radius:50%;flex-shrink:0;}
  .log-time{color:var(--text-muted);font-size:12px;margin-left:auto;}
  .intensity-bar{flex:1;height:4px;border-radius:2px;background:rgba(0,0,0,0.06);overflow:hidden;max-width:60px;}
  .intensity-fill{height:100%;border-radius:2px;opacity:0.7;}
  .counts-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px;}
  .count-tile{background:rgba(255,255,255,0.5);border-radius:10px;padding:10px 14px;border:1px solid rgba(255,255,255,0.7);display:flex;align-items:center;gap:10px;}
  .count-dot{width:10px;height:10px;border-radius:50%;flex-shrink:0;}
  .count-label{font-size:13px;color:var(--text-body);flex:1;}
  .count-num{font-family:var(--font-display);font-size:20px;font-weight:600;}
  .section-divider{border:none;border-top:1.5px solid rgba(167,139,250,0.18);margin:8px 0 32px;}
  .section-heading{font-family:var(--font-display);font-size:22px;font-weight:400;color:var(--text-heading);letter-spacing:-0.01em;margin-bottom:6px;}
  .section-heading em{font-style:italic;font-weight:300;color:var(--text-body);}
  .section-sub{font-size:12px;color:var(--text-muted);text-transform:uppercase;letter-spacing:0.06em;margin-bottom:24px;}
  .week-nav{display:flex;align-items:center;justify-content:center;gap:16px;margin-bottom:14px;}
  .week-label{font-family:var(--font-display);font-size:15px;font-weight:400;color:var(--text-heading);letter-spacing:-0.01em;min-width:230px;text-align:center;}
  .week-label em{font-style:italic;font-weight:300;color:var(--text-muted);}
  .arrow-btn{display:flex;align-items:center;justify-content:center;width:34px;height:34px;border-radius:50%;border:1.5px solid rgba(167,139,250,0.35);background:rgba(255,255,255,0.6);color:var(--text-body);font-size:16px;cursor:pointer;transition:all 0.18s ease;line-height:1;}
  .arrow-btn:hover{background:#a78bfa;color:#fff;border-color:#a78bfa;transform:scale(1.08);}
  .arrow-btn:disabled{opacity:0.3;cursor:default;pointer-events:none;}
  .weekly-panel{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:28px;}
  .day-log-section h3{font-size:12px;text-transform:uppercase;letter-spacing:0.08em;color:var(--text-muted);margin-bottom:10px;}
  .day-log-list{display:flex;flex-direction:column;gap:6px;max-height:200px;overflow-y:auto;}
  .add-form{background:rgba(255,255,255,0.45);border:1px solid rgba(255,255,255,0.7);border-radius:14px;padding:20px;}
  .add-form h3{font-size:12px;text-transform:uppercase;letter-spacing:0.08em;color:var(--text-muted);margin-bottom:14px;}
  .form-grid{display:grid;grid-template-columns:1fr 1fr;gap:10px;}
  .form-group label{display:block;font-size:11px;color:var(--text-muted);margin-bottom:5px;text-transform:uppercase;letter-spacing:0.06em;}
  .form-group select,.form-group input{width:100%;padding:9px 12px;border-radius:10px;border:1.5px solid rgba(185,147,255,0.3);background:rgba(255,255,255,0.7);font-family:var(--font-body);font-size:13px;color:var(--text-heading);outline:none;transition:border-color 0.2s;appearance:none;}
  .form-group select:focus,.form-group input:focus{border-color:#a78bfa;}
  .btn-add{padding:9px 20px;border-radius:10px;border:none;background:linear-gradient(135deg,#a78bfa,#c4b5fd);color:#fff;font-family:var(--font-body);font-size:13px;font-weight:500;cursor:pointer;transition:all 0.2s ease;white-space:nowrap;grid-column:span 2;margin-top:2px;}
  .btn-add:hover{transform:translateY(-1px);box-shadow:0 6px 20px rgba(167,139,250,0.4);}
  .btn-add:active{transform:translateY(0);}
  .manual-badge{font-size:10px;color:var(--text-muted);margin-left:4px;}
  .toast{position:fixed;bottom:28px;right:28px;background:#2e2050;color:#fff;padding:12px 20px;border-radius:12px;font-size:13px;opacity:0;transform:translateY(12px);transition:all 0.3s ease;pointer-events:none;z-index:100;}
  .toast.show{opacity:1;transform:translateY(0);}
  @media(max-width:640px){.card{padding:28px 22px 36px;}.log-panel,.weekly-panel{grid-template-columns:1fr;}.form-grid{grid-template-columns:1fr;}.btn-add{grid-column:span 1;}}
  .export-bar{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px;background:rgba(255,255,255,0.4);border:1px solid rgba(255,255,255,0.7);border-radius:14px;padding:14px 20px;margin-bottom:28px;}
  .export-bar-left{font-size:13px;color:var(--text-muted);}
  .export-bar-left strong{color:var(--text-body);font-weight:500;}
  .export-btn-group{display:flex;gap:8px;flex-wrap:wrap;}
  .btn-export{display:inline-flex;align-items:center;gap:6px;padding:8px 18px;border-radius:20px;font-family:var(--font-body);font-size:12px;font-weight:500;cursor:pointer;transition:all 0.2s ease;border:none;}
  .btn-export-all{background:linear-gradient(135deg,#a78bfa,#c4b5fd);color:#fff;}
  .btn-export-all:hover{transform:translateY(-1px);box-shadow:0 6px 20px rgba(167,139,250,0.4);}
  .btn-export-week{background:rgba(255,255,255,0.7);color:var(--text-body);border:1.5px solid rgba(167,139,250,0.35)!important;}
  .btn-export-week:hover{background:#a78bfa;color:#fff;border-color:#a78bfa!important;transform:translateY(-1px);}
</style>
</head>
<body>
<div class="card">

  <div class="header">
    <div class="header-left">
      <h1>Mood<em>Loop</em></h1>
      <p class="subtitle"><span class="live-dot"></span>Live &middot; <span id="statusText">Connecting&hellip;</span></p>
    </div>
    <div class="chip-row">
      <div class="chip" data-emotion="Happy"><span class="dot"></span>Happy</div>
      <div class="chip" data-emotion="Sad"><span class="dot"></span>Sad</div>
      <div class="chip" data-emotion="Angry"><span class="dot"></span>Angry</div>
      <div class="chip" data-emotion="Tired"><span class="dot"></span>Tired</div>
    </div>
  </div>

  <div class="stat-row">
    <div class="stat-tile">
      <div class="stat-label">Dominant Mood</div>
      <div class="stat-value" id="statDominant" style="color:var(--text-muted)">—</div>
      <div class="stat-sub">all time</div>
    </div>
    <div class="stat-tile">
      <div class="stat-label">Total Entries</div>
      <div class="stat-value" id="statTotal" style="color:var(--text-heading)">0</div>
      <div class="stat-sub">logged</div>
    </div>
    <div class="stat-tile">
      <div class="stat-label">Last Mood</div>
      <div class="stat-value" id="statLast" style="color:var(--text-muted)">—</div>
      <div class="stat-sub" id="statLastTime">waiting&hellip;</div>
    </div>
  </div>

  <div class="export-bar">
      <div class="export-bar-left">&#8659;&nbsp; Export mood data as <strong>CSV</strong></div>
      <div class="export-btn-group">
        <label class="btn-export" style="background:rgba(96,165,250,0.15);color:#60a5fa;border:1.5px solid rgba(96,165,250,0.3)!important;cursor:pointer;">
          &#8657;&nbsp;Import CSV
          <input type="file" accept=".csv" onchange="importCSV(this)" style="display:none;">
        </label>
        <button class="btn-export btn-export-week" onclick="exportCSV('week')">&#128197;&nbsp;This Week</button>
        <button class="btn-export btn-export-all" onclick="exportCSV('all')">&#8659;&nbsp;All Data</button>
        <button class="btn-export" onclick="clearAllEntries()"
          style="background:rgba(248,113,113,0.15);color:#f87171;border:1.5px solid rgba(248,113,113,0.3)!important;">
          &#128465;&nbsp;Clear All
        </button>
      </div>
  </div>

  <div class="chart-wrapper">
    <div class="chart-title">All-time Mood Frequency</div>
    <canvas id="moodChart" height="110"></canvas>
  </div>

  <div class="log-panel">
    <div class="log-section">
      <h3>Recent Log</h3>
      <div class="log-list" id="logList">
        <p style="font-size:13px;color:var(--text-muted);padding:8px 0;">Waiting for entries&hellip;</p>
      </div>
    </div>
    <div class="log-section">
      <h3>Mood Counts</h3>
      <div class="counts-grid" id="countsGrid"></div>
    </div>
  </div>

  <hr class="section-divider">
  <div class="section-heading">Weekly <em>Composition</em></div>
  <div class="section-sub">Browse by week &middot; click a bar to inspect &middot; add entries manually</div>

  <div class="chart-wrapper">
    <div class="week-nav">
      <button class="arrow-btn" id="btnPrev" onclick="shiftWeek(-1)">&#8592;</button>
      <div class="week-label" id="weekLabel"></div>
      <button class="arrow-btn" id="btnNext" onclick="shiftWeek(1)">&#8594;</button>
    </div>
    <canvas id="emotionChart" height="220"></canvas>
  </div>

  <div class="weekly-panel">
    <div class="day-log-section">
      <h3>Logs &mdash; <span id="todayLabel">click a bar</span></h3>
      <div class="day-log-list" id="dayLogList">
        <p style="font-size:13px;color:var(--text-muted);padding:8px 0;">Click a day bar to see its logs.</p>
      </div>
    </div>
    <div class="add-form">
      <h3>Add Entry Manually</h3>
      <div class="form-grid">
        <div class="form-group">
          <label>Day</label>
          <select id="selDay"></select>
        </div>
        <div class="form-group">
          <label>Mood</label>
          <select id="selEmotion"></select>
        </div>
        <div class="form-group">
          <label>Time</label>
          <input type="time" id="inputTime" value="12:00">
        </div>
        <div class="form-group">
          <label>Intensity (1&ndash;100)</label>
          <input type="number" id="inputIntensity" min="1" max="100" value="50">
        </div>
        <button class="btn-add" onclick="addManualEntry()">+ Add</button>
      </div>
    </div>
  </div>

  <!-- AI INSIGHTS -->
  <hr class="section-divider">
  <div class="section-heading">AI <em>Insights</em></div>
  <div class="section-sub">Powered by Llama &middot; analyses your recent mood patterns</div>
  <div class="chart-wrapper" id="insightPanel">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;">
      <div class="chart-title" style="margin:0;">Pattern Analysis</div>
      <button onclick="fetchInsights()" id="insightBtn" style="
        padding:7px 18px;border-radius:20px;
        border:1.5px solid rgba(167,139,250,0.45);
        background:linear-gradient(135deg,rgba(167,139,250,0.15),rgba(196,181,253,0.15));
        color:var(--text-body);font-family:var(--font-body);
        font-size:12px;font-weight:500;cursor:pointer;
        transition:all 0.2s ease;">
        ✦ Generate Insights
      </button>
    </div>
    <div id="insightText" style="font-size:14px;line-height:1.8;color:var(--text-body);min-height:52px;padding:4px 0;">
      <span style="color:var(--text-muted);">Click Generate Insights to get an AI analysis of your mood patterns.</span>
    </div>
  </div>

</div>
<div class="toast" id="toast"></div>

<script>
const MOODS   = ['Happy','Sad','Angry','Tired'];
const COLORS  = {Happy:'#4ade80',Sad:'#60a5fa',Angry:'#f87171',Tired:'#facc15'};
const DAY_NAMES = ['Sun','Mon','Tue','Wed','Thu','Fri','Sat'];

/* DATE HELPERS */
function getWeekSunday(d){const c=new Date(d);c.setHours(0,0,0,0);c.setDate(c.getDate()-c.getDay());return c;}
function fmt(d){return d.toISOString().slice(0,10);}
function fmtDisplay(d){return d.toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric'});}
function weekDates(sun){return Array.from({length:7},(_,i)=>{const d=new Date(sun);d.setDate(sun.getDate()+i);return d;});}

/* WEEKLY DATA STORE
   weeklyData[weekKey][mood][dayIdx] = [{time, intensity, source}]
*/
const weeklyData = {};
function ensureWeekFixed(wk){
  if(!weeklyData[wk]){
    weeklyData[wk]={};
    for(const m of MOODS) weeklyData[wk][m]=[[],[],[],[],[],[],[]];
  }
}

function ingestIntoWeekly(rawEntries){
  for(const k in weeklyData) delete weeklyData[k];
  rawEntries.forEach(e=>{
    const ts=new Date(e.timestamp);
    const sun=getWeekSunday(ts);
    const wk=fmt(sun);
    ensureWeekFixed(wk);
    const dayIdx=ts.getDay();
    const time=e.timestamp.slice(11,16);
    if(!COLORS[e.mood]) return;
    weeklyData[wk][e.mood][dayIdx].push({time,intensity:e.intensity,source:e.source||'hardware'});
  });
  for(const wk in weeklyData)
    for(const m of MOODS)
      for(let d=0;d<7;d++)
        weeklyData[wk][m][d].sort((a,b)=>a.time.localeCompare(b.time));
}

/* STATE */
let weekOffset=0, selectedDayIdx=null, lastCount=0;
function currentSunday(){const base=getWeekSunday(new Date());base.setDate(base.getDate()+weekOffset*7);return base;}
function currentWeekKey(){return fmt(currentSunday());}
function currentWeekData(){const wk=currentWeekKey();ensureWeekFixed(wk);return weeklyData[wk];}

/* LIVE FREQUENCY CHART */
const liveChart=new Chart(document.getElementById('moodChart').getContext('2d'),{
  type:'bar',
  data:{labels:MOODS,datasets:[{data:[0,0,0,0],backgroundColor:MOODS.map(m=>COLORS[m]),borderRadius:8,borderSkipped:false}]},
  options:{responsive:true,animation:{duration:500,easing:'easeOutQuart'},plugins:{legend:{display:false}},
    scales:{
      x:{ticks:{color:'#5a4b7a',font:{family:"'DM Sans',sans-serif",size:13}},grid:{display:false}},
      y:{min:0,ticks:{color:'#5a4b7a',stepSize:1,font:{family:"'DM Sans',sans-serif",size:11}},grid:{color:'rgba(0,0,0,0.04)'}}
    }}
});

/* WEEKLY STACKED CHART */
const weekChart=new Chart(document.getElementById('emotionChart').getContext('2d'),{
  type:'bar',
  data:{
    labels:DAY_NAMES.slice(),
    datasets:MOODS.map(m=>({label:m,data:[0,0,0,0,0,0,0],backgroundColor:COLORS[m],borderRadius:0,borderSkipped:false}))
  },
  options:{
    responsive:true,animation:{duration:600,easing:'easeOutQuart'},
    onClick(_,elements){if(elements.length)showDayLogs(elements[0].index);},
    plugins:{
      legend:{display:false},
      tooltip:{
        backgroundColor:'rgba(255,255,255,0.95)',titleColor:'#2e2050',bodyColor:'#5a4b7a',
        borderColor:'#e0d6f5',borderWidth:1,padding:12,
        callbacks:{
          title(items){return items[0].label;},
          label(ctx){
            const mood=ctx.dataset.label,dayIdx=ctx.dataIndex;
            const logs=(currentWeekData()[mood]||[[]])[dayIdx]||[];
            if(!logs.length) return mood+': no logs';
            return [mood+':'].concat(logs.map(l=>`  ${l.time}  \u00b7  ${l.intensity}%  (${l.source==='manual'?'manual':'hw'})`));
          }
        }
      }
    },
    scales:{
      x:{stacked:true,ticks:{color:'#5a4b7a',font:{family:"'DM Sans',sans-serif",size:12}},grid:{display:false}},
      y:{stacked:true,min:0,
        ticks:{color:'#5a4b7a',stepSize:50,font:{family:"'DM Sans',sans-serif",size:11}},
        grid:{color:'rgba(0,0,0,0.04)'},
        title:{display:true,text:'Cumulative Intensity',color:'#8b7aaa',font:{size:11}}}
    }
  }
});

/* WEEK NAV */
function shiftWeek(delta){
  weekOffset+=delta; selectedDayIdx=null;
  document.getElementById('todayLabel').textContent='click a bar';
  document.getElementById('dayLogList').innerHTML='<p style="font-size:13px;color:var(--text-muted);padding:8px 0;">Click a day bar to see its logs.</p>';
  refreshWeeklyChart();
}
function updateWeekLabel(){
  document.getElementById('weekLabel').innerHTML=`<em>Week of</em> ${fmtDisplay(currentSunday())}`;
  document.getElementById('btnNext').disabled=weekOffset>=0;
}
function refreshWeeklyChart(){
  updateWeekLabel();
  const wd=currentWeekData();
  weekChart.data.datasets.forEach(ds=>{
    ds.data=wd[ds.label].map(logs=>logs.reduce((s,l)=>s+l.intensity,0));
  });
  weekChart.update();
  if(selectedDayIdx!==null) showDayLogs(selectedDayIdx);
}

/* DAY LOG PANEL */
function showDayLogs(dayIdx){
  selectedDayIdx=dayIdx;
  const date=weekDates(currentSunday())[dayIdx];
  document.getElementById('todayLabel').textContent=date.toLocaleDateString('en-US',{weekday:'short',month:'short',day:'numeric',year:'numeric'});
  const list=document.getElementById('dayLogList');
  list.innerHTML='';
  const entries=[];
  for(const m of MOODS) for(const l of (currentWeekData()[m][dayIdx]||[])) entries.push({mood:m,...l});
  entries.sort((a,b)=>a.time.localeCompare(b.time));
  if(!entries.length){list.innerHTML='<p style="font-size:13px;color:var(--text-muted);padding:8px 0;">No logs for this day.</p>';return;}
  entries.forEach(e=>{
    const item=document.createElement('div'); item.className='log-item';
    item.innerHTML=`
      <span class="log-dot" style="background:${COLORS[e.mood]}"></span>
      <span style="font-weight:500;min-width:52px">${e.mood}</span>
      <span style="font-size:12px;color:var(--text-muted)">${e.time}</span>
      <div class="intensity-bar"><div class="intensity-fill" style="width:${e.intensity}%;background:${COLORS[e.mood]}"></div></div>
      <span style="font-size:12px;color:var(--text-muted)">${e.intensity}%</span>
      ${e.source==='manual'?'<span class="manual-badge">&#9998;</span>':''}`;
    list.appendChild(item);
  });
}

/* BUILD FORM */
(function(){
  const selDay=document.getElementById('selDay');
  const selEmo=document.getElementById('selEmotion');
  DAY_NAMES.forEach((d,i)=>{const o=document.createElement('option');o.value=i;o.textContent=d;selDay.appendChild(o);});
  selDay.value=new Date().getDay();
  MOODS.forEach(m=>{const o=document.createElement('option');o.value=m;o.textContent=m;selEmo.appendChild(o);});
  const now=new Date();
  document.getElementById('inputTime').value=String(now.getHours()).padStart(2,'0')+':'+String(now.getMinutes()).padStart(2,'0');
})();

/* MANUAL ADD */
async function addManualEntry(){
  const dayIdx=parseInt(document.getElementById('selDay').value,10);
  const mood=document.getElementById('selEmotion').value;
  const time=document.getElementById('inputTime').value;
  const intensity=parseInt(document.getElementById('inputIntensity').value,10);
  if(!time||isNaN(intensity)||intensity<1||intensity>100){showToast('Please fill in all fields (intensity 1\u2013100).');return;}
  const sun=currentSunday();
  const d=weekDates(sun)[dayIdx];
  const [hh,mm]=time.split(':');
  d.setHours(parseInt(hh),parseInt(mm),0,0);
  try{
    const res=await fetch('/api/moods',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({mood,intensity,timestamp:d.toISOString(),source:'manual'})});
    if(!res.ok) throw new Error();
    showToast(`Added ${mood} \u00b7 ${time} \u00b7 ${intensity}% on ${DAY_NAMES[dayIdx]}`);
    await poll();
    showDayLogs(dayIdx);
  }catch{showToast('Error saving entry.');}
}

/* DASHBOARD UPDATE */
function updateDashboard(data){
  ingestIntoWeekly(data);
  const counts={Happy:0,Sad:0,Angry:0,Tired:0};
  data.forEach(e=>{if(counts[e.mood]!==undefined)counts[e.mood]++;});
  liveChart.data.datasets[0].data=MOODS.map(m=>counts[m]);
  liveChart.update();
  const dom=MOODS.reduce((a,b)=>counts[a]>=counts[b]?a:b);
  const domEl=document.getElementById('statDominant');
  domEl.textContent=counts[dom]>0?dom:'—';
  domEl.style.color=counts[dom]>0?COLORS[dom]:'var(--text-muted)';
  document.getElementById('statTotal').textContent=data.length;
  if(data.length>0){
    const last=data[data.length-1];
    const lastEl=document.getElementById('statLast');
    lastEl.textContent=last.mood; lastEl.style.color=COLORS[last.mood]||'var(--text-muted)';
    document.getElementById('statLastTime').textContent=last.timestamp.slice(0,16).replace('T',' ');
  }
  const grid=document.getElementById('countsGrid');
  grid.innerHTML='';
  MOODS.forEach(m=>{grid.innerHTML+=`<div class="count-tile"><span class="count-dot" style="background:${COLORS[m]}"></span><span class="count-label">${m}</span><span class="count-num" style="color:${COLORS[m]}">${counts[m]}</span></div>`;});
  const list=document.getElementById('logList');
  const recent=[...data].reverse().slice(0,20);
  if(!recent.length){list.innerHTML='<p style="font-size:13px;color:var(--text-muted);padding:8px 0;">Waiting for entries\u2026</p>';}
  else{
    list.innerHTML='';
    recent.forEach(e=>{
      const item=document.createElement('div');item.className='log-item';
      item.innerHTML=`<span class="log-dot" style="background:${COLORS[e.mood]||'#ccc'}"></span><span style="font-weight:500;min-width:52px">${e.mood}</span><div class="intensity-bar"><div class="intensity-fill" style="width:${e.intensity}%;background:${COLORS[e.mood]}"></div></div><span style="font-size:12px;color:var(--text-muted)">${e.intensity}%</span><span class="log-time">${e.timestamp.slice(11,16)}</span>`;
      list.appendChild(item);
    });
  }
  refreshWeeklyChart();
  if(data.length>lastCount&&lastCount>0){
    const newest=data[data.length-1];
    if((newest.source||'hardware')==='hardware') showToast(`New entry: ${newest.mood} \u00b7 ${newest.intensity}%`);
  }
  lastCount=data.length;
  document.getElementById('statusText').textContent=`Updated ${new Date().toLocaleTimeString()} \u00b7 ${data.length} entries`;
}

/* POLL */
async function poll(){
  try{const res=await fetch('/api/moods');const data=await res.json();updateDashboard(data);}
  catch{document.getElementById('statusText').textContent='Connection error\u2026';}
}

/* AI INSIGHTS */
async function fetchInsights(){
  const btn=document.getElementById('insightBtn');
  const box=document.getElementById('insightText');
  btn.textContent='\u23f3 Thinking\u2026';
  btn.disabled=true;
  box.innerHTML='<span style="color:var(--text-muted);">Analysing your mood patterns\u2026</span>';
  try{
    const res=await fetch('/api/insights',{method:'POST'});
    const data=await res.json();
    box.textContent='';
    const text=data.insight;
    let i=0;
    const iv=setInterval(()=>{
      box.textContent+=text[i++];
      if(i>=text.length) clearInterval(iv);
    },18);
  }catch(e){
    box.innerHTML='<span style="color:var(--text-muted);">Could not load insights. Check your API key.</span>';
  }
  btn.textContent='\u2736 Generate Insights';
  btn.disabled=false;
}

async function importCSV(input) {
  const file = input.files[0];
  if (!file) return;
  const form = new FormData();
  form.append('file', file);
  try {
    const res = await fetch('/api/import/csv', { method: 'POST', body: form });
    const data = await res.json();
    if (data.ok) {
      showToast(`Imported ${data.imported} entries (${data.skipped} skipped).`);
      await poll();
    } else {
      showToast('Import failed: ' + data.error);
    }
  } catch { showToast('Import error.'); }
  input.value = '';
}

function exportCSV(scope) {
  const a = document.createElement('a');
  if (scope === 'week') {
    const sun = currentSunday();
    const from = fmt(sun);
    const toDate = new Date(sun); toDate.setDate(sun.getDate() + 6);
    const to = fmt(toDate);
    a.href = `/api/export/csv?from=${from}&to=${to}`;
  } else {
    a.href = '/api/export/csv';
  }
  a.target = '_blank';  // opens in new tab instead of triggering download blocker
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
}

async function clearAllEntries() {
  if (!confirm('Delete all mood entries? This cannot be undone.')) return;
  await fetch('/api/moods', { method: 'DELETE' });
  allMoodData = [];
  updateDashboard([]);
  showToast('All entries cleared.');
}

/* TOAST */
function showToast(msg){const t=document.getElementById('toast');t.textContent=msg;t.classList.add('show');setTimeout(()=>t.classList.remove('show'),2800);}

/* INIT */
updateWeekLabel();
poll();
setInterval(poll,2000);
</script>
</body>
</html>"""

@app.route("/")
def dashboard():
    return render_template_string(DASHBOARD_HTML)

@app.route("/api/moods", methods=["GET"])
def api_moods_get():
    return jsonify(load_data())

@app.route("/api/moods", methods=["POST"])
def api_moods_post():
    entry = request.get_json()
    if not entry or "mood" not in entry:
        return jsonify({"error": "invalid"}), 400
    if "timestamp" not in entry:
        entry["timestamp"] = datetime.now().isoformat()
    if "source" not in entry:
        entry["source"] = "manual"
    save_entry(entry)
    return jsonify({"ok": True})

@app.route("/api/moods", methods=["DELETE"])
def api_moods_delete():
    with open(DATA_FILE, "w") as f:
        json.dump([], f)
    return jsonify({"ok": True})

@app.route("/api/insights", methods=["POST"])
def api_insights():
    import os, requests

    data = load_data()
    if not data:
        return jsonify({"insight": "No mood data yet — start logging to get insights!"})

    recent = data[-50:]
    summary = "\n".join(
        f"{e['timestamp'][:16].replace('T',' ')} — {e['mood']} ({e['intensity']}% intensity)"
        for e in recent
    )

    hf_token = os.environ.get("HF_TOKEN", "")
    if not hf_token:
        return jsonify({"insight": "HF_TOKEN not set. Run: set HF_TOKEN=hf_... in your terminal."})

    prompt = f"""Here is someone's recent mood log from a personal mood tracking device.
Each entry shows a timestamp, mood (Happy/Sad/Angry/Tired), and intensity (1-100%).

{summary}

Please provide:
1. A short warm observation about their recent emotional patterns (2-3 sentences)
2. One specific trend you notice (e.g. time of day, frequency, intensity shifts)
3. One gentle, actionable suggestion based on the data

Keep the tone conversational, warm, and non-clinical. Under 150 words total."""

    try:
        r = requests.post(
            "https://router.huggingface.co/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {hf_token}",
                "Content-Type": "application/json"
            },
            json={
                "model": "meta-llama/Llama-3.1-8B-Instruct",
                "messages": [
                    {"role": "user", "content": prompt}
                ],
                "max_tokens": 200,
                "temperature": 0.7
            },
            timeout=30
        )

        if r.status_code != 200:
            print("HF RESPONSE:", r.text)
            return jsonify({"insight": "HuggingFace error. Check server console."})

        result = r.json()
        text = result["choices"][0]["message"]["content"].strip()

        return jsonify({"insight": text})

    except Exception as e:
        print("HF exception:", e)
        return jsonify({"insight": "AI insight generation failed."})

@app.route("/api/import/csv", methods=["POST"])
def api_import_csv():
    file = request.files.get("file")
    if not file:
        return jsonify({"error": "no file"}), 400
    try:
        stream = io.StringIO(file.stream.read().decode("utf-8"))
        reader = csv.DictReader(stream)
        imported, skipped = 0, 0
        existing = load_data()
        existing_ts = {e["timestamp"] for e in existing}
        for row in reader:
            ts = row.get("timestamp", "").strip()
            mood = row.get("mood", "").strip().capitalize()
            intensity = row.get("intensity", "").strip()
            if not ts or mood not in ["Happy","Sad","Angry","Tired"] or not intensity:
                skipped += 1
                continue
            if ts in existing_ts:
                skipped += 1
                continue
            existing.append({
                "timestamp": ts,
                "mood": mood,
                "intensity": int(float(intensity)),
                "source": row.get("source", "import").strip()
            })
            existing_ts.add(ts)
            imported += 1
        with open(DATA_FILE, "w") as f:
            json.dump(existing, f, indent=2)
        return jsonify({"ok": True, "imported": imported, "skipped": skipped})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/export/csv", methods=["GET"])
def api_export_csv():
    data = load_data()
    from_str = request.args.get("from")
    to_str = request.args.get("to")

    # replace both filter blocks with these
    if from_str:
        try:
            from_dt = datetime.strptime(from_str, "%Y-%m-%d")
            data = [e for e in data if datetime.fromisoformat(e["timestamp"].split("+")[0].split("Z")[0]) >= from_dt]
        except Exception as e:
            return jsonify({"error": "Invalid 'from' date"}), 400

    if to_str:
        try:
            to_dt = datetime.strptime(to_str, "%Y-%m-%d").replace(hour=23, minute=59, second=59)
            data = [e for e in data if datetime.fromisoformat(e["timestamp"].split("+")[0].split("Z")[0]) <= to_dt]
        except Exception as e:
            return jsonify({"error": "Invalid 'to' date"}), 400
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["timestamp", "date", "time", "mood", "intensity", "source"])

    for entry in data:
        ts = entry.get("timestamp", "")
        writer.writerow([
            ts, ts[:10], ts[11: 19] if len(ts) > 10 else "",
            entry.get("mood", ""), entry.get("intensity", ""), entry.get("source", "hardware"),
        ])

    filename = f"moodloop_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    return Response(output.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition":f'attachment; filename="{filename}"'})

if __name__ == "__main__":
    t = threading.Thread(target=serial_reader, daemon=True)
    t.start()
    app.run(debug=False, port=5000)
