'use strict';
const $ = id => document.getElementById(id);
const base = new URL('./', location.href);
const presets = {
  single: {a:'3/8',gamma:'1/2',radius:'1/4',center_re:'1/2',center_im:'3/8'},
  empty: {a:'3/8',gamma:'1/2',radius:'1/4',center_re:'2',center_im:'1/3'},
  merged: {a:'0',gamma:'1/2',radius:'1/2',center_re:'1/2',center_im:'1/3'},
  contact: {a:'3/8',gamma:'1/2',radius:'3/4',center_re:'1/2',center_im:'3/8'}
};
let last = null;
const messages = {
  PASS:'اكتمل التكامل على الخادم. الحصر العددي يحقق شروط القبول مقارنة بمرجع البواقي.',
  REJECTED_POLE_ON_PATH:'رُفض هذا المسار لأنه يمر بقطب. أوقف البرنامج العملية قبل تقييم الدالة.',
  INCONCLUSIVE:'نُفّذت العملية، لكن الحصر العددي لم يحقق شروط القبول. النتيجة غير محسومة.',
  TIMEOUT:'توقفت العملية بعد بلوغ مهلة التنفيذ. لم يُعتمد تكامل لهذه المحاولة.',
  SOURCE_MISMATCH:'بصمة مصدر الحساب لا تطابق النسخة المثبتة. أُوقف اعتماد النتيجة.',
  BUSY:'عاملَا الحساب مشغولان الآن. أعد المحاولة بعد قليل.',
  RATE_LIMITED:'بلغت الخدمة حد الطلبات المؤقت. أعد المحاولة بعد قليل.',
  ORIGIN_REJECTED:'رُفض مصدر الطلب. افتح الصفحة من عنوان AMNAI المنشور.',
  INSUFFICIENT_STORAGE:'توقفت العملية لعدم توفر المساحة اللازمة لحفظ الأدلة.',
  EXECUTION_FAILED:'واجه برنامج الحساب خطأ تنفيذيًا. لم تُعتمد نتيجة لهذه المحاولة.',
  RECEIPT_STORAGE_FAILED:'تعذّر حفظ إيصال العملية. لا توجد نتيجة موثقة قابلة للتنزيل لهذه المحاولة.',
  CLI_INPUT_REJECTED:'رفض برنامج الحساب هذه المدخلات.',
  OUTPUT_LIMIT:'تجاوز خرج برنامج الحساب الحد المسموح. لم تُعتمد النتيجة.'
};
function status(value) {
  $('status').textContent = value;
  $('status').className = 'badge ' + (value === 'PASS' ? 'good' : ['RUNNING','INCONCLUSIVE','BUSY','RATE_LIMITED'].includes(value) ? 'warn' : value === 'NOT_RUN' ? '' : 'bad');
}
function detail(label, value) {
  const dt = document.createElement('dt'), dd = document.createElement('dd');
  dt.textContent = label; dd.textContent = typeof value === 'string' ? value : JSON.stringify(value);
  $('details').append(dt, dd);
}
function receiptURL(value) {
  const url = new URL(value, location.origin);
  if (url.origin !== location.origin || !url.pathname.startsWith('/research/console/receipt/')) throw new Error('INVALID_RECEIPT_URL');
  return url;
}
document.querySelectorAll('[data-preset]').forEach(button => button.addEventListener('click', () => {
  Object.entries(presets[button.dataset.preset]).forEach(([key,value]) => $(key).value = value);
  $('message').textContent = 'تم اختيار المدخلات. اضغط تنفيذ الحساب لبدء طلب جديد على الخادم.';
}));
$('form').addEventListener('submit', async event => {
  event.preventDefault();
  if ($('run').disabled) return;
  const payload = Object.fromEntries(['a','gamma','radius','center_re','center_im'].map(key=>[key,$(key).value.trim()]));
  payload.bits = Number($('bits').value);
  last = null; $('results').hidden = true; $('download-state').textContent = '';
  $('run').disabled = true; status('RUNNING');
  $('message').textContent = 'أُرسل الطلب. بانتظار خرج الحساب وإيصال التنفيذ من VPS8…';
  try {
    const response = await fetch(new URL('api/contour', base), {method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    const data = await response.json();
    status(data.status || 'EXECUTION_FAILED');
    $('message').textContent = messages[data.status] || 'لم يقبل الخادم الطلب. راجع القيم الكسرية والدقة الموضحة ثم أعد المحاولة.';
    if (data.receipt && data.request_id && data.receipt_sha256) {
      last = data; const record=data.receipt, result=record.result || {};
      $('display').textContent = result.display || (data.status === 'REJECTED_POLE_ON_PATH' ? 'REJECTED_POLE_ON_PATH · evaluations = 0' : 'لا يوجد حصر عددي معتمد.');
      $('expected').textContent = result.expected || '—';
      $('evaluations').textContent = result.evaluations ?? '—';
      $('duration').textContent = record.execution.duration_seconds ?? '—';
      $('request-id').textContent = data.request_id;
      $('details').replaceChildren();
      detail('الحدود الدقيقة للجزء الحقيقي', result.real_bounds ?? null);
      detail('الحدود الدقيقة للجزء التخيلي', result.imag_bounds ?? null);
      detail('بصمة المدخلات', record.input_sha256);
      detail('بصمة المصدر قبل التنفيذ', record.source.sha256_before ?? null);
      detail('بصمة المصدر بعد التنفيذ', record.source.sha256_after ?? null);
      detail('بصمة stdout الخام', record.execution.stdout_sha256);
      detail('بصمة النتيجة المنسقة', record.result_sha256);
      detail('بصمة ملف الإيصال', data.receipt_sha256);
      detail('وقت البداية', record.started_at);
      detail('وقت النهاية', record.finished_at);
      $('receipt-link').href = receiptURL(data.receipt_url).href;
      $('raw').textContent = JSON.stringify(data, null, 2);
      $('results').hidden = false;
    }
  } catch (error) {
    status('CONNECTION_ERROR');
    $('message').textContent = 'تعذّر استلام استجابة سليمة. قد يكون الطلب بدأ على الخادم؛ لم تُعرض نتيجة أو نجاح دون إيصال.';
  } finally { $('run').disabled=false; }
});
$('download').addEventListener('click', async () => {
  if (!last) return;
  $('download').disabled=true; $('download-state').textContent='تجري مطابقة بايتات الإيصال مع بصمته…';
  try {
    const response=await fetch(receiptURL(last.receipt_url),{credentials:'same-origin'});
    if (!response.ok) throw new Error('RECEIPT_FETCH_FAILED');
    const bytes=await response.arrayBuffer();
    const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),v=>v.toString(16).padStart(2,'0')).join('');
    const record=JSON.parse(new TextDecoder().decode(bytes));
    if (digest!==last.receipt_sha256 || digest!==response.headers.get('X-Content-SHA256') || record.request_id!==last.request_id) throw new Error('RECEIPT_MISMATCH');
    const url=URL.createObjectURL(new Blob([bytes],{type:'application/json'}));
    const anchor=document.createElement('a'); anchor.href=url; anchor.download='amnai-contour-'+last.request_id+'.json'; document.body.append(anchor); anchor.click(); anchor.remove();
    setTimeout(()=>URL.revokeObjectURL(url),30000);
    $('download-state').textContent='تطابقت البايتات وبصمة SHA-256 ومعرّف الطلب. الإيصال جاهز للحفظ.';
  } catch (error) { $('download-state').textContent='تعذّر التحقق من الإيصال؛ لم يُنزّل ملف غير مطابق.'; }
  finally { $('download').disabled=false; }
});
function safeLink(raw) {
  if (typeof raw!=='string') return null;
  try { const url=new URL(raw,location.origin); return url.protocol==='https:'&&!url.username&&!url.password ? url : null; } catch { return null; }
}
async function catalog() {
  try {
    const response=await fetch(new URL('catalog.json',base)); if(!response.ok) throw new Error('CATALOG_UNAVAILABLE');
    const data=await response.json();
    if(data.updated_at) $('catalog-time').textContent='تحديث السجل: '+data.updated_at;
    const items=Array.isArray(data.items)?data.items:[];
    if(!items.length) {const p=document.createElement('p');p.className='catalog-empty';p.textContent='لا توجد بطاقات في سجل النشر الحالي.';$('catalog').append(p);return;}
    items.forEach(item=>{
      const card=document.createElement('article');card.className='card';
      const state=document.createElement('div');state.className='card-state';state.textContent=item.status || 'EVIDENCE_REFERENCE';
      const title=document.createElement('h3');title.textContent=item.title || 'مرجع بحثي';
      const desc=document.createElement('p');desc.textContent=item.description || '';
      card.append(state,title,desc);
      const links=[...(item.url?[{label:'فتح الوحدة ↗',url:item.url}]:[]),...(Array.isArray(item.links)?item.links:[])];
      links.forEach(link=>{const url=safeLink(link.url);if(!url)return;const a=document.createElement('a');a.href=url.href;a.textContent=link.label || 'الدليل';a.rel='noopener noreferrer';card.append(a);});
      $('catalog').append(card);
    });
  } catch {const p=document.createElement('p');p.className='catalog-empty';p.textContent='تعذّر تحميل سجل النتائج المرتبطة.';$('catalog').append(p);}
}
catalog();
