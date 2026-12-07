<?php
declare(strict_types=1);
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Robots-Tag: noindex,nofollow');
header('X-Content-Type-Options: nosniff');
if (($_SERVER['REQUEST_METHOD']??'')!=='GET') { http_response_code(405); exit; }
$path='https://entangentlab.com/amnai-fabric-dev/mcp.php';
function probe(string $method,array $params,int $i,string $path): array {
  $payload=json_encode(['jsonrpc'=>'2.0','id'=>$i,'method'=>$method,'params'=>$params],JSON_THROW_ON_ERROR);
  $ctx=stream_context_create(['http'=>[
    'method'=>'POST','header'=>"Content-Type: application/json\r\nAccept: application/json, text/event-stream\r\nMCP-Protocol-Version: 2025-06-18\r\n",
    'content'=>$payload,'timeout'=>7,'ignore_errors'=>true,'follow_location'=>0,
  ],'ssl'=>['verify_peer'=>true,'verify_peer_name'=>true]]);
  $res=@file_get_contents($path,false,$ctx);
  $status=0;
  foreach(($http_response_header??[]) as $head){if(preg_match('/^HTTP\/\S+\s+(\d+)/',$head,$m)){$status=(int)$m[1];break;}}
  $v=is_string($res)?json_decode($res,true):null;
  return ['http'=>$status,'body'=>is_array($v)?$v:null,'size'=>is_string($res)?strlen($res):null];
}
$cases=[
'initialize'=>['initialize',['protocolVersion'=>'2025-06-18','capabilities'=>(object)[],'clientInfo'=>['name'=>'check','version'=>'1']]],
'tools_list'=>['tools/list',[]],
'verify'=>['tools/call',['name'=>'fabric_verify','arguments'=>(object)[]]],
'stats'=>['tools/call',['name'=>'fabric_stats','arguments'=>(object)[]]],
'invalid_url'=>['tools/call',['name'=>'fabric_lookup','arguments'=>['url'=>'https://invalid.example/']]],
'native'=>['tools/call',['name'=>'fabric_native_status','arguments'=>(object)[]]],
];
$out=['schema'=>'amnai.fabric-mcp.post-smoke/1','runtime'=>'real HTTPS POST to MCP server from EntangentLab','cases'=>[]];
foreach($cases as $name=>$spec){
  $r=probe($spec[0],$spec[1],count($out['cases'])+100,$path);
  $embedded=$r['body']['result']['content'][0]['text']??null;
  $result=is_string($embedded)?json_decode($embedded,true):null;
  $details=[
    'http'=>$r['http'],
    'json_rpc'=>($r['body']['jsonrpc']??null)==='2.0',
    'response_id'=>($r['body']['id']??null),
    'has_result'=>isset($r['body']['result']),
    'has_error'=>isset($r['body']['error']),
    'status'=>is_array($result)?($result['status']??null):null,
    'request_id'=>is_array($result)?($result['request_id']??null):null,
    'code'=>$r['body']['error']['code']??null
  ];
  $details['passed']=match($name){
    'initialize'=>$r['http']===200&&($r['body']['result']['protocolVersion']??null)==='2025-06-18',
    'tools_list'=>$r['http']===200&&count($r['body']['result']['tools']??[])===6,
    'verify'=>$r['http']===200&&($result['status']??null)==='VERIFIED'&&($result['result']['broken_refs']??-1)===0,
    'stats'=>$r['http']===200&&($result['status']??null)==='COMPUTED'&&($result['result']['source_nodes']??null)===2306,
    'invalid_url'=>$r['http']===200&&($r['body']['error']['code']??null)===-32602,
    'native'=>$r['http']===200&&($result['status']??null)==='NOT_RUN',
    default=>false
  };
  $out['cases'][$name]=$details;
}
$out['passed']=count(array_filter($out['cases'],fn($v)=>$v['passed']));
$out['total']=count($out['cases']);
$out['status']=$out['passed']===$out['total']?'VERIFIED':'FUNCTIONAL_FAIL';
http_response_code($out['status']==='VERIFIED'?200:503);
echo json_encode($out,JSON_UNESCAPED_SLASHES|JSON_UNESCAPED_UNICODE|JSON_THROW_ON_ERROR);
