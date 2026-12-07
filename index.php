<?php
declare(strict_types=1);
const UPSTREAM_URL = 'https://amnai.org/research/evidence/amnai-directory/DIRECTORY.json';
const EXPECTED_SHA256 = '8061b7694c4518584b6bf07484b420ae8e0cb14c28a98108515cb88b77ed0695';
require_once __DIR__.'/arbspectruby-governor.php';
function reply(int $status,array $body): never {
  http_response_code($status);
  header('Content-Type: application/json; charset=utf-8');
  header('Cache-Control: private, no-store');
  header('X-Robots-Tag: noindex,nofollow');
  header('X-Content-Type-Options: nosniff');
  echo json_encode($body,JSON_UNESCAPED_UNICODE|JSON_UNESCAPED_SLASHES|JSON_INVALID_UTF8_SUBSTITUTE);
  exit;
}
function document(): array {
  $cache=sys_get_temp_dir().'/amnai_fabric_lab_directory_8061b769.json';
  $raw=false;
  if(is_file($cache)&&filemtime($cache)>time()-900) $raw=@file_get_contents($cache);
  if(!is_string($raw)||hash('sha256',$raw)!==EXPECTED_SHA256) {
    $ctx=stream_context_create(['http'=>['timeout'=>8,'follow_location'=>0,'header'=>"Accept: application/json\r\nUser-Agent: AMNAI-FabricLab-Dev/1\r\n"],'ssl'=>['verify_peer'=>true,'verify_peer_name'=>true]]);
    $raw=@file_get_contents(UPSTREAM_URL,false,$ctx);
    if($raw===false && function_exists('curl_init')) {
      $ch=curl_init(UPSTREAM_URL);
      curl_setopt_array($ch,[CURLOPT_RETURNTRANSFER=>true,CURLOPT_TIMEOUT=>8,CURLOPT_CONNECTTIMEOUT=>4,CURLOPT_FOLLOWLOCATION=>false,CURLOPT_SSL_VERIFYPEER=>true,CURLOPT_SSL_VERIFYHOST=>2,CURLOPT_HTTPHEADER=>['Accept: application/json']]);
      $raw=curl_exec($ch);$status=(int)curl_getinfo($ch,CURLINFO_RESPONSE_CODE);curl_close($ch);
      if($status!==200) $raw=false;
    }
    if(!is_string($raw)||hash('sha256',$raw)!==EXPECTED_SHA256) throw new RuntimeException('UPSTREAM_UNAVAILABLE_OR_HASH_MISMATCH');
    @file_put_contents($cache,$raw,LOCK_EX);
  }
  $d=json_decode($raw,true);
  if(!is_array($d)||($d['schema']??'')!=='amnai.canonical-directory.catalog/1') throw new RuntimeException('CATALOG_SCHEMA_MISMATCH');
  if(!isset($d['nodes'],$d['edges'],$d['node_ids_by_url'])||!is_array($d['nodes'])||!is_array($d['edges'])||!is_array($d['node_ids_by_url'])) throw new RuntimeException('CATALOG_INCOMPLETE');
  return $d;
}
function visible(array $n): bool {
  $url=$n['url']??'';
  $p=parse_url($url);
  return is_array($p)&&($p['scheme']??'')==='https'&&($p['host']??'')==='amnai.org'&&!array_key_exists('query',$p)&&in_array($n['status']??'',['CAPTURED','REDIRECT'],true);
}
function inputUrl(string $name): string {
  $v=$_GET[$name]??null;
  if(!is_string($v)||strlen($v)>1024||!str_starts_with($v,'https://amnai.org/')) throw new InvalidArgumentException('INVALID_URL');
  return $v;
}
if(isset($_GET['api'])){
  $id=bin2hex(random_bytes(12));$op=$_GET['api'];
  if(!is_string($op)) reply(400,['request_id'=>$id,'status'=>'REJECTED','reason'=>'INVALID_OPERATION']);
  if($_SERVER['REQUEST_METHOD']!=='GET') reply(405,['request_id'=>$id,'status'=>'REJECTED','reason'=>'METHOD_NOT_ALLOWED']);
  if($op==='governance'){try{$g=agIdentity();reply(200,['schema'=>'amnai.arbspectruby.governance-check/1','request_id'=>$id,'status'=>'VERIFIED','verification_scope'=>'GOVERNANCE_CONTRACT_ONLY','governing_language'=>$g]);}catch(Throwable $e){reply(503,['request_id'=>$id,'status'=>'BLOCKED','reason'=>$e->getMessage()]);}}
  if($op==='postcheck'){
    $payload=json_encode(['jsonrpc'=>'2.0','id'=>670,'method'=>'tools/call','params'=>['name'=>'fabric_governance','arguments'=>(object)[]]],JSON_THROW_ON_ERROR);
    $code=0;$response=false;$reason='';
    $uri='https://entangentlab.com/amnai-fabric-dev/mcp.php';
    if(function_exists('curl_init')){
      $ch=curl_init($uri);
      curl_setopt_array($ch,[CURLOPT_POST=>true,CURLOPT_POSTFIELDS=>$payload,CURLOPT_RETURNTRANSFER=>true,CURLOPT_TIMEOUT=>8,CURLOPT_CONNECTTIMEOUT=>4,CURLOPT_FOLLOWLOCATION=>false,CURLOPT_SSL_VERIFYPEER=>true,CURLOPT_SSL_VERIFYHOST=>2,CURLOPT_HTTPHEADER=>['Content-Type: application/json','Accept: application/json, text/event-stream','MCP-Protocol-Version: 2025-06-18']]);
      $response=curl_exec($ch);$code=(int)curl_getinfo($ch,CURLINFO_RESPONSE_CODE);$reason=curl_error($ch);curl_close($ch);
    }else{
      $ctx=stream_context_create(['http'=>['method'=>'POST','timeout'=>8,'ignore_errors'=>true,'header'=>"Content-Type: application/json\r\nAccept: application/json, text/event-stream\r\nMCP-Protocol-Version: 2025-06-18\r\n",'content'=>$payload],'ssl'=>['verify_peer'=>true,'verify_peer_name'=>true]]);
      $response=@file_get_contents($uri,false,$ctx);
      foreach($http_response_header??[] as $h)if(preg_match('~^HTTP/\S+\s+(\d+)~',$h,$mm)){$code=(int)$mm[1];break;}
    }
    $msg=is_string($response)?json_decode($response,true):null;
    $detail=is_array($msg)?json_decode($msg['result']['content'][0]['text']??'{}',true):null;
    $pass=($code===200&&($msg['id']??null)===670&&($detail['status']??null)==='VERIFIED'&&($detail['governing_language']['name']??null)==='ArbSpectRuby');
    reply($pass?200:503,['schema'=>'amnai.arbspectruby.postcheck/1','status'=>$pass?'VERIFIED':'BLOCKED','transport'=>'LIVE_HTTPS_POST','http_status'=>$code,'json_rpc_id'=>$msg['id']??null,'governing_language'=>$detail['governing_language']['name']??null,'remote_receipt_id'=>$detail['request_id']??null,'reason'=>$pass?null:substr($reason,0,120)]);
  }
  if($op==='native') reply(200,['request_id'=>$id,'status'=>'NOT_RUN','compute_location'=>'VPS8','governing_language'=>agIdentity(),'reason'=>'This dev domain has no authenticated connection to VPS8 native kernels; no substitute or simulated computation']);
  if(!in_array($op,['stats','verify','lookup','neighbors','path','selftest'],true)) reply(400,['request_id'=>$id,'status'=>'REJECTED','reason'=>'UNKNOWN_OPERATION']);
  try {
    $d=document();$byId=[];$byUrl=[];
    foreach($d['nodes'] as $n){$byId[$n['id']]=$n;if(visible($n))$byUrl[$n['url']]=$n;}
    $out=['schema'=>'amnai.fabric-dev.api/1','request_id'=>$id,'source'=>'VPS8_PUBLIC_DIRECTORY','source_sha256'=>EXPECTED_SHA256,'source_run_id'=>$d['source']['run_id']??null,'computation'=>'ACTUAL_PHP_GRAPH_ALGORITHM','governing_language'=>agIdentity()];
    if($op==='selftest') {
      $from='https://amnai.org/';$to='https://amnai.org/site-portal/';
      $lookup=isset($byUrl[$from],$byUrl[$to]);
      $srcId=$lookup?$byUrl[$from]['id']:null;$destId=$lookup?$byUrl[$to]['id']:null;
      $adj=[];$outgoing=0;
      foreach($d['edges'] as $e) {
        if(isset($byId[$e['source']],$byId[$e['target']])&&visible($byId[$e['source']])&&visible($byId[$e['target']])) {
          $adj[$e['source']][]=$e['target'];if($e['source']===$srcId)$outgoing++;
        }
      }
      $prev=[];$path=[];$found=false;
      if($lookup) {
        $q=new SplQueue();$q->enqueue($srcId);$prev[$srcId]=null;
        while(!$q->isEmpty()&&!array_key_exists($destId,$prev)){
          $u=$q->dequeue();foreach($adj[$u]??[] as $v)if(!array_key_exists($v,$prev)){$prev[$v]=$u;$q->enqueue($v);}
        }
        $found=array_key_exists($destId,$prev);
        if($found){$u=$destId;do{$path[]=$byId[$u]['url'];$u=$prev[$u];}while($u!==null);$path=array_reverse($path);}
      }
      $negative=!isset($byUrl['https://amnai.org/__amnai-dev-missing-999999999/']);
      $pass=$lookup&&$found&&$negative&&$outgoing>0&&($byUrl[$from]['status']??null)==='CAPTURED';
      reply($pass?200:409,$out+['status'=>$pass?'VERIFIED':'FUNCTIONAL_FAIL','result'=>[
        'lookup_from'=>$lookup?'FOUND':'MISSING','lookup_to'=>$lookup?'FOUND':'MISSING',
        'outgoing_edges'=>$outgoing,'path_found'=>$found,'path_hops'=>$found?count($path)-1:null,
        'path'=>$path,'nonexistent_url_rejected'=>$negative,
        'method'=>'Exact lookup and BFS from freshly SHA256-verified canonical graph']]);
    }
    if($op==='stats'){$k=[];foreach($d['edges'] as $e){$p=$e['purpose'];$k[$p]=($k[$p]??0)+1;}ksort($k);reply(200,$out+['status'=>'COMPUTED','result'=>['source_nodes'=>count($d['nodes']),'source_edges'=>count($d['edges']),'visible_nodes'=>count($byUrl),'edge_purposes'=>$k]]);}
    if($op==='verify'){
      $bad=0;$duplicate=0;$self=0;$seen=[];
      foreach($d['edges'] as $e){if(!isset($byId[$e['source']],$byId[$e['target']]))$bad++;if($e['source']===$e['target'])$self++;$k=$e['source']."\0".$e['target']."\0".$e['purpose'];if(isset($seen[$k]))$duplicate++;$seen[$k]=true;}
      $pass=($bad===0&&$duplicate===0&&count($d['nodes'])===2306&&count($d['edges'])===11382);
      reply($pass?200:409,$out+['status'=>$pass?'VERIFIED':'FUNCTIONAL_FAIL','result'=>['nodes'=>count($d['nodes']),'edges'=>count($d['edges']),'broken_refs'=>$bad,'duplicate_edges'=>$duplicate,'self_references_allowed'=>$self]]);
    }
    if($op==='lookup'||$op==='neighbors') {
      $url=inputUrl('url');if(!isset($byUrl[$url])) reply(404,$out+['status'=>'REJECTED','reason'=>'NOT_IN_PUBLIC_SCOPE']);
      $n=$byUrl[$url];
      if($op==='lookup')reply(200,$out+['status'=>'COMPUTED','result'=>['node'=>$n]]);
      $incoming=[];$outgoing=[];
      foreach($d['edges'] as $e){
        if($e['source']===$n['id'] && isset($byId[$e['target']]) && visible($byId[$e['target']]))$outgoing[]=['url'=>$byId[$e['target']]['url'],'purpose'=>$e['purpose']];
        if($e['target']===$n['id'] && isset($byId[$e['source']]) && visible($byId[$e['source']]))$incoming[]=['url'=>$byId[$e['source']]['url'],'purpose'=>$e['purpose']];
      }
      reply(200,$out+['status'=>'COMPUTED','result'=>['node'=>$n,'in_total'=>count($incoming),'out_total'=>count($outgoing),'incoming'=>array_slice($incoming,0,40),'outgoing'=>array_slice($outgoing,0,40),'limit_per_direction'=>40]]);
    }
    $from=inputUrl('from');$to=inputUrl('to');
    if(!isset($byUrl[$from],$byUrl[$to]))reply(404,$out+['status'=>'REJECTED','reason'=>'NOT_IN_PUBLIC_SCOPE']);
    $adj=[];foreach($d['edges'] as $e){if(isset($byId[$e['source']],$byId[$e['target']])&&visible($byId[$e['source']])&&visible($byId[$e['target']]))$adj[$e['source']][]=$e['target'];}
    $start=$byUrl[$from]['id'];$dest=$byUrl[$to]['id'];$q=new SplQueue();$q->enqueue($start);$pred=[$start=>null];
    while(!$q->isEmpty()&&!array_key_exists($dest,$pred)){
      $u=$q->dequeue();
      foreach($adj[$u]??[] as $v){if(!array_key_exists($v,$pred)){$pred[$v]=$u;$q->enqueue($v);}}
    }
    $found=array_key_exists($dest,$pred);$ids=[];
    if($found){$u=$dest;do{$ids[]=$u;$u=$pred[$u];}while($u!==null);$ids=array_reverse($ids);}
    reply(200,$out+['status'=>'COMPUTED','result'=>['found'=>$found,'hops'=>$found?count($ids)-1:null,'path'=>array_map(static fn($u)=>$byId[$u]['url'],$ids),'algorithm'=>'BFS on live canonical directed graph']]);
  }catch(InvalidArgumentException $e){reply(422,['request_id'=>$id,'status'=>'REJECTED','reason'=>$e->getMessage()]);}
  catch(Throwable $e){reply(503,['request_id'=>$id,'status'=>'BLOCKED','reason'=>$e->getMessage(),'source'=>'VPS8_PUBLIC_DIRECTORY','no_fallback_data'=>true]);}
}
header('X-Robots-Tag: noindex,nofollow');
?>
<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>AMNAI — مختبر النسيج التجريبي</title><style>
:root{color-scheme:dark;--bg:#0a1020;--p:#111d34;--border:#2c4064;--ink:#eff4ff;--muted:#9eb1d0;--cyan:#7bdcf1}*{box-sizing:border-box}body{background:radial-gradient(900px 500px at 15% 0%,#1b315e 0,#0a1020 76%);font:16px/1.7 system-ui,-apple-system,sans-serif;color:var(--ink);margin:0}main{max-width:1140px;padding:24px 22px 80px;margin:auto}header{border-bottom:1px solid var(--border);display:flex;justify-content:space-between;align-items:center;padding:12px 0 24px}.brand{letter-spacing:.12em;color:var(--cyan);font-weight:800}.chip{border:1px solid var(--border);border-radius:50px;padding:5px 12px;font-size:13px;color:var(--muted)}h1{font-size:clamp(29px,4.5vw,48px);margin:38px 0 8px}p{color:var(--muted)}.metrics,.grid{display:grid;gap:16px}.metrics{grid-template-columns:repeat(4,1fr);margin:30px 0}.grid{grid-template-columns:1fr 1fr}.card{border:1px solid var(--border);border-radius:16px;background:var(--p);padding:20px}.metric{font-size:30px;font-weight:800;display:block;color:#fff}small{color:var(--muted)}h2{font-size:18px;margin-top:0}label{display:block;font-size:13px;color:var(--muted);margin:10px 0 4px}input{width:100%;background:#0a1528;border:1px solid #456088;border-radius:8px;padding:12px;color:#fff;text-align:left;direction:ltr}button{border:0;background:var(--cyan);border-radius:8px;padding:11px 15px;color:#071423;font-weight:750;cursor:pointer;margin:11px 5px 0 0}button.sec{background:#233a59;color:var(--cyan)}pre{direction:ltr;text-align:left;white-space:pre-wrap;word-break:break-word;overflow:auto;max-height:440px;min-height:130px;border:1px solid var(--border);border-radius:10px;padding:16px;background:#060d19;font-size:12px}.notice{border-right:3px solid #edbd6a;padding-right:14px;font-size:13px;margin-top:24px}@media(max-width:700px){.metrics,.grid{grid-template-columns:1fr 1fr}.grid{grid-template-columns:1fr}}</style></head><body>
<main><header><div class="brand">AMNAI / ENTANGENTLAB</div><div class="chip">Development · Public metadata only</div></header>
<h1>مختبر النسيج الحاكم ArbSpectRuby</h1><p>ArbSpectRuby حاكم لتنظيم نطاق الحساب والدليل والبرهان؛ JSON وسيط البيانات، وتظل كل طبقة بلغتها البرمجية الأصلية. نقرأ دليل الروابط من VPS8 ونحسب العلاقات فعليًا على استضافة التطوير دون ادعاء تشغيل النوى الخاصة.</p>
<div class="metrics"><div class="card"><span class="metric" id="n">—</span><small>عقد المصدر</small></div><div class="card"><span class="metric" id="e">—</span><small>علاقات المصدر</small></div><div class="card"><span class="metric" id="v">—</span><small>عقد المعاينة العامة</small></div><div class="card"><span class="metric" id="status">NOT_RUN</span><small>التحقق الحي</small></div></div>
<div class="grid"><section class="card"><h2>بحث وعلاقات</h2><label>رابط على AMNAI</label><input id="url" value="https://amnai.org/"><button id="lookup">ابحث</button><button id="neighbors" class="sec">العلاقات</button></section>
<section class="card"><h2>أقصر مسار موجه</h2><label>من</label><input id="from" value="https://amnai.org/"><label>إلى</label><input id="to" value="https://amnai.org/site-portal/"><button id="path">احسب BFS</button></section></div>
<section class="card" style="margin-top:17px"><h2>نتيجة المعالجة على الخادم</h2><p>تظهر هنا معرّفات الطلب، والنتيجة المحسوبة، وبصمة مصدر VPS8 المثبتة.</p><pre id="output">جاري طلب فحص من الخادم...</pre><button class="sec" id="verify">فحص سلامة الروابط</button><button class="sec" id="governance">فحص اللغة الحاكمة</button><button class="sec" id="native">حالة النوى الأصلية</button></section>
<p class="notice">تجربة معزولة عن النواة: تحفظ المصادر الخاصة على VPS8. يُستبعد من العرض العام أي رابط محمي أو مستبعد أو يتضمن معاملات استعلام. الحسابات الرياضية الأصلية عبر VPS8 تستلزم مصادقة منفصلة، وتبقى NOT_RUN إذا لم تُستدع فعليًا.</p>
</main><script>
const el=k=>document.getElementById(k);
async function call(op,args={}){el('output').textContent='جارٍ حساب النتيجة من المصدر...';try{const r=await fetch('?api='+encodeURIComponent(op)+'&'+new URLSearchParams(args),{cache:'no-store'});const j=await r.json();el('output').textContent=JSON.stringify(j,null,2);if(op==='verify')el('status').textContent=j.status;if(op==='stats'&&j.result){el('n').textContent=j.result.source_nodes;el('e').textContent=j.result.source_edges;el('v').textContent=j.result.visible_nodes;}return j;}catch(e){el('output').textContent=JSON.stringify({status:'BLOCKED',error:String(e),no_mock:true},null,2);el('status').textContent='BLOCKED';}}
el('lookup').onclick=()=>call('lookup',{url:el('url').value});el('neighbors').onclick=()=>call('neighbors',{url:el('url').value});el('path').onclick=()=>call('path',{from:el('from').value,to:el('to').value});el('verify').onclick=()=>call('verify');el('governance').onclick=()=>call('governance');el('native').onclick=()=>call('native');(async()=>{const s=await call('stats');if(s?.status==='COMPUTED')await call('verify');})();
</script></body></html>