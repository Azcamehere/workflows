import assert from "node:assert/strict";
import test from "node:test";
import { lifecycleRecord, validOrigin, ProgressInbox, ProgressStream } from "../src/workflow-progress.js";

const owner={id:103241502,login:"HereLiesAz"};
const central={id:99,full_name:"HereLiesAz/workflows",owner,private:false};
const target={id:42,full_name:"HereLiesAz/demo",owner,private:false};
const workflow=".github/workflows/android-play-release.yml";
const targetPath=".github/workflows/release.yml";
const consumers={"42":{repository:target.full_name}};
const run={id:123,run_attempt:2,path:workflow,repository:central,head_repository:central,head_sha:"a".repeat(40),head_branch:"main",status:"in_progress"};
const binding={central_run_id:"123",repository_id:"42",repository:target.full_name,central_workflow:workflow,workflow_path:targetPath,target_sha:"b".repeat(40),target_ref:"feature"};
const raw={repository:central,action:"in_progress",workflow_job:{run_id:123,run_attempt:2,id:456,name:"Build",status:"in_progress",
  head_sha:"a".repeat(40),steps:[{number:1,name:"Checkout",status:"completed",conclusion:"success"},{number:2,name:"Compile",status:"in_progress"}],runner_name:"private runner",secret:"do not relay"}};
const record=lifecycleRecord("workflow_job",raw);
class Storage{
  data=new Map();alarm=null;
  async get(k){return structuredClone(this.data.get(k));}
  async put(k,v){for(const [name,value]of typeof k==="string"?[[k,v]]:Object.entries(k))this.data.set(name,structuredClone(value));}
  async delete(k){this.data.delete(k);}
  async deleteAll(){this.data.clear();}
  async list({prefix,start="",limit}){return new Map([...this.data].filter(([k])=>k.startsWith(prefix)&&k>=start).sort(([a],[b])=>a.localeCompare(b)).slice(0,limit));}
  async setAlarm(v){this.alarm=v;}
  async getAlarm(){return this.alarm;}
  async deleteAlarm(){this.alarm=null;}
}
const digest=n=>n.toString(16).padStart(64,"0");

test("lifecycle records expose only job progress and constructed log links",()=>{
  assert.equal(record.steps_completed,1);assert.equal(record.steps_total,2);
  assert.equal(record.log_url,"https://github.com/HereLiesAz/workflows/actions/runs/123/job/456");
  assert.equal(record.job_id,"456");assert.equal(record.attempt,"2");
  assert.equal("runner_name" in record,false);assert.equal("secret" in record,false);
  assert.equal(lifecycleRecord("workflow_job",{...raw,repository:{...central,private:true}}),null);
  assert.equal(lifecycleRecord("workflow_job",{...raw,repository:{...central,owner:{id:12}}}),null);
});
test("central jobs resolve only through exact origin binding, never display name",()=>{
  assert.deepEqual(validOrigin(record,run,binding,consumers),{repository:target.full_name,repository_id:"42",workflow_path:targetPath,sha:"b".repeat(40),ref:"feature",kind:"central"});
  assert.equal(validOrigin(record,run,null,consumers),null);
  assert.equal(validOrigin(record,run,{...binding,central_workflow:".github/workflows/other.yml"},consumers),null);
  assert.equal(validOrigin(record,run,{...binding,repository_id:"77"},consumers),null);
  assert.equal(validOrigin(record,{...run,repository:{...central,id:88}},binding,consumers),null);
});
test("job-first webhook is buffered until the immutable binding appears; replay deduplicates",async()=>{
  const store=new Storage(),streamStore=new Storage(),stream=new ProgressStream(streamStore,()=>[],()=>1000);
  let bound=false;
  const q=()=>new ProgressInbox(store,{now:()=>1000,resolve:async()=>bound?validOrigin(record,run,binding,consumers):null,
    publish:async(id,event,key)=>{assert.equal(id,"42");return stream.publish(event,key);}});
  await q().ingest(record,digest(1));await q().ingest(record,digest(1));await q().alarm();
  assert.equal((await stream.replay()).events.length,0);
  bound=true;await q().alarm();
  const events=(await stream.replay()).events;assert.equal(events.length,1);
  assert.equal(events[0].event.sha,"b".repeat(40));assert.equal(events[0].event.workflow_path,targetPath);
  assert.equal(events[0].event.log_url,"https://github.com/HereLiesAz/workflows/actions/runs/123/job/456");
});
test("run completion identifies the original archive without claiming logs were copied",async()=>{
  const store=new Storage(),published=[];
  const completed=lifecycleRecord("workflow_run",{action:"completed",repository:central,workflow_run:{...run,status:"completed",conclusion:"failure"}});
  const q=new ProgressInbox(store,{now:()=>1000,resolve:async()=>validOrigin(completed,run,binding,consumers),publish:async(id,event)=>published.push(event)});
  await q.ingest(completed,digest(1));await q.alarm();
  assert.equal(published[0].archive_status,"pending");
  assert.equal(published[0].archive_url,"https://github.com/HereLiesAz/demo/tree/workflow-outcomes/runs/123/2");
});
test("private or transferred origin never publishes buffered central events",async()=>{
  const store=new Storage(),published=[];
  const q=new ProgressInbox(store,{now:()=>1000,resolve:async()=>validOrigin(record,run,binding,consumers),
    verify:async()=>false,publish:async(...args)=>published.push(args)});
  await q.ingest(record,digest(1));await q.alarm();assert.deepEqual(published,[]);
});
test("repository stream has durable ordered cursors, bounded replay and reconnect gaps",async()=>{
  const store=new Storage(),stream=new ProgressStream(store,()=>[],()=>1000);
  for(let i=1;i<=260;i++)await stream.publish({value:i},digest(i));
  assert.equal(await stream.publish({value:260},digest(260)),260);
  const fresh=new ProgressStream(store,()=>[],()=>1000);
  const snapshot=await fresh.replay(0);
  assert.equal(snapshot.earliest,5);assert.equal(snapshot.latest,260);assert.equal(snapshot.gap,true);
  assert.equal(snapshot.events.length,256);assert.deepEqual(snapshot.events[0],{sequence:5,event:{value:5}});
  assert.deepEqual((await fresh.replay(258)).events,[{sequence:259,event:{value:259}},{sequence:260,event:{value:260}}]);
});
test("connected sockets replay then receive live events and expire",async()=>{
  const store=new Storage(),messages=[];let attachment,closed=false,now=1000,connected=false;
  const socket={serializeAttachment:v=>attachment=v,deserializeAttachment:()=>attachment,send:s=>messages.push(JSON.parse(s)),close:()=>{closed=true;}};
  const stream=new ProgressStream(store,()=>connected?[socket]:[],()=>now);
  await stream.publish({value:"first"},digest(1));
  assert.equal(await stream.connect(socket,0,()=>{connected=true;}),true);
  assert.equal(closed,false);
  assert.equal(messages[0].type,"hello");assert.equal(messages[1].event.value,"first");
  await stream.publish({value:"next"},digest(2));assert.equal(messages[2].event.value,"next");
  now+=900001;await stream.expire();assert.equal(closed,true);
});


test("delayed completion cannot regress already delivered logs",async()=>{
  const stream=new ProgressStream(new Storage(),()=>[],()=>1000);
  const attempt={kind:"central",run_id:"123",attempt:"2"};
  await stream.publish({...attempt,type:"logs",archive_status:"complete"},digest(1));
  await stream.publish({...attempt,type:"run",status:"completed",archive_status:"pending"},digest(2));
  assert.equal((await stream.replay()).events[1].event.archive_status,"complete");
});

test("socket accepted during serialized connect is not closed by an earlier publish",async()=>{
  const storage=new Storage(),sockets=[];let release,entered;
  const blocked=new Promise(resolve=>release=resolve),started=new Promise(resolve=>entered=resolve);
  const get=storage.get.bind(storage);
  storage.get=async key=>{if(key==="latest"){entered();await blocked;}return get(key);};
  const stream=new ProgressStream(storage,()=>sockets,()=>1000);
  let attachment,closed=false;
  const socket={serializeAttachment:v=>attachment=v,deserializeAttachment:()=>attachment,send:()=>{},close:()=>{closed=true;}};
  const publish=stream.publish({value:1},digest(1));await started;
  const connect=stream.connect(socket,0,()=>sockets.push(socket));
  release();await publish;assert.equal(await connect,true);assert.equal(closed,false);
});

test("ingress acknowledges while origin lookup is blocked",async()=>{
  const store=new Storage();let release,entered;
  const blocked=new Promise(resolve=>release=resolve),started=new Promise(resolve=>entered=resolve);
  const q=new ProgressInbox(store,{now:()=>1000,resolve:async()=>{entered();await blocked;return validOrigin(record,run,binding,consumers);},publish:async()=>{}});
  await q.ingest(record,digest(1));const alarm=q.alarm();await started;
  await q.ingest({...record,job_id:"789"},digest(2));release();await alarm;
  assert.equal((await store.list({prefix:"pending:",limit:20})).size,1);
});

test("unbound non-reporting central deployments are discarded",()=>{
  assert.deepEqual(validOrigin(record,{...run,path:".github/workflows/web-deploy.yml"},null,consumers),{ignore:true});
});


test("rate-limited origin lookup retains durable pending records and backs off",async()=>{
  const storage=new Storage();
  const q=new ProgressInbox(storage,{now:()=>1000,resolve:async()=>{throw Object.assign(Error("GitHub (429)"),{retryAfterMs:120000});},publish:async()=>assert.fail("unverified origin")});
  await q.ingest(record,digest(1));await q.alarm();
  assert.equal(storage.alarm,121000);
  assert.equal((await storage.list({prefix:"pending:",limit:20})).size,1);
});


test("new lifecycle delivery cannot lose its wakeup during an unresolved lookup",async()=>{
  const storage=new Storage();let entered,release;
  const started=new Promise(resolve=>entered=resolve),blocked=new Promise(resolve=>release=resolve);
  const q=new ProgressInbox(storage,{now:()=>1000,resolve:async()=>{entered();await blocked;return null;},publish:async()=>assert.fail("unbound")});
  await storage.put("resolve-attempts",5);
  await q.ingest(record,digest(1));const alarm=q.alarm();await started;
  await q.ingest({...record,job_id:"789"},digest(2));release();await alarm;
  assert.equal(storage.alarm,2000);
});
