<?php
declare(strict_types=1);
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Robots-Tag: noindex, nofollow');
if (($_SERVER['REQUEST_METHOD']??'') !== 'GET') { http_response_code(405); echo '{}'; exit; }
function probe(string $method,array $params,int $id): array {
  $req=json_encode(['jsonrpc'=>'2.0','id'=>$id,'method'=>$method,'params'=>(object)$params],JSON_THROW_ON_ERROR);
  $url='https://entangentlab.com/amnai-fabric-dev/mcp.php';
  $opts=['http'=>['method'=>'POST','header'=>"Content-Type: application/json\r\nAccept: application/json, text/event-stream\r\nMCP-Protocol-Version: 2025-06-18\r\n",'content'=>$req,'timeout'=>12,'ignore_errors'=>true,'follow_location'=>0],'ssl'=>['verify_peer'=>true,'verify_peer_name'=>true]];
  $body=@file_get_contents($url,false,stream_context_create($opts));
  $status=0;
  foreach(($http_response_header??[]) as $line)if(preg_match('~^HTTP/\S+\s+(\d+)~',$line,$m))$status=(int)$m[1];
  if(!is_string($body))return ['ok'=>false,'status'=>$status,'error'=>'POST_REQUEST_FAILED'];
  $parsed=json_decode($body,true);
  if(!is_array($parsed))return ['ok'=>false,'status'=>$status,'error'=>'INVALID_JSON','bytes'=>strlen($body)];
  return ['ok'=>$status===200,'status'=>$status,'data'=>$parsed];
}
function payload(array $r): array {
  $t=$r['data']['result']['content'][0]['text']??null;
  if(!is_string($t))return [];
  return json_decode($t,true)??[];
}
$a=probe('initialize',[],1);
$b=probe('tools/list',[],2);
$c=probe('tools/call',['name'=>'fabric_stats','arguments'=>(object)[]],3);
$d=probe('tools/call',['name'=>'fabric_verify','arguments'=>(object)[]],4);
$e=probe('tools/call',['name'=>'fabric_shortest_path','arguments'=>['from'=>'https://amnai.org/','to'=>'https://amnai.org/site-portal/']],5);
$f=probe('tools/call',['name'=>'fabric_native_status','arguments'=>(object)[]],6);
$g=probe('tools/call',['name'=>'fabric_lookup','arguments'=>['url'=>'https://invalid.example/']],7);
$h=probe('tools/call',['name'=>'fabric_governance','arguments'=>(object)[]],8);
$cp=payload($c);$dp=payload($d);$ep=payload($e);$fp=payload($f);$hp=payload($h);
$checks=[
 'initialize'=>($a['data']['result']['protocolVersion']??null)==='2025-06-18'&&($a['ok']??false),
 'tools_list'=>count($b['data']['result']['tools']??[])===7&&($b['ok']??false),
 'stats_real_graph'=>($cp['status']??'')==='COMPUTED'&&($cp['result']['source_nodes']??null)===2306&&($cp['result']['source_edges']??null)===11382,
 'verify_edges'=>($dp['status']??'')==='VERIFIED'&&($dp['result']['broken_refs']??null)===0&&($dp['result']['duplicate_edges']??null)===0,
 'directed_bfs'=>($ep['status']??'')==='COMPUTED'&&($ep['result']['found']??false)===true&&($ep['result']['hops']??-1)===1,
 'native_gate'=>($fp['status']??'')==='NOT_RUN',
 'reject_external_url'=>($g['data']['error']['code']??null)===-32602,
 'governor_arbspectruby'=>($hp['status']??null)==='VERIFIED'&&($hp['governing_language']['name']??null)==='ArbSpectRuby',
 'field_language_preserved'=>($hp['governing_language']['native_field_language_policy']??null)==='PRESERVE_VERBATIM'&&($hp['governing_language']['transport_language']??null)==='JSON',
 'native_layers_unchanged'=>($hp['governing_language']['native_layers_sha256']??null)==='b93ddd90044a058cd467f4646bfd906e5d373b79dc0f8042e7380ec247d166fe'
];
$passed=count(array_filter($checks));$total=count($checks);
echo json_encode(['schema'=>'amnai.fabric-dev.mcp-post-acceptance/1','result'=>$passed===$total?'VERIFIED':'FUNCTIONAL_FAIL','passed'=>$passed,'total'=>$total,'checks'=>$checks,'http_statuses'=>array_map(fn($x)=>$x['status']??null,[$a,$b,$c,$d,$e,$f,$g,$h]),'source_sha256'=>$cp['source_sha256']??null,'receipt_ids'=>['stats'=>$cp['request_id']??null,'integrity'=>$dp['request_id']??null,'bfs'=>$ep['request_id']??null,'governance'=>$hp['request_id']??null],'errors'=>array_map(fn($x)=>$x['error']??null,[$a,$b,$c,$d,$e,$f,$g])],JSON_UNESCAPED_SLASHES|JSON_THROW_ON_ERROR);
