<?php
declare(strict_types=1);
/** AMNAI development MCP core: public URL graph only; no shell, credentials, or private source. */
require_once __DIR__.'/arbspectruby-governor.php';
function amDocument(): array {
  $hash='8061b7694c4518584b6bf07484b420ae8e0cb14c28a98108515cb88b77ed0695';
  $url='https://amnai.org/research/evidence/amnai-directory/DIRECTORY.json';
  $cache=sys_get_temp_dir().'/amnai_mcp_fabric_8061b769.json';
  $raw=false;
  if(is_file($cache) && filemtime($cache)>time()-900) $raw=@file_get_contents($cache);
  if(!is_string($raw)||hash('sha256',$raw)!==$hash) {
    $ctx=stream_context_create(['http'=>['timeout'=>10,'follow_location'=>0,'header'=>"Accept: application/json\r\nUser-Agent: AMNAI-FabricMCP/0.1\r\n"],'ssl'=>['verify_peer'=>true,'verify_peer_name'=>true]]);
    $raw=@file_get_contents($url,false,$ctx);
    if(!is_string($raw) && function_exists('curl_init')) {
      $ch=curl_init($url);
      curl_setopt_array($ch,[CURLOPT_RETURNTRANSFER=>true,CURLOPT_TIMEOUT=>10,CURLOPT_CONNECTTIMEOUT=>5,CURLOPT_FOLLOWLOCATION=>false,CURLOPT_SSL_VERIFYPEER=>true,CURLOPT_SSL_VERIFYHOST=>2]);
      $raw=curl_exec($ch);$status=(int)curl_getinfo($ch,CURLINFO_RESPONSE_CODE);curl_close($ch);
      if($status!==200) $raw=false;
    }
    if(!is_string($raw)||hash('sha256',$raw)!==$hash)throw new RuntimeException('CANONICAL_DIRECTORY_HASH_MISMATCH_OR_UNAVAILABLE');
    @file_put_contents($cache,$raw,LOCK_EX);
  }
  $d=json_decode($raw,true,128,JSON_THROW_ON_ERROR);
  if(($d['schema']??null)!=='amnai.canonical-directory.catalog/1'||!isset($d['nodes'],$d['edges'],$d['node_ids_by_url'])||!is_array($d['nodes'])||!is_array($d['edges']))throw new RuntimeException('CANONICAL_SCHEMA_MISMATCH');
  return $d;
}
function amVisible(array $n): bool {
  $url=$n['url']??'';
  $p=parse_url($url);
  return is_array($p)&&($p['scheme']??'')==='https'&&($p['host']??'')==='amnai.org'&&!isset($p['query'])&&in_array($n['status']??'',['CAPTURED','REDIRECT'],true);
}
function amPublicNode(array $n): array {
  $fields=['id','url','title','kind','status','http_status','content_type','sha256','observed_at','incoming_count','outgoing_count'];
  $x=[];foreach($fields as $key)if(array_key_exists($key,$n))$x[$key]=$n[$key];
  return $x;
}
function amBackend(string $operation,array $args): array {
  $id=bin2hex(random_bytes(12));
  $governor=agIdentity();
  if($operation==='governance') return ['schema'=>'amnai.fabric-governance-check/1','request_id'=>$id,'status'=>'VERIFIED','verification_scope'=>'GOVERNANCE_CONTRACT_ONLY','governing_language'=>$governor,'native_execution'=>'NOT_RUN'];
  if($operation==='native') return ['request_id'=>$id,'status'=>'NOT_RUN','compute_location'=>'VPS8','governing_language'=>$governor,'reason'=>'No authenticated native VPS8 kernel route; no canned computation'];
  $d=amDocument();$byId=[];$byUrl=[];
  foreach($d['nodes'] as $n){$byId[$n['id']]=$n;if(amVisible($n))$byUrl[$n['url']]=$n;}
  $out=['schema'=>'amnai.fabric-dev.mcp-result/1','request_id'=>$id,'source'=>'VPS8_PUBLIC_DIRECTORY','source_sha256'=>'8061b7694c4518584b6bf07484b420ae8e0cb14c28a98108515cb88b77ed0695','source_run_id'=>$d['source']['run_id']??null,'computation'=>'PHP_GRAPH_ALGORITHM_ON_ENTANGENTLAB','governing_language'=>$governor];
  if($operation==='stats'){
    $purpose=[];foreach($d['edges'] as $e){$p=$e['purpose'];$purpose[$p]=($purpose[$p]??0)+1;}ksort($purpose);
    return $out+['status'=>'COMPUTED','result'=>['source_nodes'=>count($d['nodes']),'source_edges'=>count($d['edges']),'visible_nodes'=>count($byUrl),'edge_purposes'=>$purpose]];
  }
  if($operation==='verify'){
    $bad=0;$duplicates=0;$self=0;$seen=[];
    foreach($d['edges'] as $e){
      if(!isset($byId[$e['source']],$byId[$e['target']]))$bad++;
      if($e['source']===$e['target'])$self++;
      $key=$e['source']."\0".$e['target']."\0".$e['purpose'];
      if(isset($seen[$key]))$duplicates++;$seen[$key]=true;
    }
    $pass=$bad===0&&$duplicates===0&&count($d['nodes'])===2306&&count($d['edges'])===11382;
    return $out+['status'=>$pass?'VERIFIED':'FUNCTIONAL_FAIL','result'=>['nodes'=>count($d['nodes']),'edges'=>count($d['edges']),'broken_refs'=>$bad,'duplicate_edges'=>$duplicates,'self_references_allowed'=>$self]];
  }
  if($operation==='lookup'||$operation==='neighbors'){
    $url=$args['url'];if(!isset($byUrl[$url]))return $out+['status'=>'REJECTED','reason'=>'NOT_IN_PUBLIC_GRAPH'];
    $n=$byUrl[$url];if($operation==='lookup')return $out+['status'=>'COMPUTED','result'=>['node'=>amPublicNode($n)]];
    $incoming=[];$outgoing=[];
    foreach($d['edges'] as $e){
      if($e['source']===$n['id']&&isset($byId[$e['target']])&&amVisible($byId[$e['target']]))$outgoing[]=['url'=>$byId[$e['target']]['url'],'purpose'=>$e['purpose']];
      if($e['target']===$n['id']&&isset($byId[$e['source']])&&amVisible($byId[$e['source']]))$incoming[]=['url'=>$byId[$e['source']]['url'],'purpose'=>$e['purpose']];
    }
    return $out+['status'=>'COMPUTED','result'=>['node'=>amPublicNode($n),'in_total'=>count($incoming),'out_total'=>count($outgoing),'incoming'=>array_slice($incoming,0,40),'outgoing'=>array_slice($outgoing,0,40),'limit_per_direction'=>40]];
  }
  $from=$args['from'];$to=$args['to'];
  if(!isset($byUrl[$from],$byUrl[$to]))return $out+['status'=>'REJECTED','reason'=>'NOT_IN_PUBLIC_GRAPH'];
  $adj=[];foreach($d['edges'] as $e){
    if(isset($byId[$e['source']],$byId[$e['target']])&&amVisible($byId[$e['source']])&&amVisible($byId[$e['target']]))$adj[$e['source']][]=$e['target'];
  }
  $src=$byUrl[$from]['id'];$dst=$byUrl[$to]['id'];$q=new SplQueue();$q->enqueue($src);$pred=[$src=>null];
  while(!$q->isEmpty()&&!array_key_exists($dst,$pred)){
    $u=$q->dequeue();foreach($adj[$u]??[] as $v)if(!array_key_exists($v,$pred)){$pred[$v]=$u;$q->enqueue($v);}
  }
  $found=array_key_exists($dst,$pred);$path=[];
  if($found){$u=$dst;do{$path[]=$byId[$u]['url'];$u=$pred[$u];}while($u!==null);$path=array_reverse($path);}
  return $out+['status'=>'COMPUTED','result'=>['found'=>$found,'hops'=>$found?count($path)-1:null,'path'=>$path,'algorithm'=>'BFS on SHA256-pinned canonical graph']];
}
