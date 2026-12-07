<?php
declare(strict_types=1);
/** Fixed, public-read-only acceptance tests. No user-supplied requests or credentials. */
header('Content-Type: application/json; charset=utf-8');
header('X-Robots-Tag: noindex,nofollow');
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');
if ($_SERVER['REQUEST_METHOD'] !== 'GET') {
  http_response_code(405);
  echo '{"status":"REJECTED","reason":"GET_ONLY"}';
  exit;
}
$url = 'https://entangentlab.com/amnai-fabric-dev/mcp.php';
function rpc(string $url, string $method, array $params, int $id): array {
  $json = json_encode(['jsonrpc'=>'2.0','id'=>$id,'method'=>$method,'params'=>(object)$params], JSON_THROW_ON_ERROR);
  if (function_exists('curl_init')) {
    $ch = curl_init($url);
    curl_setopt_array($ch,[
      CURLOPT_POST=>true,CURLOPT_POSTFIELDS=>$json,CURLOPT_RETURNTRANSFER=>true,
      CURLOPT_TIMEOUT=>12,CURLOPT_CONNECTTIMEOUT=>6,CURLOPT_FOLLOWLOCATION=>false,
      CURLOPT_SSL_VERIFYPEER=>true,CURLOPT_SSL_VERIFYHOST=>2,
      CURLOPT_HTTPHEADER=>['Content-Type: application/json','Accept: application/json, text/event-stream','MCP-Protocol-Version: 2025-06-18']
    ]);
    $data = curl_exec($ch);
    $code = (int)curl_getinfo($ch,CURLINFO_HTTP_CODE);
    $err = curl_error($ch);
    curl_close($ch);
  } else {
    $context=stream_context_create(['http'=>[
       'method'=>'POST','timeout'=>12,'ignore_errors'=>true,'follow_location'=>0,
       'header'=>"Content-Type: application/json\r\nAccept: application/json, text/event-stream\r\nMCP-Protocol-Version: 2025-06-18\r\n",
       'content'=>$json
    ],'ssl'=>['verify_peer'=>true,'verify_peer_name'=>true]]);
    $data = @file_get_contents($url,false,$context);
    $code = 0; $err='';
    if(isset($http_response_header[0]) && preg_match('/\s(\d{3})\s/',$http_response_header[0],$m)) $code=(int)$m[1];
  }
  if(!is_string($data))return ['http'=>$code,'error'=>'POST_UNAVAILABLE','detail'=>substr((string)$err,0,80)];
  $response=json_decode($data,true);
  if(!is_array($response))return ['http'=>$code,'error'=>'INVALID_JSON','bytes'=>strlen($data)];
  return ['http'=>$code,'response'=>$response];
}
function unwrap(array $r): ?array {
  $content=$r['response']['result']['content'][0]['text']??null;
  if(!is_string($content))return null;
  $json=json_decode($content,true);
  return is_array($json)?$json:null;
}
$tests=[];
$init=rpc($url,'initialize',[],11);
$tests['initialize']=($init['http']??0)===200 && ($init['response']['result']['protocolVersion']??null)==='2025-06-18';
$list=rpc($url,'tools/list',[],12);
$names=array_column($list['response']['result']['tools']??[],'name');
$expected=['fabric_stats','fabric_verify','fabric_lookup','fabric_neighbors','fabric_shortest_path','fabric_native_status'];
$tests['tools_list']=($list['http']??0)===200 && count($names)===6 && count(array_diff($expected,$names))===0;
$stats=rpc($url,'tools/call',['name'=>'fabric_stats','arguments'=>(object)[]],13);
$s=unwrap($stats);
$tests['real_graph_stats']=($stats['http']??0)===200 && ($s['status']??null)==='COMPUTED' && ($s['result']['source_nodes']??null)===2306 && ($s['result']['source_edges']??null)===11382;
$verify=rpc($url,'tools/call',['name'=>'fabric_verify','arguments'=>(object)[]],14);
$v=unwrap($verify);
$tests['real_graph_integrity']=($verify['http']??0)===200 && ($v['status']??null)==='VERIFIED' && ($v['result']['broken_refs']??null)===0 && ($v['result']['duplicate_edges']??null)===0;
$path=rpc($url,'tools/call',['name'=>'fabric_shortest_path','arguments'=>['from'=>'https://amnai.org/','to'=>'https://amnai.org/site-portal/']],15);
$p=unwrap($path);
$tests['actual_bfs']=($path['http']??0)===200 && ($p['status']??null)==='COMPUTED' && ($p['result']['found']??null)===true && ($p['result']['hops']??null)===1;
$native=rpc($url,'tools/call',['name'=>'fabric_native_status','arguments'=>(object)[]],16);
$n=unwrap($native);
$tests['native_gate_not_run']=($native['http']??0)===200 && ($n['status']??null)==='NOT_RUN';
$invalid=rpc($url,'tools/call',['name'=>'fabric_lookup','arguments'=>['url'=>'https://evil.invalid/x']],17);
$tests['invalid_input_rejected']=($invalid['response']['error']['code']??null)===-32602;
$pass=count(array_filter($tests));
$status=$pass===count($tests)?'VERIFIED':'FUNCTIONAL_FAIL';
// Always deliver JSON diagnostics; status inside the document remains authoritative.
http_response_code(200);
echo json_encode([
 'schema'=>'amnai.fabric-mcp.acceptance/1',
 'status'=>$status,
 'tests'=>$tests,
 'passed'=>$pass,'total'=>count($tests),
 'backend_source_sha256'=>$s['source_sha256']??null,
 'mcp_server'=>'amnai-fabric-dev-readonly',
 'native_vps8_execution'=>'NOT_RUN',
 'backend_receipts'=>[
   'stats'=>$s['request_id']??null,
   'verify'=>$v['request_id']??null,
   'path'=>$p['request_id']??null,
   'native'=>$n['request_id']??null
 ],
 'diagnostics'=>[
   'init_http'=>$init['http']??null,
   'init_error'=>$init['error']??null,
   'tools_http'=>$list['http']??null,
   'stats_http'=>$stats['http']??null,
   'stats_error'=>$stats['error']??null,
   'verify_http'=>$verify['http']??null,
   'verify_error'=>$verify['error']??null,
   'path_http'=>$path['http']??null,
   'native_http'=>$native['http']??null
 ]
], JSON_UNESCAPED_SLASHES|JSON_THROW_ON_ERROR);
