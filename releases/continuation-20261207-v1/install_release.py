#!/usr/bin/env python3
"""Deploy the explicitly approved AMNAI continuation release on its existing VPS8."""
from pathlib import Path
import datetime, hashlib, html, json, os, shutil, socket, subprocess, sys, time, uuid
from urllib.request import urlopen

BUNDLE = Path('/opt/amnai/continuation-bundle')
STATE = Path('/var/lib/amnai-continuation-20261207')
VERSION = '20261207-v1'
PIN = '30f177ff3df43eb70c472c2c03b53009c6230b58b085cb05b1c08e696253ca33'
SOURCE = Path('/opt/amnai/ci-audits/paired-complex-centers-20261207/project/paired_contour_acb.py')
NGINX = Path('/etc/nginx/sites-enabled/amnai-network.conf')
SNIPPET = Path('/etc/nginx/snippets/amnai-continuation-20261207.conf')
PORTAL = Path('/srv/amnai-page-directory-20261204-v3/site-portal/index.html')

def digest(b): return hashlib.sha256(b).hexdigest()
def run(args, **kw):
    r = subprocess.run(args, text=True, capture_output=True, timeout=60, **kw)
    if r.returncode:
        raise RuntimeError(str(args[:3]) + ': ' + r.stderr[-1500:] + r.stdout[-500:])
    return r.stdout
def write_new(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f: f.write(raw)
    path.chmod(0o644)
def json_bytes(d): return (json.dumps(d,ensure_ascii=False,indent=2)+'\n').encode()
def install_tree(source, target):
    if target.exists(): raise RuntimeError('Release already exists: '+str(target))
    shutil.copytree(source, target, ignore=shutil.ignore_patterns('__pycache__','*.gz','*.zip','*.xz','local-*','synthetic_*','test_*'))
    for p in target.rglob('*'): p.chmod(0o755 if p.is_dir() else 0o644)
    target.chmod(0o755)

def main():
    if socket.gethostname() not in ('srv1772800','srv1772800.hstgr.cloud'): raise RuntimeError('Wrong host')
    if os.geteuid()!=0: raise RuntimeError('Existing administrator terminal required')
    if digest(SOURCE.read_bytes())!=PIN: raise RuntimeError('CLI source pin changed')
    if shutil.disk_usage('/').free < 512*1024*1024: raise RuntimeError('Insufficient staging space')
    with socket.socket() as s:
        if s.connect_ex(('127.0.0.1',18949))==0: raise RuntimeError('Port already used')
    manifest=json.loads((BUNDLE/'bundle-manifest.json').read_text())
    for name, expected in manifest['files'].items():
        p=BUNDLE/name
        if not p.resolve().is_relative_to(BUNDLE.resolve()) or digest(p.read_bytes())!=expected: raise RuntimeError('Bundle mismatch: '+name)
    STATE.mkdir(mode=0o700,exist_ok=True)
    stamp=datetime.datetime.now(datetime.timezone.utc).isoformat()
    receipt={'schema':'amnai.continuation-deploy/1','run_id':str(uuid.uuid4()),'host':socket.gethostname(),'started_at':stamp,'version':VERSION,'bundle_files':len(manifest['files']),'checks':{},'status':'STAGING'}
    original=NGINX.read_bytes(); portal_original=PORTAL.read_bytes()
    anchor='    include /etc/nginx/snippets/amnai-imtithal.conf;'
    if original.decode().count(anchor)!=1: raise RuntimeError('Expected one active HTTPS include anchor')
    if 'continuation-20261207' in portal_original.decode() or portal_original.decode().count('</div></main>')!=1: raise RuntimeError('Portal insertion anchor changed')
    if SNIPPET.exists(): raise RuntimeError('Scoped snippet already exists')
    write_new(STATE/'nginx-before.conf',original)
    write_new(STATE/'portal-before.html',portal_original)
    receipt['before']={'nginx_sha256':digest(original),'portal_sha256':digest(portal_original)}
    console=Path('/srv/amnai-research-console')/'releases'/VERSION
    fabric=Path('/srv/amnai-site-fabric')
    install_tree(BUNDLE/'research-console',console)
    install_tree(BUNDLE/'site-fabric',fabric)
    console.parent.chmod(0o755);console.parent.parent.chmod(0o755)
    engine=console.parent.parent/'engine'
    engine.mkdir(mode=0o755)
    shutil.copyfile(SOURCE,engine/'paired_contour_acb.py')
    (engine/'paired_contour_acb.py').chmod(0o644)
    shutil.copytree('/opt/amnai/venvs/arbspectruby-20261126',engine/'python',symlinks=True,ignore=shutil.ignore_patterns('__pycache__'))
    for parent, release in ((console.parent.parent,console),):
        link=parent/'current'
        if link.exists() or link.is_symlink(): raise RuntimeError('Current link already exists: '+str(link))
        link.symlink_to(release,target_is_directory=True)
    config={'source_sha256':PIN,'source_revision':'dadff7f810054cf9a2e70cfc9aeea2706c9ffa24','public_origin':'https://amnai.org'}
    write_new(Path('/etc/amnai-research-console.json'),json_bytes(config))
    unit=(console/'amnai-research-console.service').read_text()
    if 'CPUQuota=' not in unit: unit=unit.replace('MemoryMax=512M','MemoryMax=512M\nCPUQuota=100%')
    write_new(Path('/etc/systemd/system/amnai-research-console.service'),unit.encode())
    for name in ('amnai-site-fabric.service','amnai-site-fabric.timer'):
        write_new(Path('/etc/systemd/system')/name,(fabric/name).read_bytes())
    receipt['checks']['scientific_evidence_preparation']=json.loads(run(['/usr/bin/python3','-B',str(BUNDLE/'publish-support/prepare_evidence.py')]))
    receipt['checks']['cli_read_by_unprivileged_user']=run(['runuser','-u','nobody','--','/usr/bin/python3','-c',
        'from pathlib import Path;import hashlib;assert hashlib.sha256(Path('+repr(str(engine/'paired_contour_acb.py'))+').read_bytes()).hexdigest()=='+repr(PIN)+';print("PASS")']).strip()
    receipt['checks']['flint_import_by_unprivileged_user']=run(['runuser','-u','nobody','--',str(engine/'python/bin/python'),'-c','import flint;print("PASS",flint.__version__)']).strip()
    receipt['checks']['engine']={'original_path':str(SOURCE),'runtime_path':str(engine/'paired_contour_acb.py'),'sha256':digest((engine/'paired_contour_acb.py').read_bytes()),'python_source':'/opt/amnai/venvs/arbspectruby-20261126','python_runtime':str(engine/'python')}
    run(['systemctl','daemon-reload'])
    run(['systemctl','start','amnai-research-console.service'])
    receipt['checks']['console_active']=run(['systemctl','is-active','amnai-research-console.service']).strip()
    for attempt in range(10):
        try:
            with urlopen('http://127.0.0.1:18949/research/console/',timeout=2) as response:
                if response.status!=200: raise RuntimeError('Console HTTP readiness failed')
                break
        except OSError:
            if attempt==9: raise
            time.sleep(.2)
    receipt['checks']['console_http_ready']=True
    snippet=(console/'nginx-location.conf').read_text()+'''
location = /research/evidence { return 308 /research/evidence/; }
location ^~ /research/evidence/ {
    alias /srv/amnai-research-evidence/20261207-v1/;
    index index.html;
    autoindex off;
    charset utf-8;
    add_header Cache-Control "no-cache" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header Content-Security-Policy "default-src 'none'; style-src 'self' 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'" always;
    limit_except GET { deny all; }
}
location = /site-fabric { return 308 /site-fabric/; }
location = /site-fabric/ {
    alias /var/lib/amnai-site-fabric/public/;
    index index.html;
    autoindex off;
    default_type text/html;
    charset utf-8;
    add_header Cache-Control "no-cache" always;
    add_header X-Content-Type-Options "nosniff" always;
}
location = /site-fabric/index.html {
    alias /var/lib/amnai-site-fabric/public/index.html;
    default_type text/html;
    charset utf-8;
    add_header Cache-Control "no-cache" always;
    add_header X-Content-Type-Options "nosniff" always;
}
location = /site-fabric/graph.json {
    alias /var/lib/amnai-site-fabric/public/graph.json;
    default_type application/json;
    charset utf-8;
    add_header Cache-Control "no-store" always;
    add_header X-Content-Type-Options "nosniff" always;
}
location /site-fabric/ { return 404; }
'''
    write_new(SNIPPET,snippet.encode())
    include='    include '+str(SNIPPET)+';\n'
    text=original.decode()
    if NGINX.read_bytes()!=original: raise RuntimeError('Concurrent Nginx change; stop without overwriting it')
    NGINX.write_text(text.replace(anchor,include+anchor,1))
    try:
        run(['nginx','-t'])
        run(['systemctl','reload','nginx'])
    except Exception:
        NGINX.write_bytes(original)
        run(['nginx','-t'])
        run(['systemctl','reload','nginx'])
        raise
    run(['systemctl','enable','amnai-research-console.service'])
    links=[('/research/console/','الحساب البحثي','تكامل النواة المزدوجة','مدخلات كسرية وحساب Acb فعلي وإيصال مستقل.'),
      ('/research/evidence/','الأدلة','نتائج النفاثات وLi','الإصدارات والحالات وحدود النتائج وملفات التحقق.'),
      ('/imtithal/blog/','الجودة الصحية','مدونة امتثال','المدونة المنشورة ومواعيد المقالات القادمة.'),
      ('/site-fabric/','المسارات','نسيج صفحات AMNAI','روابط الصفحات وتغيراتها وبصماتها وحالة الوصول.'),
      ('/service-review/','الخدمات','مراجعة الخدمات الـ33','اتصال TCP والوظيفة والمصادقة والأدلة كل على حدة.'),
      ('/black-game/play/','اللعب','بطاقات Black Game','اختيار البطاقة ومتابعة الحالة وإيصال المحرك.'),
      ('/proof-arena/social/#society','المجتمع','مجتمع الندرة','مجلس الوكلاء وجولات Proof Arena.'),
      ('/humanos-demo/','الابتكار الصحي','HumanOS','عرض ببيانات اصطناعية؛ القياس الفيزيائي غير متحقق.')]
    cards=''.join('<a class="page-card" href="'+html.escape(u,quote=True)+'"><span class="card-top"><span class="tag">'+html.escape(tag)+'</span><span class="arrow" aria-hidden="true">↗</span></span><span class="card-name">'+html.escape(title)+'</span><span class="card-desc">'+html.escape(desc)+'</span><span class="card-foot">افتح الصفحة ←</span></a>' for u,tag,title,desc in links)
    section='<section class="directory-group research" id="continuation-20261207" aria-labelledby="group-continuation"><div class="group-heading"><div><span class="group-index">05 / المسار</span><h2 id="group-continuation">مساحات التشغيل والأدلة</h2><p>روابط الأعمال المتصلة ومخرجات البحث المحددة النطاق.</p></div><span class="group-count">08 صفحات</span></div><div class="cards">'+cards+'</div></section>'
    ptext=portal_original.decode()
    if ptext.count('<small>01 — 04</small>')==1:
        ptext=ptext.replace('<small>01 — 04</small>','<small>01 — 05</small>',1)
    if PORTAL.read_bytes()!=portal_original: raise RuntimeError('Concurrent portal change; stop without overwriting it')
    PORTAL.write_text(ptext.replace('</div></main>',section+'</div></main>',1))
    published=datetime.datetime.now(datetime.timezone.utc).isoformat()
    catalog={'schema':'amnai.research-catalog/1','updated_at':published,'items':[
       {'title':title,'description':desc,'status':'PUBLISHED','url':u,'links':[]} for u,tag,title,desc in links if u!='/research/console/']}
    (console/'catalog.json').write_bytes(json_bytes(catalog))
    public=Path('/var/lib/amnai-site-fabric/public');public.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(fabric/'index.html',public/'index.html')
    run(['systemctl','start','--no-block','amnai-site-fabric.service'])
    receipt.update(status='DEPLOYED_PENDING_ACCEPTANCE',finished_at=published,
      paths={'console':str(console),'existing_blog':'/opt/amnai/imtithal-blog','fabric':str(fabric),'evidence':'/srv/amnai-research-evidence/20261207-v1'},
      after={'nginx_sha256':digest(NGINX.read_bytes()),'portal_sha256':digest(PORTAL.read_bytes()),'snippet_sha256':digest(SNIPPET.read_bytes()),'catalog_sha256':digest((console/'catalog.json').read_bytes())})
    (STATE/'deploy.json').write_bytes(json_bytes(receipt))
    print(json.dumps({'status':receipt['status'],'run_id':receipt['run_id'],'paths':receipt['paths'],'checks':receipt['checks'],'receipt':str(STATE/'deploy.json')},ensure_ascii=False))

if __name__=='__main__':
    try: main()
    except Exception as exc:
        STATE.mkdir(mode=0o700,exist_ok=True)
        (STATE/'deploy-failure.json').write_bytes(json_bytes({'status':'FAILED','at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'error_type':type(exc).__name__,'error':str(exc)}))
        raise
