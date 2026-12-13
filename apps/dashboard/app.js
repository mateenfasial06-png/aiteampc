const AGENTS=[
{id:"maximus",name:"MAXIMUS",role:"Personal Assistant",initials:"MX",color:"#54d7f5",desc:"Personal planning, reminders, memory and business opportunity guidance."},
{id:"falcon",name:"FALCON",role:"Chief Commander",initials:"FC",color:"#a78bfa",desc:"Task breakdown, agent assignment, priorities, scheduling and result verification."},
{id:"blaze",name:"BLAZE",role:"PC Operator",initials:"BZ",color:"#fb923c",desc:"Approved browser, desktop, application and workspace file operations."},
{id:"ares",name:"ARES",role:"Research Analyst",initials:"AR",color:"#4adea5",desc:"Web research, fact checking, market research and source-backed reports."},
{id:"titan",name:"TITAN",role:"Finance Analyst",initials:"TT",color:"#f5c46b",desc:"Financial analysis, watchlists and risk calculations. Analysis only."},
{id:"axel",name:"AXEL",role:"Software Engineer",initials:"AX",color:"#22d3ee",desc:"Software, websites, APIs, debugging, tests and Git workflows."},
{id:"hunter",name:"HUNTER",role:"Business Development",initials:"HN",color:"#fb7185",desc:"Verified prospect research, lead management, proposals and outreach drafts."},
{id:"nolan",name:"NOLAN",role:"Creative Director",initials:"NL",color:"#f472b6",desc:"Branding, content, SEO, social campaigns and creative direction."},
{id:"orion",name:"ORION",role:"Integration Manager",initials:"OR",color:"#c4b5fd",desc:"Integration discovery, connection health and permission reviews."}
];
const $=(s,root=document)=>root.querySelector(s);
const $$=(s,root=document)=>[...root.querySelectorAll(s)];
const safeRead=()=>{try{return JSON.parse(sessionStorage.getItem("ai-army-demo-tasks")||"[]")}catch{return[]}};
let tasks=safeRead();
function saveTasks(){try{sessionStorage.setItem("ai-army-demo-tasks",JSON.stringify(tasks))}catch{}}
function agentCard(a){return `<article class="agent-card" style="--agent:${a.color}"><div class="agent-head"><div class="agent-avatar">${a.initials}</div><div><div class="agent-name">${a.name}</div><div class="agent-role">${a.role}</div></div><span class="agent-state">PROFILE</span></div><p class="agent-desc">${a.desc}</p></article>`}
function renderAgents(){$("#overviewAgents").innerHTML=AGENTS.slice(0,6).map(agentCard).join("");$("#allAgents").innerHTML=AGENTS.map(agentCard).join("");$("#taskAgent").innerHTML=AGENTS.map(a=>`<option value="${a.id}">${a.name}</option>`).join("")}
function renderTasks(){
 const active=tasks.filter(t=>!t.done).length;
 $("#activeTaskCount").textContent=String(active).padStart(2,"0");
 $("#taskProgress").style.width=(tasks.length?Math.round(tasks.filter(t=>t.done).length/tasks.length*100):0)+"%";
 $("#taskTotal").textContent=tasks.length+" task"+(tasks.length===1?"":"s");
 const row=t=>{const a=AGENTS.find(x=>x.id===t.agent)||AGENTS[0];return `<div class="task-row"><input class="task-check" type="checkbox" data-complete="${t.id}" ${t.done?"checked":""} aria-label="Mark task complete"><div class="task-info"><strong>${escapeHtml(t.title)}</strong><small>${a.name} • ${new Date(t.created).toLocaleString()}</small></div><span class="task-status">${t.done?"DONE":"QUEUED"}</span><button class="task-delete" data-delete="${t.id}" aria-label="Delete task">×</button></div>`};
 $("#taskList").innerHTML=tasks.length?tasks.map(row).join():'<div class="empty-state"><span class="empty-icon">▤</span><strong>Your task queue is empty</strong><small>Add an internal demo task above.</small></div>';
 $("#recentTasks").innerHTML=tasks.length?tasks.slice(-3).reverse().map(row).join():'<span class="empty-icon">▤</span><strong>No tasks yet</strong><small>Create your first internal task to test the dashboard.</small>';
}
function escapeHtml(value){return String(value).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
function showToast(message){const t=$("#toast");t.textContent=message;t.classList.add("show");clearTimeout(showToast.timer);showToast.timer=setTimeout(()=>t.classList.remove("show"),2400)}
function navigate(view){$$(".page").forEach(p=>p.classList.toggle("active",p.id==="view-"+view));$$(".nav-item").forEach(b=>b.classList.toggle("active",b.dataset.view===view));$("#currentSection").textContent=view.toUpperCase();$("#sidebar").classList.remove("open");window.scrollTo({top:0,behavior:"smooth"})}
document.addEventListener("click",e=>{
 const nav=e.target.closest("[data-view]");if(nav){navigate(nav.dataset.view);return}
 const go=e.target.closest("[data-go]");if(go){navigate(go.dataset.go);return}
 const complete=e.target.closest("[data-complete]");if(complete){const t=tasks.find(x=>x.id===complete.dataset.complete);if(t){t.done=complete.checked;saveTasks();renderTasks()}return}
 const del=e.target.closest("[data-delete]");if(del){tasks=tasks.filter(t=>t.id!==del.dataset.delete);saveTasks();renderTasks();showToast("Task removed from this preview.");return}
});
$("#taskForm").addEventListener("submit",e=>{e.preventDefault();const title=$("#taskTitle").value.trim();if(!title)return;tasks.push({id:crypto.randomUUID?crypto.randomUUID():String(Date.now()),title,agent:$("#taskAgent").value,done:false,created:Date.now()});saveTasks();renderTasks();$("#taskTitle").value="";showToast("Demo task added to this browser session.")});
$("#menuToggle").addEventListener("click",()=>$("#sidebar").classList.toggle("open"));
$("#commanderButton").addEventListener("click",()=>showToast("MAXIMUS chat will be connected in the backend phase."));
renderAgents();renderTasks();
$$(".nav-item").forEach(b=>b.addEventListener("click",()=>navigate(b.dataset.view)));
