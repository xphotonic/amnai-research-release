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
// The GET diagnostic is public metadata only. Standard MCP uses POST.
require_once __DIR__.'/mcp-core.php';
if ($_SERVER['REQUEST_METHOD']==='GET' && ($_GET['check']??null)==='1') {
  try{
    $check=amBackend('verify',[]);
    $gov=amBackend('governance',[]);
    http_response_code($check['status']==='VERIFIED'?200:503);
    echo json_encode(['schema'=>'amnai.fabric-mcp.live-check/1','transport'=>'POST JSON-RPC','status'=>$check['status'],'graph_check'=>$check,'governance_check'=>$gov,'native_vps8'=>'NOT_RUN'],JSON_UNESCAPED_SLASHES|JSON_THROW_ON_ERROR);
  }catch(Throwable $e){http_response_code(503);echo json_encode(['status'=>'BLOCKED','reason'=>$e->getMessage()]);}
  exit;
}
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
        descriptor('fabric_native_status','Report native VPS8 kernel access gate. Explicit NOT_RUN when no authenticated native connection exists.',$empty),
        descriptor('fabric_governance','Verify ArbSpectRuby governing-language contract and preserve the original field programming languages, source SHA256 and evidence scope. Not a native execution.',$empty)
    ];
}
function validUrl($v): bool {
    if(!is_string($v)||strlen($v)>1024||!preg_match('~^https://amnai\.org/~D',$v)) return false;
    $p=parse_url($v);
    return is_array($p)&&($p['scheme']??'')==='https'&&($p['host']??'')==='amnai.org'&&!isset($p['user'])&&!isset($p['pass'])&&!isset($p['port'])&&!isset($p['query'])&&!isset($p['fragment']);
}
function backend(string $operation,array $args): array { return amBackend($operation,$args); }

if(!is_array($req) || ($req['jsonrpc']??null)!=='2.0') rpcError(null,-32600,'INVALID_REQUEST');
if(!array_key_exists('id',$req)) {http_response_code(202);exit;}
$id=$req['id'];
if(!is_int($id)&&!is_string($id)&&$id!==null)rpcError(null,-32600,'INVALID_ID');
$method=$req['method']??null;
if($method==='initialize')result($id,['protocolVersion'=>'2025-06-18','capabilities'=>['tools'=>(object)[]],'serverInfo'=>['name'=>'amnai-fabric-dev-readonly','version'=>'0.2.0'],'instructions'=>'ArbSpectRuby governs proof and evidence metadata; JSON transports data and the native field languages are unchanged. This MCP computes public graph relations only; private VPS8 native execution remains NOT_RUN.']);
if($method==='ping')result($id,(object)[]);
if($method==='tools/list')result($id,['tools'=>specs()]);
if($method!=='tools/call')rpcError($id,-32601,'METHOD_NOT_FOUND');
$params=$req['params']??[];
if(!is_array($params)||!isset($params['name'])||!is_string($params['name']))rpcError($id,-32602,'INVALID_PARAMS');
$name=$params['name'];
$args=$params['arguments']??[];
if(!is_array($args))rpcError($id,-32602,'INVALID_ARGUMENTS');
$routes=['fabric_stats'=>'stats','fabric_verify'=>'verify','fabric_lookup'=>'lookup','fabric_neighbors'=>'neighbors','fabric_shortest_path'=>'path','fabric_native_status'=>'native','fabric_governance'=>'governance'];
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
