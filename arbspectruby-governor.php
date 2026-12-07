<?php
declare(strict_types=1);
/** ArbSpectRuby *governing contract*: NOT a native Ruby/Arb/Lean worker. */
function agGovernance(): array {
  $p=__DIR__.'/arbspectruby-governor.json';
  if (!is_file($p) || is_link($p) || filesize($p)>20000) throw new RuntimeException('GOVERNOR_FILE_MISSING_OR_UNSAFE');
  $raw=file_get_contents($p);
  if(!is_string($raw)) throw new RuntimeException('GOVERNOR_UNREADABLE');
  $g=json_decode($raw,true,16,JSON_THROW_ON_ERROR);
  if(!is_array($g)
    || ($g['schema']??null)!=='amnai.arbspectruby-governor/1'
    || ($g['name']??null)!=='ArbSpectRuby'
    || ($g['role']??null)!=='GOVERNING_ANALYTICAL_LANGUAGE_AND_EVIDENCE_CONTRACT'
    || ($g['serialization']['format']??null)!=='JSON'
    || ($g['field_language_policy']['action']??null)!=='PRESERVE_VERBATIM'
    || ($g['field_language_policy']['source_language']??null)!=='UNCHANGED'
    || ($g['field_language_policy']['source_encoding']??null)!=='PRESERVE_ORIGINAL_BYTES'
    || ($g['not_a_replacement_programming_language']??null)!==true
    || ($g['source_archive_sha256']??null)!=='8058710d268cc55823c4077f6726ff856af625e8ebfce4968ffcf8370fd0e1c6'
    || ($g['native_layers_core_sha256']??null)!=='b93ddd90044a058cd467f4646bfd906e5d373b79dc0f8042e7380ec247d166fe'
    || ($g['source_coverage']??null)!=='ARCHIVE_ONLY_NOT_PRIVATE_VPS8_FILE'
  )throw new RuntimeException('GOVERNOR_CONTRACT_INVALID');
  $expected=[
    '0656526a95ef2a0d84db8c45526e8df6b9b53c5f822723cc2ac0589f53eb7762',
    '3a9050d3333889a66265e7d37b8934afad001aac975e2d76e87d266207394edf',
    'deeda67875e9e93aff5a7ad5c6dd54b840cd125d6311c8941451884647d2aaf8'
  ];
  $pins=array_column($g['source_pins']??[],'sha256');
  if($pins!==$expected || count($g['roles']??[])!==4) throw new RuntimeException('GOVERNOR_SOURCE_PIN_MISMATCH');
  foreach(($g['current_execution']??[]) as $status)if($status!=='NOT_RUN')throw new RuntimeException('GOVERNOR_FALSE_NATIVE_EXECUTION_CLAIM');
  $g['_registry_sha256']=hash('sha256',$raw);
  return $g;
}
function agIdentity(): array {
  $g=agGovernance();
  return [
    'name'=>$g['name'],
    'schema'=>$g['schema'],
    'version'=>$g['version'],
    'role'=>$g['role'],
    'contract_sha256'=>$g['_registry_sha256'],
    'transport_language'=>$g['serialization']['format'],
    'native_field_language_policy'=>$g['field_language_policy']['action'],
    'native_layers_sha256'=>$g['native_layers_core_sha256'],
    'scope'=>$g['source_coverage'],
    'native_execution'=>'NOT_RUN'
  ];
}
