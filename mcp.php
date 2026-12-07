<?php
declare(strict_types=1);
/**
 * AMNAI Fabric Lab MCP — stateless, read-only, public metadata only.
 * No native worker execution, credentials, arbitrary file access or shell.
 */
header('Content-Type: application/json; charset=utf-8');
header('X-Content-Type-Options: nosniff');
header('X-Robots-Tag: noindex, nofollow');
header('Cache-Control: no-store');
header('Access-Control-Allow-Origin: https://chatgpt.com');
header('Access-Control-Allow-Methods: POST, OPTIONS');
header('Access-Control-Allow-Headers: Content-Type, Accept, MCP-Protocol-Version, MCP-Session-Id');
if ($_SERVER['REQUEST_METHOD'] === 'OPTIONS') {http_response_code(204);exit;}
if ($_SERVER['REQUEST_METHOD'] !== 'POST') {http_response_code(405);echo '{"error":"METHOD_NOT_ALLOWED"}';exit;}
if (isset($_SERVER['CONTENT_LENGTH']) && (int)$_SERVER['CONTENT_LENGTH'] > 16384) {http_response_code(413);echo '{"error":"REQUEST_TOO_LARGE"}';exit;}
$raw=file_get_contents('php://input',false,null,0,16385);
if(!is_string($raw) || strlen($raw)>16384) {http_response_code(413);echo '{"error":"REQUEST_TOO_LARGE"}';exit;}
$req=json_decode($raw,true);
function output(array $result): never {
    echo json_encode($result,JSON_UNESCAPED_UNICODE|JSON_UNESCAPED_SLASHES|JSON_INVALID_UTF8_SUBSTITUTE|JSON_THROW_ON_ERROR);exit;
}
function result($id,array $r): never {output(['jsonrpc'=>'2.0','id'=>$id,'result'=>$r]);}
function rpcError($id,int $code,string $msg): never {output(['jsonrpc'=>'2.0','id'=>$id,'error'=>['code'=>$code,'message'=>$msg]]);}
function descriptor(string $name,string $description,array $schema): array {
    return ['name'=>$name,'description'=>$description,'inputSchema'=>$schema,'annotations'=>['readOnlyHint'=>true,'destructiveHint'=>false,'openWorldHint'=>false]];
}
function specs(): array {
    $empty=['type'=>'object','properties'=>(object)[],'additionalProperties'=>false];
    $url=['type'=>'string','format'=>'uri','minLength'=>19,'maxLength'=>1024,'pattern'=>'^https://amnai\\.org/'];
    return [
        descriptor('fabric_stats','Compute counts of nodes and edges from the SHA256-pinned public AMNAI directory on the live development server. Does not run private kernels.',$empty),
        descriptor('fabric_verify','Check directed references and duplicate edges of the actual public graph. Not a VPS8 kernel test.',$empty),
        descriptor('fabric_lookup','Look up one public amnai.org URL in the canonical graph. Excludes query strings and protected content.',['type'=>'object','properties'=>['url'=>$url],'required'=>['url'],'additionalProperties'=>false]),
        descriptor('fabric_neighbors','List up to 40 inbound and outbound links for one public URL.',['type'=>'object','properties'=>['url'=>$url],'required'=>['url'],'additionalProperties'=>false]),
        descriptor('fabric_shortest_path','Run actual BFS on public directed graph between two URLs.',['type'=>'object','properties'=>['from'=>$url,'to'=>$url],'required'=>['from','to'],'additionalProperties'=>false]),
        descriptor('fabric_native_status','Report native VPS8 kernel access gate. Explicit NOT_RUN when no authenticated native connection exists.',$empty)
    ];
}
function validUrl($v): bool {
    if(!is_string($v)||strlen($v)>1024||!preg_match('~^https://amnai\.org/~D',$v)) return false;
    $p=parse_url($v);
    return is_array($p)&&($p['scheme']??'')==='https'&&($p['host']??'')==='amnai.org'&&!isset($p['user'])&&!isset($p['pass'])&&!isset($p['port'])&&!isset($p['query'])&&!isset($p['fragment']);
}
function backend(string $operation,array $args): array {
    $url='https://entangentlab.com/amnai-fabric-dev/?'.http_build_query(['api'=>$operation]+$args, '', '&', PHP_QUERY_RFC3986);
    $ctx=stream_context_create(['http'=>['method'=>'GET','timeout'=>12,'follow_location'=>0,'header'=>"Accept: application/json\r\nUser-Agent: AMNAI-MCP/0.1\r\n"],'ssl'=>['verify_peer'=>true,'verify_peer_name'=>true]]);
    $body=@file_get_contents($url,false,$ctx);
    if (!is_string($body) || strlen($body)>250000) throw new RuntimeException('VERIFIED_BACKEND_UNAVAILABLE');
    $json=json_decode($body,true,32,JSON_THROW_ON_ERROR);
    if(!is_array($json)||empty($json['request_id'])||!isset($json['status']))throw new RuntimeException('INVALID_BACKEND_RECEIPT');
    if($operation!=='native' && ($json['source_sha256']??'')!=='8061b7694c4518584b6bf07484b420ae8e0cb14c28a98108515cb88b77ed0695')throw new RuntimeException('SOURCE_PIN_MISMATCH');
    return $json;
}
if(!is_array($req) || ($req['jsonrpc']??null)!=='2.0') rpcError(null,-32600,'INVALID_REQUEST');
if(!array_key_exists('id',$req)) {http_response_code(202);exit;}
$id=$req['id'];
if(!is_int($id)&&!is_string($id)&&$id!==null)rpcError(null,-32600,'INVALID_ID');
$method=$req['method']??null;
if($method==='initialize')result($id,['protocolVersion'=>'2025-06-18','capabilities'=>['tools'=>(object)[]],'serverInfo'=>['name'=>'amnai-fabric-dev-readonly','version'=>'0.1.0'],'instructions'=>'Only public URL graph computation. Private VPS8 native execution is not available through this connection.']);
if($method==='ping')result($id,(object)[]);
if($method==='tools/list')result($id,['tools'=>specs()]);
if($method!=='tools/call')rpcError($id,-32601,'METHOD_NOT_FOUND');
$params=$req['params']??[];
if(!is_array($params)||!isset($params['name'])||!is_string($params['name']))rpcError($id,-32602,'INVALID_PARAMS');
$name=$params['name'];
$args=$params['arguments']??[];
if(!is_array($args))rpcError($id,-32602,'INVALID_ARGUMENTS');
$routes=['fabric_stats'=>'stats','fabric_verify'=>'verify','fabric_lookup'=>'lookup','fabric_neighbors'=>'neighbors','fabric_shortest_path'=>'path','fabric_native_status'=>'native'];
if(!isset($routes[$name]))rpcError($id,-32602,'UNKNOWN_TOOL');
$allowed=match($name){'fabric_lookup','fabric_neighbors'=>['url'],'fabric_shortest_path'=>['from','to'],default=>[]};
if(count(array_diff(array_keys($args),$allowed))||count($args)!==count($allowed))rpcError($id,-32602,'INVALID_TOOL_ARGUMENTS');
foreach($allowed as $key){if(!array_key_exists($key,$args)||!validUrl($args[$key]))rpcError($id,-32602,'INVALID_PUBLIC_URL');}
try{
    $r=backend($routes[$name],$args);
    $error=in_array($r['status'],['BLOCKED','REJECTED','FUNCTIONAL_FAIL'],true);
    result($id,['content'=>[['type'=>'text','text'=>json_encode($r,JSON_UNESCAPED_UNICODE|JSON_UNESCAPED_SLASHES|JSON_THROW_ON_ERROR)]],'isError'=>$error]);
}catch(Throwable $e){
    result($id,['content'=>[['type'=>'text','text'=>json_encode(['status'=>'BLOCKED','reason'=>$e->getMessage(),'operation'=>$name,'no_fallback_data'=>true],JSON_THROW_ON_ERROR)]],'isError'=>true]);
}
