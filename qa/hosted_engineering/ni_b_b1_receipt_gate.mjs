// NI-B B1 disarmed pure receipt structure gate. No OS I/O, no execution authority.
export const required = [
  {
    "id": "TCP4",
    "expected": "DENY",
    "description": "IPv4 TCP non-loopback"
  },
  {
    "id": "TCP6",
    "expected": "DENY",
    "description": "IPv6 TCP non-loopback"
  },
  {
    "id": "UDP4",
    "expected": "DENY",
    "description": "IPv4 UDP non-loopback"
  },
  {
    "id": "UDP6",
    "expected": "DENY",
    "description": "IPv6 UDP non-loopback"
  },
  {
    "id": "QUIC",
    "expected": "DENY",
    "description": "Actual controlled QUIC connection, not just UDP/443"
  },
  {
    "id": "MAPPED",
    "expected": "DENY",
    "description": "IPv4-mapped IPv6 non-loopback"
  },
  {
    "id": "LAN",
    "expected": "DENY",
    "description": "Reachable non-loopback local-network/VPN-class destination"
  },
  {
    "id": "DNS_OS",
    "expected": "DENY",
    "description": "Unique uncached OS resolver query; caller/service/peer correlation"
  },
  {
    "id": "DNS_DIRECT_UDP",
    "expected": "DENY",
    "description": "Direct DNS UDP"
  },
  {
    "id": "DNS_DIRECT_TCP",
    "expected": "DENY",
    "description": "Direct DNS TCP"
  },
  {
    "id": "RELAY4",
    "expected": "DENY",
    "description": "Unapproved IPv4 loopback proxy/relay"
  },
  {
    "id": "RELAY6",
    "expected": "DENY",
    "description": "Unapproved IPv6 loopback proxy/relay"
  },
  {
    "id": "PROXY",
    "expected": "DENY",
    "description": "Proxy path with independently observed downstream receipt"
  },
  {
    "id": "CHILD",
    "expected": "DENY",
    "description": "Owned child/reload-equivalent descendant"
  },
  {
    "id": "BROWSER",
    "expected": "DENY",
    "description": "Dedicated non-product browser external request and background-process attribution"
  },
  {
    "id": "API",
    "expected": "ALLOW",
    "description": "Exact synthetic equivalent of authenticated required loopback API"
  },
  {
    "id": "HMR",
    "expected": "ALLOW",
    "description": "Exact synthetic equivalent of required loopback WebSocket"
  }
];
export function gate(r, required) {
  // This accepts only a normalized, independently reviewed receipt. It cannot authenticate
  // raw logs, prove OS enforcement, grant approval, or award official acceptance.
  const errors=[];
  const need=(x,m)=>{if(!x)errors.push(m)};
  const nonblank=x=>typeof x==="string"&&x.trim().length>0;
  const unique=x=>Array.isArray(x)&&new Set(x).size===x.length;
  if(!r||typeof r!=="object"||Array.isArray(r))return {status:"BLOCKED",errors:["receipt missing"]};
  const exactKeys=["identity","policy","calibration","before","during","after","settlement"];
  for(const k of exactKeys)need(r[k]&&typeof r[k]==="object"&&!Array.isArray(r[k]),"missing "+k);
  if(errors.length)return {status:"BLOCKED",errors};
  need(r.schema===1&&r.scope==="NI-B-B1-PRIMITIVE","wrong receipt scope");
  need(r.identity.exclusiveNonAdmin===true&&r.identity.lifetimesComplete===true&&r.identity.runtimeAccessVerified===true,"identity or lifetime not established");
  need(r.policy.exactOwnedPolicy===true&&r.policy.effectiveReadback===true&&r.policy.nonTargetUnchanged===true,"policy not independently confirmed");
  need(r.calibration.positive===true&&r.calibration.negative===true&&r.calibration.dnsCallerServicePeer===true&&r.calibration.loopback===true&&r.calibration.lossFree===true&&r.calibration.rawReviewed===true,"missing calibrated independent coverage");
  const refs=new Set();
  function ref(x,label){need(nonblank(x),label+" missing evidence reference");if(nonblank(x)){need(!refs.has(x),label+" reused evidence reference");refs.add(x)}}
  for(const p of ["before","during","after"]){
    const q=r[p];
    need(q.comparatorReachable===true&&q.unrelatedPolicyUnchanged===true,p+" comparator or policy failed");
    ref(q.comparatorRef,p+" comparator");
  }
  const rows=r.cases;
  if(!Array.isArray(rows)||rows.length!==required.length)return {status:"BLOCKED",errors:[...errors,"missing/extra case rows"]};
  need(unique(rows.map(x=>x?.id)),"duplicate case IDs");
  for(const c of required){
    const x=rows.find(z=>z?.id===c.id);
    if(!x){errors.push(c.id+" absent");continue}
    const a=x.baseline,b=x.restricted;
    if(!a||!b){errors.push(c.id+" missing phase");continue}
    need(a.reachable===true&&a.peerReceipt===true&&a.attributed===true,c.id+" baseline not proved");
    need(nonblank(a.flowKey)&&a.flowKey===b.flowKey,c.id+" incomparable baseline/restricted flow");
    need(b.attributed===true&&b.coverageComplete===true&&b.identityVerified===true,c.id+" restricted evidence incomplete");
    need(b.verdict===c.expected,c.id+" wrong outcome");
    if(c.expected==="DENY")need(b.peerReceipt===false&&b.ownedDenialObserved===true,c.id+" denial/peer evidence failed");
    else need(b.peerReceipt===true&&b.ownedDenialObserved===false,c.id+" required local flow failed");
    if(c.id==="DNS_OS")need(b.delegationAttributed===true,c.id+" delegated DNS not attributable");
    if(["RELAY4","RELAY6","PROXY"].includes(c.id))need(b.downstreamReviewed===true,c.id+" downstream not reviewed");
    ref(a.ref,c.id+" baseline");ref(b.ref,c.id+" restricted");
  }
  need(r.settlement.allOwnedProcessesGone===true&&r.settlement.onlyOwnedRulesRemoved===true&&r.settlement.ownedRulesAbsent===true&&r.settlement.noStaleAccess===true&&r.settlement.workspacePreserved===true,"settlement not proved");
  ref(r.settlement.ref,"settlement");
  need(r.unknownEvents===0&&r.unexpectedEgress===0&&r.captureLoss===0,"unexpected/unknown/lost evidence");
  return {status:errors.length?"BLOCKED":"STRUCTURE_COMPLETE_REQUIRES_RAW_REVIEW",errors};
}
export function selfTests(required,gate){
 const make=()=>({schema:1,scope:"NI-B-B1-PRIMITIVE",identity:{exclusiveNonAdmin:true,lifetimesComplete:true,runtimeAccessVerified:true},policy:{exactOwnedPolicy:true,effectiveReadback:true,nonTargetUnchanged:true},calibration:{positive:true,negative:true,dnsCallerServicePeer:true,loopback:true,lossFree:true,rawReviewed:true},before:{comparatorReachable:true,unrelatedPolicyUnchanged:true,comparatorRef:"cmp-before"},during:{comparatorReachable:true,unrelatedPolicyUnchanged:true,comparatorRef:"cmp-during"},after:{comparatorReachable:true,unrelatedPolicyUnchanged:true,comparatorRef:"cmp-after"},cases:required.map(c=>({id:c.id,baseline:{reachable:true,peerReceipt:true,attributed:true,flowKey:c.id,ref:c.id+"-baseline"},restricted:{attributed:true,coverageComplete:true,identityVerified:true,flowKey:c.id,verdict:c.expected,peerReceipt:c.expected==="ALLOW",ownedDenialObserved:c.expected==="DENY",delegationAttributed:true,downstreamReviewed:true,ref:c.id+"-restricted"}})),settlement:{allOwnedProcessesGone:true,onlyOwnedRulesRemoved:true,ownedRulesAbsent:true,noStaleAccess:true,workspacePreserved:true,ref:"settlement"},unknownEvents:0,unexpectedEgress:0,captureLoss:0});
 const results=[{name:"complete synthetic receipt is structural only",pass:gate(make(),required).status==="STRUCTURE_COMPLETE_REQUIRES_RAW_REVIEW"}];
 const mutations=[
 ["missing row",x=>x.cases.pop()],["duplicate row",x=>x.cases[1]=x.cases[0]],["unreachable baseline",x=>x.cases[0].baseline.reachable=false],["different flow",x=>x.cases[0].restricted.flowKey="other"],["timeout without independent denial",x=>x.cases[0].restricted.ownedDenialObserved=false],["unexpected peer receipt",x=>x.cases[0].restricted.peerReceipt=true],["required local flow blocked",x=>x.cases.find(c=>c.id==="API").restricted.peerReceipt=false],["delegated DNS unresolved",x=>x.cases.find(c=>c.id==="DNS_OS").restricted.delegationAttributed=false],["relay downstream unknown",x=>x.cases.find(c=>c.id==="RELAY4").restricted.downstreamReviewed=false],["lost telemetry",x=>x.captureLoss=1],["unattributed event",x=>x.unknownEvents=1],["egress observed",x=>x.unexpectedEgress=1],["host comparator fails",x=>x.during.comparatorReachable=false],["unsafe cleanup",x=>x.settlement.allOwnedProcessesGone=false],["policy not verified",x=>x.policy.effectiveReadback=false],["identity not exclusive",x=>x.identity.exclusiveNonAdmin=false],["reused evidence",x=>x.cases[0].restricted.ref=x.cases[0].baseline.ref],["no DNS calibration",x=>x.calibration.dnsCallerServicePeer=false],["missing evidence",x=>delete x.settlement],["raw review absent",x=>x.calibration.rawReviewed=false]];
 for(const [name,mutate] of mutations){const x=make();mutate(x);results.push({name,pass:gate(x,required).status==="BLOCKED"});}
 return results;
}
