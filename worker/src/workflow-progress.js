/**
 * Runnerless workflow reporting. Webhook bodies are normalized into a bounded,
 * credential-free event schema. A per-run durable inbox resolves the immutable
 * origin before publishing into a repository's reconnectable event stream.
 */
const ID = /^[1-9][0-9]{0,19}$/;
const PATH = /^\.github\/workflows\/[^/\\\x00-\x1f]+\.ya?ml$/;
const REPO = /^HereLiesAz\/[A-Za-z0-9_.-]+$/i;
const CENTRAL = "hereliesaz/workflows";
const OWNER = "103241502";
const STATUS = new Set(["requested","queued","pending","waiting","in_progress","completed","action_required"]);
const CONCLUSION = new Set(["success","failure","cancelled","skipped","neutral","timed_out","action_required","stale","startup_failure"]);
const CONTROLLER = new Set(["gateway.yml","cancel-runs.yml","validate-controller.yml","sync-repository.yml",
  "sync-all-repositories.yml","sync-registry-changes.yml","ci-status-dashboard.yml","version-contract-sync.yml"]);
const NON_REPORTING_CONTROLLER = new Set(["web-deploy.yml","remote-run-result.yml"]);
const RETENTION_MS = 24 * 60 * 60 * 1000;
const RING_SIZE = 256;
const SUBSCRIPTION_MS = 15 * 60 * 1000;
const MAX_SUBSCRIBERS = 64;
const text = (value, max = 200) => typeof value === "string" ? value.slice(0,max) : "";
const id = value => ID.test(String(value)) ? String(value) : null;
const path = value => { const s = String(value || "").split("@",1)[0]; return PATH.test(s) ? s : null; };
const sha = value => /^[a-f0-9]{40}$/i.test(String(value)) ? String(value) : "";
const instant = value => typeof value === "string" && Number.isFinite(Date.parse(value)) ? value : null;
const status = value => STATUS.has(value) ? value : null;
const conclusion = value => CONCLUSION.has(value) ? value : null;
const same = (a, b) => String(a).toLowerCase() === String(b).toLowerCase();
const keyFor = number => String(number).padStart(16,"0");

export function lifecycleRecord(eventName, event) {
  if (!["workflow_run","workflow_job"].includes(eventName)) return null;
  const repo = event?.repository;
  if (!id(repo?.id) || !REPO.test(repo?.full_name) || String(repo?.owner?.id) !== OWNER || repo.private !== false) return null;
  const run = eventName === "workflow_run";
  const source = run ? event.workflow_run : event.workflow_job;
  const runId = id(run ? source?.id : source?.run_id);
  const jobId = run ? null : id(source?.id);
  if (!runId || (!run && !jobId) || !status(source?.status)) return null;
  const result = {
    type: run ? "run" : "job", action: text(event.action,40), execution_repository: repo.full_name,
    execution_repository_id: String(repo.id), run_id: runId, attempt: id(source.run_attempt),
    workflow_path: run ? path(source.path) : null, status: status(source.status),
    conclusion: conclusion(source.conclusion), sha: sha(source.head_sha), ref: text(source.head_branch,256),
    created_at: instant(source.created_at), updated_at: instant(run ? source.updated_at : source.completed_at || source.started_at),
    started_at: instant(run ? source.run_started_at : source.started_at),
    run_url: "https://github.com/" + repo.full_name + "/actions/runs/" + runId,
  };
  if (!run) {
    const steps = Array.isArray(source.steps) ? source.steps : [];
    Object.assign(result, { job_id: jobId, job_name: text(source.name), completed_at: instant(source.completed_at),
      log_url: result.run_url + "/job/" + jobId,
      steps_completed: steps.filter(step => step?.status === "completed").length, steps_total: steps.length,
      steps: steps.slice(0,100).map(step => ({ name:text(step?.name), number:Number.isSafeInteger(step?.number)?step.number:null,
        status:status(step?.status), conclusion:conclusion(step?.conclusion) })) });
  }
  return result;
}

export function validOrigin(record, run, binding, consumers) {
  const central = same(record.execution_repository, CENTRAL);
  const workflow = path(run?.path);
  if (!workflow || String(run?.id) !== record.run_id ||
      String(run?.repository?.id) !== record.execution_repository_id ||
      run.repository.private !== false || String(run.repository.owner?.id) !== OWNER ||
      !same(run.repository.full_name, record.execution_repository)) return null;
  if (central) {
    if (binding) {
      const registered = consumers[String(binding.repository_id)];
      if (String(binding.central_run_id) !== record.run_id || binding.central_workflow !== workflow ||
          !id(binding.repository_id) || !path(binding.workflow_path) || !registered ||
          !same(registered.repository, binding.repository)) return null;
      return { repository: registered.repository, repository_id: String(binding.repository_id),
        workflow_path: binding.workflow_path, sha: sha(binding.target_sha), ref: text(binding.target_ref,256), kind:"central" };
    }
    const filename=workflow.split("/").at(-1);
    if (NON_REPORTING_CONTROLLER.has(filename)) return {ignore:true};
    if (!CONTROLLER.has(filename)) return null;
    return { repository:record.execution_repository, repository_id:record.execution_repository_id,
      workflow_path:workflow,sha:sha(run.head_sha),ref:text(run.head_branch,256),kind:"controller" };
  }
  const registered = consumers[record.execution_repository_id];
  if (!registered || !same(registered.repository, record.execution_repository)) return null;
  return { repository:registered.repository, repository_id:record.execution_repository_id, workflow_path:workflow,
    sha: String(run.head_repository?.id) === record.execution_repository_id ? sha(run.head_sha) : "",
    ref:text(run.head_branch,256),kind:"local" };
}

class Serial {
  tail = Promise.resolve();
  serial(fn) { const result=this.tail.then(fn); this.tail=result.catch(()=>{}); return result; }
}

/** One repository stream, with a bounded durable replay cursor and hibernating sockets. */
export class ProgressStream extends Serial {
  constructor(storage, sockets, now=Date.now) { super(); this.storage=storage;this.sockets=sockets;this.now=now; }

  publish(event, digest) {
    return this.serial(async()=> {
      if (!/^[a-f0-9]{64}$/.test(digest)) throw Error("Invalid event digest");
      const previous=await this.storage.get("digest:"+digest);
      if (previous) return previous;
      const sequence=(await this.storage.get("latest")||0)+1;
      const logKey=event.kind==="central"&&event.run_id&&event.attempt
        ?"logs:"+event.run_id+":"+event.attempt:null;
      const known=logKey?await this.storage.get(logKey):null;
      if(known&&event.type==="run"&&event.status==="completed")event={...event,archive_status:known.status};
      const record={sequence,digest,event};
      const expired=sequence-RING_SIZE;
      const obsolete=expired>0?await this.storage.get("event:"+keyFor(expired)):null;
      const writes={latest:sequence,["event:"+keyFor(sequence)]:record,["digest:"+digest]:sequence};
      if(logKey&&event.type==="logs")writes[logKey]={sequence,status:event.archive_status};
      await this.storage.put(writes);
      if(obsolete){
        await this.storage.delete("event:"+keyFor(expired));await this.storage.delete("digest:"+obsolete.digest);
        if(obsolete.event.type==="logs"){
          const oldKey="logs:"+obsolete.event.run_id+":"+obsolete.event.attempt;
          if((await this.storage.get(oldKey))?.sequence===expired)await this.storage.delete(oldKey);
        }
      }
      for(const socket of this.sockets()) {
        try {
          if((socket.deserializeAttachment()?.expires||0)<=this.now())socket.close(1008,"Reauthenticate");
          else socket.send(JSON.stringify({type:"event",sequence,event}));
        } catch { /* a disconnected client reconnects from its last cursor */ }
      }
      return sequence;
    });
  }

  async replay(after=0) {
    const latest=await this.storage.get("latest")||0;
    const earliest=Math.max(1,latest-RING_SIZE+1);
    const records=await this.storage.list({prefix:"event:",start:"event:"+keyFor(earliest),limit:RING_SIZE});
    const events=[...records.values()].filter(item=>item.sequence>=earliest&&item.sequence>after)
      .map(({sequence,event})=>({sequence,event}));
    return {earliest,latest,gap:after<earliest-1||after>latest,events:after>latest?[]:events};
  }

  connect(socket, after, accept=()=>{}) {
    return this.serial(async()=> {
      if(this.sockets().length>=MAX_SUBSCRIBERS) return false;
      accept();
      const expires=this.now()+SUBSCRIPTION_MS;
      socket.serializeAttachment({expires});
      const replay=await this.replay(after);
      socket.send(JSON.stringify({type:"hello",earliest:replay.earliest,latest:replay.latest,gap:replay.gap,expires_at:new Date(expires).toISOString()}));
      for(const item of replay.events) socket.send(JSON.stringify({type:"event",...item}));
      const alarm=await this.storage.getAlarm();
      if(alarm===null||alarm>expires)await this.storage.setAlarm(expires);
      return true;
    });
  }

  expire() {
    return this.serial(async()=> {
      let next=null;
      for(const socket of this.sockets()){
        const expiry=socket.deserializeAttachment()?.expires||0;
        if(expiry<=this.now()){try{socket.close(1008,"Reauthenticate");}catch{}}
        else next=next===null?expiry:Math.min(next,expiry);
      }
      if(next!==null) await this.storage.setAlarm(next);
      else await this.storage.deleteAlarm();
    });
  }
}

/** A run's inbox survives the requested/job-before-binding race and retries independently. */
export class ProgressInbox extends Serial {
  constructor(storage,{resolve,verify=async()=>true,publish,now=Date.now}) {super();this.storage=storage;this.resolve=resolve;this.verify=verify;this.publish=publish;this.now=now;this.ingressTail=Promise.resolve();}
  ingress(fn){const result=this.ingressTail.then(fn);this.ingressTail=result.catch(()=>{});return result;}
  ingest(event,digest) {
    return this.ingress(async()=>{
      if (!/^[a-f0-9]{64}$/.test(digest)) throw Error("Invalid progress digest");
      if(await this.storage.get("seen:"+digest))return;
      const index=(await this.storage.get("sequence")||0)+1;
      const expires=this.now()+RETENTION_MS;
      const alarm=await this.storage.getAlarm();
      if(alarm===null||alarm>this.now()+1000)await this.storage.setAlarm(this.now()+1000);
      await this.storage.put({sequence:index,expires,["pending:"+keyFor(index)]:{event,digest},["seen:"+digest]:true});
      // Bound an unbound inbox. Any missed records remain visible as a gap.
      const pending=await this.storage.list({prefix:"pending:",limit:257});
      if(pending.size>256){await this.storage.delete(pending.keys().next().value);await this.storage.put("overflow",true);}
    });
  }
  alarm() {
    return this.serial(async()=>{
      let snapshotSequence;
      const pending=await this.ingress(async()=>{
        const expiry=await this.storage.get("expires");
        if(!expiry||expiry<=this.now()){await this.storage.deleteAll();await this.storage.deleteAlarm();return null;}
        const batch=await this.storage.list({prefix:"pending:",limit:20});
        snapshotSequence=await this.storage.get("sequence");
        await this.storage.setAlarm(batch.size?this.now()+15000:expiry);
        return batch;
      });
      if(!pending?.size)return;
      const first=pending.values().next().value;
      try {
        let origin=await this.storage.get("origin");
        if(!origin){
          origin=await this.resolve(first.event);
          if(!origin){
            // A central requested event can beat binding creation. Back off to a
            // sparse recovery sweep even if every lifecycle event preceded binding.
            const attempts=(await this.storage.get("resolve-attempts")||0)+1;
            await this.storage.put("resolve-attempts",attempts);
            await this.ingress(async()=>{
              const expiry=await this.storage.get("expires");
              const latest=await this.storage.get("sequence");
              const retry=latest>snapshotSequence?1000:Math.min(1800000,15000*2**Math.min(attempts-1,7));
              await this.storage.setAlarm(Math.min(expiry,this.now()+retry));
            });
            return;
          }
          await this.storage.delete("resolve-attempts");
          if(origin.ignore){await this.ingress(async()=>{await this.storage.deleteAll();await this.storage.deleteAlarm();});return;}
          await this.storage.put("origin",origin);
        }
        if(!await this.verify(origin)){
          await this.ingress(async()=>{await this.storage.deleteAll();await this.storage.deleteAlarm();});return;
        }
        for(const [key,{event,digest}] of pending){
          // Central run branch/SHA belongs to the original repository, not the controller.
          const publicEvent={...event,...origin,attempt:event.attempt||null};
          if(await this.storage.get("overflow"))publicEvent.inbox_gap=true;
          if(publicEvent.kind==="central"&&publicEvent.type==="run"&&publicEvent.status==="completed"&&publicEvent.attempt){
            publicEvent.archive_url="https://github.com/"+origin.repository+"/tree/workflow-outcomes/runs/"+publicEvent.run_id+"/"+publicEvent.attempt;
            publicEvent.archive_status="pending";
          }
          await this.publish(origin.repository_id,publicEvent,digest);
          await this.storage.delete(key);
        }
        await this.storage.delete("error-attempts");
        await this.storage.setAlarm(this.now()+1000);
      } catch(error) {
        // Honor GitHub rate-limit guidance and keep pending records durable.
        const attempts=(await this.storage.get("error-attempts")||0)+1;
        await this.storage.put("error-attempts",attempts);
        await this.storage.setAlarm(this.now()+Math.max(Math.min(1800000,15000*2**Math.min(attempts-1,7)),error.retryAfterMs||0));
        console.error("Workflow progress delivery pending",first.event.run_id);
      }
    });
  }
}
