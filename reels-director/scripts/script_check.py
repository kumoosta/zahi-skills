#!/usr/bin/env python3
"""فاحص سكربت الفيديو القصير (مخرج الريلز · زاهي ستوديو).

يقرأ سكربت (نص الكلام المنطوق) ويعطي درجة من ١٠٠ مع ملاحظات محددة.
الاستخدام:
  python3 script_check.py script.txt [--seconds 45] [--wps 2.0] [--json]

السطور اللي تبدأ بـ # أو [شاشة] أو [لقطة] تنحسب ملاحظات إخراج وما تدخل في الكلام.
"""
import re, sys, json, argparse

AR_DIGITS = '٠١٢٣٤٥٦٧٨٩'
OPENERS = ['السلام عليكم', 'هلا والله', 'أهلا', 'اهلا', 'مرحبا', 'حياكم', 'اليوم بتكلم', 'اليوم راح',
           'اليوم بنتكلم', 'في هذا الفيديو', 'في هالفيديو', 'بهالفيديو', 'قبل ما نبدأ', 'خلونا نبدأ', 'معكم']
WEAK_LINKS = ['وبعدين', 'وبعد كذا', 'وبعدها', 'ثم ']
PIVOTS = ['بس ', 'لكن', 'عشان كذا', 'المشكلة', 'الفرق', 'والسبب', 'السر', 'المفاجأة', 'بدل ما', 'مو ', 'والأهم', 'وإذا عندك', 'وفوق كذا', 'حتى ']
LOSS = ['يمسح', 'بيمسح', 'يضيع', 'ضيّع', 'تخسر', 'خسرت', 'راح', 'راحت', 'يتعطل', 'تعطل', 'يطلع لك', 'غلط', 'لا تسوي', 'لا ت']
DEFINE = re.compile(r'^\S+(\s\S+)?\s(هي|هو|يعني)\s')
QWORDS = ('هل ', 'وش ', 'ليش ', 'كيف ', 'متى ', 'مين ', 'عندك ', 'تبي ', 'تبغى ', 'سويت ', 'قريت ', 'تكتب ', 'جربت ', 'تدري ')
PROOF = ['جربنا', 'جربناها', 'جرّبنا', 'جرّبناها', 'النتيجة', 'صارت', 'طلع', 'طلعت', 'كانت', 'قبل', 'بعد']
CTA = {'comment': ['اكتب', 'علّق', 'علق', 'قول لي', 'قل لي', 'التعليقات'], 'save': ['احفظ', 'خزّن'],
       'send': ['أرسله ل', 'ارسله ل', 'أرسلها ل', 'ارسلها ل', 'شاركه', 'شارك الفيديو', 'منشن'], 'follow': ['تابع', 'تابعني', 'لايك', 'اشترك']}
CONCRETE = re.compile(r'[0-9%٪' + AR_DIGITS + r']|؟|\?|«|لا ')
NUMBER = re.compile(r'(أكثر من|أقل من|حوالي|تقريبًا)?\s*[0-9' + AR_DIGITS + r'][0-9' + AR_DIGITS + r'.,٬٫]*\s*(٪|%|ألف|مليون|نجمة|ريال|دقيقة|ثانية|يوم|سنة)?')
NUM_WORDS = ['ألف', 'مليون', 'مية', 'مئة', 'سبعطعش', 'عشرين', 'ثلاثين', 'أربعين', 'خمسين', 'ستين', 'سبعين', 'ثمانين', 'تسعين']


def speech_lines(text):
    out = []
    for l in text.splitlines():
        s = l.strip()
        if not s or s.startswith('#') or s.startswith('[') or s.startswith('('):
            continue
        s = re.sub(r'^\s*[\d٠-٩:.\-–]+\s*[|:\-–]\s*', '', s)  # timestamps like 0:03 |
        out.append(s)
    return out


def sentences(text):
    parts = re.split(r'[.!؟?\n،]+|…', text)
    return [p.strip() for p in parts if len(p.split()) >= 1]


def check(text, seconds=None, wps=2.0):
    lines = speech_lines(text)
    body = ' '.join(lines)
    words = body.split()
    n = len(words)
    sents = sentences('\n'.join(lines))
    first = re.split(r'[.!؟?]', lines[0])[0].strip() if lines else ''
    if len(first.split()) < 3 and len(lines) > 1:  # هوك مقسوم على سطرين
        first = first + ' ' + re.split(r'[.!؟?]', lines[1])[0].strip()
    hook = first
    hook_q = bool(lines) and bool(re.match(r'^[^.!؟?]*[؟?]', lines[0]))
    tail = ' '.join(words[int(n * 0.8):])
    score, notes, items = 0, [], []

    def add(name, pts, ok, msg_ok, msg_bad):
        nonlocal score
        if ok: score += pts
        items.append({'check': name, 'points': pts if ok else 0, 'of': pts, 'ok': ok, 'note': msg_ok if ok else msg_bad})

    hw = len(hook.split())
    add('الهوك قصير', 15, 0 < hw <= 12, f'أول جملة {hw} كلمات', f'أول جملة {hw} كلمة. خلّها ١٢ أو أقل، وتنقال في ثانيتين إلى ثلاث')
    opener = next((o for o in OPENERS if o in ' '.join(words[:12])), None)
    add('بدون مقدمة', 10, opener is None, 'يدخل في الموضوع من أول كلمة', f'يبدأ بمقدمة («{opener}»). احذفها وابدأ بالهوك')
    defin = bool(DEFINE.search(hook))
    concrete = hook_q or bool(CONCRETE.search(hook)) or any(p in hook + ' ' for p in PIVOTS) or hook.startswith(QWORDS) or any(w in hook for w in LOSS)
    add('هوك محدد', 10, concrete and not defin,
        'الهوك فيه سؤال أو رقم أو خسارة أو تناقض',
        'الهوك يبدأ بتعريف («… هي …»). ابدأ بالنتيجة أو الخسارة أو سؤال' if defin else 'الهوك عام. حط سؤال، أو رقم، أو خسارة، أو «بس…»')
    est = n / wps
    if seconds:
        ok = abs(est - seconds) <= seconds * 0.15
        add('الطول مناسب', 15, ok, f'{n} كلمة ≈ {est:.0f} ثانية (الهدف {seconds})',
            f'{n} كلمة ≈ {est:.0f} ثانية والهدف {seconds}. ' + (f'احذف حوالي {int(n - seconds * wps)} كلمة' if est > seconds else f'تقدر تضيف حوالي {int(seconds * wps - n)} كلمة'))
    else:
        add('الطول مناسب', 15, est <= 60, f'{n} كلمة ≈ {est:.0f} ثانية', f'{n} كلمة ≈ {est:.0f} ثانية، أطول من دقيقة')
    weak = sum(body.count(w) for w in WEAK_LINKS)
    add('روابط قوية', 5, weak <= 1, 'ما فيه «وبعدين» كثير', f'«وبعدين/ثم» تكررت {weak} مرات. استبدلها بـ«بس» أو «عشان كذا»، أو احذف الجملة اللي ما تضيف')
    mid = ' '.join(words[int(n * 0.2):int(n * 0.8)])
    piv = [p.strip() for p in PIVOTS if p in mid + ' ']
    add('تصعيد في النص', 10, bool(piv), 'فيه نقطة تقلب الانتباه في النص (' + '، '.join(piv[:3]) + ')',
        'النص يمشي على وتيرة وحدة. حط جملة تشد مرة ثانية في النص: «بس الأهم…» أو «والمشكلة…»')
    proof = [p for p in PROOF if p in body]
    add('نتيجة ظاهرة', 10, bool(proof) or bool(re.search('[0-9' + AR_DIGITS + ']', body)),
        'فيه تجربة أو نتيجة', 'ما فيه دليل. قل وش صار لما جربت: قبل وبعد، أو رقم من التجربة')
    kinds = [k for k, vs in CTA.items() if any(v in body for v in vs)]
    tail_cta = any(v in tail for vs in CTA.values() for v in vs)
    add('دعوة وحدة في الآخر', 15, tail_cta and len(kinds) == 1,
        f'دعوة وحدة ({kinds[0] if kinds else ""}) في الآخر',
        'لازم دعوة وحدة واضحة في آخر الفيديو' if not tail_cta else f'فيه أكثر من نوع دعوة ({"، ".join(kinds)}). خلّها وحدة')
    avg = n / max(1, len(sents))
    add('جمل قصيرة', 10, avg <= 12, f'متوسط الجملة {avg:.0f} كلمات', f'متوسط الجملة {avg:.0f} كلمة. قسّمها، الكلام المنطوق يبيله جمل قصيرة')

    claims = []
    for s in sents:
        if NUMBER.search(s) and re.search('[0-9' + AR_DIGITS + ']', s) or any(w in s for w in NUM_WORDS) or 'نجمة' in s or 'أول' in s and 'في العالم' in s:
            claims.append(s)
    return {'score': score, 'words': n, 'seconds_est': round(est, 1), 'hook': hook, 'checks': items,
            'verify': claims}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('file'); ap.add_argument('--seconds', type=float); ap.add_argument('--wps', type=float, default=2.0)
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    r = check(open(a.file, encoding='utf-8').read(), a.seconds, a.wps)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1)); return
    print(f"الدرجة: {r['score']}/100   ·   {r['words']} كلمة ≈ {r['seconds_est']} ثانية")
    print(f"الهوك: {r['hook']}")
    for c in r['checks']:
        print(f"  {'✅' if c['ok'] else '❌'} {c['check']} ({c['points']}/{c['of']}): {c['note']}")
    if r['verify']:
        print('تحقق قبل التسجيل (أرقام وادعاءات):')
        for s in r['verify']:
            print('  •', s)


if __name__ == '__main__':
    main()
