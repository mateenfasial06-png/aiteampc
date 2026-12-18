const API_BASE = "http://127.0.0.1:8000/api/v1";
function loadLocalSessionToken(){
 const key="ai-army-local-session";
 const params=new URLSearchParams(window.location.hash.replace(/^#/,""));
 const supplied=params.get("ai-army-session");
 if(supplied){
  try{sessionStorage.setItem(key,supplied)}catch{}
  history.replaceState(null,"",window.location.pathname+window.location.search);
 }
 try{return sessionStorage.getItem(key)||""}catch{return ""}
}
const API_SESSION_TOKEN=loadLocalSessionToken();
const FALLBACK_AGENTS = [
{id:"maximus",name:"MAXIMUS",role:"Personal Assistant",initials:"MX",color:"#54d7f5",desc:"Personal planning, reminders, memory and business opportunity guidance."},
{id:"falcon",name:"FALCON",role:"Chief Commander",initials:"FC",color:"#a78bfa",desc:"Task breakdown, agent assignment, priorities, scheduling and result verification."},
{id:"blaze",name:"BLAZE",role:"PC Operator",initials:"BZ",color:"#fb923c",desc:"Approved browser, desktop, application and workspace file operations."},
{id:"ares",name:"ARES",role:"Research Analyst",initials:"AR",color:"#4adea5",desc:"Web research, fact checking, market research and source-backed reports."},
{id:"titan",name:"TITAN",role:"Finance Analyst",initials:"TT",color:"#f5c46b",desc:"Financial analysis, watchlists and risk calculations. Analysis only."},
{id:"axel",name:"AXEL",role:"Software Engineer",initials:"AX",color:"#22d3ee",desc:"Software, websites, APIs, debugging, tests and Git workflows."},
{id:"hunter",name:"HUNTER",role:"Business Development",initials:"HN",color:"#fb7185",desc:"Verified prospect research, lead management, proposals and outreach drafts."},
{id:"nolan",name:"NOLAN",role:"Creative Director",initials:"NL",color:"#f472b6",desc:"Branding, content, SEO, social campaigns and creative direction."},
{id:"orion",name:"ORION",role:"System & Security Manager",initials:"OR",color:"#c4b5fd",desc:"System health, permission enforcement, security reviews and safe recovery."}
];
const $=(s,root=document)=>root.querySelector(s);
const $$=(s,root=document)=>[...root.querySelectorAll(s)];
let AGENTS=[...FALLBACK_AGENTS];
let AGENT_WORKFLOWS=[];
let tasks=[];
let apiAvailable=false;
let maximusConversationId=null;
let conversationSignature=null;
function safeRead(){try{return JSON.parse(sessionStorage.getItem("ai-army-demo-tasks")||"[]")}catch{return[]}}
function saveTasks(){try{sessionStorage.setItem("ai-army-demo-tasks",JSON.stringify(tasks))}catch{}}
async function apiRequest(path,options={}){
 const response=await fetch(API_BASE+path,{...options,headers:{"Content-Type":"application/json","X-AI-Army-Session":API_SESSION_TOKEN,...(options.headers||{})}});
 if(!response.ok){const detail=await response.text();throw new Error(detail||"Local API request failed.");}
 return response.status===204?null:response.json();
}
async function executeApprovedCoreTool(toolName,action,argumentsObject,agentId){
 const request={tool_name:toolName,action,arguments:argumentsObject||{},agent_id:agentId};
 const approval=await apiRequest("/core/approvals",{method:"POST",body:JSON.stringify(request)});
 return apiRequest("/core/execute",{method:"POST",body:JSON.stringify({...request,approval_id:approval.approval_id})});
}
function normalizeTask(t){return{id:t.id,title:t.title,agent:t.agent_id||t.agent,done:t.status==="completed"||t.done,created:t.created_at||t.created}}
function agentCard(a){return `<article class="agent-card" style="--agent:${a.color||a.accent}"><div class="agent-head"><div class="agent-avatar">${a.initials||a.name.slice(0,2)}</div><div><div class="agent-name">${a.name}</div><div class="agent-role">${a.role}</div></div><span class="agent-state">PROFILE</span></div><p class="agent-desc">${a.desc||"Specialist agent profile. Live AI execution is not enabled yet."}</p></article>`}

let selectedAgentId="maximus";
const AGENT_SIGILS={maximus:"✦",falcon:"⌘",blaze:"ϟ",ares:"⌕",titan:"◈",axel:"⌬",hunter:"➶",nolan:"✧",orion:"◎"};
function renderAgentDock(){
 const dock=$("#dockAgents");if(!dock)return;
 dock.innerHTML=AGENTS.map(a=>`<button type="button" class="dock-agent ${a.id===selectedAgentId?"selected":""}" data-agent-select="${escapeHtml(a.id)}" style="--agent:${escapeHtml(a.color||a.accent||"#54d7f5")}" aria-pressed="${a.id===selectedAgentId}" title="Open ${escapeHtml(a.name)}"><span class="dock-agent-mark">${escapeHtml(AGENT_SIGILS[a.id]||a.initials||a.name.slice(0,2))}</span><span class="dock-agent-name">${escapeHtml(a.name)}</span></button>`).join("");
 const selected=AGENTS.find(a=>a.id===selectedAgentId)||AGENTS[0];
 $("#dockSelectedLabel").textContent=selected.name+" SELECTED";
}
function openAgentPanel(id){
 const a=AGENTS.find(x=>x.id===id);if(!a)return;
 selectedAgentId=id;renderAgentDock();
 $("#chatAgentMark").textContent=a.initials||a.name.slice(0,2);
 $("#chatAgentMark").style.color=a.color||a.accent||"var(--cyan)";
 $("#chatAgentName").textContent=a.name;
 $("#chatAgentRole").textContent=a.role;
 $("#chatAgentDescription").textContent=a.desc||"Specialist agent profile.";
 $("#agentChatPanel").classList.add("open");
}

function renderAgents(){$("#overviewAgents").innerHTML=AGENTS.slice(0,6).map(agentCard).join("");$("#allAgents").innerHTML=AGENTS.map(agentCard).join("");$("#taskAgent").innerHTML=AGENTS.map(a=>`<option value="${a.id}">${a.name}</option>`).join("");renderAgentDock()}
function renderAgentWorkflows(){
 const target=$("#agentWorkflowList");if(!target)return;
 if(!AGENT_WORKFLOWS.length){target.innerHTML='<div class="empty-state"><strong>Department workflows unavailable</strong><small>Start the local backend to load the specialist playbooks.</small></div>';return}
 target.innerHTML=AGENT_WORKFLOWS.map(agent=>{
  const workflows=(agent.workflows||[]).map(workflow=>'<article class="approval-card"><div class="approval-card-head"><strong>'+escapeHtml(workflow.title)+'</strong><span class="provider-state">'+escapeHtml(workflow.id)+'</span></div><p class="approval-tool">'+escapeHtml(workflow.trigger)+'</p><ol>'+workflow.steps.map(step=>'<li>'+escapeHtml(step)+'</li>').join('')+'</ol><p class="approval-tool"><strong>Deliverable:</strong> '+escapeHtml(workflow.deliverable)+'</p><p class="security-footnote"><strong>Guardrails:</strong> '+escapeHtml(workflow.guardrails)+'</p></article>').join('');
  return '<section class="panel"><div class="panel-heading"><div><p class="eyebrow">DEPARTMENT</p><h3>'+escapeHtml(agent.name)+' — '+escapeHtml(agent.title)+'</h3></div><span class="live-tag">'+(agent.skills||[]).length+' SKILLS</span></div><div class="approval-list">'+workflows+'</div></section>';
 }).join('');
}

function renderPcReport(report){
 const target=$("#pcScanResult");if(!target)return;
 const cpu=report.cpu||{},mem=report.memory||{},gpu=(report.gpus||[]).map(x=>x.name).filter(Boolean);
 const software=report.software_inventory||{},apps=software.items||[];
 const audio=report.audio_devices||[],displays=report.displays||[];
 const gb=n=>typeof n==="number"?(n/1024**3).toFixed(1)+" GB":"Unavailable";
 const appRows=apps.slice(0,40).map(x=>`<div class="pc-app-row"><strong>${escapeHtml(x.name||"Unknown app")}</strong><span>${escapeHtml(x.version||"Version n/a")}</span><small>${escapeHtml(x.publisher||"Publisher n/a")}</small></div>`).join("");
 target.innerHTML='<div class="pc-metrics"><div><small>CPU</small><strong>'+escapeHtml(cpu.name||"Unavailable")+'</strong></div><div><small>LOGICAL CORES</small><strong>'+(cpu.logical_cores??"—")+'</strong></div><div><small>RAM TOTAL</small><strong>'+gb(mem.total_bytes)+'</strong></div><div><small>RAM AVAILABLE</small><strong>'+gb(mem.available_bytes)+'</strong></div><div><small>GPU</small><strong>'+escapeHtml(gpu.join(", ")||"Unavailable")+'</strong></div><div><small>WINDOWS</small><strong>'+escapeHtml(report.system?.windows_caption||report.system?.platform||"Unavailable")+'</strong></div><div><small>INSTALLED APPS</small><strong>'+String(software.count??apps.length)+'</strong></div><div><small>AUDIO / DISPLAY</small><strong>'+audio.length+' / '+displays.length+'</strong></div></div><details class="pc-software"><summary>View installed software (first 40 of '+String(software.count??apps.length)+')</summary>'+(appRows||'<p class="muted">No software entries were returned by Windows.</p>')+'</details><p class="muted">Saved locally. Inventory is read-only. Personal files scanned: No. Network upload: No. Windows may omit portable apps.</p>';
}
function renderResourceStatus(data){
 const target=$("#pcScanResult");if(!target)return;
 const limits=data.recommended_concurrency||{};
 const summary='Recommended limits — Heavy: '+(limits.heavy_local_inference??0)+', Medium: '+(limits.medium_build_or_test??0)+', Light: '+(limits.light_background_jobs??1)+'. ';
 const existing=target.querySelector(".pc-resource");if(existing)existing.remove();
 const box=document.createElement("div");box.className="pc-resource";box.textContent=summary+(data.reason||data.notice||"Conservative estimates.");target.append(box);
}
async function runPcScan(){
 const button=$("#runPcScan");if(button)button.disabled=true;
 const target=$("#pcScanResult");if(target)target.textContent="Scanning hardware inventory…";
 try{
  if(!apiAvailable)throw new Error("Start the local backend first.");
  const report=await apiRequest("/system/pc-scan",{method:"POST"});
  renderPcReport(report);
  const resources=await apiRequest("/system/resources");
  renderResourceStatus(resources);
  showToast("PC scan completed and saved locally.");
 }catch(error){if(target)target.textContent=error.message||"PC scan failed. Check the local backend."}
 finally{if(button)button.disabled=false}
}
async function refreshResources(){
 try{if(!apiAvailable)throw new Error("Local backend is not connected.");const data=await apiRequest("/system/resources");renderResourceStatus(data);showToast("Live workload limits refreshed.");}
 catch(error){showToast(error.message||"Could not refresh resource limits.");}
}

function renderTasks(){
 const active=tasks.filter(t=>!t.done).length;
 $("#activeTaskCount").textContent=String(active).padStart(2,"0");
 $("#taskProgress").style.width=(tasks.length?Math.round(tasks.filter(t=>t.done).length/tasks.length*100):0)+"%";
 $("#taskTotal").textContent=tasks.length+" task"+(tasks.length===1?"":"s");
 const row=t=>{const a=AGENTS.find(x=>x.id===t.agent)||AGENTS[0];return `<div class="task-row"><input class="task-check" type="checkbox" data-complete="${t.id}" ${t.done?"checked":""} aria-label="Mark task complete"><div class="task-info"><strong>${escapeHtml(t.title)}</strong><small>${a.name} • ${new Date(t.created).toLocaleString()}</small></div><span class="task-status">${t.done?"DONE":"QUEUED"}</span><button class="task-delete" data-delete="${t.id}" aria-label="Delete task">×</button></div>`};
 $("#taskList").innerHTML=tasks.length?tasks.map(row).join():'<div class="empty-state"><span class="empty-icon">▤</span><strong>Your task queue is empty</strong><small>Add an internal task above.</small></div>';
 $("#recentTasks").innerHTML=tasks.length?tasks.slice(-3).reverse().map(row).join():'<span class="empty-icon">▤</span><strong>No tasks yet</strong><small>Create your first internal task to test the dashboard.</small>';
}
function escapeHtml(value){return String(value).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}

let loadedProjects=[];
function selectedProjectAgentIds(){
 const select=$("#projectAgents");
 return select?[...select.selectedOptions].map(option=>option.value):[];
}
function renderProjects(){
 const list=$("#projectList");if(!list)return;
 const activeProjects=loadedProjects.filter(project=>project.status==="active");
 const options=activeProjects.map(project=>'<option value="'+escapeHtml(project.id)+'">'+escapeHtml(project.name)+'</option>').join("");
 const planSelect=$("#falconProject"),memorySelect=$("#memoryProject");
 if(planSelect){
  const selected=planSelect.value;
  planSelect.innerHTML='<option value="">General task — no project</option>'+options;
  if(loadedProjects.some(project=>project.id===selected))planSelect.value=selected;
 }
 if(memorySelect){
  const selected=memorySelect.value;
  memorySelect.innerHTML='<option value="">Select project</option>'+options;
  if(loadedProjects.some(project=>project.id===selected))memorySelect.value=selected;
 }
 if(!list)return;
 if(!loadedProjects.length){list.innerHTML='<div class="empty-state"><strong>No projects yet</strong><small>Create a project and assign its agents.</small></div>';return}
 list.innerHTML=loadedProjects.map(project=>{
  const agents=["maximus","falcon","blaze","ares","titan","axel","hunter","nolan","orion"];
  const choices=agents.map(id=>'<option value="'+id+'" '+(project.assigned_agents.includes(id)?"selected":"")+'>'+id.toUpperCase()+'</option>').join("");
  const archived=project.status==="archived";
  const hasWorkspace=!!project.workspace_path;
  return '<article class="approval-card"><div class="approval-card-head"><strong>'+escapeHtml(project.name)+'</strong><span class="approval-status '+(archived?"rejected":"approved")+'">'+escapeHtml(project.status.toUpperCase())+'</span></div><p class="approval-tool">'+escapeHtml(project.description||"No description")+'</p><p class="approval-tool">'+(hasWorkspace?'BOUND FOLDER: '+escapeHtml(project.workspace_path):'NO FOLDER BOUND')+'</p><label>ASSIGNED AGENTS<select multiple size="3" data-project-agents="'+escapeHtml(project.id)+'" '+(archived?"disabled":"")+'>'+choices+'</select></label><div class="approval-actions">'+(archived?"":'<button class="small-btn" type="button" data-save-project-agents="'+escapeHtml(project.id)+'">Save assignments</button><button class="small-btn" type="button" data-bind-project-workspace="'+escapeHtml(project.id)+'">Bind selected folder</button>'+(hasWorkspace?'<button class="small-btn" type="button" data-activate-project-workspace="'+escapeHtml(project.id)+'">Open project folder</button>':''))+(hasWorkspace?'<button class="small-btn" type="button" data-unbind-project-workspace="'+escapeHtml(project.id)+'">Unbind folder</button>':'')+'<button class="small-btn" type="button" data-project-status="'+escapeHtml(project.id)+'" data-next-status="'+(archived?"active":"archived")+'">'+(archived?"Restore project":"Archive project")+'</button></div></article>';
 }).join("");
}
async function loadProjects(){
 if(!apiAvailable)return;
 try{loadedProjects=await apiRequest("/projects");renderProjects();}
 catch(error){const feedback=$("#projectFeedback");if(feedback)feedback.textContent="Could not load project registry. Check local backend."}
}
$("#projectList")?.addEventListener("click",async event=>{
 const assignmentButton=event.target.closest("[data-save-project-agents]");
 const statusButton=event.target.closest("[data-project-status]");
 const bindButton=event.target.closest("[data-bind-project-workspace]");
 const activateButton=event.target.closest("[data-activate-project-workspace]");
 const unbindButton=event.target.closest("[data-unbind-project-workspace]");
 const button=assignmentButton||statusButton||bindButton||activateButton||unbindButton;if(!button)return;
 const projectId=assignmentButton?assignmentButton.dataset.saveProjectAgents:statusButton?statusButton.dataset.projectStatus:bindButton?bindButton.dataset.bindProjectWorkspace:activateButton?activateButton.dataset.activateProjectWorkspace:unbindButton.dataset.unbindProjectWorkspace;
 button.disabled=true;
 try{
  if(assignmentButton){
   const select=$("#projectList").querySelector('[data-project-agents="'+CSS.escape(projectId)+'"]');
   if(!select)return;
   await apiRequest("/projects/"+encodeURIComponent(projectId)+"/assignments",{method:"PUT",body:JSON.stringify({assigned_agents:[...select.selectedOptions].map(option=>option.value)})});
  }else if(bindButton){
   await apiRequest("/projects/"+encodeURIComponent(projectId)+"/workspace/bind",{method:"POST"});
  }else if(activateButton){
   await apiRequest("/projects/"+encodeURIComponent(projectId)+"/workspace/activate",{method:"POST"});
   await loadWorkspaceFiles();
  }else if(unbindButton){
   await apiRequest("/projects/"+encodeURIComponent(projectId)+"/workspace",{method:"DELETE"});
  }else{
   const nextStatus=statusButton.dataset.nextStatus;
   await apiRequest("/projects/"+encodeURIComponent(projectId)+"/status",{method:"PATCH",body:JSON.stringify({status:nextStatus})});
  }
  await loadProjects();
  const feedback=$("#projectFeedback");if(feedback)feedback.textContent=assignmentButton?"Project assignments updated. Existing plans are rechecked before execution.":bindButton?"Current selected folder bound to project.":activateButton?"Project folder activated as the current workspace.":unbindButton?"Project folder unbound.":(statusButton.dataset.nextStatus==="archived"?"Project archived. Existing runs cannot be started or resumed.":"Project restored and available for new plans.");
 }catch(error){const feedback=$("#projectFeedback");if(feedback)feedback.textContent="Project change was not saved. Check the local backend."}
 finally{button.disabled=false}
});
$("#projectForm")?.addEventListener("submit",async event=>{
 event.preventDefault();
 if(!apiAvailable){$("#projectFeedback").textContent="Start the local PC backend first.";return}
 const name=$("#projectName").value.trim(),description=$("#projectDescription").value.trim(),assigned_agents=selectedProjectAgentIds();
 if(!name)return;
 const button=$("#projectCreateButton");button.disabled=true;
 try{
  await apiRequest("/projects",{method:"POST",body:JSON.stringify({name,description,assigned_agents})});
  $("#projectForm").reset();await loadProjects();
  $("#projectFeedback").textContent="Project created. Its agent assignments are saved locally.";
 }catch(error){$("#projectFeedback").textContent="Project could not be created. Check the name and agent assignments."}
 finally{button.disabled=false}
});
function showToast(message){const t=$("#toast");t.textContent=message;t.classList.add("show");clearTimeout(showToast.timer);showToast.timer=setTimeout(()=>t.classList.remove("show"),2600)}
function setConnectionStatus(connected){const pill=$(".system-pill");if(pill){pill.innerHTML=connected?'<i></i> LOCAL API':'<i></i> UI PREVIEW';pill.style.color=connected?"var(--green)":"#aab8ca"}}
function navigate(view){$(".page").forEach(p=>p.classList.toggle("active",p.id==="view-"+view));$(".nav-item").forEach(b=>b.classList.toggle("active",b.dataset.view===view));$("#currentSection").textContent=view.toUpperCase();$("#sidebar").classList.remove("open");if(view==="knowledge"&&typeof loadMemories==="function")loadMemories();if(view==="agents"&&apiAvailable&&typeof loadAgentWorkflows==="function")loadAgentWorkflows();if(view==="tasks"&&apiAvailable&&typeof loadProjects==="function")loadProjects();if(view==="security"&&typeof loadApprovals==="function")loadApprovals();if(view==="notifications"&&typeof loadNotifications==="function")loadNotifications();if(view==="pc-operator"&&typeof loadDesktopStatus==="function")loadDesktopStatus();if(view==="tasks"&&typeof loadAgentPlans==="function")loadAgentPlans();if(view==="tasks"&&typeof loadMaximusWorkManager==="function")loadMaximusWorkManager();window.scrollTo({top:0,behavior:"smooth"})}
async function loadAgentWorkflows(){try{AGENT_WORKFLOWS=await apiRequest("/skills");renderAgentWorkflows()}catch{AGENT_WORKFLOWS=[];renderAgentWorkflows()}}
async function refreshFromApi(){
 try{
  const [agentsData,tasksData,skillsData]=await Promise.all([apiRequest("/agents"),apiRequest("/tasks"),apiRequest("/skills")]);
  AGENTS=agentsData.map(a=>({...a,initials:a.name.slice(0,2),color:a.accent,desc:FALLBACK_AGENTS.find(x=>x.id===a.id)?.desc||"Specialist agent profile."}));
  tasks=tasksData.map(normalizeTask);
  AGENT_WORKFLOWS=skillsData;
  apiAvailable=true;
  setConnectionStatus(true);
 }catch{
  apiAvailable=false;
  AGENTS=[...FALLBACK_AGENTS];
  AGENT_WORKFLOWS=[];
  tasks=safeRead();
  setConnectionStatus(false);
 }
 renderAgents();renderAgentWorkflows();renderTasks();
}
document.addEventListener("click",async e=>{
 const agent=e.target.closest("[data-agent-select]");if(agent){openAgentPanel(agent.dataset.agentSelect);return}
 const nav=e.target.closest("[data-view]");if(nav){navigate(nav.dataset.view);return}
 const go=e.target.closest("[data-go]");if(go){navigate(go.dataset.go);return}
 const complete=e.target.closest("[data-complete]");if(complete){
  const task=tasks.find(x=>x.id===complete.dataset.complete);if(!task)return;
  try{
   if(apiAvailable){const updated=await apiRequest("/tasks/"+encodeURIComponent(task.id),{method:"PATCH",body:JSON.stringify({status:complete.checked?"completed":"queued"})});Object.assign(task,normalizeTask(updated))}
   else task.done=complete.checked;
   saveTasks();renderTasks();
  }catch{showToast("Could not update task. Check the local API.");renderTasks()}
  return;
 }
 const enqueue=e.target.closest("[data-plan-enqueue]");if(enqueue){enqueue.disabled=true;try{await apiRequest("/plans/"+encodeURIComponent(enqueue.dataset.planEnqueue)+"/enqueue",{method:"POST"});showToast("Approved plan added to the task queue. Nothing has executed.");await loadAgentPlans()}catch(error){showToast("Could not queue plan. It may already have a run or needs approval.")}return}
 const startRun=e.target.closest("[data-run-start]");if(startRun){startRun.disabled=true;try{await apiRequest("/runs/"+encodeURIComponent(startRun.dataset.runStart)+"/start",{method:"POST"});showToast("FALCON worker started. Refresh to follow agent progress.");await loadAgentRuns()}catch(error){showToast("Could not start run. Check that it is queued and its plan is approved.");await loadAgentRuns()}return}
 const resumeRun=e.target.closest("[data-run-resume]");if(resumeRun){resumeRun.disabled=true;try{await apiRequest("/runs/"+encodeURIComponent(resumeRun.dataset.runResume)+"/resume",{method:"POST"});showToast("Interrupted FALCON run resumed by your request.");await loadAgentRuns()}catch(error){showToast("Could not resume this run. Its saved state or approval may no longer be valid.");await loadAgentRuns()}return}
 const cancelRun=e.target.closest("[data-run-cancel]");if(cancelRun){cancelRun.disabled=true;try{await apiRequest("/runs/"+encodeURIComponent(cancelRun.dataset.runCancel)+"/cancel",{method:"POST"});showToast("Run cancellation requested.");await loadAgentRuns()}catch(error){showToast("Could not cancel this run.")}return}
 const planDecision=e.target.closest("[data-plan-decision]");
 if(planDecision){
  const id=planDecision.dataset.planId,decision=planDecision.dataset.planDecision;
  const feedback=planDecision.closest(".approval-card")?.querySelector("[data-plan-feedback]")?.value.trim()||"";
  planDecision.disabled=true;
  try{
   await apiRequest("/plans/"+encodeURIComponent(id)+"/decision",{method:"POST",body:JSON.stringify({decision,feedback})});
   showToast(decision==="approved"?"Plan approved for review. No actions were run.":"Plan rejected.");
   await loadAgentPlans();
  }catch(error){showToast("Plan decision could not be saved.")}
  return;
 }
 const del=e.target.closest("[data-delete]");if(del){
  try{if(apiAvailable)await apiRequest("/tasks/"+encodeURIComponent(del.dataset.delete),{method:"DELETE"});tasks=tasks.filter(t=>t.id!==del.dataset.delete);saveTasks();renderTasks();showToast("Task deleted.")}
  catch{showToast("Could not delete task. Check the local API.")}
  return;
 }
});

function renderAgentPlans(plans){
 const root=$("#falconPlanList");if(!root)return;
 if(!plans.length){root.innerHTML='<div class="empty-state"><strong>No FALCON plans yet</strong><small>Describe an outcome above to generate a draft plan.</small></div>';return}
 root.innerHTML=plans.map(plan=>{
  const project=loadedProjects.find(item=>item.id===plan.project_id);
  const steps=plan.plan.map((step,index)=>'<li><strong>'+escapeHtml(step.title)+'</strong> <span class="approval-agent">'+escapeHtml(step.agent_id.toUpperCase())+'</span><p class="approval-tool">'+escapeHtml(step.objective)+'</p></li>').join("");
  const actions=plan.status==="pending"?'<label class="approval-tool" for="plan-feedback-'+escapeHtml(plan.id)+'">Optional feedback (MAXIMUS can use this in future plans)</label><textarea id="plan-feedback-'+escapeHtml(plan.id)+'" data-plan-feedback maxlength="1000" placeholder="e.g. Keep plans shorter, assign research before outreach, avoid paid tools."></textarea><div class="approval-actions"><button class="small-btn" data-plan-decision="approved" data-plan-id="'+escapeHtml(plan.id)+'">Approve plan</button><button class="small-btn" data-plan-decision="rejected" data-plan-id="'+escapeHtml(plan.id)+'">Reject</button></div>':(plan.status==="approved"?'<div class="approval-actions"><button class="small-btn" data-plan-enqueue="'+escapeHtml(plan.id)+'">Queue approved plan</button></div>':"");
  return '<article class="approval-card"><div class="approval-card-head"><span class="approval-agent">FALCON • '+escapeHtml(plan.provider.toUpperCase())+'</span><span class="approval-status '+escapeHtml(plan.status)+'">'+escapeHtml(plan.status.toUpperCase())+'</span></div><h4>'+escapeHtml(plan.request)+'</h4><p class="approval-tool">'+escapeHtml(plan.model)+' • '+plan.plan.length+' planned steps'+(project?' • Project: '+escapeHtml(project.name):' • General task')+'</p><ol>'+steps+'</ol>'+actions+(plan.status==="approved"?'<p class="security-footnote">Plan approved for review only. No tasks or PC actions have been executed.</p>':"")+'</article>';
 }).join("");
}
async function loadAgentPlans(){
 const feedback=$("#falconPlanFeedback");if(!apiAvailable){if(feedback)feedback.textContent="Connect the local PC backend to use FALCON planning.";return}
 try{const plans=await apiRequest("/plans");renderAgentPlans(plans);await loadAgentRuns()}
 catch(error){if(feedback)feedback.textContent="Could not load saved plans. Check the local backend."}
}
function renderAgentRuns(runs){
 const root=$("#falconRunList");if(!root)return;
 if(!runs.length){root.innerHTML='<div class="empty-state"><strong>No queued runs</strong><small>Queue an approved plan, then explicitly start it.</small></div>';return}
 root.innerHTML=runs.map(run=>{
  const progress=run.progress||{};
  const progressLine='<p class="approval-tool">Progress: '+Number(progress.completed_steps||0)+' / '+Number(progress.total_steps||run.steps.length)+' steps • '+Number(progress.progress_percent||0)+'%</p>'+(progress.active_step?'<p class="approval-tool">Active: '+escapeHtml(progress.active_step.agent_id.toUpperCase())+' — '+escapeHtml(progress.active_step.title)+'</p>':'');
  const stepRows=run.steps.map(step=>'<li><strong>'+escapeHtml(step.title)+'</strong> <span class="approval-agent">'+escapeHtml(step.agent_id.toUpperCase())+'</span><p class="approval-tool">'+escapeHtml(step.status.toUpperCase())+(step.depends_on_step_id?' • waits for previous step':' • first step')+(step.attempts?' • attempts '+step.attempts:'')+'</p>'+(step.result?'<pre>'+escapeHtml(step.result)+'</pre>':'')+(step.error?'<p class="approval-tool">'+escapeHtml(step.error)+'</p>':'')+'</li>').join('');
  let actions='';
  if(run.status==='queued')actions='<div class="approval-actions"><button class="primary-btn" data-run-start="'+escapeHtml(run.id)+'">Start AI run</button><button class="small-btn" data-run-cancel="'+escapeHtml(run.id)+'">Cancel</button></div>';
  else if(run.status==='running')actions='<div class="approval-actions"><button class="small-btn" data-run-cancel="'+escapeHtml(run.id)+'">Cancel running task</button></div>';
  else if(run.can_resume===true)actions='<div class="approval-actions"><button class="primary-btn" data-run-resume="'+escapeHtml(run.id)+'">Resume interrupted run</button></div><p class="security-footnote">Completed specialist work is preserved. Resume requires your explicit approval.</p>';
  const briefingAction=run.status==="completed"?'<div class="agent-message-tools"><button class="primary-btn" type="button" data-run-briefing="'+escapeHtml(run.id)+'">Generate MAXIMUS briefing</button><div class="maximus-briefing" id="maximusBriefing-'+escapeHtml(run.id)+'" hidden></div></div>':'';
  return '<article class="approval-card"><div class="approval-card-head"><span class="approval-agent">RUN • '+escapeHtml(run.id.slice(0,8))+'</span><span class="approval-status '+escapeHtml(run.status)+'">'+escapeHtml(run.status.toUpperCase())+'</span></div>'+progressLine+'<ol>'+stepRows+'</ol>'+actions+'<div class="agent-message-tools"><button class="small-btn" type="button" data-run-messages="'+escapeHtml(run.id)+'">View agent conversation</button><div class="agent-message-history" id="agentMessages-'+escapeHtml(run.id)+'" hidden></div></div>'+briefingAction+'<p class="security-footnote">Model-only execution. No PC, browser, terminal, email, account or payment actions are available to these workers.</p></article>';
 }).join('');
}
let falconRunsLoading=false;
let falconRunPollHandle=null;
async function loadAgentRuns(){
 if(falconRunsLoading)return;
 falconRunsLoading=true;
 try{
  const runs=await apiRequest("/runs");
  renderAgentRuns(runs);
  const active=runs.some(run=>run.status==="queued"||run.status==="running");
  const feedback=$("#falconRunFeedback");
  if(feedback)feedback.textContent="Updated "+new Date().toLocaleTimeString()+" • "+runs.length+" saved run(s)";
  if(active&&!falconRunPollHandle){
   falconRunPollHandle=window.setInterval(()=>{
    if(document.visibilityState==="visible")loadAgentRuns();
   },4000);
  }else if(!active&&falconRunPollHandle){
   window.clearInterval(falconRunPollHandle);falconRunPollHandle=null;
  }
 }catch(error){
  const root=$("#falconRunList");if(root)root.textContent="Could not load saved runs. Check the local backend.";
 }finally{falconRunsLoading=false}
}
$("#falconRunList")?.addEventListener("click",async event=>{
 const button=event.target.closest("[data-run-briefing]");if(!button)return;
 const runId=button.dataset.runBriefing,root=$("#maximusBriefing-"+CSS.escape(runId));
 if(!root)return;
 root.hidden=false;root.textContent="MAXIMUS is preparing your final briefing…";button.disabled=true;
 try{
  const profile=await apiRequest("/setup/profile");
  const provider=profile.primary_provider;
  const model=$(provider==="gemini"?"#geminiModel":"#groqModel")?.value.trim();
  const slot=Number($("#chatSlot")?.value||1);
  if(!model)throw new Error("Choose a model in AI Core settings first.");
  const result=await apiRequest("/runs/"+encodeURIComponent(runId)+"/maximus-briefing",{method:"POST",body:JSON.stringify({model,slot})});
  const briefing=result.briefing;
  root.innerHTML='<div class="maximus-briefing-head"><strong>MAXIMUS FINAL BRIEFING</strong><small>'+escapeHtml(briefing.provider.toUpperCase())+' • '+escapeHtml(briefing.model)+' • '+escapeHtml(localDateLabel(briefing.created_at))+'</small></div><div class="maximus-briefing-content">'+escapeHtml(briefing.content)+'</div>';
  button.textContent="View saved MAXIMUS briefing";
 }catch(error){root.textContent=error.message||"Could not generate MAXIMUS briefing. Check the primary provider key and model."}
 finally{button.disabled=false}
});
$("#falconRunList")?.addEventListener("click",async event=>{
 const button=event.target.closest("[data-run-messages]");if(!button)return;
 const runId=button.dataset.runMessages,root=$("#agentMessages-"+CSS.escape(runId));
 if(!root)return;
 if(!root.hidden){root.hidden=true;button.textContent="View agent conversation";return}
 root.hidden=false;root.textContent="Loading structured handoffs…";button.disabled=true;
 try{
  const data=await apiRequest("/runs/"+encodeURIComponent(runId)+"/messages?limit=200");
  if(!data.messages.length){root.innerHTML='<p class="security-footnote">No specialist handoffs recorded yet.</p>';return}
  root.innerHTML='<ol class="agent-message-list">'+data.messages.map(message=>{
   const payload=message.payload||{},evidence=payload.evidence||payload;
   const findings=Array.isArray(evidence.findings)?evidence.findings:[];
   const note=typeof evidence.completion_note==="string"?evidence.completion_note:"";
   const summary=note||(typeof evidence.summary==="string"?evidence.summary:"")||findings.join(" • ")||"Structured handoff recorded.";
   const gaps=Array.isArray(evidence.gaps)?evidence.gaps:[];
   return '<li><div class="notification-item-heading"><strong>'+escapeHtml(message.sender_agent_id.toUpperCase())+' → '+escapeHtml(message.recipient_agent_id.toUpperCase())+'</strong><time>'+escapeHtml(localDateLabel(message.created_at))+'</time></div><small>'+escapeHtml(message.message_type.toUpperCase())+(evidence.verdict?' • '+escapeHtml(String(evidence.verdict).toUpperCase()):'')+'</small><p>'+escapeHtml(summary)+'</p>'+(findings.length?'<ul>'+findings.map(value=>'<li>'+escapeHtml(value)+'</li>').join("")+'</ul>':'')+(gaps.length?'<p class="security-footnote">Gaps: '+escapeHtml(gaps.join(" • "))+'</p>':'')+(Array.isArray(evidence.uncertainties)&&evidence.uncertainties.length?'<p class="security-footnote">Uncertainties: '+escapeHtml(evidence.uncertainties.join(" • "))+'</p>':'')+'</li>';
  }).join("")+'</ol>';
 }catch(error){root.textContent="Could not load agent conversation."}
 finally{button.disabled=false;button.textContent="Hide agent conversation"}
});
$("#refreshFalconRuns")?.addEventListener("click",loadAgentRuns);
document.addEventListener("visibilitychange",()=>{
 if(document.visibilityState==="visible"&&falconRunPollHandle)loadAgentRuns();
});
$("#falconPlanProvider")?.addEventListener("change",()=>{
 const provider=$("#falconPlanProvider").value;
 $("#falconPlanModel").value=provider==="gemini"?"gemini-2.5-flash":"llama-3.3-70b-versatile";
});
$("#falconPlanForm")?.addEventListener("submit",async event=>{
 event.preventDefault();
 const request=$("#falconPlanRequest").value.trim(),provider=$("#falconPlanProvider").value;
 const model=$("#falconPlanModel").value.trim(),slot=Number($("#falconPlanSlot").value);
 const feedback=$("#falconPlanFeedback"),button=$("#falconPlanSubmit");
 if(!request)return;
 if(!apiAvailable){feedback.textContent="Start the local PC app and save a provider key first.";return}
 button.disabled=true;feedback.textContent="FALCON is preparing a draft plan…";
 try{
  const project_id=$("#falconProject")?.value||null;
  const plan=await apiRequest("/plans",{method:"POST",body:JSON.stringify({request,provider,slot,model,project_id})});
  feedback.textContent="Draft plan created. Review each step and project assignment before approving.";
  $("#falconPlanRequest").value="";
  const plans=await apiRequest("/plans");renderAgentPlans(plans);
 }catch(error){feedback.textContent="Plan generation failed. Check provider key, model and request; do not include secrets."}
 finally{button.disabled=false}
});

$("#taskForm").addEventListener("submit",async e=>{
 e.preventDefault();const title=$("#taskTitle").value.trim();if(!title)return;
 try{
  let task;
  if(apiAvailable){task=normalizeTask(await apiRequest("/tasks",{method:"POST",body:JSON.stringify({title,agent_id:$("#taskAgent").value})}))}
  else task={id:crypto.randomUUID?crypto.randomUUID():String(Date.now()),title,agent:$("#taskAgent").value,done:false,created:Date.now()};
  tasks.push(task);saveTasks();renderTasks();$("#taskTitle").value="";
  showToast(apiAvailable?"Task saved to local database.":"Demo task saved in this browser session.");
 }catch{showToast("Task could not be saved. Check the local API.")}
});
$("#menuToggle").addEventListener("click",()=>$("#sidebar").classList.toggle("open"));
$("#runPcScan").addEventListener("click",runPcScan);
$("#refreshResources").addEventListener("click",refreshResources);
$("#commanderButton").addEventListener("click",()=>openAgentPanel("maximus"));
$("#chatClose").addEventListener("click",()=>$("#agentChatPanel").classList.remove("open"));
$$(".nav-item").forEach(b=>b.addEventListener("click",()=>navigate(b.dataset.view)));
renderAgentDock();
refreshFromApi().then(()=>loadProjects());



// AI provider controls. API secrets are only sent to the local backend; never saved in browser storage.
function buildProviderSlots(provider){
 const root=document.querySelector('#'+provider+'KeySlots'); if(!root)return;
 root.innerHTML=[1,2,3,4].map(function(n){return '<div class="key-slot"><label>'+provider.toUpperCase()+' KEY SLOT '+n+'</label><input id="'+provider+'Key'+n+'" type="password" autocomplete="new-password" placeholder="Paste API key"><button type="button" data-save-key="'+provider+'" data-slot="'+n+'">Save securely</button><span class="slot-status" id="'+provider+'SlotStatus'+n+'">NOT SET</span></div>'}).join('');
}
async function loadProviderStatus(){
 for(const provider of ['groq','gemini']){
  try{const data=await apiRequest('/providers/'+provider+'/status');const state=document.querySelector('#'+provider+'State');state.textContent=data.configured+' / 4 KEYS';state.classList.toggle('connected',data.configured>0);
   for(let n=1;n<=4;n++){const el=document.querySelector('#'+provider+'SlotStatus'+n);if(el)el.textContent=data.slots[String(n)]?'SECURELY SAVED':'NOT SET'}
   if(data.configured&&provider==='groq')document.querySelector('#providerSummary').textContent='GROQ READY';
   else if(data.configured&&provider==='gemini'&&document.querySelector('#providerSummary').textContent==='NOT CONNECTED')document.querySelector('#providerSummary').textContent='GEMINI READY';
  }catch(error){const state=document.querySelector('#'+provider+'State');if(state)state.textContent='LOCAL BACKEND OFFLINE'}
 }
}
async function saveProviderKey(provider,slot,button){
 const input=document.querySelector('#'+provider+'Key'+slot),value=input.value.trim();if(!value){showToast('Paste an API key first.');return}button.disabled=true;
 try{await apiRequest('/providers/'+provider+'/keys/'+slot,{method:'PUT',body:JSON.stringify({api_key:value})});input.value='';showToast('Key saved to OS credential storage.');await loadProviderStatus()}catch(error){showToast('Could not save key. Start the local backend and check secure storage.')}finally{button.disabled=false}
}
async function testProvider(provider){
 const model=document.querySelector(provider==='groq'?'#groqModel':'#geminiModel').value,slot=Number(document.querySelector('#'+provider+'TestSlot').value),feedback=document.querySelector('#'+provider+'Feedback');feedback.textContent='Testing key slot '+slot+'…';feedback.className='provider-feedback';
 try{const result=await apiRequest('/providers/'+provider+'/test',{method:'POST',body:JSON.stringify({model:model,slot:slot})});feedback.textContent='CONNECTED • '+result.message;feedback.className='provider-feedback success';document.querySelector('#providerSummary').textContent=provider.toUpperCase()+' READY';document.querySelector('#runtimeSummary').textContent='LOCAL API CONNECTED'}catch(error){feedback.textContent='Test failed. Check selected key slot, model availability and internet.';feedback.className='provider-feedback error'}
}
function addChatBubble(role,message){const root=document.querySelector('#chatTranscript');const welcome=root.querySelector('.chat-welcome');if(welcome)welcome.remove();const bubble=document.createElement('div');bubble.className='chat-bubble '+role;bubble.textContent=message;root.appendChild(bubble);root.scrollTop=root.scrollHeight;return bubble}
async function sendMaximusMessage(event){
 event.preventDefault();const input=document.querySelector('#providerChatInput'),send=document.querySelector('#providerChatSend'),message=input.value.trim();if(!message)return;
 const provider=document.querySelector('#chatProvider').value,slot=Number(document.querySelector('#chatSlot').value),model=document.querySelector(provider==='groq'?'#groqModel':'#geminiModel').value;
 addChatBubble('user',message);input.value='';send.disabled=true;const pending=addChatBubble('assistant','MAXIMUS is thinking…');
 const signature=[selectedAgentId,provider,slot,model].join("|");
 if(conversationSignature!==signature){maximusConversationId=null;conversationSignature=signature}
 try{
  const result=await apiRequest('/chat',{method:'POST',body:JSON.stringify({provider:provider,slot:slot,model:model,message:message,agent_id:selectedAgentId,conversation_id:maximusConversationId})});
  maximusConversationId=result.conversation_id||null;
  pending.textContent=result.reply;
  if(document.querySelector('#speakMaximusReplies')?.checked) speakMaximusReply(result.reply);
  document.querySelector('#runtimeSummary').textContent='MULTI-TURN CHAT READY';
 }catch(error){pending.textContent='Could not reach AI provider. Confirm local backend, saved key slot and model.'}
 finally{send.disabled=false;input.focus()}
}
function applyAppearanceSettings(){
 const theme=localStorage.getItem('ai-army-theme')||'cinematic',motion=localStorage.getItem('ai-army-motion')||'full',density=localStorage.getItem('ai-army-density')||'comfortable',accent=localStorage.getItem('ai-army-accent')||'#54d7f5';document.body.dataset.theme=theme;document.body.dataset.motion=motion;document.body.dataset.density=density;document.body.style.setProperty('--cyan',accent);
 document.querySelector('#themeSetting').value=theme;document.querySelector('#motionSetting').value=motion;document.querySelector('#densitySetting').value=density;document.querySelector('#accentSetting').value=accent;
}
['groq','gemini'].forEach(buildProviderSlots);
const isLocalDashboard=['localhost','127.0.0.1'].includes(window.location.hostname);
if(!isLocalDashboard){
 document.querySelectorAll('.key-slot input,.key-slot button,#testGroq,#testGemini,#groqTestSlot,#geminiTestSlot,#providerChatInput,#providerChatSend,#voiceInputButton').forEach(function(el){el.disabled=true});
 document.querySelectorAll('.provider-feedback').forEach(function(el){el.textContent='Hosted preview only. API keys and chat are enabled only from localhost on your own PC.'});
}
document.addEventListener('click',function(event){const button=event.target.closest('[data-save-key]');if(button&&isLocalDashboard)saveProviderKey(button.dataset.saveKey,Number(button.dataset.slot),button)});
document.querySelector('#testGroq').addEventListener('click',function(){if(isLocalDashboard)testProvider('groq')});
document.querySelector('#testGemini').addEventListener('click',function(){if(isLocalDashboard)testProvider('gemini')});
document.querySelector('#providerChatForm').addEventListener('submit',function(e){if(!isLocalDashboard){e.preventDefault();return}sendMaximusMessage(e)});
document.querySelector('#newMaximusConversation')?.addEventListener('click',function(){
 maximusConversationId=null;conversationSignature=null;
 const root=document.querySelector('#chatTranscript');
 root.innerHTML='<div class="chat-welcome"><div class="chat-welcome-orb">M</div><strong>MAXIMUS chat test</strong><span>New conversation. Send a message when ready.</span></div>';
});
[['themeSetting','ai-army-theme'],['motionSetting','ai-army-motion'],['densitySetting','ai-army-density'],['accentSetting','ai-army-accent']].forEach(function(pair){document.querySelector('#'+pair[0]).addEventListener('change',function(event){localStorage.setItem(pair[1],event.target.value);applyAppearanceSettings()})});
applyAppearanceSettings();
const refreshOriginal=refreshFromApi;
refreshFromApi=async function(){await refreshOriginal();document.querySelector('#runtimeSummary').textContent=apiAvailable?'LOCAL API CONNECTED':'PREVIEW MODE';await loadProviderStatus();await loadCommandCenter();await loadNotifications();await loadMaximusWorkManager();await loadMaximusBlockers()};
refreshFromApi();


// Explicitly user-approved local memory. No automatic memory writes are performed.
let editingMemoryId=null;
function setMemoryFeedback(message,kind=""){
 const el=$("#memoryFeedback");if(!el)return;el.textContent=message;el.className="provider-feedback"+(kind?" "+kind:"");
}
function resetMemoryForm(){
 editingMemoryId=null;$("#memoryForm").reset();$("#memorySourceType").value="user";
 ["#memoryCategory","#memoryScope","#memoryOwnerAgent","#memoryProject"].forEach(selector=>{const field=$(selector);if(field)field.disabled=false});
 $("#memoryFormHeading").textContent="Save a note for your AI Army";$("#memorySaveButton").textContent="＋ Save memory";$("#memoryCancelEdit").hidden=true;
}
function renderMemories(items){
 const root=$("#memoryList");if(!root)return;
 if(!items.length){root.innerHTML='<div class="empty-state"><span class="empty-icon">▧</span><strong>No saved memories yet</strong><small>Add a note above when you want the agents to remember it.</small></div>';return}
 root.innerHTML=items.map(m=>{
  const expired=m.expires_at&&new Date(m.expires_at)<=new Date();
  const confidence=m.confidence==null?"Unknown":Math.round(m.confidence*100)+"%";
  return '<article class="memory-card"><div class="memory-card-top"><span class="memory-category">'+escapeHtml(m.category.toUpperCase())+'</span><span class="memory-scope">'+escapeHtml(m.scope.toUpperCase()+(m.owner_agent_id?" • "+m.owner_agent_id.toUpperCase():"")+(m.project_id?" • PROJECT":""))+'</span></div><p>'+escapeHtml(m.content)+'</p><div class="memory-meta"><span>Source: '+escapeHtml(m.source_type||"legacy")+'</span><span>Confidence: '+escapeHtml(confidence)+'</span><span>Sensitivity: '+escapeHtml((m.sensitivity||"normal").toUpperCase())+'</span><span>Expires: '+escapeHtml(m.expires_at?new Date(m.expires_at).toLocaleDateString():"Never")+'</span></div>'+(expired?'<span class="memory-expired">EXPIRED • excluded from agent context</span>':'')+'<div class="memory-card-bottom"><small>Updated '+escapeHtml(new Date(m.updated_at).toLocaleString())+' • v'+escapeHtml(String(m.version))+'</small><div><button class="small-btn" type="button" data-memory-history="'+escapeHtml(m.id)+'">History</button><button class="small-btn" type="button" data-edit-memory="'+escapeHtml(m.id)+'">Edit</button><button class="small-btn memory-delete" type="button" data-delete-memory="'+escapeHtml(m.id)+'">Delete</button></div></div></article>';
 }).join("");
}
async function loadMemories(){
 if(!apiAvailable){setMemoryFeedback("Local backend is offline. Start AI Army on your PC first.","error");return}
 try{const items=await apiRequest("/memory/scoped?agent_id=user");renderMemories(items);setMemoryFeedback(items.length+" scoped memory item(s) loaded from this PC.","success")}
 catch(error){setMemoryFeedback("Could not load local memories. Check the backend.","error")}
}

function renderMemoryQuality(result){
 const summary=$("#memoryQualitySummary"),root=$("#memoryQualityList");if(!summary||!root)return;
 const counts=Object.entries(result.counts||{}).map(([key,value])=>key.replaceAll("_"," ")+": "+value).join(" • ");
 summary.textContent=result.scanned+" memories scanned • "+result.issue_count+" possible issue(s)"+(counts?" • "+counts:"");
 if(!result.issues?.length){root.innerHTML='<div class="empty-state"><strong>No quality flags found</strong><small>This scan did not detect likely duplicates, conflicts or low-confidence/expired notes.</small></div>';return}
 root.innerHTML=result.issues.map(item=>{
  const previews=item.content_previews||[item.content_preview||""];
  return '<article class="memory-quality-item"><div class="memory-quality-head"><strong>'+escapeHtml(item.kind.replaceAll("_"," ").toUpperCase())+'</strong><span>'+escapeHtml(item.severity.toUpperCase())+'</span></div><p>'+escapeHtml(item.reason)+'</p>'+previews.map(value=>'<blockquote>'+escapeHtml(value)+'</blockquote>').join("")+'<small>Memory ID(s): '+escapeHtml((item.memory_ids||[item.memory_id]).filter(Boolean).join(", "))+'</small></article>';
 }).join("");
}
async function scanMemoryQuality(){
 if(!apiAvailable){$("#memoryQualitySummary").textContent="Start the local PC app to scan memory.";return}
 const button=$("#scanMemoryQuality");if(button)button.disabled=true;
 try{const result=await apiRequest("/memory/quality");renderMemoryQuality(result)}
 catch(error){$("#memoryQualitySummary").textContent="Quality scan unavailable. Check the local backend."}
 finally{if(button)button.disabled=false}
}
$("#scanMemoryQuality")?.addEventListener("click",scanMemoryQuality);
$("#memoryForm").addEventListener("submit",async event=>{
 event.preventDefault();if(!apiAvailable){setMemoryFeedback("Start the local PC app before saving memory.","error");return}
 const confidenceValue=$("#memoryConfidence").value;
 const expiryDate=$("#memoryExpiresAt").value;
 const payload={content:$("#memoryContent").value.trim(),category:$("#memoryCategory").value,scope:$("#memoryScope").value,owner_agent_id:$("#memoryOwnerAgent").value,project_id:$("#memoryProject").value,source_type:$("#memorySourceType").value.trim()||"user",source_ref:$("#memorySourceRef").value.trim(),confidence:confidenceValue===""?null:Number(confidenceValue)/100,expires_at:expiryDate?new Date(expiryDate+"T23:59:59Z").toISOString():"",sensitivity:$("#memorySensitivity").value};
 if(!payload.content)return;
 if(payload.scope==="agent_private"&&!payload.owner_agent_id){setMemoryFeedback("Select the owner agent for private memory.","error");return}
 if(payload.scope==="project"&&!payload.project_id){setMemoryFeedback("Select a project for project memory.","error");return}
 const button=$("#memorySaveButton");button.disabled=true;
 try{
  await apiRequest(editingMemoryId?"/memory/scoped/"+encodeURIComponent(editingMemoryId):"/memory/scoped",{method:editingMemoryId?"PATCH":"POST",body:JSON.stringify(editingMemoryId?{content:payload.content,confidence:payload.confidence,expires_at:payload.expires_at,source_type:payload.source_type,source_ref:payload.source_ref,sensitivity:payload.sensitivity}:payload)});
  resetMemoryForm();await loadMemories();setMemoryFeedback("Memory saved locally. No external service received it.","success");
 }catch(error){setMemoryFeedback("Memory was not saved. Check the note and local backend.","error")}
 finally{button.disabled=false}
});
$("#memoryCancelEdit").addEventListener("click",resetMemoryForm);
$("#refreshMemories").addEventListener("click",loadMemories);
$("#memoryList").addEventListener("click",async event=>{
 const edit=event.target.closest("[data-edit-memory]");
 if(edit){
  try{const items=await apiRequest("/memory/scoped?agent_id=user");const item=items.find(x=>x.id===edit.dataset.editMemory);if(!item)return;
   editingMemoryId=item.id;$("#memoryContent").value=item.content;$("#memoryCategory").value=item.category;$("#memoryScope").value=item.scope;$("#memoryOwnerAgent").value=item.owner_agent_id||"";$("#memoryProject").value=item.project_id||"";$("#memoryConfidence").value=item.confidence==null?"":Math.round(item.confidence*100);$("#memorySourceType").value=item.source_type||"legacy";$("#memorySourceRef").value=item.source_ref||"";$("#memoryExpiresAt").value=item.expires_at?new Date(item.expires_at).toISOString().slice(0,10):"";$("#memorySensitivity").value=item.sensitivity||"normal";["#memoryCategory","#memoryScope","#memoryOwnerAgent","#memoryProject"].forEach(selector=>{const field=$(selector);if(field)field.disabled=true});$("#memoryFormHeading").textContent="Edit approved memory";$("#memorySaveButton").textContent="Save changes";$("#memoryCancelEdit").hidden=false;$("#memoryContent").focus();
  }catch{setMemoryFeedback("Could not open memory for editing.","error")}
  return;
 }
 const history=event.target.closest("[data-memory-history]");
 if(history){
  try{const rows=await apiRequest("/memory/scoped/"+encodeURIComponent(history.dataset.memoryHistory)+"/history");const summary=rows.map(v=>"v"+v.version+" • "+new Date(v.created_at).toLocaleString()+" • "+v.content).join("\n\n");window.alert(summary||"No revision history available.");}
  catch{setMemoryFeedback("Could not load memory history.","error")}
  return;
 }
 const del=event.target.closest("[data-delete-memory]");
 if(del){
  if(!window.confirm("Delete this saved memory from this PC?"))return;
  try{await apiRequest("/memory/scoped/"+encodeURIComponent(del.dataset.deleteMemory),{method:"DELETE"});if(editingMemoryId===del.dataset.deleteMemory)resetMemoryForm();await loadMemories();setMemoryFeedback("Memory deleted from local storage.","success")}
  catch{setMemoryFeedback("Could not delete this memory.","error")}
 }
});


// Owner-controlled approval queue. A decision records consent only; no tool runs here.
function setApprovalFeedback(message,kind=""){
 const el=$("#approvalFeedback");if(!el)return;el.textContent=message;el.className="provider-feedback"+(kind?" "+kind:"");
}
async function loadApprovals(){
 if(!apiAvailable){setApprovalFeedback("Local backend is offline. Start AI Army on your PC first.","error");return}
 try{
  const [items,catalogue]=await Promise.all([apiRequest("/approvals?status_filter=pending"),apiRequest("/tools/catalogue")]);
  const list=$("#approvalList");
  if(!items.length)list.innerHTML='<div class="empty-state"><span class="empty-icon">✓</span><strong>No pending approvals</strong><small>Nothing is waiting for your decision.</small></div>';
  else list.innerHTML=items.map(item=>'<article class="approval-card"><div class="approval-card-head"><span class="approval-agent">'+escapeHtml(item.agent_id.toUpperCase())+'</span><span class="approval-status pending">PENDING</span></div><h4>'+escapeHtml(item.summary)+'</h4><p class="approval-tool">'+escapeHtml(item.tool_name)+'</p><pre>'+escapeHtml(JSON.stringify(item.details||{},null,2))+'</pre><div class="approval-actions"><button class="primary-btn" type="button" data-approval-decision="approved" data-approval-id="'+escapeHtml(item.id)+'">Approve</button><button class="small-btn" type="button" data-approval-decision="rejected" data-approval-id="'+escapeHtml(item.id)+'">Reject</button></div></article>').join("");
  $("#toolCatalogue").innerHTML=catalogue.map(item=>'<div class="tool-status-row"><span><strong>'+escapeHtml(item.name)+'</strong><small>'+escapeHtml(item.description)+'</small></span><b class="tool-state '+(item.status==="available_read_only"||item.status==="configured_read_only"||item.status==="available_opt_in"||item.status==="enabled"||item.status==="manual_browser"?"readonly":"disconnected")+'">'+(item.status==="configured_read_only"?"CONNECTED • READ ONLY":item.status==="available_read_only"?"READ ONLY":item.status==="enabled"?"ENABLED • LOCAL":item.status==="available_opt_in"?"AVAILABLE • OPT-IN":item.status==="manual_browser"?"MANUAL • VISIBLE BROWSER":"NOT CONNECTED")+'</b></div>').join("");
  setApprovalFeedback(items.length+" pending proposal(s). Approval does not execute an action.","success");
 }catch(error){setApprovalFeedback("Could not load approvals. Check the local API.","error")}
}
$("#refreshApprovals")?.addEventListener("click",loadApprovals);
$("#approvalList")?.addEventListener("click",async event=>{
 const button=event.target.closest("[data-approval-decision]");if(!button)return;
 const id=button.dataset.approvalId,decision=button.dataset.approvalDecision;
 if(!window.confirm((decision==="approved"?"Approve":"Reject")+" this proposal? Approval records consent only and will not execute it."))return;
 button.disabled=true;
 try{
  await apiRequest("/approvals/"+encodeURIComponent(id)+"/decision",{method:"POST",body:JSON.stringify({decision})});
  await loadApprovals();setApprovalFeedback("Decision recorded. No external or PC action was executed.","success");
 }catch(error){button.disabled=false;setApprovalFeedback("Could not record the decision. Refresh and try again.","error")}
});


// Local AXEL GitHub connector: token stays in OS keyring; API exposes read-only operations only.
// BLAZE visible browser operator. Every action is a direct, user-triggered control.
async function refreshBrowserWindows(){
 const feedback=$("#browserOperatorFeedback"),select=$("#browserWindowSelect");
 try{
  const data=await apiRequest("/browser/windows");
  select.innerHTML='<option value="">Select a browser window…</option>'+data.windows.map(w=>'<option value="'+escapeHtml(w.id)+'">'+escapeHtml(w.title)+'</option>').join("");
  feedback.textContent=data.count+" visible browser window(s) found. Page contents are not inspected.";
 }catch(error){feedback.textContent="Could not list browser windows. Enable desktop operator and open a supported browser."}
}
$("#refreshBrowserWindows")?.addEventListener("click",refreshBrowserWindows);
$("#focusBrowserWindow")?.addEventListener("click",async()=>{
 const id=$("#browserWindowSelect").value;if(!id){$("#browserOperatorFeedback").textContent="Select a browser window first.";return}
 try{const r=await apiRequest("/browser/focus",{method:"POST",body:JSON.stringify({window_id:id})});$("#browserOperatorFeedback").textContent=r.last_action}
 catch(error){$("#browserOperatorFeedback").textContent="Could not focus that browser. Refresh the browser list."}
});
$("#browserNavigateButton")?.addEventListener("click",async()=>{
 const url=$("#browserNavigateUrl").value.trim();if(!url){$("#browserOperatorFeedback").textContent="Enter a public HTTPS URL.";return}
 try{const r=await executeApprovedCoreTool("browser","navigate_public_https",{url},"blaze");if(!r.ok)throw new Error(r.error||"Navigation denied.");$("#browserOperatorFeedback").textContent=r.output?.last_action||"Navigation request completed."}
 catch(error){$("#browserOperatorFeedback").textContent="Navigation blocked. Focus a recognized browser and use a public HTTPS URL."}
});
$("#browserCaptureButton")?.addEventListener("click",async()=>{
 try{
  const r=await apiRequest("/browser/screenshot",{method:"POST"});
  $("#browserScreenPreview").src="data:image/png;base64,"+r.image_base64;$("#browserScreenPreview").hidden=false;$("#browserScreenPlaceholder").hidden=true;
  $("#browserOperatorFeedback").textContent="Captured visible screen: "+r.browser_title;
 }catch(error){$("#browserOperatorFeedback").textContent="Capture failed. Focus a recognized browser window first."}
});
let browserVisionState={targets:[],selectedIndex:-1,width:0,height:0,visionToken:null};
const BROWSER_WORKFLOW_STORAGE_KEY="ai-army-browser-workflow-v1";
function loadBrowserWorkflowQueue(){
 try{
  const saved=JSON.parse(localStorage.getItem(BROWSER_WORKFLOW_STORAGE_KEY)||"[]");
  if(!Array.isArray(saved))return [];
  return saved.slice(0,5).filter(step=>step&&typeof step.label==="string"&&typeof step.purpose==="string")
   .map(step=>({id:String(step.id||crypto.randomUUID?.()||Date.now()),label:step.label.slice(0,80),purpose:step.purpose.slice(0,240),state:"Pending fresh analysis and explicit click approval"}));
 }catch{return []}
}
let browserWorkflowQueue=loadBrowserWorkflowQueue();
function saveBrowserWorkflowQueue(){
 try{localStorage.setItem(BROWSER_WORKFLOW_STORAGE_KEY,JSON.stringify(browserWorkflowQueue))}catch{}
 apiRequest("/browser/workflow",{method:"PUT",body:JSON.stringify({steps:browserWorkflowQueue.map(({id,label,purpose})=>({id,label,purpose}))})})
  .then(()=>{const status=$("#browserWorkflowStatus");if(status)status.dataset.storage="saved"})
  .catch(()=>{const status=$("#browserWorkflowStatus");if(status){status.dataset.storage="local-only";status.textContent="Backend storage unavailable; this queue is saved only in this browser for now."}});
}
async function loadBrowserWorkflowQueueFromBackend(){
 try{
  const saved=await apiRequest("/browser/workflow");
  if(Array.isArray(saved.steps)){
   browserWorkflowQueue=saved.steps.slice(0,5).map(step=>({...step,state:"Pending fresh analysis and explicit click approval"}));
   try{localStorage.setItem(BROWSER_WORKFLOW_STORAGE_KEY,JSON.stringify(browserWorkflowQueue))}catch{}
   renderBrowserWorkflow();
  }
 }catch{
  const status=$("#browserWorkflowStatus");if(status)status.textContent="Using this browser's saved queue; local backend workflow history is currently unavailable.";
 }
}
async function logBrowserWorkflowEvent(step,eventType,detail=""){
 try{return await apiRequest("/browser/workflow/events",{method:"POST",body:JSON.stringify({step_id:step.id,label:step.label,event_type:eventType,detail})})}
 catch(error){const status=$("#browserWorkflowStatus");if(status)status.textContent="Workflow history could not be saved to SQLite. Check local backend connection.";return null}
}
async function loadBrowserWorkflowHistory(){
 const list=$("#browserWorkflowHistory");if(!list)return;
 try{
  const result=await apiRequest("/browser/workflow/events?limit=30");
  list.replaceChildren();
  if(!result.events.length){const empty=document.createElement("li");empty.className="muted";empty.textContent="No recorded events yet.";list.append(empty);return}
  result.events.forEach(event=>{
   const item=document.createElement("li"),strong=document.createElement("strong"),detail=document.createElement("small");
   strong.textContent=event.label+" · "+event.event_type;
   detail.textContent=event.detail+" · "+new Date(event.created_at).toLocaleString();
   item.append(strong,detail);list.append(item);
  });
 }catch{list.textContent="Local execution history unavailable."}
}
function renderBrowserWorkflow(){
 const list=$("#browserWorkflowQueue"),status=$("#browserWorkflowStatus");
 if(!list||!status)return;
 list.replaceChildren();
 if(!browserWorkflowQueue.length){const item=document.createElement("li");item.className="muted";item.textContent="No workflow steps queued.";list.append(item);status.textContent="Workflow is idle. Queue a visible target to begin.";return;}
 browserWorkflowQueue.forEach((step,index)=>{const item=document.createElement("li");const strong=document.createElement("strong");strong.textContent=(index+1)+". "+step.label;const detail=document.createElement("small");detail.textContent=step.purpose+" · "+step.state;item.append(strong,detail);list.append(item);});
 status.textContent="Next step: "+browserWorkflowQueue[0].label+". Re-analyze the current page, select the matching target, then approve its click. Remaining: "+browserWorkflowQueue.length+".";
}

function selectBrowserVisionTarget(index){
 const target=browserVisionState.targets[index];if(!target)return;
 browserVisionState.selectedIndex=index;
 document.querySelectorAll(".browser-target-marker,.browser-vision-targets button").forEach((el,i)=>{
  const marker=el.classList.contains("browser-target-marker");
  const itemIndex=Number(el.dataset.targetIndex);
  el.setAttribute("aria-pressed",String(itemIndex===index));
 });
 $("#browserClickSelectedTarget").disabled=false;
 if($("#browserQueueSelectedTarget"))$("#browserQueueSelectedTarget").disabled=browserWorkflowQueue.length>=5;
 $("#browserSelectedTargetInfo").textContent="Selected: "+target.label+" — "+target.purpose+" | Verify the page has not moved, then approve the click.";
}
function renderBrowserVisionTargets(){
 const overlay=$("#browserTargetOverlay"),list=$("#browserVisionTargets");
 overlay.replaceChildren();list.replaceChildren();
 browserVisionState.targets.forEach((target,index)=>{
  const marker=document.createElement("button");marker.type="button";marker.className="browser-target-marker";
  marker.textContent=String(index+1);marker.title=target.label+" — "+target.purpose;
  marker.style.left=target.x_percent+"%";marker.style.top=target.y_percent+"%";
  marker.dataset.targetIndex=String(index);marker.setAttribute("aria-label","Select target "+target.label);
  marker.setAttribute("aria-pressed","false");marker.addEventListener("click",()=>selectBrowserVisionTarget(index));overlay.append(marker);
  const item=document.createElement("button");item.type="button";item.dataset.targetIndex=String(index);
  item.innerHTML="<strong></strong><small></small>";item.querySelector("strong").textContent=(index+1)+". "+target.label;
  item.querySelector("small").textContent=target.purpose+" · "+Math.round(target.x_percent)+"%, "+Math.round(target.y_percent)+"%";
  item.setAttribute("aria-pressed","false");item.addEventListener("click",()=>selectBrowserVisionTarget(index));list.append(item);
 });
 if(!browserVisionState.targets.length)list.textContent="No confident visible targets were identified. You can still use manual coordinates.";
 browserVisionState.selectedIndex=-1;$("#browserClickSelectedTarget").disabled=true;
 $("#browserSelectedTargetInfo").textContent="Select a marker or target below. Selection does not click it.";
}
$("#browserAnalyzeButton")?.addEventListener("click",async()=>{
 const button=$("#browserAnalyzeButton"),output=$("#browserVisionAnalysis"),slot=Number($("#browserVisionSlot").value||1);
 button.disabled=true;output.textContent="Capturing the active browser and asking Gemini to identify visible controls…";
 try{
  const result=await apiRequest("/browser/analyze",{method:"POST",body:JSON.stringify({slot,model:"gemini-2.5-flash",prompt:"Describe the visible page and list clearly visible buttons, links and form fields. Give approximate positions as percentages from top-left. Return only the requested JSON."})});
  const parsed=JSON.parse(result.analysis);
  browserVisionState={targets:Array.isArray(parsed.targets)?parsed.targets:[],selectedIndex:-1,width:result.width,height:result.height,visionToken:result.vision_token};
  $("#browserScreenPreview").src="data:image/png;base64,"+result.image_base64;$("#browserScreenPreview").hidden=false;$("#browserScreenPlaceholder").hidden=true;
  renderBrowserVisionTargets();
  output.textContent=parsed.summary+"\n\n"+result.note+"\nScreenshot: "+result.width+" × "+result.height+" px.";
  $("#browserOperatorFeedback").textContent="Analyzed visible browser: "+result.browser_title;
 }catch(error){output.textContent="Visual analysis failed or returned invalid data. Check Gemini key, active browser and network connection."}
 finally{button.disabled=false}
});
$("#browserQueueSelectedTarget")?.addEventListener("click",()=>{
 const target=browserVisionState.targets[browserVisionState.selectedIndex];
 if(!target||browserWorkflowQueue.length>=5)return;
 const queuedStep={id:crypto.randomUUID?.()||String(Date.now()),label:target.label,purpose:target.purpose,state:"Pending fresh analysis and explicit click approval"};
 browserWorkflowQueue.push(queuedStep);
 logBrowserWorkflowEvent(queuedStep,"queued","Added to workflow queue");
 saveBrowserWorkflowQueue();renderBrowserWorkflow();loadBrowserWorkflowHistory();
 $("#browserQueueSelectedTarget").disabled=true;
});
$("#browserClearWorkflow")?.addEventListener("click",()=>{
 browserWorkflowQueue.forEach(step=>logBrowserWorkflowEvent(step,"cleared","Removed when workflow queue was cleared"));
 browserWorkflowQueue=[];saveBrowserWorkflowQueue();renderBrowserWorkflow();loadBrowserWorkflowHistory();
 $("#browserQueueSelectedTarget").disabled=browserVisionState.selectedIndex<0;
});
renderBrowserWorkflow();
loadBrowserWorkflowQueueFromBackend();
loadBrowserWorkflowHistory();
$("#browserClickSelectedTarget")?.addEventListener("click",async()=>{
 const index=browserVisionState.selectedIndex,target=browserVisionState.targets[index];
 if(!target||!browserVisionState.visionToken)return;
 if(browserWorkflowQueue.length && browserWorkflowQueue[0].label!==target.label){
  $("#browserWorkflowStatus").textContent="Workflow paused: select the next queued target, '"+browserWorkflowQueue[0].label+"', from a fresh AI analysis.";
  return;
 }
 const button=$("#browserClickSelectedTarget");
 button.disabled=true;
 button.textContent="Verifying screenshot…";
 try{
  const approvalResult=await executeApprovedCoreTool("browser","click_visual_target",{vision_token:browserVisionState.visionToken,target_index:index},"blaze");
  if(!approvalResult.ok)throw new Error(approvalResult.error||"Visual click denied.");
  const result=approvalResult.output;
  await logBrowserWorkflowEvent({id:browserWorkflowQueue[0]?.id||"manual-"+Date.now(),label:target.label},"clicked","User-approved visible click at ("+result.x+", "+result.y+").");
  $("#browserOperatorFeedback").textContent="User-approved click sent to '"+target.label+"' at ("+result.x+", "+result.y+").";
  loadBrowserWorkflowHistory();
  $("#browserSelectedTargetInfo").textContent="Click sent. The one-time visual approval is consumed; capture and analyze again before another click.";
  if(browserWorkflowQueue.length && browserWorkflowQueue[0].label===target.label){browserWorkflowQueue.shift();saveBrowserWorkflowQueue();renderBrowserWorkflow();}
  browserVisionState.selectedIndex=-1;browserVisionState.visionToken=null;
 }catch(error){
  await logBrowserWorkflowEvent({id:browserWorkflowQueue[0]?.id||"manual-"+Date.now(),label:target.label},"blocked","Click rejected: browser screenshot changed, browser window changed, or approval expired.");
  $("#browserOperatorFeedback").textContent="Target click blocked: the browser screen may have changed or approval expired. Analyze again.";
  loadBrowserWorkflowHistory();
  $("#browserSelectedTargetInfo").textContent="Visual approval consumed or expired. Run a fresh screenshot analysis.";
  browserVisionState.selectedIndex=-1;browserVisionState.visionToken=null;
 }
 finally{button.textContent="Click selected target";button.disabled=true}
});
$("#browserClickButton")?.addEventListener("click",async()=>{
 const x=Number($("#browserClickX").value),y=Number($("#browserClickY").value);
 try{const r=await executeApprovedCoreTool("browser","click",{x,y,button:"left",clicks:1},"blaze");if(!r.ok)throw new Error(r.error||"Click denied.");$("#browserOperatorFeedback").textContent="Clicked visible browser at ("+x+", "+y+")."}
 catch(error){$("#browserOperatorFeedback").textContent="Click blocked. Make sure a browser is the active window."}
});
$("#browserTypeButton")?.addEventListener("click",async()=>{
 const text=$("#browserTypeText").value;if(!text){$("#browserOperatorFeedback").textContent="Enter non-sensitive text first.";return}
 try{const r=await executeApprovedCoreTool("browser","type_text",{text},"blaze");if(!r.ok)throw new Error(r.error||"Typing denied.");$("#browserOperatorFeedback").textContent="Typed text into the focused browser field."}
 catch(error){$("#browserOperatorFeedback").textContent="Typing blocked. Focus a recognized browser first."}
});
$("#browserEnterButton")?.addEventListener("click",async()=>{
 try{const r=await executeApprovedCoreTool("browser","press_key",{key:"enter"},"blaze");if(!r.ok)throw new Error(r.error||"Key press denied.");$("#browserOperatorFeedback").textContent="Pressed Enter in the active browser."}
 catch(error){$("#browserOperatorFeedback").textContent="Enter key blocked. Focus a recognized browser first."}
});

// Full Operator Mode: explicit local enable, direct desktop controls, emergency stop integration.
async function desktopApi(path,body){
 return apiRequest("/desktop/"+path,{method:"POST",body:body===undefined?undefined:JSON.stringify(body)});
}
function setDesktopOperatorUi(data){
 const state=$("#desktopOperatorState"),feedback=$("#desktopOperatorFeedback"),enable=$("#enableDesktopOperator"),disable=$("#disableDesktopOperator");
 if(!state)return;
 state.textContent=data.enabled?"FULL OPERATOR • ACTIVE":"DISABLED";
 state.classList.toggle("connected",!!data.enabled);
 enable.disabled=!!data.enabled;disable.disabled=!data.enabled;
 feedback.textContent=data.enabled?"Operator active on this Windows PC. Keep the emergency stop accessible.":"Operator disabled. Enable it when you are ready.";
 if(data.last_action)$("#desktopLastAction").textContent=data.last_action;
}
async function loadDesktopStatus(){
 try{setDesktopOperatorUi(await apiRequest("/desktop/status"))}
 catch{$("#desktopOperatorState").textContent="LOCAL BACKEND OFFLINE";$("#desktopOperatorFeedback").textContent="Run python main.py on your Windows PC first."}
}
async function runDesktopAction(path,body){
 const feedback=$("#desktopOperatorFeedback");
 try{
  const protectedActions={click:"click",type:"type_text",press:"press_key",hotkey:"hotkey",scroll:"scroll"};
  let result;
  if(protectedActions[path]){
   const response=await executeApprovedCoreTool("desktop",protectedActions[path],body,"blaze");
   if(!response.ok)throw new Error(response.error||"Action denied.");
   result=response.output||{};
  }else{
   result=await desktopApi(path,body);
  }
  if(result.last_action)$("#desktopLastAction").textContent=result.last_action;
  feedback.textContent=result.last_action||"Action completed.";
  return result;
 }catch(error){
  feedback.textContent="Action blocked or failed. Check operator state, approval and local backend.";
  return null;
 }
}
$("#enableDesktopOperator")?.addEventListener("click",async()=>{
 try{const result=await desktopApi("enable");setDesktopOperatorUi(result)}
 catch{$("#desktopOperatorFeedback").textContent="Could not enable operator. Confirm PyAutoGUI is installed and this is the local Windows app."}
});
$("#disableDesktopOperator")?.addEventListener("click",async()=>{
 try{setDesktopOperatorUi(await desktopApi("disable"))}
 catch{$("#desktopOperatorFeedback").textContent="Could not reach local operator. Use the terminal emergency stop."}
});
$("#captureDesktopScreen")?.addEventListener("click",async()=>{
 const result=await runDesktopAction("screenshot");
 if(!result)return;
 const img=$("#desktopScreenPreview"),placeholder=$("#desktopScreenPlaceholder");
 img.src="data:image/png;base64,"+result.image_base64;
 img.hidden=false;placeholder.hidden=true;
 $("#desktopOperatorFeedback").textContent="Screen captured ("+result.width+" × "+result.height+").";
});
$("#desktopMoveMouse")?.addEventListener("click",()=>runDesktopAction("move",{x:Number($("#desktopMouseX").value),y:Number($("#desktopMouseY").value)}));
$("#desktopClickMouse")?.addEventListener("click",()=>runDesktopAction("click",{x:Number($("#desktopMouseX").value),y:Number($("#desktopMouseY").value),button:"left",clicks:1}));
$("#desktopDoubleClickMouse")?.addEventListener("click",()=>runDesktopAction("click",{x:Number($("#desktopMouseX").value),y:Number($("#desktopMouseY").value),button:"left",clicks:2}));
$("#desktopRightClickMouse")?.addEventListener("click",()=>runDesktopAction("click",{x:Number($("#desktopMouseX").value),y:Number($("#desktopMouseY").value),button:"right",clicks:1}));
$("#desktopScrollUp")?.addEventListener("click",()=>runDesktopAction("scroll",{amount:3}));
$("#desktopScrollDown")?.addEventListener("click",()=>runDesktopAction("scroll",{amount:-3}));
$("#desktopTypeButton")?.addEventListener("click",async()=>{
 const text=$("#desktopTypeText").value;
 if(!text.trim())return;
 const result=await runDesktopAction("type",{text});
 if(result)$("#desktopTypeText").value="";
});
$("#desktopEnterKey")?.addEventListener("click",()=>runDesktopAction("press",{key:"enter"}));
$("#desktopTabKey")?.addEventListener("click",()=>runDesktopAction("press",{key:"tab"}));
$$("[data-desktop-hotkey]").forEach(button=>button.addEventListener("click",()=>runDesktopAction("hotkey",{keys:button.dataset.desktopHotkey.split(",")})));


// Active-window title is read only after the owner explicitly requests it.
$("#readForegroundWindow")?.addEventListener("click",async()=>{
 const output=$("#foregroundWindowInfo"),button=$("#readForegroundWindow");
 button.disabled=true;output.textContent="Reading active app title…";
 try{
  const result=await apiRequest("/desktop/foreground-window");
  output.textContent=result.available?(result.title||"Active app has no visible title."):"No foreground window detected.";
 }catch(error){
  output.textContent="Could not read the active app. Make sure the local operator is enabled.";
 }finally{button.disabled=false}
});

async function refreshDesktopWindows(){
 const select=$("#desktopWindowSelect"),feedback=$("#desktopWindowFeedback"),button=$("#refreshDesktopWindows");
 if(button)button.disabled=true;
 try{
  const result=await apiRequest("/desktop/windows");
  select.innerHTML='<option value="">Select an open app…</option>'+result.windows.map(win=>'<option value="'+escapeHtml(win.id)+'">'+escapeHtml(win.title)+'</option>').join("");
  feedback.textContent=result.windows.length+" visible window(s) found. Titles only; no window contents are read.";
 }catch(error){feedback.textContent="Could not list open apps. Enable the desktop operator first."}
 finally{if(button)button.disabled=false}
}
$("#refreshDesktopWindows")?.addEventListener("click",refreshDesktopWindows);
$("#focusDesktopWindow")?.addEventListener("click",async()=>{
 const select=$("#desktopWindowSelect"),feedback=$("#desktopWindowFeedback"),windowId=select?.value;
 if(!windowId){feedback.textContent="Select an open app first.";return}
 const button=$("#focusDesktopWindow");button.disabled=true;
 try{
  const result=await apiRequest("/desktop/focus",{method:"POST",body:JSON.stringify({window_id:windowId})});
  feedback.textContent=result.last_action||"Switched application.";
  $("#desktopLastAction").textContent=result.last_action||"Application switched.";
 }catch(error){feedback.textContent="Could not switch to that app. Refresh the list and try again."}
 finally{button.disabled=false}
});

$("#openDesktopWebsite")?.addEventListener("click",async()=>{
 const input=$("#desktopWebsiteUrl"),feedback=$("#desktopWebsiteFeedback"),button=$("#openDesktopWebsite");
 const url=input?.value.trim();if(!url){feedback.textContent="Enter a public HTTPS website address.";return}
 button.disabled=true;feedback.textContent="Opening the website in your default browser…";
 try{
  const result=await executeApprovedCoreTool("desktop","navigate_public_https",{url},"blaze");
  if(!result.ok)throw new Error(result.error||"Navigation denied.");
  const output=result.output||{};
  feedback.textContent=(output.last_action||"Website opened.")+" • Visible browser session; no app API used.";
  $("#desktopLastAction").textContent=output.last_action||"Website opened.";
 }catch(error){feedback.textContent="Website was blocked or could not be opened. Use a public HTTPS address and enable the operator."}
 finally{button.disabled=false}
});



// Universal coding editor discovery. The server only launches IDs returned by its local scanner.
function renderDevelopmentTools(data){
 const root=$("#developmentToolsList");
 if(!root)return;
 const tools=data.tools||[];
 if(!tools.length){
  root.innerHTML='<div class="empty-state"><strong>No supported coding tools found</strong><small>Portable/custom installs may not appear in this first scan.</small></div>';
  return;
 }
 root.innerHTML=tools.map(tool=>'<div class="development-tool-row"><span><strong>'+escapeHtml(tool.name)+'</strong><small>'+escapeHtml(tool.source+(tool.launch_kind==="cli"?" • TERMINAL":" • APP"))+'</small></span><button class="small-btn" type="button" data-launch-development-tool="'+escapeHtml(tool.id)+'">Open</button></div>').join("");
}
async function scanDevelopmentTools(){
 const button=$("#scanDevelopmentTools"),feedback=$("#developmentToolsFeedback");
 if(button)button.disabled=true;
 feedback.textContent="Scanning supported coding editors…";
 try{
  const data=await apiRequest("/development-tools");
  renderDevelopmentTools(data);
  feedback.textContent=data.count+" coding editor(s) found. Inventory is read-only; no app was opened.";
 }catch(error){
  feedback.textContent="Could not scan coding editors. Start AI Army on your Windows PC first.";
 }finally{if(button)button.disabled=false}
}
$("#scanDevelopmentTools")?.addEventListener("click",scanDevelopmentTools);
$("#developmentToolsList")?.addEventListener("click",async event=>{
 const button=event.target.closest("[data-launch-development-tool]");
 if(!button)return;
 if(!window.confirm("Open "+button.closest(".development-tool-row").querySelector("strong").textContent+" on this PC?"))return;
 button.disabled=true;
 try{
  const response=await executeApprovedCoreTool("applications","launch_editor",{tool_id:button.dataset.launchDevelopmentTool},"blaze");
  if(!response.ok)throw new Error(response.error||"Editor launch denied.");
  const result=response.output||{};
  $("#developmentToolsFeedback").textContent=result.workspace_opened?result.launched+" opened with the selected project folder.":" "+result.launched+" launch requested. Check your Windows desktop.";
  $("#desktopLastAction").textContent="Launched "+result.launched+".";
 }catch(error){
  $("#developmentToolsFeedback").textContent="Could not launch this editor. Run a fresh scan and try again.";
 }finally{button.disabled=false}
});


// Approved local workspace: selection is performed by the Windows native folder picker.
async function loadWorkspaceFiles(){
 const list=$("#workspaceFileList"),status=$("#workspaceStatus");
 try{
  const state=await apiRequest("/workspace");
  if(!state.selected){
   status.textContent="No project folder selected.";
   list.innerHTML='<div class="empty-state"><strong>No workspace loaded</strong><small>Choose a folder to inspect files.</small></div>';
   return;
  }
  status.textContent="Selected workspace: "+state.workspace.name+" • AXEL approval-based editing";
  const data=await apiRequest("/workspace/files");
  list.innerHTML=data.entries.map(entry=>entry.kind==="file"
   ?'<button class="workspace-file-row" type="button" data-workspace-file="'+escapeHtml(entry.path)+'"><span>▤</span><span>'+escapeHtml(entry.path)+'</span><small>'+Math.ceil(entry.size/1024)+' KB</small></button>'
   :'<div class="workspace-file-row"><span>▣</span><span>'+escapeHtml(entry.path)+'</span></div>'
  ).join("")||'<div class="empty-state"><strong>No visible project files</strong></div>';
  if(data.truncated)status.textContent+=" • File list limited to first 500 entries / 4 levels."; await loadWorkspaceChanges();
 }catch(error){
  status.textContent="Could not load workspace. Start AI Army locally and choose a folder.";
 }
}
$("#selectWorkspace")?.addEventListener("click",async()=>{
 const button=$("#selectWorkspace"),status=$("#workspaceStatus");
 button.disabled=true;status.textContent="Opening Windows folder picker…";
 try{
  const result=await apiRequest("/workspace/select",{method:"POST"});
  if(result.selected){$("#workspaceFilePreview").innerHTML='<div class="empty-state"><strong>Workspace selected</strong><small>Choose a text file to preview.</small></div>';await loadWorkspaceFiles();}
  else status.textContent="Folder selection cancelled. Current workspace remains unchanged.";
 }catch(error){status.textContent="Folder picker could not open. Run AI Army on your Windows PC."}
 finally{button.disabled=false}
});
$("#refreshWorkspaceFiles")?.addEventListener("click",loadWorkspaceFiles);

async function loadWorkspaceChanges(){
 const host=$("#workspaceChanges");if(!host)return;
 try{
  const changes=await apiRequest("/workspace/changes");
  host.innerHTML=changes.length?changes.map(change=>{
   let actions="";
   if(change.status==="pending") actions='<button class="small-btn" data-change-decision="approved" data-change-id="'+escapeHtml(change.id)+'">Approve exact diff</button><button class="small-btn" data-change-decision="rejected" data-change-id="'+escapeHtml(change.id)+'">Reject</button>';
   else if(change.status==="approved") actions='<button class="primary-btn" data-change-apply="'+escapeHtml(change.id)+'">Apply approved change</button>';
   else if(change.status==="applied") actions='<button class="small-btn" data-change-restore="'+escapeHtml(change.id)+'">Propose restore</button>';
   return '<article class="memory-card"><div class="panel-heading"><strong>'+escapeHtml(change.path)+'</strong><span class="live-tag">'+escapeHtml(change.status.toUpperCase())+'</span></div><pre>'+escapeHtml(change.diff)+'</pre><div class="memory-actions">'+actions+'</div></article>';
  }).join(""):'<div class="empty-state"><strong>No change proposals</strong><small>Choose a file and prepare a proposed edit.</small></div>';
 }catch(error){host.textContent="Could not load change proposals."}
}
$("#workspaceFilePreview")?.addEventListener("click",async event=>{
 const button=event.target.closest("[data-propose-edit]");if(!button)return;
 const path=button.dataset.proposeEdit,content=$("#workspaceEditor")?.value;
 if(typeof content!=="string")return;
 button.disabled=true;
 try{
  await apiRequest("/workspace/propose-edit",{method:"POST",body:JSON.stringify({path,content})});
  await loadWorkspaceChanges();
 }catch(error){alert("Could not create proposal: "+error.message)}
 finally{button.disabled=false}
});
$("#workspaceChanges")?.addEventListener("click",async event=>{
 const decision=event.target.closest("[data-change-decision]");
 const apply=event.target.closest("[data-change-apply]");
 const restore=event.target.closest("[data-change-restore]");
 try{
  if(decision) await apiRequest("/workspace/changes/"+encodeURIComponent(decision.dataset.changeId)+"/decision",{method:"POST",body:JSON.stringify({decision:decision.dataset.changeDecision})});
  else if(apply){
   if(!confirm("Apply this exact approved diff? A backup will be created first."))return;
   const applied=await executeApprovedCoreTool("filesystem","apply_approved_edit",{change_id:apply.dataset.changeApply},"axel");
   if(!applied.ok)throw new Error(applied.error||"File apply denied.");
   await loadWorkspaceFiles();
  }else if(restore) await apiRequest("/workspace/changes/"+encodeURIComponent(restore.dataset.changeRestore)+"/propose-restore",{method:"POST"});
  else return;
  await loadWorkspaceChanges();
 }catch(error){alert("Workspace change action failed: "+error.message)}
});
$("#refreshWorkspaceChanges")?.addEventListener("click",loadWorkspaceChanges);

async function loadTerminalCommands(){
 const host=$("#terminalCommands");if(!host)return;
 try{
  const commands=await apiRequest("/terminal/commands");
  host.innerHTML=commands.length?commands.map(item=>{
   const argv=JSON.parse(item.command);
   let actions="";
   if(item.status==="pending")actions='<button class="small-btn" data-terminal-decision="approved" data-terminal-id="'+escapeHtml(item.id)+'">Approve exact command</button><button class="small-btn" data-terminal-decision="rejected" data-terminal-id="'+escapeHtml(item.id)+'">Reject</button>';
   else if(item.status==="approved")actions='<button class="primary-btn" data-terminal-run="'+escapeHtml(item.id)+'">Run approved command</button>';
   return '<article class="memory-card"><div class="panel-heading"><strong>'+escapeHtml(item.command_key)+'</strong><span class="live-tag">'+escapeHtml(item.status.toUpperCase())+'</span></div><pre>'+escapeHtml(argv.join(" "))+'</pre><small>Working folder: '+escapeHtml(item.workspace)+'</small><div class="memory-actions">'+actions+'</div></article>';
  }).join(""):'<div class="empty-state"><strong>No command proposals</strong><small>Choose a command to create an approval request.</small></div>';
 }catch(error){host.textContent="Could not load terminal commands."}
}
$("#proposeTerminalCommand")?.addEventListener("click",async()=>{
 const choice=$("#terminalCommandChoice")?.value,feedback=$("#terminalCommandFeedback");
 try{
  await apiRequest("/terminal/propose",{method:"POST",body:JSON.stringify({command_id:choice})});
  feedback.textContent="Command proposal created. Review the exact command and approve it below.";
  await loadTerminalCommands();
 }catch(error){feedback.textContent="Could not propose command: "+error.message}
});
$("#terminalCommands")?.addEventListener("click",async event=>{
 const decision=event.target.closest("[data-terminal-decision]");
 const run=event.target.closest("[data-terminal-run]");
 try{
  if(decision){
   await apiRequest("/terminal/commands/"+encodeURIComponent(decision.dataset.terminalId)+"/decision",{method:"POST",body:JSON.stringify({decision:decision.dataset.terminalDecision})});
   $("#terminalCommandFeedback").textContent="Command decision saved.";
  }else if(run){
   if(!confirm("Run this exact approved command inside the selected project folder?"))return;
   run.disabled=true;
   $("#terminalCommandFeedback").textContent="Command running… Emergency Stop can cancel it.";
   const response=await executeApprovedCoreTool("terminal","run_approved_command",{command_id:run.dataset.terminalRun},"axel");
   if(!response.ok)throw new Error(response.error||"Command execution denied.");
   const result=response.output||{};
   $("#terminalCommandFeedback").textContent="Status: "+result.status+" • Exit code: "+result.exit_code+"\n"+result.output;
  }else return;
  await loadTerminalCommands();
 }catch(error){$("#terminalCommandFeedback").textContent="Terminal action failed: "+error.message;await loadTerminalCommands()}
});
$("#refreshTerminalCommands")?.addEventListener("click",loadTerminalCommands);
$("#cancelTerminalCommands")?.addEventListener("click",async()=>{
 if(!confirm("Emergency cancel all terminal commands? This locks terminal execution until AI Army is restarted."))return;
 try{await apiRequest("/terminal/cancel",{method:"POST"});$("#terminalCommandFeedback").textContent="Terminal execution locked until AI Army restart."}
 catch(error){$("#terminalCommandFeedback").textContent="Could not cancel terminal commands: "+error.message}
});


$("#workspaceFileList")?.addEventListener("click",async event=>{
 const button=event.target.closest("[data-workspace-file]");if(!button)return;
 const path=button.dataset.workspaceFile,preview=$("#workspaceFilePreview");
 preview.textContent="Reading "+path+"…";
 try{
  const result=await apiRequest("/workspace/read",{method:"POST",body:JSON.stringify({path})});
  preview.innerHTML='<div class="panel-heading"><strong>'+escapeHtml(path)+'</strong><span class="live-tag">LOCAL FILE</span></div><pre>'+escapeHtml(result.content)+'</pre><label for="workspaceEditor">PROPOSED FILE CONTENT</label><textarea id="workspaceEditor" rows="14" maxlength="200000" style="width:100%;font-family:monospace">'+escapeHtml(result.content)+'</textarea><button class="primary-btn" type="button" data-propose-edit="'+escapeHtml(path)+'">Preview proposed change</button><p class="security-footnote">The file remains unchanged until you approve and apply the exact diff.</p>';
 }catch(error){preview.textContent="This file is blocked or could not be read. Secret files and unsupported types are intentionally excluded."}
});


const SETUP_AGENT_IDS=["maximus","falcon","blaze","ares","titan","axel","hunter","nolan","orion"];
function renderSetupAgentChoices(enabled){
 const host=$("#setupAgentChoices");if(!host)return;
 host.innerHTML=SETUP_AGENT_IDS.map(id=>'<label class="setup-agent-choice"><input type="checkbox" name="setupAgent" value="'+id+'" '+(enabled.includes(id)?"checked":"")+'><span>'+id.toUpperCase()+'</span></label>').join("");
}
async function loadSetupProfile(){
 const feedback=$("#setupFeedback");if(!feedback||!apiAvailable){if(feedback)feedback.textContent="Start the local PC backend to load and save setup.";return}
 try{
  const [profile,status]=await Promise.all([apiRequest("/setup/profile"),apiRequest("/setup/status")]);
  $("#setupDisplayName").value=profile.display_name||"";
  $("#setupLanguage").value=profile.language||"roman_urdu";
  $("#setupResponseStyle").value=profile.response_style||"concise_stepwise";
  $("#setupPrimaryProvider").value=profile.primary_provider||"groq";
  $("#setupSecondaryProvider").value=profile.secondary_provider||"gemini";
  if($("#chatProvider"))$("#chatProvider").value=profile.primary_provider||"groq";
  if($("#falconPlanProvider"))$("#falconPlanProvider").value=profile.primary_provider||"groq";
  renderSetupAgentChoices(profile.enabled_agents||SETUP_AGENT_IDS);
  $("#setupFeedbackPersonalization").checked=profile.use_feedback_personalization!==false;
  $("#setupCompletionState").textContent=status.setup_completed?"SETUP SAVED":"NOT CONFIGURED";
  feedback.textContent="Profile loaded locally. Provider keys configured — Groq: "+status.provider_keys.groq_configured_slots+"/4, Gemini: "+status.provider_keys.gemini_configured_slots+"/4. Keys are stored in the OS credential store.";
 }catch(error){feedback.textContent="Setup profile could not be loaded. Check the local backend."}
}
$("#setupProfileForm")?.addEventListener("submit",async event=>{
 event.preventDefault();
 const feedback=$("#setupFeedback"),button=$("#saveSetupProfile");
 if(!apiAvailable){feedback.textContent="Start the local PC backend first.";return}
 const enabled_agents=$$('input[name="setupAgent"]:checked').map(input=>input.value);
 if(!enabled_agents.length){feedback.textContent="At least one agent must remain enabled.";return}
 if($("#setupPrimaryProvider").value===$("#setupSecondaryProvider").value){feedback.textContent="Primary and backup providers must be different.";return}
 button.disabled=true;
 try{
  const profile=await apiRequest("/setup/profile",{method:"PUT",body:JSON.stringify({
   display_name:$("#setupDisplayName").value.trim(),
   language:$("#setupLanguage").value,
   response_style:$("#setupResponseStyle").value,
   primary_provider:$("#setupPrimaryProvider").value,
   secondary_provider:$("#setupSecondaryProvider").value,
   enabled_agents,
   use_feedback_personalization:$("#setupFeedbackPersonalization").checked,
   setup_completed:true
  })});
  $("#setupCompletionState").textContent="SETUP SAVED";
  feedback.textContent="Setup saved on this PC. "+profile.enabled_agents.length+" agents enabled. API keys were not changed.";
  showToast("AI Army setup saved.");
 }catch(error){feedback.textContent="Setup was not saved. Check your selections and local backend."}
 finally{button.disabled=false}
});
$("#refreshSetupStatus")?.addEventListener("click",loadSetupProfile);
$("#setupPcScan")?.addEventListener("click",runPcScan);
$('.nav-item[data-view="settings"]').forEach(button=>button.addEventListener("click",()=>loadSetupProfile()));
$('[data-go="settings"]').forEach(button=>button.addEventListener("click",()=>loadSetupProfile()));


// Browser-native voice: microphone starts only after an explicit click.
let activeSpeechRecognition=null;
function setVoiceStatus(message){const node=$("#voiceStatus");if(node)node.textContent=message}
function voiceLanguage(){
 const selected=$("#setupLanguage")?.value||"roman_urdu";
 return selected==="urdu"?"ur-PK":selected==="english"?"en-US":"en-PK";
}
function startVoiceDictation(){
 const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition;
 if(!Recognition){setVoiceStatus("Voice recognition is not supported in this browser. Use Chrome on your PC.");return}
 if(activeSpeechRecognition){activeSpeechRecognition.stop();activeSpeechRecognition=null;setVoiceStatus("Voice input stopped.");return}
 const recognition=new Recognition();
 activeSpeechRecognition=recognition;recognition.lang=voiceLanguage();recognition.interimResults=false;recognition.maxAlternatives=1;
 recognition.onstart=()=>setVoiceStatus("Listening… speak your message.");
 recognition.onresult=event=>{
  const transcript=event.results?.[0]?.[0]?.transcript||"";
  if(transcript){$("#providerChatInput").value=transcript;setVoiceStatus("Voice captured. Sending to MAXIMUS…");$("#providerChatForm").requestSubmit();}
 };
 recognition.onerror=event=>setVoiceStatus("Voice input error: "+event.error+". Check microphone permission.");
 recognition.onend=()=>{activeSpeechRecognition=null;if($("#voiceStatus")?.textContent==="Listening… speak your message.")setVoiceStatus("Voice input stopped.")};
 recognition.start();
}
function speakMaximusReply(text){
 if(!("speechSynthesis" in window)){setVoiceStatus("Text-to-speech is not supported in this browser.");return}
 window.speechSynthesis.cancel();
 const utterance=new SpeechSynthesisUtterance(String(text).slice(0,5000));
 utterance.lang=voiceLanguage();utterance.rate=1;window.speechSynthesis.speak(utterance);
}
$("#voiceInputButton")?.addEventListener("click",startVoiceDictation);

function localDateLabel(value){const date=new Date(value);return Number.isNaN(date.getTime())?"Invalid date":date.toLocaleString()}
function renderReminders(items){
 const root=$("#reminderList");if(!root)return;
 $("#reminderCount").textContent=items.length+" ACTIVE";
 root.innerHTML=items.length?items.map(item=>'<article class="reminder-row"><div><strong>'+escapeHtml(item.title)+'</strong><small>'+localDateLabel(item.due_at)+' • '+(item.recurrence==="none"?"Once":item.recurrence)+'</small></div><button class="task-delete" data-reminder-delete="'+escapeHtml(item.id)+'" aria-label="Delete reminder">×</button></article>').join(""):'<div class="empty-state"><strong>No active reminders</strong><small>Add a reminder above.</small></div>';
}
async function loadReminders(){
 if(!apiAvailable)return;
 try{const items=await apiRequest("/reminders");renderReminders(items)}
 catch(error){$("#reminderFeedback").textContent="Could not load reminders. Check the local backend."}
}
$("#reminderForm")?.addEventListener("submit",async event=>{
 event.preventDefault();
 const feedback=$("#reminderFeedback");if(!apiAvailable){feedback.textContent="Start the local AI Army backend first.";return}
 const localValue=$("#reminderDueAt").value;
 if(!localValue){feedback.textContent="Choose a date and time.";return}
 const due=new Date(localValue);
 if(Number.isNaN(due.getTime())){feedback.textContent="Invalid reminder date.";return}
 try{
  await apiRequest("/reminders",{method:"POST",body:JSON.stringify({title:$("#reminderTitle").value.trim(),due_at:due.toISOString(),recurrence:$("#reminderRecurrence").value})});
  $("#reminderForm").reset();feedback.textContent="Reminder saved locally.";await loadReminders();showToast("Reminder saved.");
 }catch(error){feedback.textContent="Reminder not saved. Check title, date and time."}
});
$("#refreshReminders")?.addEventListener("click",loadReminders);
$("#notificationBell")?.addEventListener("click",()=>{navigate("notifications");loadNotifications()});
$("#enableBrowserNotifications")?.addEventListener("click",async()=>{
 if(!("Notification" in window)){showToast("Browser notifications are not supported.");return}
 const permission=await Notification.requestPermission();
 $("#reminderFeedback").textContent=permission==="granted"?"Browser notifications enabled.":"Browser notifications were not enabled.";
});
async function checkDueReminders(){
 if(!apiAvailable)return;
 try{
  const due=await apiRequest("/reminders/due");
  for(const item of due){
   showToast("REMINDER: "+item.title);
   if("Notification" in window&&Notification.permission==="granted")new Notification("AI Army Reminder",{body:item.title,tag:item.id});
   await apiRequest("/reminders/"+encodeURIComponent(item.id)+"/notified",{method:"POST"});
  }
  if(due.length)await loadReminders();
 }catch{}
}
$("#reminderList")?.addEventListener("click",async event=>{
 const button=event.target.closest("[data-reminder-delete]");if(!button)return;
 try{await apiRequest("/reminders/"+encodeURIComponent(button.dataset.reminderDelete),{method:"DELETE"});await loadReminders();showToast("Reminder deleted.");}
 catch{showToast("Could not delete reminder.")}
});
$$('.nav-item[data-view="tasks"]').forEach(button=>button.addEventListener("click",loadReminders));
$$('[data-go="tasks"]').forEach(button=>button.addEventListener("click",loadReminders));
setInterval(checkDueReminders,30000);


function activityLabel(eventType){
 return String(eventType||"system event").replaceAll("_"," ").replace(/\\b\\w/g,letter=>letter.toUpperCase());
}
function renderCommandCenter(data){
 const counts=data.tasks||{},runs=data.runs||{},approvals=data.approvals||{},reminders=data.reminders||{};
 $("#commandCenterConnection").textContent="LIVE • LOCAL";
 $("#commandCenterConnection").classList.add("connected");
 $("#liveQueuedTasks").textContent=counts.queued??0;
 $("#liveActiveRuns").textContent=(runs.queued||0)+(runs.running||0);
 $("#livePendingApprovals").textContent=approvals.pending??0;
 $("#liveActiveReminders").textContent=reminders.active??0;
 const roster=$("#liveAgentRoster");
 roster.innerHTML=(data.agents||[]).map(agent=>'<article class="live-agent-card '+(agent.enabled?"enabled":"disabled")+' state-'+escapeHtml(agent.status||"idle")+'"><div class="live-agent-card-top"><strong>'+escapeHtml(agent.name)+'</strong><span class="live-agent-state">'+escapeHtml((agent.status||"idle").toUpperCase())+'</span></div><small>'+Number(agent.running_steps||0)+' running • '+Number(agent.queued_work||0)+' queued</small></article>').join("");
 const feed=$("#liveActivityFeed"),activity=data.activity||[];
 feed.innerHTML=activity.length?activity.map(item=>'<div class="live-activity-item"><span class="activity-dot '+(item.outcome==="success"?"green-dot":item.outcome==="denied"?"amber-dot":"red-dot")+'"></span><div><strong>'+escapeHtml(activityLabel(item.event_type))+'</strong><small>'+escapeHtml(item.actor)+' • '+escapeHtml(item.outcome)+'</small></div><time>'+escapeHtml(localDateLabel(item.created_at))+'</time></div>').join(""):'<span class="muted">No recorded events yet.</span>';
 const safety=$("#liveSafetyState");
 safety.textContent=data.safety?.emergency_stop?"EMERGENCY STOP ACTIVE • AUTOMATION OFF":"Safety: guarded • approvals required";
 safety.classList.toggle("safety-alert",!!data.safety?.emergency_stop);
 $("#commandCenterUpdated").textContent="Updated "+new Date(data.generated_at).toLocaleTimeString();
}
async function loadCommandCenter(){
 const connection=$("#commandCenterConnection");
 if(!apiAvailable){connection.textContent="BACKEND OFFLINE";connection.classList.remove("connected");return}
 try{const snapshot=await apiRequest("/command-center");renderCommandCenter(snapshot)}
 catch(error){connection.textContent="SYNC ERROR";connection.classList.remove("connected");$("#commandCenterUpdated").textContent="Could not load live status."}
}
$("#refreshCommandCenter")?.addEventListener("click",loadCommandCenter);

$("#maximusGoalForm")?.addEventListener("submit",async event=>{
 event.preventDefault();
 const request=$("#maximusGoalRequest").value.trim();
 const feedback=$("#maximusGoalFeedback"),button=$("#maximusGoalSubmit");
 if(!request)return;
 if(!apiAvailable){feedback.textContent="Start the local AI Army backend on your PC first.";return}
 button.disabled=true;feedback.textContent="MAXIMUS is preparing your goal plan…";
 try{
  const plan=await apiRequest("/maximus/plan",{method:"POST",body:JSON.stringify({request,project_id:null})});
  feedback.textContent="Draft created with "+plan.plan.length+" steps. Review and approve it in Task Manager.";
  $("#maximusGoalRequest").value="";
  await loadAgentPlans();
  navigate("tasks");
 }catch(error){feedback.textContent="Plan could not be created. Check MAXIMUS is enabled and your saved primary provider has an API key."}
 finally{button.disabled=false}
});

function renderMaximusRecovery(data){
 const counts=data.counts||{},summary=$("#maximusRecoverySummary"),target=$("#maximusRecoveryList");
 summary.innerHTML='<div class="maximus-recovery-metric"><small>ELIGIBLE</small><strong>'+Number(counts.eligible||0)+'</strong></div><div class="maximus-recovery-metric"><small>BLOCKED</small><strong>'+Number(counts.blocked||0)+'</strong></div>';
 const reports=data.reports||[];
 if(!reports.length){target.innerHTML='<div class="empty-state"><strong>No interrupted runs need recovery</strong><small>There are no restart-interrupted FALCON runs in the recent history.</small></div>'}
 else target.innerHTML=reports.map(report=>{
  const reasons=report.reasons||[];
  return '<article class="maximus-recovery-card '+(report.eligible?"eligible":"blocked")+'"><div class="maximus-recovery-head"><strong>RUN '+escapeHtml(String(report.run_id).slice(0,8).toUpperCase())+'</strong><span>'+(report.eligible?"ELIGIBLE":"BLOCKED")+'</span></div>'+(reasons.length?'<ul>'+reasons.map(reason=>'<li>'+escapeHtml(reason)+'</li>').join("")+'</ul>':'<p>Persisted recovery checks passed. Runtime gates will be checked again when you choose Resume.</p>')+'<p class="recovery-next">'+escapeHtml(report.next_step||"Review in Task Manager.")+'</p><button class="small-btn" type="button" data-recovery-open="tasks">Open Task Manager</button></article>';
 }).join("");
 $("#maximusRecoveryNotice").textContent=data.notice||"Read-only eligibility snapshot. Resume remains an explicit user action.";
}
async function loadMaximusRecovery(){
 const button=$("#refreshMaximusRecovery"),summary=$("#maximusRecoverySummary"),target=$("#maximusRecoveryList");
 if(!apiAvailable){summary.textContent="Local backend offline. Start AI Army on your PC.";return}
 if(button)button.disabled=true;summary.textContent="Checking interrupted-run recovery rules…";target.innerHTML="";
 try{renderMaximusRecovery(await apiRequest("/maximus/recovery-advisor"))}
 catch(error){summary.textContent="Recovery eligibility is unavailable. Check MAXIMUS setup and local backend."}
 finally{if(button)button.disabled=false}
}
$("#refreshMaximusRecovery")?.addEventListener("click",loadMaximusRecovery);
$("#maximusRecoveryList")?.addEventListener("click",event=>{
 if(!event.target.closest("[data-recovery-open]"))return;
 navigate("tasks");loadAgentRuns();
});

function renderMaximusBlockers(data){
 const counts=data.counts||{},summary=$("#maximusBlockerSummary"),target=$("#maximusBlockerList");
 const labels=[["DEPENDENCIES",counts.blocked_dependency],["FAILED STEPS",counts.failed_step],["STALE WORKERS",counts.stale_worker],["QUEUED",counts.queued_waiting],["EMERGENCY STOP",counts.emergency_stop]];
 summary.innerHTML=labels.map(([label,value])=>'<div class="maximus-blocker-metric"><small>'+label+'</small><strong>'+Number(value||0)+'</strong></div>').join("");
 const reports=data.reports||[];
 if(!reports.length){target.innerHTML='<div class="empty-state"><strong>No active blockers detected</strong><small>No queued, running or failed FALCON run currently needs diagnosis.</small></div>'}
 else target.innerHTML=reports.map(report=>{
  const cards=(report.blockers||[]).map(blocker=>{
   const severity=blocker.severity==="high"?"high":blocker.severity==="medium"?"medium":"low";
   const agent=blocker.agent_id?escapeHtml(blocker.agent_id.toUpperCase())+" • ":"";
   const step=blocker.step?'<small>'+agent+escapeHtml(blocker.step)+'</small>':"";
   const detail=blocker.dependency_state?"Dependency state: "+blocker.dependency_state:blocker.category?String(blocker.category).replaceAll("_"," "):"";
   return '<div class="maximus-blocker-item severity-'+severity+'"><div><strong>'+escapeHtml(String(blocker.type||"blocker").replaceAll("_"," ").toUpperCase())+'</strong><span>'+severity.toUpperCase()+'</span></div>'+step+'<p>'+escapeHtml(blocker.reason||"Review saved run state.")+'</p>'+(detail?'<small>'+escapeHtml(detail)+'</small>':"")+'<p class="blocker-next"><b>Next safe step:</b> '+escapeHtml(blocker.next_action||"Review in Task Manager.")+'</p></div>';
  }).join("");
  return '<article class="maximus-blocker-run"><div class="maximus-blocker-run-head"><strong>RUN '+escapeHtml(String(report.run_id).slice(0,8).toUpperCase())+'</strong><span>'+escapeHtml(String(report.run_status||"unknown").toUpperCase())+'</span></div>'+cards+'</article>';
 }).join("");
 $("#maximusBlockerNotice").textContent=(data.emergency_stop?"EMERGENCY STOP ACTIVE. ":"")+"Likely causes are heuristic, not proof. No dependency, run, approval or safety setting was changed.";
}
async function loadMaximusBlockers(){
 const button=$("#refreshMaximusBlockers"),summary=$("#maximusBlockerSummary"),target=$("#maximusBlockerList");
 if(!apiAvailable){summary.textContent="Local backend offline. Start AI Army on your PC.";return}
 if(button)button.disabled=true;summary.textContent="Checking saved dependencies, step errors and worker timestamps…";target.innerHTML="";
 try{renderMaximusBlockers(await apiRequest("/maximus/blocker-intelligence"))}
 catch(error){summary.textContent="Could not diagnose blockers. Check MAXIMUS setup and local backend."}
 finally{if(button)button.disabled=false}
}
$("#refreshMaximusBlockers")?.addEventListener("click",loadMaximusBlockers);

function renderMaximusWorkManager(data){
 const counts=data.counts||{},summary=$("#maximusWorkManagerSummary"),target=$("#maximusWorkManagerList");
 summary.innerHTML=[["NEEDS APPROVAL",counts.needs_approval],["RECOVERY",counts.manual_recovery],["QUEUED",counts.queued],["IN PROGRESS",counts.in_progress],["DUE REMINDERS",counts.due_reminders]].map(([label,value])=>'<div class="maximus-work-metric"><small>'+label+'</small><strong>'+Number(value||0)+'</strong></div>').join("");
 const items=data.items||[];
 if(!items.length){target.innerHTML='<div class="empty-state"><strong>All clear</strong><small>No pending reviews, queued runs, recovery items or due reminders.</small></div>'}
 else target.innerHTML=items.map(item=>{
  const priority=["critical","high","medium","low"].includes(item.priority)?item.priority:"medium";
  const state=String(item.state||"pending").replaceAll("_"," ").toUpperCase();
  return '<article class="maximus-work-card priority-'+priority+'"><div class="maximus-work-card-head"><strong>'+escapeHtml(item.title||"Next action")+'</strong><span>'+escapeHtml(priority.toUpperCase())+'</span></div><p>'+escapeHtml(item.summary||"")+'</p><small>'+escapeHtml(state)+' • '+escapeHtml(localDateLabel(item.created_at))+'</small><div class="maximus-work-card-foot"><span>'+escapeHtml(item.action_label||"Review in Task Manager")+'</span><button class="small-btn" type="button" data-work-manager-open="'+escapeHtml(item.target||"tasks")+'">Open review</button></div></article>';
 }).join("");
 const stop=data.emergency_stop===true;
 $("#maximusWorkManagerNotice").textContent=(stop?"EMERGENCY STOP IS ACTIVE. ":"")+"Read-only queue. Drafts need owner approval; queued runs need an explicit start. No action is taken by this panel.";
}
async function loadMaximusWorkManager(){
 const button=$("#refreshMaximusWorkManager"),summary=$("#maximusWorkManagerSummary"),target=$("#maximusWorkManagerList");
 if(!apiAvailable){summary.textContent="Local backend offline. Start AI Army on your PC.";return}
 if(button)button.disabled=true;
 summary.textContent="Reviewing saved plans, runs and reminders…";
 try{renderMaximusWorkManager(await apiRequest("/maximus/work-manager"))}
 catch(error){summary.textContent="Could not build the work queue. Check MAXIMUS setup and local backend.";target.innerHTML=""}
 finally{if(button)button.disabled=false}
}
$("#refreshMaximusWorkManager")?.addEventListener("click",loadMaximusWorkManager);
$("#maximusWorkManagerList")?.addEventListener("click",event=>{
 const button=event.target.closest("[data-work-manager-open]");if(!button)return;
 const target=button.dataset.workManagerOpen;
 navigate(target==="security"?"security":"tasks");
 if(target==="security")loadApprovals();else{loadAgentPlans();loadReminders()}
});

function renderMaximusDecisions(data){
 const target=$("#maximusDecisionList");
 const items=data.recommendations||[];
 if(!items.length){target.innerHTML='<span class="muted">No recommendations available.</span>';return}
 const rank=["critical","high","medium","low"];
 target.innerHTML=items.map(item=>{
  const priority=rank.includes(item.priority)?item.priority:"low";
  const title=escapeHtml(item.title||"Suggested action");
  const reason=escapeHtml(item.reason||"");
  const kind=escapeHtml(String(item.kind||"action").replaceAll("_"," ").toUpperCase());
  const action=item.target==="/security"?"security":"tasks";
  return '<article class="maximus-decision-item priority-'+priority+'"><div class="maximus-decision-copy"><div><span class="decision-priority">'+priority.toUpperCase()+'</span><small>'+kind+'</small></div><strong>'+title+'</strong><p>'+reason+'</p></div><button class="small-btn" type="button" data-decision-view="'+action+'">Review</button></article>';
 }).join("");
 $("#maximusDecisionNotice").textContent=data.notice||"Suggestions only; no action was executed.";
}
async function loadMaximusDecisions(){
 const button=$("#refreshMaximusDecisions"),target=$("#maximusDecisionList");
 if(!apiAvailable){target.textContent="Local backend offline. Start AI Army on your PC.";return}
 if(button)button.disabled=true;
 target.textContent="Analyzing current local priorities…";
 try{
  const data=await apiRequest("/maximus/decision-briefing");
  renderMaximusDecisions(data);
 }catch(error){target.textContent="Could not build the decision brief. Check MAXIMUS setup and local backend."}
 finally{if(button)button.disabled=false}
}
$("#refreshMaximusDecisions")?.addEventListener("click",loadMaximusDecisions);
$("#maximusDecisionList")?.addEventListener("click",event=>{
 const button=event.target.closest("[data-decision-view]");if(!button)return;
 navigate(button.dataset.decisionView==="security"?"security":"tasks");
 if(button.dataset.decisionView==="security")loadApprovals();
 else{loadReminders();loadAgentPlans()}
});

function renderMaximusProgress(data){
 const summary=$("#maximusProgressSummary"),target=$("#maximusProgressList");
 const counts=data.counts||{};
 summary.innerHTML=["queued","running","failed","completed"].map(key=>'<div class="maximus-progress-metric"><small>'+key.toUpperCase()+'</small><strong>'+Number(counts[key]||0)+'</strong></div>').join("");
 const runs=data.runs||[];
 if(!runs.length){target.innerHTML='<div class="empty-state"><strong>No FALCON runs yet</strong><small>Create and queue an approved plan to see progress here.</small></div>'}
 else target.innerHTML=runs.map(run=>{
  const status=["queued","running","failed","completed"].includes(run.status)?run.status:"unknown";
  const pct=Math.max(0,Math.min(100,Number(run.progress_percent||0)));
  const active=run.active_step?escapeHtml(run.active_step.agent_id.toUpperCase()+" • "+run.active_step.title):"No active specialist";
  const next=run.next_step?escapeHtml(run.next_step.agent_id.toUpperCase()+" • "+run.next_step.title):"No pending step";
  const age=run.stale_minutes===null?"Age unavailable":Number(run.stale_minutes)+" min since update";
  const recovery=run.recovery_state==="interrupted"?" • INTERRUPTED / REVIEW":"";
  return '<article class="maximus-progress-card status-'+status+'"><div class="maximus-progress-card-head"><strong>RUN '+escapeHtml(String(run.run_id).slice(0,8).toUpperCase())+'</strong><span>'+status.toUpperCase()+escapeHtml(recovery)+'</span></div><div class="maximus-progress-track"><i style="width:'+pct+'%"></i></div><div class="maximus-progress-meta"><span>'+Number(run.completed_steps||0)+' / '+Number(run.total_steps||0)+' steps • '+pct+'%</span><small>'+escapeHtml(age)+'</small></div><p><b>Active:</b> '+active+'</p><p><b>Next:</b> '+next+'</p>'+(run.needs_attention?'<div class="maximus-progress-warning">Needs review / check worker state</div>':'')+'<button class="small-btn" type="button" data-progress-open="tasks">Open Task Manager</button></article>';
 }).join("");
 const attention=data.attention||[];
 if(attention.length)target.insertAdjacentHTML("afterbegin",'<div class="maximus-progress-attention"><strong>Attention needed</strong>'+attention.map(item=>'<p>'+escapeHtml(item.title)+': '+escapeHtml(item.reason)+'</p>').join("")+'</div>');
 $("#maximusProgressNotice").textContent=data.notice||"Read-only progress snapshot.";
}
async function loadMaximusProgress(){
 const button=$("#refreshMaximusProgress"),summary=$("#maximusProgressSummary"),target=$("#maximusProgressList");
 if(!apiAvailable){summary.textContent="Local backend offline. Start AI Army on your PC.";return}
 button.disabled=true;summary.textContent="Reading FALCON run state…";target.innerHTML="";
 try{renderMaximusProgress(await apiRequest("/maximus/progress-intelligence"))}
 catch(error){summary.textContent="Could not read run progress. Check MAXIMUS setup and local backend."}
 finally{button.disabled=false}
}
$("#refreshMaximusProgress")?.addEventListener("click",loadMaximusProgress);
$("#maximusProgressList")?.addEventListener("click",event=>{
 if(!event.target.closest("[data-progress-open]"))return;
 navigate("tasks");loadAgentRuns();
});

let commandCenterPoll=null;
function startCommandCenterPolling(){
 if(commandCenterPoll)clearInterval(commandCenterPoll);
 commandCenterPoll=setInterval(()=>{if(document.visibilityState==="visible"){loadCommandCenter();loadNotifications()}},10000);
}
document.addEventListener("visibilitychange",()=>{if(document.visibilityState==="visible"){loadCommandCenter();loadNotifications()}});
startCommandCenterPolling();


function renderNotifications(data){
 const items=data.items||[];
 const total=Number(data.total||0),unread=Number(data.unread_count||0),high=Number(data.high_priority_unread||0);
 const badge=$("#notificationBadge"),side=$("#sidebarNotificationCount");
 badge.textContent=unread>99?"99+":String(unread);badge.hidden=unread===0;
 badge.classList.toggle("priority-alert",high>0);
 side.textContent=unread>99?"99+":String(unread);
 $("#notificationTotal").textContent=String(total);
 $("#notificationSummary").textContent="Unread: "+unread+" • High priority: "+high;
 const target=$("#notificationList");
 if(!items.length){target.innerHTML='<div class="empty-state"><span class="empty-icon">✓</span><strong>All clear</strong><small>No active notifications. Dismissed items are hidden.</small></div>';return}
 target.innerHTML=items.map(item=>{
  const severity=["danger","warning","success"].includes(item.severity)?item.severity:"warning";
  const priority=["high","medium","low"].includes(item.priority)?item.priority:"medium";
  const state=item.state==="read"?"read":"unread";
  const icon=severity==="danger"?"!":severity==="success"?"✓":"•";
  const stateAction=state==="unread"?"read":"unread";
  const stateLabel=state==="unread"?"Mark read":"Mark unread";
  return '<article class="notification-item severity-'+severity+' priority-'+priority+' state-'+state+'"><span class="notification-icon">'+icon+'</span><div class="notification-copy"><div class="notification-item-heading"><strong>'+escapeHtml(item.title)+'</strong><time>'+escapeHtml(localDateLabel(item.created_at))+'</time></div><p>'+escapeHtml(item.description||"")+'</p><small>'+escapeHtml(String(item.kind||"event").replaceAll("_"," ").toUpperCase())+' • '+escapeHtml(priority.toUpperCase())+' PRIORITY • '+state.toUpperCase()+'</small></div><div class="notification-item-actions"><button class="small-btn" type="button" data-notification-view="'+escapeHtml(item.action_view||"overview")+'">Open</button><button class="small-btn" type="button" data-notification-state="'+stateAction+'" data-notification-id="'+escapeHtml(item.id)+'">'+stateLabel+'</button><button class="small-btn dismiss-notification" type="button" data-notification-state="dismissed" data-notification-id="'+escapeHtml(item.id)+'">Dismiss</button></div></article>'
 }).join("");
}
async function loadNotifications(){
 const feedback=$("#notificationFeedback");
 if(!apiAvailable){if(feedback)feedback.textContent="Local backend offline. Start AI Army on your PC.";return}
 try{
  const data=await apiRequest("/notifications?limit=100");
  renderNotifications(data);
  if(feedback)feedback.textContent="Synced from local database • "+new Date(data.generated_at).toLocaleTimeString();
 }catch(error){if(feedback)feedback.textContent="Could not load notifications. Check the local backend."}
}
$("#refreshNotifications")?.addEventListener("click",loadNotifications);
$("#markAllNotificationsRead")?.addEventListener("click",async()=>{
 const button=$("#markAllNotificationsRead");button.disabled=true;
 try{await apiRequest("/notifications/read-all",{method:"POST"});await loadNotifications()}
 catch(error){showToast("Could not update notifications. Check the local backend.")}
 finally{button.disabled=false}
});
$("#notificationList")?.addEventListener("click",async event=>{
 const stateButton=event.target.closest("[data-notification-state]");
 if(stateButton){
  stateButton.disabled=true;
  try{await apiRequest("/notifications/"+encodeURIComponent(stateButton.dataset.notificationId)+"/state",{method:"POST",body:JSON.stringify({state:stateButton.dataset.notificationState})});await loadNotifications()}
  catch(error){showToast("Could not update this notification.")}
  return;
 }
 const button=event.target.closest("[data-notification-view]");if(!button)return;
 const view=button.dataset.notificationView;
 navigate(["security","tasks","overview"].includes(view)?view:"overview");
 if(view==="security")loadApprovals();
 if(view==="tasks"){loadReminders();loadAgentPlans()}
});
