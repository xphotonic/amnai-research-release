<?php
declare(strict_types=1);
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Robots-Tag: noindex,nofollow');
if(($_SERVER['REQUEST_METHOD']??'')!=='GET'){http_response_code(405);exit;}
$method='initialize';
$req=json_encode(['jsonrpc'=>'2.0','id'=>731,'method'=>$method,'params'=>['protocolVersion'=>'2025-06-18','capabilities'=>(object)[],'clientInfo'=>['name'=>'governance-test','version'=>'1.0']]],JSON_THROW_ON_ERROR);
$ctx=stream_context_create(['http'=>['method'=>'POST','timeout'=>8,'ignore_errors'=>true,'header'=>"Content-Type: application/json\r\nAccept: application/json, text/event-stream\r\nMCP-Protocol-Version: 2025-06-18\r\n",'content'=>$req],'ssl'=>['verify_peer'=>true,'verify_peer_name'=>true]]);
$res=@file_get_contents('https://entangentlab.com/amnai-fabric-dev/mcp.php',false,$ctx);
$json=is_string($res)?json_decode($res,true):null;
$out=['schema'=>'amnai.mcp-post-smoke/1','actual_post'=>true,'method'=>$method,'response_id'=>$json['id']??null,'protocol_version'=>$json['result']['protocolVersion']??null,'server_version'=>$json['result']['serverInfo']['version']??null,'status'=>(is_array($json)&&($json['id']??null)===731&&isset($json['result']))?'VERIFIED':'BLOCKED'];
echo json_encode($out,JSON_UNESCAPED_SLASHES);
