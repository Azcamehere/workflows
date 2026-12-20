import assert from "node:assert/strict";
import test from "node:test";
import { eventTrigger, eventJson, globMatch, planDirect } from "../src/direct-dispatch.js";

const repository = "HereLiesAz/demo";
const id = "42";
const path = ".github/workflows/deploy.yml";
const central = ".github/workflows/cloudflare-worker-deploy.yml";
const contract = { path, name: "Deploy", source: "registry/42/deploy.source.yml", sha: "b".repeat(64),
  binding: "curated", central, on: {push: {branches: ["main"], paths: ["src/**", "!src/docs/**"]}},
  vars: true, inputs: ["target_repository","target_repository_id","target_sha","target_event_name","target_event_json",
    "target_vars_json","source_workflow_path","source_sha256","target_repository_name","purpose_profile_json"],
  required: ["target_repository","target_sha"], repository_name: true, profile: { build_command: "npm test" } };
const manifest = { repository: {id:42, full_name:repository, owner_id:103241502, owner_login:"HereLiesAz", default_branch:"main"},
  workflows: {[path]: {status:"active", name:"Deploy", registry_source:contract.source, source_sha256:contract.sha, binding:"curated", central_workflow:central}} };
const consumers = {[id]: {repository, default_branch:"main", dispatch:[contract]}};
const push = {ref:"refs/heads/main",size:1, commits:[{added:["src/index.js"],modified:[],removed:[]}],
  head_commit:{added:["src/index.js"],modified:[],removed:[]}};
const request = {repository, repository_id:id, repository_owner:"HereLiesAz", repository_owner_id:"103241502",
  sha:"a".repeat(40), check_sha:"a".repeat(40), ref:"refs/heads/main", ref_name:"main", ref_type:"branch",
  event_name:"push", event:push, actor:"octocat", run_id:"webhook-abc"};
function apiFor(value = manifest) {
  const calls = [];
  const api = async (endpoint, method) => {
    calls.push([endpoint, method]);
    if (endpoint.includes("manifest.json")) return {encoding:"base64",content:Buffer.from(JSON.stringify(value)).toString("base64")};
    if (endpoint.endsWith("/actions/variables?per_page=100")) return {variables:[{name:"CHANNEL",value:"test"}]};
    throw Error("Unexpected API: " + endpoint);
  };
  return {api,calls};
}
test("GitHub globs distinguish segment, recursive, ordered negation and optional characters", () => {
  assert.equal(globMatch("src/a/b.js","src/*.js"),false);
  assert.equal(globMatch("src/b.js","src/**/*.js"),true);
  assert.equal(globMatch("src/a/b.js","src/**/*.js"),true);
  assert.equal(globMatch("abc","ab?c"),true);
  assert.equal(globMatch("ac","ab?c"),true);
  assert.equal(eventTrigger(contract.on,"push",push,["src/docs/a"]),null);
  assert.equal(eventTrigger(contract.on,"push",push,["src/a.js"]),"push");
  assert.equal(eventTrigger(contract.on,"push",{ref:"refs/heads/dev"},["src/a.js"]),null);
  assert.equal(eventTrigger({push:{tags:["v*"],paths:["src/**"]}},"push",{ref:"refs/tags/v1"},[]),"push");
});
test("PR aliases and default action types are authoritative", () => {
  assert.equal(eventTrigger("pull_request","pull_request",{action:"closed"},[]),null);
  assert.equal(eventTrigger(["pull_request_target"],"pull_request",{action:"opened"},[]),"pull_request_target");
  assert.equal(eventTrigger({pull_request:{types:["closed"]}},"pull_request",{action:"closed"},[]),"pull_request");
  assert.equal(eventTrigger({pull_request:{},pull_request_target:{types:["closed"]}},"pull_request",{action:"closed"},[]),null);
});
test("verified webhook directly plans a single actual executor with only declared inputs", async () => {
  const {api,calls} = apiFor();
  const [action] = await planDirect(request,api,consumers);
  assert.equal(action.endpoint,"/repos/HereLiesAz/workflows/actions/workflows/cloudflare-worker-deploy.yml/dispatches");
  assert.deepEqual(action.body,{ref:"main",inputs:{
    target_repository:repository,target_repository_id:"42",target_sha:"a".repeat(40),target_event_name:"push",
    target_event_json:JSON.stringify(push),target_vars_json:'{"CHANNEL":"test"}',source_workflow_path:path,
    source_sha256:"b".repeat(64),target_repository_name:"demo",purpose_profile_json:'{"build_command":"npm test"}'}});
  assert.deepEqual(action.binding,{repository,repository_id:"42",workflow_path:path,central_workflow:central,
    target_sha:"a".repeat(40),target_ref:"main",target_event_name:"push",target_action:"",target_base_ref:"",cancellation_ref:"refs/heads/main"});
  assert.equal(calls.some(([,method]) => method === "POST"),false);
});
test("stale deployments fall back instead of authorizing removed bindings",async()=>{
  const stale=structuredClone(manifest);stale.workflows[path].status="local";
  assert.equal(await planDirect(request,apiFor(stale).api,consumers),null);
  const wrong=structuredClone(manifest);wrong.repository.owner_id=99;
  await assert.rejects(planDirect(request,apiFor(wrong).api,consumers),/identity/);
});
test("workflow setup changes request sync without inventing an executor",async()=>{
  const event={...push,commits:[{added:[".github/workflows/new.yml"],modified:[],removed:[]}],
    head_commit:{added:[".github/workflows/new.yml"],modified:[],removed:[]}};
  const actions=await planDirect({...request,event},apiFor().api,consumers);
  assert.deepEqual(actions,[{endpoint:"/repos/HereLiesAz/workflows/actions/workflows/sync-repository.yml/dispatches",body:{ref:"main",inputs:{repository}},binding:null}]);
});
test("fork, missing head and different repository PRs cannot enter secret-bearing executors",async()=>{
  const rules={[id]:{...consumers[id],dispatch:[{...contract,on:"pull_request_target"}]}};
  for (const repo of [undefined,{full_name:"someone/demo",fork:true},{full_name:"HereLiesAz/other",fork:false},{}]){
    const event={action:"opened",pull_request:{head:{repo}}};
    assert.deepEqual(await planDirect({...request,event_name:"pull_request",event},apiFor().api,rules),[]);
  }
});
test("large event is trimmed without cutting ref/id/sha or leading command",()=>{
  const payload={ref:"refs/heads/main",after:"a".repeat(40),issue:{id:42,body:"@jules /review "+ "x".repeat(90000)}};
  const text=eventJson(payload), result=JSON.parse(text);
  assert.ok(Buffer.byteLength(text)<=40000);
  assert.equal(result.after,"a".repeat(40));assert.equal(result.issue.id,42);
  assert.ok(result.issue.body.startsWith("@jules /review"));assert.match(result.issue.body,/truncated by dispatch/);
});

test("central executor or policy changes force fallback even when manifest remains unchanged",async()=>{
  const compiled={...contract,source_blob:"source",central_blob:"central"};
  const map={[id]:{...consumers[id],dispatch:[compiled],contract_blobs:{"policy/workflow-policy.json":"policy"}}};
  const api=async endpoint=>{
    if(endpoint.includes("manifest.json"))return {sha:"manifest",encoding:"base64",content:Buffer.from(JSON.stringify(manifest)).toString("base64")};
    if(endpoint.includes("/git/trees/"))return {tree:[
      {type:"blob",path:"registry/42/manifest.json",sha:"manifest"},
      {type:"blob",path:contract.source,sha:"source"},{type:"blob",path:central,sha:"changed"},
      {type:"blob",path:"policy/workflow-policy.json",sha:"policy"}]};
    throw Error("unexpected endpoint");
  };
  assert.equal(await planDirect(request,api,map),null);
});
