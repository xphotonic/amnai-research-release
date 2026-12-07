#!/usr/bin/env python3
"""Verify and publish selected existing VPS8 evidence; performs no new simulation or proof run."""
import csv
import hashlib
import html
import io
import json
import os
import re
from datetime import datetime, timezone
from decimal import Decimal, localcontext
from pathlib import Path

DEST = Path('/srv/amnai-research-evidence/20261207-v1')
MICRO = Path('/srv/amnai-microjet-bench-20261207-Auu6oN/fixed-sweep-r2-EyIirJ')
README = Path('/opt/amnai/continuation-bundle/inventory-simulation/README_MICROJET_FIXED_SWEEP_R2_AR.md')
ARB = Path('/opt/amnai/isolated/li-tail-after-2000-v1/runs/9d9d806f-0d62-48a0-9a96-3b9866f426fa')
LEAN = Path('/opt/amnai/isolated/li-tail-lean-2000-v1/verified-runs/f5010829-1adc-448a-8077-0a2b26961f0d/receipt.json')
SOURCE_SHA = 'b889b1bc010c86e9a33481e20d47ee6196f3dca4affc4d299bc6e2c2af455b64'
ARB_SHA = '84cdb4fe4b609319f23e7c6661f9fcd93eb9db185d6b0f839cc7a09ac31e5807'
ARB_RESULT_SHA = '7d2afa14f77b151902d7a247da7a290ae637be079a10e8bcb8b70be1edc43655'
LEAN_RESULT_SHA = '38cad284c83c5117d60f79bb6e661822acc5d9dca850657ff31c2ae5bc66168a'
PROFILES = ['reference', 'fine_trim', 'force_led', 'torque_led', 'alternating', 'sustained']
ANGLES = [10, 15, 25, 35, 45, 55]
escape = lambda x: html.escape(str(x), quote=True)
sha = lambda raw: hashlib.sha256(raw).hexdigest()
canonical = lambda value: (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def require(condition, explanation):
    if not condition:
        raise ValueError(explanation)


def checked_files(folder):
    raw = (folder/'receipt.json').read_bytes()
    receipt = json.loads(raw)
    require(receipt['version'] == 'fixed-adaptive-sweep-r2', 'wrong microjet version')
    require(receipt['source_sha256'] == SOURCE_SHA, 'wrong microjet source pin')
    require(receipt['rows'] == 864 and receipt['cells'] == 36, 'wrong microjet receipt counts')
    require(receipt['budgets'] == {'total_thrust_N': 1.0, 'scalar_impulse_Ns': 4.0}, 'wrong microjet budgets')
    require(receipt['angles'] == ANGLES and receipt['profiles'] == PROFILES, 'wrong angle/profile presets')
    require(receipt['dt_s'] == .05 and receipt['duration_s'] == 12, 'wrong simulation time settings')
    outputs = {}
    require(isinstance(receipt['files'], dict) and receipt['files'], 'missing output manifest')
    for name, reference in receipt['files'].items():
        require(isinstance(name, str) and Path(name).name == name, 'unexpected manifest path')
        digest = reference if isinstance(reference, str) else reference['sha256']
        require(re.fullmatch(r'[0-9a-f]{64}', digest), 'malformed digest')
        data = (folder/name).read_bytes()
        require(sha(data) == digest, 'microjet output digest mismatch: ' + name)
        outputs[name] = data
    return raw, receipt, outputs


def table(headers, rows):
    return '<div class="scroll"><table><thead><tr>' + ''.join('<th>'+escape(h)+'</th>' for h in headers) + '</tr></thead><tbody>' + ''.join('<tr>'+''.join('<td>'+escape(v)+'</td>' for v in row)+'</tr>' for row in rows) + '</tbody></table></div>'


def page(title, content, nested=True):
    css = '../style.css' if nested else 'style.css'
    return ('<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+escape(title)+' | AMNAI</title><link rel="stylesheet" href="'+css+'"></head><body><header><a href="https://amnai.org/">AMNAI</a><a href="/research/console/">مختبر الحساب</a><a href="/research/evidence/">سجل الأدلة</a></header><main><p class="eyebrow">أدلة بحثية محفوظة · إعداد العرض AMNAI.org</p><h1>'+escape(title)+'</h1>'+content+'</main><footer>AMNAI.org · فحص سلامة ملفات ونشر نتائج سابقة؛ لا تشغيل حسابي أو برهان جديد ضمن هذا التحضير.</footer></body></html>').encode()


def links(items):
    return '<nav>' + ''.join('<a download href="'+escape(path)+'">'+escape(label)+'</a>' for label, path in items) + '</nav>'


def approx(dyadic):
    require(isinstance(dyadic, list) and len(dyadic) == 2 and isinstance(dyadic[0], str) and re.fullmatch(r'-?\d+', dyadic[0]) and type(dyadic[1]) is int, 'invalid exact dyadic')
    with localcontext() as context:
        context.prec = 45
        return format(Decimal(dyadic[0]) * Decimal(2) ** dyadic[1], '.15g')


def interval(value):
    require(isinstance(value, list) and len(value) == 2, 'invalid interval')
    return '[' + approx(value[0]) + ', ' + approx(value[1]) + ']'


def main():
    primary_raw, primary, first = checked_files(MICRO/'primary')
    replay_raw, replay, second = checked_files(MICRO/'replay')
    require(sha((MICRO/'sweep.py').read_bytes()) == SOURCE_SHA, 'live microjet source changed')
    require(first.keys() == second.keys() and all(first[name] == second[name] for name in first), 'microjet replay bytes differ')
    require(sha(first['cases.csv']) == '9193fad56b2d09f1302b831e3837dfaba9441a186a24ceb6cc320d98fc083f01', 'wrong cases dataset')
    require(sha(first['decisions.csv']) == 'e5be6f4d717e91dfd4985b6c97b5035fd84c1e7fff1c04679a4642547dc1eaac', 'wrong decision dataset')
    cases = list(csv.DictReader(io.StringIO(first['cases.csv'].decode())))
    decisions = list(csv.DictReader(io.StringIO(first['decisions.csv'].decode())))
    require(len(cases) == 864 and len(decisions) == 36, 'actual CSV counts disagree')
    require(all(Decimal('0') <= Decimal(row['impulse_Ns']) <= Decimal('4.000000000001') for row in cases), 'recorded impulse outside cap')
    require({(row['maneuver'], Decimal(row['angle_deg'])) for row in decisions} == {(p, Decimal(a)) for p in PROFILES for a in ANGLES}, 'missing or duplicate decision cell')
    ordered = sorted(decisions, key=lambda row: (PROFILES.index(row['maneuver']), Decimal(row['angle_deg'])))
    columns = ['maneuver','angle_deg','pass16','pass64','winF','winT','winBoth','median_F16_pct','median_T16_pct','median_F64_pct','median_T64_pct']
    outputs = {'microjet/receipt.json': primary_raw, 'microjet/cases.csv': first['cases.csv'], 'microjet/decisions.csv': first['decisions.csv'], 'microjet/README_AR.md': README.read_bytes()}
    micro_content = '<p>الإصدار <code>fixed-adaptive-sweep-r2</code>، نتائج تشغيل VPS8 السابقة في 7 ديسمبر 2026. قورنت هندستا 16 و64 نفاثة ضمن قانون التكيف نفسه: 6 زوايا × 6 مناورات × 6 اتجاهات، وحساسية المحلل عند 70 و140 تكرارًا. البيانات: 864 صفًا و36 خلية قرار.</p><section><h2>ما الذي تثبته المقارنة؟</h2><p>حد الدفع المشترك 1 نيوتن، وميزانية الدفع المتكامل 4 نيوتن·ثانية، لمدة 12 ثانية. تساوي الحد المسموح لا يثبت تساوي الاستهلاك الفعلي أو كتلة الغاز أو الطاقة. طبقة البيروفسكايت–السيليكون نموذج مختزل غير معاير على عينة مادية. هذه نتائج محاكاة؛ <code>physical_measurement=false</code>.</p><p>فحص التحضير الحالي طابق بصمات كل ملفات الإيصال في primary وreplay، ثم تحقق من تطابق بايتاتها. لم يُعد تشغيل المحاكاة.</p></section>'
    micro_content += links([('إيصال التشغيل الأصلي','receipt.json'),('جميع الحالات CSV','cases.csv'),('جدول القرارات CSV','decisions.csv'),('المنهج والقيود','README_AR.md')])
    micro_content += '<h2>جدول الزوايا والمناورات</h2><p>الأعمدة pass16 وpass64 وwinF وwinT وwinBoth معروضة كما أخرجها المشغّل. تفسير معايير النجاح والتفوق في ملف المنهج؛ لا تمثل الأعداد شهادات أداء عتادي. أعمدة median هي نسب خطأ التتبع الوسيطة.</p>' + table(columns, [[row[key] for key in columns] for row in ordered])
    micro_content += '<p>معرّف الحزمة: <code>'+escape(MICRO.name)+'</code><br>بصمة مصدر الحساب: <code>'+SOURCE_SHA+'</code></p>'
    outputs['microjet/index.html'] = page('مقارنة 16 و64 نفاثة', micro_content)

    arb_raw, result_raw, lean_raw = (ARB/'receipt.json').read_bytes(), (ARB/'result.json').read_bytes(), LEAN.read_bytes()
    require(sha(arb_raw) == ARB_SHA and sha(result_raw) == ARB_RESULT_SHA, 'pinned Arb bytes differ')
    arb, result, lean = json.loads(arb_raw), json.loads(result_raw), json.loads(lean_raw)
    require(arb['status'] == lean['status'] == 'VERIFIED', 'unverified parent receipt')
    require(arb['result_sha256'] == ARB_RESULT_SHA and arb['result'] == result, 'Arb result linkage failed')
    require(sha(canonical(lean['result'])) == lean['result_sha256'] == LEAN_RESULT_SHA, 'Lean result digest failed')
    require(lean['result']['arb_receipt_sha256'] == ARB_SHA and lean['result']['arb_result_sha256'] == ARB_RESULT_SHA, 'Lean-to-Arb linkage failed')
    require(lean['result']['global_RH_assumed'] is False and result['main_bound_assumes_RH'] is False, 'unexpected RH assumption')
    require(result['cut']['H_integer'] == 2516 and result['cut']['N_H'] == 2000 and result['prefix']['count'] == 2000, 'wrong cutoff')
    require(result['dyadic_format'] == '[integer string, exponent of 2]' and [row['n'] for row in result['rows']] == [1,2,4,8], 'wrong result schema/orders')
    require(lean['utc'].startswith('2026-12-06') and all(value['returncode'] == 0 for value in lean['files'].values()), 'unexpected Lean verification metadata')
    outputs.update({'li-tail/arb-receipt.json': arb_raw, 'li-tail/arb-result.json': result_raw, 'li-tail/lean-receipt.json': lean_raw})
    rows = [[row['n'], approx(row['prefix_arithmetic_halfwidth_upper']), approx(row['prefix_location_abs_upper']), interval(row['unconditional_tail_interval']), interval(row['full_lambda_unconditional_interval']), approx(row['RH_only_simple_tail_upper'])] for row in result['rows']]
    li_content = '<p>نتائج التحقق السابق على VPS8 بتاريخ <strong>6 ديسمبر 2026</strong>. القطع في الفجوة عند H=2516 بعد 2000 صفر موجب مع احتساب التعددية، والرتب 1 و2 و4 و8. هذا النشر يطابق ملفات Arb وروابط إيصال Lean المحفوظ؛ لم يُشغّل Lean أو Arb من جديد.</p><section><h2>حدود الإثبات</h2><p>برهان Lean شرطي بالمقدمات المسجلة: حد Brent–Platt–Trudgian للعد، وبناء انعكاس الأصفار الحافظ للارتفاع والرتبة، والمدخل N(2516)=2000، والتقييمات العددية الموجهة لـM وE. الصيغة الرئيسية لا تفترض RH العالمي؛ عمود الحد الاختياري الأخير مشروط به. <strong>فرضية ريمان غير مثبتة.</strong></p><p>خطأ الحساب، وعدم يقين مواقع أصفار الجزء المحدود، وحد الذيل مفصولة في الجدول. عرض الأرقام أدناه تقريب عشري حتى 15 رقمًا معنويًا؛ الأطراف الثنائية الدقيقة محفوظة دون تعديل في JSON.</p></section>'
    li_content += links([('نتيجة Arb الدقيقة','arb-result.json'),('إيصال Arb الأصلي','arb-receipt.json'),('إيصال Lean المرتبط','lean-receipt.json')])
    li_content += table(['n','نصف عرض خطأ الحساب ≈','عدم يقين المواقع ≈','حصر الذيل الرئيسي ≈','حصر λ الكامل ≈','حد اختياري مشروط بـRH ≈'], rows)
    li_content += '<p>هوية تشغيل Arb: <code>'+escape(arb['run_id'])+'</code><br>هوية تشغيل Lean: <code>'+escape(lean['run_id'])+'</code><br>وقت تحقق Lean السابق: <code>'+escape(lean['utc'])+'</code></p>'
    outputs['li-tail/index.html'] = page('حد ذيل معاملات Li', li_content)
    outputs['index.html'] = page('سجل الأدلة البحثية', '<p>نتائج سابقة مرتبطة بملفاتها الأصلية، مع فحص جديد لسلامة البايتات وروابط الإيصالات. هذا التحضير للنشر لا يعادل تنفيذ التجارب من جديد.</p><section><h2><a href="microjet/">مقارنة 16 و64 نفاثة</a></h2><p>864 صفًا و36 خلية قرار؛ حدود دفع مشتركة مع فصل المحاكاة عن القياس.</p></section><section><h2><a href="li-tail/">حد ذيل معاملات Li</a></h2><p>الرتب 1 و2 و4 و8، مع ربط إيصال Arb ببرهان Lean الشرطي.</p></section><p><a href="manifest.json">بيان ملفات النشر وبصماتها</a></p>', nested=False)
    outputs['style.css'] = b'body{margin:0;background:#100d17;color:#eee8f5;font:16px/1.9 system-ui,sans-serif}header,main,footer{max-width:1180px;margin:auto;padding:24px}header{display:flex;gap:24px;border-bottom:1px solid #3a2b49}a{color:#c9a2f3}h1{font-size:clamp(28px,5vw,44px);line-height:1.4}h2{font-size:23px}.eyebrow{color:#b693db;font-size:12px}section{padding:22px;background:#1c1526;border:1px solid #3c2d4b;border-radius:14px;margin:22px 0}nav{display:flex;gap:12px;flex-wrap:wrap;margin:25px 0}nav a{padding:8px 13px;border:1px solid #76518f;border-radius:8px;font-size:13px}.scroll{overflow:auto;border:1px solid #4a355c;border-radius:10px}table{border-collapse:collapse;width:100%;font-size:12px}th,td{padding:12px;border-bottom:1px solid #35283f;text-align:center;white-space:nowrap}th{background:#2c2038}td{direction:ltr}code{direction:ltr;display:inline-block;overflow-wrap:anywhere;max-width:100%;font-size:12px}footer{font-size:12px;color:#b19bbf}p{overflow-wrap:anywhere}@media(max-width:600px){header,main,footer{padding:17px}header{gap:13px;font-size:12px}section{padding:16px}}'
    manifest_path = DEST/'manifest.json'
    prior = json.loads(manifest_path.read_bytes()) if manifest_path.exists() else {}
    manifest = {'schema':'amnai.research-evidence-publication/1','prepared_at':prior.get('prepared_at',datetime.now(timezone.utc).isoformat()),'author':'AMNAI.org','source_preparation':'PASS','new_simulation_run':False,'new_lean_run':False,'physical_measurement':False,
                'microjet':{'source_id':MICRO.name,'source_directory':str(MICRO),'version':primary['version'],'source_sha256':SOURCE_SHA,'primary_receipt_sha256':sha(primary_raw),'replay_receipt_sha256':sha(replay_raw),'replay_files_identical':True,'verified_output_files':len(first),'rows':864,'decision_rows':36,'budgets':primary['budgets']},
                'li':{'arb_run_id':arb['run_id'],'lean_run_id':lean['run_id'],'prior_lean_verification_utc':lean['utc'],'arb_receipt_sha256':ARB_SHA,'arb_result_sha256':ARB_RESULT_SHA,'lean_receipt_sha256':sha(lean_raw),'lean_result_sha256':LEAN_RESULT_SHA,'formal_status':'CONDITIONAL_ON_DECLARED_INPUTS','RH':'NOT_PROVED'},
                'files':{name:{'sha256':sha(raw),'bytes':len(raw)} for name,raw in sorted(outputs.items())}}
    outputs['manifest.json'] = canonical(manifest)
    # Preflight every destination before writing any file; never replace differing data.
    for name, raw in outputs.items():
        target = DEST/name
        require(not target.exists() or target.is_file() and target.read_bytes() == raw, 'destination already exists with different bytes: '+str(target))
    copied = 0
    for name, raw in outputs.items():
        target = DEST/name
        if not target.exists():
            target.parent.mkdir(parents=True,exist_ok=True,mode=0o755)
            with target.open('xb') as file:
                file.write(raw)
            os.chmod(target,0o644)
            copied += 1
        require(sha(target.read_bytes()) == sha(raw), 'post-copy digest mismatch')
    summary = {'status':'PREPARED','source_preparation':'PASS','destination':str(DEST),'copied':copied,'unchanged':len(outputs)-copied,'files':len(outputs),'microjet_rows':864,'decision_rows':36,'li_orders':[1,2,4,8],'new_compute':False,'manifest_sha256':sha(outputs['manifest.json']),'raw_hashes':{'cases.csv':sha(first['cases.csv']),'arb-receipt.json':ARB_SHA,'lean-receipt.json':sha(lean_raw)}}
    rendered = json.dumps(summary,separators=(',',':'))
    require(len(rendered.encode()) <= 1500, 'summary exceeds output budget')
    print(rendered)


if __name__ == '__main__':
    main()
