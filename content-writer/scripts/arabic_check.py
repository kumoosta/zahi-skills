#!/usr/bin/env python3
"""فاحص سريع للأخطاء العربية الشائعة (زاهي ستوديو · كاتب المحتوى).

يلقط الأخطاء الآلية الواضحة فقط: همزات شائعة، صيغ تفضيل مخترعة، ألف مقصورة، تاء مربوطة
مكتوبة هاء، علامات ترقيم لاتينية، تكرار، جمل طويلة، وعبارات النص الآلي.
ما يغني عن القراءة: النحو ومطابقة الصفة والأعداد ووضوح الضمائر تحتاج مراجعة بشرية.

الاستخدام:
  python3 arabic_check.py النص.txt
  python3 arabic_check.py النص.txt --json
  echo "نص" | python3 arabic_check.py -
"""
import re, sys, json, argparse

AR = r'[ء-ي٠-٩ـً-ْ]'
TASHKEEL = re.compile(r'[ً-ْـ]')

# كلمة كاملة ← التصحيح
HAMZA = {
    'الى': 'إلى', 'اذا': 'إذا', 'او': 'أو', 'انت': 'أنت', 'انتي': 'أنتِ', 'انتم': 'أنتم', 'انا': 'أنا',
    'اي': 'أي', 'ايضا': 'أيضًا', 'الان': 'الآن', 'اول': 'أول', 'اخر': 'آخر', 'احد': 'أحد', 'امس': 'أمس',
    'اكثر': 'أكثر', 'اقل': 'أقل', 'افضل': 'أفضل', 'احسن': 'أحسن', 'اكبر': 'أكبر', 'اصغر': 'أصغر',
    'اسرع': 'أسرع', 'ابعد': 'أبعد', 'اقرب': 'أقرب', 'اغلى': 'أغلى', 'ارخص': 'أرخص', 'اسهل': 'أسهل', 'اقوى': 'أقوى', 'اجمل': 'أجمل', 'اهم': 'أهم', 'ابدا': 'أبدًا',
    'اين': 'أين', 'ايش': 'إيش', 'اذن': 'إذن', 'ارسل': 'أرسل', 'اكمل': 'أكمل', 'اطلب': 'اطلب',
    'مسئول': 'مسؤول', 'مسئولية': 'مسؤولية', 'شئون': 'شؤون', 'رئيسى': 'رئيسي',
}
HAMZA.pop('اطلب')  # «اطلب» أمر من ثلاثي: همزة وصل، صحيحة بدون همزة

AMBIG_HAMZA = {'ان': 'أن / إن', 'انه': 'أنه / إنه', 'انها': 'أنها / إنها', 'انك': 'أنك / إنك',
               'انهم': 'أنهم / إنهم', 'لان': 'لأن', 'لانه': 'لأنه', 'لانها': 'لأنها', 'باي': 'بأي'}

WASL = ['إستخدام', 'إستخدم', 'إستمر', 'إستمرار', 'إستمتع', 'إستفاد', 'إستفادة', 'إستثمار', 'إستعداد',
        'إستراحة', 'إستلام', 'إستقبال', 'إستشارة', 'إجتماع', 'إختيار', 'إختر', 'إتصال', 'إتصل', 'إنتظار',
        'إنتظر', 'إحتياج', 'إحترافي', 'إحترافية', 'إهتمام', 'إنطلاق', 'إنطلق', 'إنتشار', 'إبتكار', 'إقتصاد',
        'إعتماد', 'إلتزام', 'إمتياز', 'إنتقال', 'إرتفاع', 'إنخفاض', 'إتفاق', 'إختبار', 'إنضمام', 'إشتراك',
        'إشترك', 'إكتشف', 'إكتشاف', 'إقتراح', 'إحتفال', 'إستراتيجية']

INVENTED_SUPERLATIVE = {'أحمس': 'أكثر حماسة', 'احمس': 'أكثر حماسة', 'أطبع': 'أكثر طبيعية (إذا القصد من طبيعي)',
                        'أحترف': 'أكثر احترافية', 'أمهن': 'أكثر مهنية', 'أعملي': 'أكثر عملية',
                        'أإبداعي': 'أكثر إبداعًا', 'أمنطقي': 'أكثر منطقية'}

MAQSURA = {'فى': 'في', 'حتي': 'حتى', 'متي': 'متى', 'مستشفي': 'مستشفى', 'مصطفي': 'مصطفى',
           'مبني': None, 'انشاء': None}
MAQSURA = {k: v for k, v in MAQSURA.items() if v}

PHRASES = [
    (r'انشاء الله|إنشاء الله|ان شاء الله', 'إن شاء الله', 'إملاء'),
    (r'\bعلي ال', 'على ال…', 'ألف مقصورة'),
    (r'\bالي ال', 'إلى ال…', 'ألف مقصورة'),
    (r'يبحث على|يبحثون على|تبحث على', 'يبحث عن', 'حروف الجر'),
    (r'يؤثر على|تؤثر على|يأثر', 'يؤثر في', 'حروف الجر'),
    (r'في عالمنا (اليوم|المتسارع|الحديث)', 'ابدأ بالفايدة مباشرة', 'أسلوب آلي'),
    (r'لا شك (أن|ان)|مما لا شك فيه|لا يخفى على أحد', 'احذفها وابدأ بالمعلومة', 'أسلوب آلي'),
    (r'علاوة على ذلك|بالإضافة إلى ذلك', '«وكمان» / «و» أو احذفها', 'أسلوب آلي'),
    (r'[يت]لعب دور[اًا]? (محوري|هام|مهم|كبير)', 'فعل مباشر: «يساعد»، «يحدد»…', 'أسلوب آلي'),
    (r'ليس مجرد', 'قل الفكرة مباشرة', 'أسلوب آلي'),
    (r'\bتم (ال|إ|ا)\S+', 'فعل مع فاعل واضح', 'أسلوب آلي'),
    (r'[!؟?]{2,}', 'علامة وحدة', 'ترقيم'),
]

NOT_PREFIXED = {'واحد', 'واحدة', 'وان', 'فان', 'واي', 'وانا'}

TA_EXCEPT = {'الله', 'الوجه', 'الفواكه', 'التنبيه', 'الشبه', 'الانتباه', 'الاتجاه', 'المياه', 'التوجيه',
             'الترفيه', 'الإله', 'التشويه', 'التمويه', 'الكراهية', 'النزاهة', 'المتاه', 'الجاه', 'الأفواه',
             'المشتبه', 'التافه', 'السفه', 'البديهة'}


def strip(w):
    return TASHKEEL.sub('', w)


def check(text, max_words=25):
    issues = []
    lines = text.split('\n')
    for ln, line in enumerate(lines, 1):
        words = re.findall(AR + '+', line)
        for m in re.finditer(r'(' + AR + r'+)\s+\1(?!' + AR + r')', line):
            if strip(m.group(1)) not in ('جدا', 'شوي', 'خطوة', 'كلمة', 'وحدة', 'شوي'):
                issues.append((ln, m.group(0), m.group(1), 'تكرار'))
        for raw in words:
            w = strip(raw)
            base = w[1:] if len(w) > 2 and w[0] in 'وف' and w[1:] in HAMZA and w not in NOT_PREFIXED else w
            pre = w[0] if base != w else ''
            if base in HAMZA:
                issues.append((ln, raw, pre + HAMZA[base], 'همزة'))
            elif w in AMBIG_HAMZA:
                issues.append((ln, raw, AMBIG_HAMZA[w], 'همزة (حسب المعنى)'))
            elif w in WASL or (len(w) > 4 and w.startswith('إست')):
                issues.append((ln, raw, 'ا' + w[1:], 'همزة وصل'))
            elif w in INVENTED_SUPERLATIVE:
                issues.append((ln, raw, INVENTED_SUPERLATIVE[w], 'صيغة مخترعة'))
            elif w in MAQSURA or (w.startswith('ال') and w[2:] in MAQSURA):
                fx = MAQSURA[w] if w in MAQSURA else 'ال' + MAQSURA[w[2:]]
                issues.append((ln, raw, fx, 'ألف مقصورة'))
            elif w.startswith('ال') and len(w) > 4 and w.endswith('ه') and w not in TA_EXCEPT \
                    and w[-2] in 'يدزرلنمعحكبتسصفقجخغطشو':
                issues.append((ln, raw, w[:-1] + 'ة', 'تاء مربوطة؟'))
        for pat, fix, cat in PHRASES:
            for m in re.finditer(pat, line):
                issues.append((ln, m.group(0), fix, cat))
        if re.search(AR, line):
            if re.search(r'\S,\s*' + AR, line) or re.search(AR + r'\s*,', line):
                issues.append((ln, ',', '،', 'ترقيم'))
            if re.search(AR + r'[^\n?]*\?', line) and not re.search(r'https?://', line):
                issues.append((ln, '?', '؟', 'ترقيم'))
            if re.search(AR + r'\s*;', line):
                issues.append((ln, ';', '؛', 'ترقيم'))
        for sent in re.split(r'[.!؟?\n]+', line):
            n = len(re.findall(r'\S+', sent))
            if n > max_words:
                issues.append((ln, sent.strip()[:40] + '…', f'قسّمها ({n} كلمة)', 'جملة طويلة'))
    return issues


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('file')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--max-words', type=int, default=25)
    a = ap.parse_args()
    text = sys.stdin.read() if a.file == '-' else open(a.file, encoding='utf-8').read()
    issues = check(text, a.max_words)
    if a.json:
        print(json.dumps([dict(line=l, found=f, fix=x, type=t) for l, f, x, t in issues], ensure_ascii=False, indent=1))
    else:
        if not issues:
            print('✅ ما فيه أخطاء آلية واضحة. راجع النحو والأعداد والضمائر بالقراءة.')
        for l, f, x, t in issues:
            print(f'سطر {l} · {t}: «{f}» ← {x}')
        print(f'\nالمجموع: {len(issues)} ملاحظة. الفاحص يلقط الأخطاء الآلية فقط، والنحو يحتاج قراءة.')
    sys.exit(1 if issues else 0)


if __name__ == '__main__':
    main()
