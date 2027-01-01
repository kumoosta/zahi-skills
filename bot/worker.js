// بوت مهارات زاهي ستوديو على تيليقرام · Cloudflare Worker
// المتغيرات (Settings → Variables and Secrets):
//   BOT_TOKEN    (Secret)  توكن البوت من BotFather
//   ADMIN_ID     (Text)    أرقام حسابات المدراء في تيليقرام، بينها فاصلة (من الأمر /myid)، عشان توصلهم الطلبات
//   CHANNEL_URL  (Text، اختياري)  رابط القناة، مثل https://t.me/zahiskills
//   STATS        (KV binding، اختياري)  للإحصائيات: الأمر /stats للمدراء
//   CHANNEL_ID   (Text، اختياري)  يوزر القناة للنشر المجدول، مثل @zahiskills (البوت لازم يكون مشرف فيها)
// المنشورات المجدولة في bot/posts.json، والتشغيل بـ Cron Trigger: 0 9,18 * * * (١٢ الظهر و٩ الليل بتوقيت الرياض)
// بعد النشر افتح مرة وحدة: https://<اسم-الوركر>.workers.dev/setup

const DATA_URL = 'https://raw.githubusercontent.com/kumoosta/zahi-skills/main/bot/skills.json';
const POSTS_URL = 'https://raw.githubusercontent.com/kumoosta/zahi-skills/main/bot/posts.json';
const REQ_MARK = '📝 اكتب طلبك';
const NOTE_MARK = '💡 طلب مهارة جديد';
const REP_MARK = '✍️ الرد على';
const SUG_MARK = '💬 اقتراحك لـ';
const SUG_NOTE = '💬 اقتراح جديد';

const CATS = {
  design: '🎨 تصميم',
  marketing: '📈 تسويق ومحتوى',
  dev: '💻 برمجة',
  video: '🎬 فيديو موشن',
  other: '📚 مهارات ثانية',
};

const FALLBACK = {"repo": "https://github.com/kumoosta/zahi-skills", "skills": [{"slug": "arabic-ui", "name": "مصمم الواجهات العربية", "desc": "تعطيه جملة وحدة عن مشروعك، ويطلّع نظام تصميم كامل: ألوان مفحوص وضوحها، وخطوط عربية تناسب مجالك، وصفحة جاهزة على الجوال. وإذا عندك موقع، يفحصه سطر سطر ويكشف مشاكل الاتجاه من اليمين لليسار (RTL)، مع الحل ومكان كل مشكلة بالملف ورقم السطر", "cat": "design", "kw": ["واجهة"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/arabic-ui-v1.0/arabic-ui.zip"}, {"slug": "designer-touch", "name": "لمسة مصمم", "desc": "تعطيه صفحة أو موقع مسوّى بالذكاء الاصطناعي، ويكشف العلامات اللي تفضحه: تدرّج بنفسجي، وإيموجي بدل الأيقونات، وكلام تسويقي مبالغ. بعدها يعيد تصميمها خطوة خطوة بخط عربي واضح ولون واحد، ويطلّع صورة قبل وبعد", "cat": "design", "kw": ["لمسة"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/designer-touch-v1.0/designer-touch.zip"}, {"slug": "draw-idea", "name": "ارسم فكرتك", "desc": "توصف له فكرتك بجملة، ويرسمها مخطط بخط عربي واضح ومن اليمين لليسار: شجرة أفكار، أو مسار، أو خط زمني، أو طبقات نظام. ويطلّعه صورة بمقاس الجوال أو العرض", "cat": "design", "kw": ["ارسم"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/draw-idea-v1.0/draw-idea.zip"}, {"slug": "marketer-kit", "name": "حقيبة المسوّق", "desc": "تعطيه صفحة منتجك أو إعلانك، ويفحصها ويعطيك درجة من ١٠٠ مع أول ما تصلّح. يحسب لك العروض قبل ما تنزّلها (خصم ولا باقة؟)، ويكتب الصفحة من جديد بلهجتك بدون ما يخترع معلومات", "cat": "marketing", "kw": ["مسوق"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/marketer-kit-v1.0/marketer-kit.zip"}, {"slug": "arabic-seo", "name": "سيو عربي", "desc": "يفحص صفحة موقعك ويعطيك درجة من ١٠٠ وتقرير بالحلول، ويطلّع صيغ الكلمة اللي يبحث فيها الناس بالعربي، ويكتب لك البيانات المنظمة (Schema)", "cat": "marketing", "kw": ["سيو"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/arabic-seo-v1.0/arabic-seo.zip"}, {"slug": "ai-tells", "name": "كاشف الكلام الآلي", "desc": "تعطيه نصك العربي (بوست، إعلان، مقال، إيميل)، ويعلّم على العبارات اللي تفضح إن الذكاء الاصطناعي كتبه، مثل «في عالمنا المتسارع» و«ليس مجرد… بل». بعدها يعيد كتابته بلهجتك بدون ما يغيّر المعنى، ويطلّع تقرير بالصورة ومقارنة قبل وبعد", "cat": "marketing", "kw": ["كاشف"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/ai-tells-v1.0/ai-tells.zip"}, {"slug": "brand-voice", "name": "صوت براندك", "desc": "يحلل بوستاتك ويطلّع ملف بأسلوبك، عشان كل اللي يكتبه Claude يطلع بصوتك أنت", "cat": "marketing", "kw": ["صوت"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/brand-voice-v1.0/brand-voice.zip"}, {"slug": "review-replies", "name": "راد التقييمات", "desc": "يكتب ردود على تقييمات قوقل ماب بلهجتك، ويطلّع لك وش يشتكي منه زباينك", "cat": "marketing", "kw": ["تقييمات"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/review-replies-v1.1/review-replies.zip"}, {"slug": "season-campaign", "name": "حملة الموسم", "desc": "خطة حملة كاملة لرمضان والعيد والمناسبات الوطنية: تقويم، وعروض، ومحتوى جاهز بصوتك", "cat": "marketing", "kw": ["حملة", "رمضان"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/season-campaign-v1.0/season-campaign.zip"}, {"slug": "reels-director", "name": "مخرج الريلز", "desc": "من فكرة (أو سكربت جاهز) لسكربت ريل أو تيك توك يمسك المشاهد: ٦ هوكات من ٣ أنواع، وهوك ← تصعيد ← نتيجة ← دعوة، وجدول لقطات، وفاحص يعطي السكربت درجة من ١٠٠ ويكشف وين المشاهد بيطلع", "cat": "marketing", "kw": ["ريلز", "سكربت"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/reels-director-v2.0/reels-director.zip"}, {"slug": "carousel", "name": "صانع الكاروسيل", "desc": "تعطيه موضوع أو فكرة، ويطلّع كاروسيل صور متتالية جاهز للنشر: هوك، وفكرة لكل شريحة، وختام. صور إنستقرام وتيك توك وPDF للينكدإن، بخط عربي واضح", "cat": "marketing", "kw": ["كاروسيل"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/carousel-v1.0/carousel.zip"}, {"slug": "ad-variants", "name": "مضاعف الإعلان", "desc": "تعطيه إعلان منتج واحد، ويطلّع منه ١٢ نسخة فيديو جاهزة لاختبار A/B: ٣ هوكات مختلفة لأول ٣ ثواني، ونسخة بثيم ثاني، وكل وحدة بثلاث مقاسات يُعاد ترتيبها مو بس قص. ومعها لوحة مقارنة، وجدول CSV، وخطة اختبار خطوة بخطوة", "cat": "marketing", "kw": ["نسخ"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/ad-variants-v1.0/ad-variants.zip"}, {"slug": "product-spotlight", "name": "إعلان منتج من صورة", "desc": "تعطيه صورة منتجك والسعر والمميزات، ويطلّع إعلان فيديو موشن جاهز: تنشال الخلفية تلقائيًا، والكاميرا تقرّب على كل ميزة، والسعر قبل وبعد مع الخصم، وعدّاد للعرض، وزر «اطلب الآن». ثلاث ثيمات، وبمقاس تيك توك وسناب وإنستقرام ويوتيوب", "cat": "marketing", "kw": ["إعلان", "اعلان"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/product-spotlight-v1.0/product-spotlight.zip"}, {"slug": "prompt-writer", "name": "كاتب البرومبت", "desc": "تكتب له فكرتك بالعامية، ويكتب البرومبت المناسب للأداة اللي تستخدمها: صور، أو فيديو، أو مواقع، أو ChatGPT. ويعطيه درجة من ١٠٠ قبل وبعد، ويراعي النص العربي داخل الصور واتجاه المواقع من اليمين", "cat": "marketing", "kw": ["برومبت"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/prompt-writer-v1.0/prompt-writer.zip"}, {"slug": "content-writer", "name": "كاتب المحتوى", "desc": "يكتب لك أي نص عربي جاهز للنشر: إعلان، ووصف منتج لسلة أو زد، ومقال، وبوست، وإيميل. بلهجتك أو بالفصحى، ويراجع كل نص لغويًا قبل ما يسلّمه: الهمزات، والتاء المربوطة، والصيغ الغلط، والنحو", "cat": "marketing", "kw": ["كاتب المحتوى", "محتوى", "تدقيق", "صياغة"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/content-writer-v1.0/content-writer.zip"}, {"slug": "system-analyst", "name": "محلل النظام", "desc": "لأصحاب الـ vibe coding: يحوّل فكرتك لوثيقة متطلبات، أو يحلل مشروعك أو موقعك ويكشف الأعطال الصامتة بالملف ورقم السطر", "cat": "dev", "kw": ["تحليل"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/system-analyst-v1.2/system-analyst.zip"}, {"slug": "db-designer", "name": "مصمم قاعدة البيانات", "desc": "يصمم قاعدة بياناتك من الفكرة (ERD + كود Laravel أو Supabase أو Prisma)، أو يفحص قاعدتك ويكشف الحذف المتسلسل والجداول اللي تكبر للأبد", "cat": "dev", "kw": ["جداول"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/db-designer-v1.2/db-designer.zip"}, {"slug": "security-check", "name": "فاحص الأمان", "desc": "يفحص موقعك من برّا ومن الكود: الأسرار المكشوفة، والصلاحيات، وأي عضو يقدر يعدّل شي مو له، ورفع الملفات، وحد المحاولات. كل ملاحظة بدليل وحل، وتقرير خاص", "cat": "dev", "kw": ["أمان", "امان"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/security-check-v1.0/security-check.zip"}, {"slug": "project-memory", "name": "مولّد CLAUDE.md", "desc": "يكتب ملف CLAUDE.md لمشروعك من الكود نفسه، أو يفحص ملفك الحالي ويكشف الغلط والناقص والزايد. قواعد بدليل، تحت ٢٠٠ سطر، عشان Claude ما يكرر نفس الغلط", "cat": "dev", "kw": ["claude.md", "ذاكرة"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/project-memory-v1.0/project-memory.zip"}, {"slug": "travel-map", "name": "خريطة الرحلة", "desc": "فيديو موشن لرحلة على خريطة تضاريس حقيقية: الطيارة تقلع من مدينة، والكاميرا تلحقها، والخط يترسم وراها، والمسافة تعدّ لين تهبط. أكثر من محطة، وطيارة أو سيارة أو سفينة، وبمقاس تيك توك وإنستقرام ويوتيوب", "cat": "video", "kw": ["خريطة"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/travel-map-v1.0/travel-map.zip"}, {"slug": "site-tour", "name": "جولة في موقعك", "desc": "فيديو موشن يعرض موقعك داخل جوال أو متصفح: الكاميرا تنزل في الصفحة وتقرّب على أهم الأقسام، وكل قسم يتلوّن ومعه تعليق، والماوس يضغط على الأزرار، وفي الآخر رابط موقعك. من لقطة شاشة وحدة", "cat": "video", "kw": ["جولة"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/site-tour-v1.0/site-tour.zip"}, {"slug": "tactics-board", "name": "سبورة التكتيك", "desc": "فيديو موشن يشرح هجمة أو هدف أو خطة كرة قدم على ملعب من فوق: الكاميرا تلحق الكورة، وكل تمريرة وجري وتسديدة ترسم سهمها، ومع الهدف يطلع «هدف!». أمثلة: هجمة مرتدة، ومقصية رونالدو", "cat": "video", "kw": ["تكتيك"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/tactics-board-v1.0/tactics-board.zip"}, {"slug": "floor-plan", "name": "مخطط العقار", "desc": "تعطيه مخطط أو وصف مكتوب لشقة أو فيلا أو مكتب، ويطلّع فيديو مجسم 3D: يبدأ بلقطة من فوق كأن العقار منفّذ بالسور والنخل والشارع، بعدين يطير السقف والكاميرا تمشي غرفة غرفة، وكل غرفة يطلع اسمها ومساحتها. ويحط الأبواب والشبابيك والأثاث تلقائيًا", "cat": "video", "kw": ["مخطط"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/floor-plan-v1.0/floor-plan.zip"}, {"slug": "book-skill", "name": "من كتاب لمهارة", "desc": "تعطيه كتاب PDF أو Word، ويحوّله لمهارة Claude تشتغل بأفكاره: الأطر والقواعد والخطوات، وClaude يطبقها على شغلك. ويتعامل مع الحروف العربية المفككة والصفحات المصورة", "cat": "other", "kw": ["كتاب"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/book-skill-v1.0/book-skill.zip"}, {"slug": "thesis-helper", "name": "مساعد الرسالة", "desc": "لطلاب الماجستير والدكتوراه: يرتّب مراجعك بأسلوب APA 7 (العربي أول) في ملف وورد، ويسوي مصفوفة الدراسات السابقة في إكسل. وما يخترع مراجع: ينبّهك على أي مرجع ناقص أو ما تأكد منه", "cat": "other", "kw": ["رسالة", "مراجع"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/thesis-helper-v1.0/thesis-helper.zip"}, {"slug": "min-alakhir", "name": "من الآخر", "desc": "يخلّي Claude يرد عليك باختصار: الجواب أول، بدون مقدمات ولا تلخيص، وما يضيع أي معلومة. فيه ثلاث مستويات، وما يختصر في الأشياء الخطيرة", "cat": "other", "kw": ["اختصر"], "url": "https://github.com/kumoosta/zahi-skills/releases/download/min-alakhir-v1.0/min-alakhir.zip"}], "kits": [{"slug": "designer-kit", "name": "حقيبة المصمم", "emoji": "🎨", "cat": "design", "count": 3, "ver": "1.0.0", "date": "٥ ديسمبر ٢٠٢٦"}, {"slug": "marketing-kit", "name": "حقيبة المسوّق", "emoji": "📈", "cat": "marketing", "count": 12, "ver": "1.2.0", "date": "٦ ديسمبر ٢٠٢٦"}, {"slug": "developer-kit", "name": "حقيبة المبرمج", "emoji": "💻", "cat": "dev", "count": 4, "ver": "1.1.0", "date": "٥ ديسمبر ٢٠٢٦"}, {"slug": "zahi-film", "name": "زاهي فيلم", "emoji": "🎬", "cat": "film", "ver": "0.3.0", "date": "٧ ديسمبر ٢٠٢٦", "market": "kumoosta/zahi-film", "install": "zahi-film@zahi-film", "kw": ["زاهي فيلم", "زاهي فلم", "zahi film", "zahi-film"], "tag": "أفلام قصيرة عربية مصنوعة بالكود، بصوتك وباسم متجرك", "items": ["المنتج يطلع من إطاره: تنشال خلفية صورة منتجك ويطلع قدّام الإطار", "معرض صور تمر عليه الكاميرا", "عداد ورقي بأرقام عربية تدوّر", "جوال ورقي تنزل عليه إشعارات الطلبات", "الحركة على توقيت صوتك، ومعها مؤثرات صوتية", "أسلوب «فوانيس رمضان» وشعارك في الختام"]}]};

let cache = { at: 0, data: null };
async function getData() {
  if (cache.data && Date.now() - cache.at < 10 * 60 * 1000) return cache.data;
  try {
    const r = await fetch(DATA_URL, { cf: { cacheTtl: 600 } });
    if (r.ok) {
      const d = await r.json();
      if (d && Array.isArray(d.skills) && d.skills.length) {
        cache = { at: Date.now(), data: d };
        return d;
      }
    }
  } catch (e) {}
  return cache.data || FALLBACK;
}

// توحيد الكتابة العربية عشان «أمان» و«امان» و«الأمان» كلها تنفهم
function norm(s) {
  return (s || '')
    .toLowerCase()
    .replace(/[ً-ْـ]/g, '')
    .replace(/[«»"'`.,!?؟،:;()\[\]{}]/g, ' ')
    .replace(/[أإآ]/g, 'ا')
    .replace(/ة/g, 'ه')
    .replace(/ى/g, 'ي')
    .replace(/ّ/g, '')
    .replace(/\s+/g, ' ')
    .trim();
}

function findMatch(text, d) {
  const t = norm(text);
  if (!t) return null;
  const words = t.split(' ').map((w) => w.replace(/^ال(?=..)/, ''));
  if (/حقيب|plugin|بلقن/.test(t)) {
    for (const k of d.kits) if (t.includes(norm(k.name).replace('حقيبه ', ''))) return { kit: k };
    return { kits: true };
  }
  for (const c of d.courses || []) if (c.kw && c.kw.some((w) => t.includes(norm(w)))) return { course: c };
  if (/دور(ه|ات)|كورس/.test(t) && (d.courses || []).length) return { courses: true };
  for (const k of d.kits) if (k.kw && k.kw.some((w) => t.includes(norm(w)))) return { kit: k };
  for (const s of d.skills) {
    const keys = [...s.kw, s.name, s.slug].map(norm);
    for (const k of keys) {
      const kk = k.replace(/^ال(?=..)/, '');
      if (t === k || words.includes(kk) || (k.length > 4 && t.includes(k))) return { skill: s };
    }
  }
  return null;
}

const ar = (n) => String(n).replace(/\d/g, (x) => '٠١٢٣٤٥٦٧٨٩'[x]);
const esc = (s) => String(s).replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));

function mainMenu(env) {
  const rows = [
    [{ text: '🎨 حقيبة المصمم', callback_data: 'kit:designer-kit' }, { text: '📈 حقيبة المسوّق', callback_data: 'kit:marketing-kit' }],
    [{ text: '💻 حقيبة المبرمج', callback_data: 'kit:developer-kit' }, { text: '🎬 زاهي فيلم', callback_data: 'kit:zahi-film' }],
    [{ text: '📚 كل المهارات', callback_data: 'cats' }, { text: '🎓 دورات زاهي', callback_data: 'courses' }],
    [{ text: '🛠️ كيف أثبّت؟', callback_data: 'how' }, { text: '💡 اطلب مهارة', callback_data: 'req' }],
  ];
  const social = [{ text: '𝕏 إكس', url: 'https://x.com/zahiskills' }, { text: '🎵 تيك توك', url: 'https://www.tiktok.com/@zahiskills' }];
  rows.push(env.CHANNEL_URL ? [{ text: '📢 القناة', url: env.CHANNEL_URL }, ...social] : social);
  return { inline_keyboard: rows };
}

const WELCOME =
  'هلا والله 👋\n' +
  'هنا مكتبة <b>مهارات Claude المجانية</b> من زاهي ستوديو.\n\n' +
  'اكتب اسم المهارة أو الكلمة اللي شفتها في الفيديو (مثل: <b>أمان</b>، <b>جداول</b>، <b>حقيبة</b>)، أو اختر من تحت 👇';

function skillCard(s, d, env) {
  const text =
    `<b>${esc(s.name)}</b>\n\n${esc(s.desc)}\n\n` +
    '<b>التثبيت:</b> حمّل الملف (لا تفك الضغط)، وفي Claude افتح ' +
    '<code>Customize</code> ← <code>Skills</code> ← <code>+</code> ← <code>Upload a skill</code>.';
  const kb = [
    [{ text: '⬇️ تحميل المهارة', url: s.url }],
    [{ text: 'تفاصيل على GitHub', url: `${d.repo}/tree/main/${s.slug}` }],
    [{ text: '↩️ القائمة', callback_data: 'menu' }],
  ];
  return withChannel(env, { text, reply_markup: { inline_keyboard: kb } });
}

function productCard(k, d, env) {   // a product with its own repo (e.g. زاهي فيلم)
  const text =
    `${k.emoji} <b>${esc(k.name)}</b>` + (k.ver ? ` · <code>v${esc(k.ver)}</code>${k.date ? ' · ' + esc(k.date) : ''}` : '') + '\n' +
    (k.tag ? `${esc(k.tag)}\n` : '') +
    `\n${(k.items || []).map((x) => `• ${esc(x)}`).join('\n')}\n\n` +
    '<b>التثبيت في Claude Code (سطرين):</b>\n' +
    `<code>/plugin marketplace add ${esc(k.market)}</code>\n` +
    `<code>/plugin install ${esc(k.install)}</code>\n\n` +
    `وإذا كان عندك قبل، حدّثه بـ <code>/plugin marketplace update ${esc(k.install.split('@')[1])}</code>`;
  const kb = [
    [{ text: '💬 اقتراح لـ' + k.name, callback_data: `sug:${k.slug}` }, { text: '📋 وش الجديد', url: `https://github.com/${k.market}/blob/main/CHANGELOG.md` }],
    [{ text: 'تفاصيل على GitHub', url: `https://github.com/${k.market}#readme` }],
    [{ text: '↩️ القائمة', callback_data: 'menu' }],
  ];
  return withChannel(env, { text, reply_markup: { inline_keyboard: kb } });
}

// دورات زاهي على Gumroad: الدرس الأول مجاني، والرابط يفتح صفحة الدورة
function courseCard(c, env) {
  const text =
    `${c.emoji || '🎓'} <b>${esc(c.name)}</b>\n` +
    (c.tag ? `${esc(c.tag)}\n` : '') +
    ((c.items || []).length ? `\n${c.items.map((x) => `• ${esc(x)}`).join('\n')}\n` : '') +
    (c.free ? `\n🎁 ${esc(c.free)}` : '');
  const kb = [
    [{ text: c.cta || '🎁 شوف الدرس الأول مجانًا', url: c.url }],
    [{ text: '↩️ الدورات', callback_data: 'courses' }, { text: '🏠 القائمة', callback_data: 'menu' }],
  ];
  return withChannel(env, { text, reply_markup: { inline_keyboard: kb } });
}

function coursesMenu(d) {
  const cs = d.courses || [];
  if (!cs.length) return { text: 'الدورات جاية قريب 🎓', reply_markup: { inline_keyboard: [[{ text: '↩️ القائمة', callback_data: 'menu' }]] } };
  const kb = cs.map((c) => [{ text: `${c.emoji || '🎓'} ${c.name}`, callback_data: `c:${c.slug}` }]);
  kb.push([{ text: '↩️ القائمة', callback_data: 'menu' }]);
  return { text: '🎓 <b>دورات زاهي</b>\nدروس قصيرة بالعربي، والدرس الأول من كل دورة مجاني.\nاختر الدورة:', reply_markup: { inline_keyboard: kb } };
}

function kitCard(k, d, env) {
  if (k.market) return productCard(k, d, env);
  const list = d.skills.filter((s) => s.cat === k.cat).map((s) => `• ${esc(s.name)}`).join('\n');
  const text =
    `${k.emoji} <b>${esc(k.name)}</b> · ${ar(k.count)} ${k.count > 10 ? 'مهارة' : 'مهارات'}\n` +
    (k.ver ? `الإصدار <code>v${esc(k.ver)}</code>${k.date ? ' · ' + esc(k.date) : ''}\n` : '') +
    `\n${list}\n\n` +
    '<b>التثبيت في Claude Code (سطرين):</b>\n' +
    '<code>/plugin marketplace add kumoosta/zahi-skills</code>\n' +
    `<code>/plugin install ${k.slug}@zahi-skills</code>\n\n` +
    'وإذا كانت عندك قبل، حدّثها بـ <code>/plugin marketplace update zahi-skills</code>';
  const kb = [
    [{ text: 'المهارات وحدة وحدة', callback_data: `cat:${k.cat}` }],
    [{ text: '💬 اقتراح لهالحقيبة', callback_data: `sug:${k.slug}` }, { text: '📋 وش الجديد', url: `${d.repo}/blob/main/kits/${k.slug}/CHANGELOG.md` }],
    [{ text: 'تفاصيل على GitHub', url: `${d.repo}#readme` }],
    [{ text: '↩️ القائمة', callback_data: 'menu' }],
  ];
  return withChannel(env, { text, reply_markup: { inline_keyboard: kb } });
}

const askSuggest = (env, chat, k) =>
  tg(env, 'sendMessage', {
    chat_id: chat,
    text: `${SUG_MARK} ${k.name} (${k.slug})\nاكتب اقتراحك في رد على هالرسالة 👇\nمهارة تبيها تنضاف؟ شي ما اشتغل معك؟ تحسين؟ الاقتراحات الحلوة تدخل في الإصدار الجاي.`,
    reply_markup: { force_reply: true, input_field_placeholder: 'مثال: أبي مهارة تكتب وصف منتجات سلة' },
  });

function withChannel(env, m) {
  if (!env || !env.CHANNEL_URL) return m;
  m.text += '\n\n📢 تابع القناة عشان توصلك المهارات الجديدة أول بأول.';
  m.reply_markup.inline_keyboard.splice(1, 0, [{ text: '📢 تابع قناة زاهي', url: env.CHANNEL_URL }]);
  return m;
}

function catsMenu(d) {
  const kb = Object.entries(CATS).map(([c, label]) => {
    const n = d.skills.filter((s) => s.cat === c).length;
    return [{ text: `${label} (${ar(n)})`, callback_data: `cat:${c}` }];
  });
  kb.push([{ text: '↩️ القائمة', callback_data: 'menu' }]);
  return { text: `📚 <b>كل المهارات</b> · ${ar(d.skills.length)} مهارة\nاختر القسم:`, reply_markup: { inline_keyboard: kb } };
}

function catList(c, d) {
  const ss = d.skills.filter((s) => s.cat === c);
  const kb = ss.map((s) => [{ text: s.name, callback_data: `s:${s.slug}` }]);
  kb.push([{ text: '↩️ الأقسام', callback_data: 'cats' }]);
  return { text: `${CATS[c] || ''}\nاختر المهارة:`, reply_markup: { inline_keyboard: kb } };
}

const HOW =
  '🛠️ <b>طريقتين للتثبيت</b>\n\n' +
  '<b>١. مهارة وحدة (Claude على الموقع أو التطبيق):</b>\n' +
  'حمّل ملف المهارة <b>بدون ما تفك الضغط</b>، وبعدها:\n' +
  '<code>Customize</code> ← <code>Skills</code> ← <code>+</code> ← <code>Upload a skill</code>\n\n' +
  '<b>٢. حقيبة كاملة (Claude Code):</b>\n' +
  '<code>/plugin marketplace add kumoosta/zahi-skills</code>\n' +
  '<code>/plugin install اسم-الحقيبة@zahi-skills</code>\n' +
  'الحقائب: <code>designer-kit</code> · <code>marketing-kit</code> · <code>developer-kit</code>';

async function tg(env, method, body) {
  const r = await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/${method}`, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(body),
  });
  return r.json();
}

const send = (env, chat_id, m) =>
  tg(env, 'sendMessage', { chat_id, text: m.text, parse_mode: 'HTML', reply_markup: m.reply_markup, disable_web_page_preview: true });

async function secretFor(env) {
  const h = await crypto.subtle.digest('SHA-256', new TextEncoder().encode('zahi:' + env.BOT_TOKEN));
  return [...new Uint8Array(h)].slice(0, 24).map((b) => b.toString(16).padStart(2, '0')).join('');
}

// إحصائيات بسيطة في Workers KV (binding اسمه STATS). إذا ما فيه ربط، البوت يشتغل عادي بدونها.
async function bump(env, key, n = 1) {
  if (!env.STATS) return;
  try {
    const v = parseInt((await env.STATS.get(key)) || '0', 10);
    await env.STATS.put(key, String(v + n));
  } catch (e) {}
}
async function seenUser(env, id) {
  if (!env.STATS || !id) return;
  try {
    const k = 'u:' + id;
    if (!(await env.STATS.get(k))) {
      await env.STATS.put(k, '1');
      await bump(env, 'users');
      await bump(env, 'users:' + new Date().toISOString().slice(0, 10));
    }
  } catch (e) {}
}
const track = (env, key) => (env.__ctx ? env.__ctx.waitUntil(bump(env, key)) : bump(env, key));

async function statsText(env, d) {
  if (!env.STATS) return 'الإحصائيات تحتاج ربط KV باسم STATS.';
  const g = async (k) => parseInt((await env.STATS.get(k)) || '0', 10);
  const today = new Date().toISOString().slice(0, 10);
  const views = [];
  for (const s of d.skills) views.push([s.name, await g('v:' + s.slug)]);
  for (const k of d.kits) views.push(['🎒 ' + k.name, await g('v:' + k.slug)]);
  for (const c of d.courses || []) views.push(['🎓 ' + c.name, await g('v:' + c.slug)]);
  views.sort((a, b) => b[1] - a[1]);
  const top = views.filter((x) => x[1] > 0).slice(0, 10).map(([n, v], i) => `${ar(i + 1)}. ${esc(n)} · ${ar(v)}`).join('\n') || 'لسه ما فيه';
  return (
    '📊 <b>إحصائيات البوت</b>\n\n' +
    `👥 المستخدمين: <b>${ar(await g('users'))}</b> (اليوم: ${ar(await g('users:' + today))})\n` +
    `▶️ مرات /start: ${ar(await g('starts'))}\n` +
    `💡 طلبات المهارات: ${ar(await g('requests'))} (ردود: ${ar(await g('replies'))})\n` +
    `🔎 بحث بدون نتيجة: ${ar(await g('misses'))}\n` +
    `💬 اقتراحات الحقائب: ${(await Promise.all(d.kits.map(async (k) => `${k.emoji} ${ar(await g('sug:' + k.slug))}`))).join(' · ')}\n\n` +
    `<b>أكثر المهارات طلبًا:</b>\n${top}`
  );
}

const isAdmin = (env, id) => String(env.ADMIN_ID || '').split(/[,\s]+/).includes(String(id));

async function getPosts() {
  const r = await fetch(POSTS_URL + '?t=' + Date.now(), { cf: { cacheTtl: 0 } });
  if (!r.ok) throw new Error('posts.json ' + r.status);
  return (await r.json()).map((p) => ({ ...p, t: Date.parse(p.at) })).sort((a, b) => a.t - b.t);
}

const fmtTime = (t) =>
  new Date(t).toLocaleString('ar-SA-u-ca-gregory-nu-arab', { timeZone: 'Asia/Riyadh', weekday: 'long', day: 'numeric', month: 'long', hour: 'numeric', minute: '2-digit' });

async function onMessage(env, msg) {
  const chat = msg.chat.id;
  if (msg.chat.type !== 'private') return;
  const d = await getData();
  const text = (msg.text || '').trim();
  if (env.__ctx) env.__ctx.waitUntil(seenUser(env, msg.from && msg.from.id));

  // رد المدير على صاحب الطلب: رد على رسالة «✍️ الرد على…» أو على إشعار الطلب نفسه
  if (msg.reply_to_message && isAdmin(env, chat)) {
    const rt = msg.reply_to_message.text || '';
    let uid = null;
    if (rt.startsWith(REP_MARK)) uid = (rt.match(/رقم: (\d+)/) || [])[1];
    else if (rt.startsWith(NOTE_MARK) || rt.startsWith(SUG_NOTE)) uid = (rt.match(/\((\d{3,})\)/) || [])[1];
    if (uid) return replyToUser(env, chat, msg, uid, text);
  }

  // اقتراح لحقيبة: رد على رسالة «💬 اقتراحك لـ…»
  if (msg.reply_to_message && (msg.reply_to_message.text || '').startsWith(SUG_MARK)) {
    const slug = ((msg.reply_to_message.text || '').match(/\(([a-z][a-z-]+)\)\s*\n/) || [])[1];   // any kit, زاهي فيلم included
    const k = d.kits.find((x) => x.slug === slug);
    if (!k) return send(env, chat, { text: 'ما عرفت أي حقيبة تقصد، اختر الحقيبة من القائمة واضغط «اقتراح» 🙏', reply_markup: mainMenu(env) });
    if (!text || text.length < 5) return send(env, chat, { text: 'اكتب اقتراحك بجملة أو جملتين 🙏' });
    const u = msg.from || {};
    const who = u.username ? '@' + u.username : esc([u.first_name, u.last_name].filter(Boolean).join(' '));
    const note = `💬 <b>اقتراح جديد · ${esc(k.name)}</b> (v${esc(k.ver || '?')})\nمن: ${who} (<code>${u.id}</code>)\n\n${esc(text.slice(0, 3500))}`;
    const kb = { inline_keyboard: [[{ text: '✍️ رد عليه', callback_data: `rep:${u.id}` }]] };
    for (const a of String(env.ADMIN_ID || '').split(/[,\s]+/).filter(Boolean)) await tg(env, 'sendMessage', { chat_id: a, text: note, parse_mode: 'HTML', reply_markup: kb });
    track(env, 'sug:' + k.slug);
    return send(env, chat, {
      text: `وصل اقتراحك لـ${esc(k.name)} 🙌\nنراجع الاقتراحات قبل كل إصدار، واللي يدخل نعلن عنه في القناة.`,
      reply_markup: mainMenu(env),
    });
  }

  // طلب مهارة: رد على رسالة «اكتب طلبك»
  if (msg.reply_to_message && (msg.reply_to_message.text || '').startsWith(REQ_MARK)) {
    if (!text || text.length < 5) return send(env, chat, { text: 'اكتب طلبك بجملة أو جملتين 🙏' });
    const admins = String(env.ADMIN_ID || '').split(/[,\s]+/).filter(Boolean);
    if (admins.length) {
      const u = msg.from || {};
      const who = u.username ? '@' + u.username : esc([u.first_name, u.last_name].filter(Boolean).join(' '));
      const note = `💡 <b>طلب مهارة جديد</b>\nمن: ${who} (<code>${u.id}</code>)\n\n${esc(text.slice(0, 3500))}`;
      const kb = { inline_keyboard: [[{ text: '✍️ رد عليه', callback_data: `rep:${u.id}` }]] };
      for (const a of admins) await tg(env, 'sendMessage', { chat_id: a, text: note, parse_mode: 'HTML', reply_markup: kb });
    }
    track(env, 'requests');
    return send(env, chat, {
      text: 'وصل طلبك 🙌\nنختار كل أسبوع طلب أو طلبين نسويهم مجانًا، ونعلن عنهم في القناة. لا ترسل بيانات عملاء أو كلمات سر.',
      reply_markup: mainMenu(env),
    });
  }

  if (text.startsWith('/start')) {
    track(env, 'starts');
    const p = text.split(' ')[1];
    if (p && p.startsWith('sug-')) { const k = d.kits.find((x) => x.slug === p.slice(4)); if (k) return askSuggest(env, chat, k); }
    if (p) {
      const k = d.kits.find((x) => x.slug === p);
      if (k) { track(env, 'v:' + k.slug); return send(env, chat, kitCard(k, d, env)); }
      const s = d.skills.find((x) => x.slug === p);
      if (s) { track(env, 'v:' + s.slug); return send(env, chat, skillCard(s, d, env)); }
      const c = (d.courses || []).find((x) => x.slug === p);
      if (c) { track(env, 'v:' + c.slug); return send(env, chat, courseCard(c, env)); }
    }
    return send(env, chat, { text: WELCOME, reply_markup: mainMenu(env) });
  }
  if (text === '/stats' && isAdmin(env, chat)) return send(env, chat, { text: await statsText(env, d) });
  if ((text === '/queue' || text === '/preview') && isAdmin(env, chat)) {
    const upcoming = (await getPosts()).filter((p) => !p.manual && p.t > Date.now() - 60000);
    if (!upcoming.length) return send(env, chat, { text: 'ما فيه منشورات مجدولة.' });
    if (text === '/preview') {
      await send(env, chat, { text: `👀 المنشور الجاي (${esc(fmtTime(upcoming[0].t))}):` });
      return sendPost(env, chat, upcoming[0]);
    }
    const list = upcoming.slice(0, 14).map((p) => `• ${esc(fmtTime(p.t))}\n   ${esc(p.text.split('\n')[0])}`).join('\n');
    return send(env, chat, { text: `🗓️ <b>المنشورات المجدولة</b> (${ar(upcoming.length)})\nالقناة: ${esc(env.CHANNEL_ID || 'غير محددة')}\n\n${list}` });
  }
  if (text.startsWith('/publish') && isAdmin(env, chat)) {
    const id = text.split(/\s+/)[1];
    const manual = (await getPosts()).filter((p) => p.manual);
    if (!id) {
      if (!manual.length) return send(env, chat, { text: 'ما فيه منشورات جاهزة للنشر اليدوي.' });
      return send(env, chat, { text: '📝 <b>جاهزة للنشر</b>\n\n' + manual.map((p) => `<code>/publish ${esc(p.id)}</code>\n   ${esc(p.text.split('\n')[0])}${p.photo ? ' 🖼️' : ''}`).join('\n') + '\n\nجرّب أول: <code>/test ID</code> يرسله لك هنا.' });
    }
    const p = manual.find((x) => x.id === id);
    if (!p) return send(env, chat, { text: `ما لقيت منشور <code>${esc(id)}</code>. اكتب /publish بدون شي تشوف القائمة.` });
    const r = await sendPost(env, env.CHANNEL_ID, p);
    if (!r.ok) return send(env, chat, { text: `⚠️ ما انتشر: ${esc(r.description || 'خطأ')}` });
    const by = msg.from && msg.from.username ? '@' + msg.from.username : 'مدير';
    for (const a of String(env.ADMIN_ID || '').split(/[,\s]+/).filter(Boolean)) await send(env, a, { text: `✅ انتشر في القناة: <code>${esc(id)}</code> (نشره ${esc(by)})` });
    return;
  }
  if (text.startsWith('/test') && isAdmin(env, chat)) {
    const id = text.split(/\s+/)[1];
    const p = (await getPosts()).find((x) => x.id === id);
    if (!p) return send(env, chat, { text: 'اكتب: <code>/test ID</code>' });
    await send(env, chat, { text: `👀 كذا بيطلع في القناة (<code>${esc(id)}</code>):` });
    return sendPost(env, chat, p);
  }
  if (text === '/myid') return send(env, chat, { text: `رقمك: <code>${chat}</code>` });
  if (text === '/skills') return send(env, chat, catsMenu(d));
  if (text === '/courses') return send(env, chat, coursesMenu(d));
  if (text === '/kits') return send(env, chat, { text: 'اختر الحقيبة 👇', reply_markup: mainMenu(env) });
  if (text === '/request') return askRequest(env, chat);
  if (text === '/help') return send(env, chat, { text: HOW, reply_markup: mainMenu(env) });

  const m = findMatch(text, d);
  if (m && m.skill) { track(env, 'v:' + m.skill.slug); return send(env, chat, skillCard(m.skill, d, env)); }
  if (m && m.course) { track(env, 'v:' + m.course.slug); return send(env, chat, courseCard(m.course, env)); }
  if (m && m.courses) return send(env, chat, coursesMenu(d));
  if (m && m.kit) { track(env, 'v:' + m.kit.slug); return send(env, chat, kitCard(m.kit, d, env)); }
  if (m && m.kits) return send(env, chat, { text: 'عندنا ٣ حقائب، اختر وحدة 👇', reply_markup: mainMenu(env) });
  track(env, 'misses');
  return send(env, chat, { text: 'ما لقيت مهارة بهالاسم 🤔\nجرّب كلمة ثانية، أو اختر من القائمة:', reply_markup: mainMenu(env) });
}

const askRequest = (env, chat) =>
  tg(env, 'sendMessage', {
    chat_id: chat,
    text: `${REQ_MARK} في رد على هالرسالة 👇\nوش المهارة اللي تحتاجها؟ ووش مجال شغلك؟ وإذا عندك مثال، اذكره.`,
    reply_markup: { force_reply: true, input_field_placeholder: 'مثال: مهارة تكتب عروض أسعار لمكتب تصميم' },
  });

async function replyToUser(env, chat, msg, uid, text) {
  if (!text) return send(env, chat, { text: 'الرد لازم يكون نص 🙏' });
  const r = await tg(env, 'sendMessage', {
    chat_id: uid,
    text: `💬 <b>رد من فريق زاهي على طلبك</b>\n\n${esc(text.slice(0, 3500))}`,
    parse_mode: 'HTML',
    reply_markup: { inline_keyboard: [[{ text: '✍️ رد على الفريق', callback_data: 'req' }], [{ text: '↩️ القائمة', callback_data: 'menu' }]] },
  });
  if (!r.ok) return send(env, chat, { text: `⚠️ ما وصل الرد: ${esc(r.description || 'خطأ')}\n(ممكن صاحب الطلب أوقف البوت)` });
  track(env, 'replies');
  await send(env, chat, { text: '✅ وصل ردك لصاحب الطلب' });
  const me = msg.from || {};
  const by = me.username ? '@' + me.username : esc(me.first_name || 'مدير');
  const others = String(env.ADMIN_ID || '').split(/[,\s]+/).filter((a) => a && a !== String(chat));
  for (const a of others) await send(env, a, { text: `📨 ${by} رد على الطلب (<code>${uid}</code>):\n\n${esc(text.slice(0, 3000))}` });
}

const askReply = (env, chat, uid) =>
  tg(env, 'sendMessage', {
    chat_id: chat,
    text: `${REP_MARK} صاحب الطلب\nرقم: ${uid}\nاكتب ردك في رد على هالرسالة 👇 والبوت يوصله له باسم «بوت مكتبة زاهي».`,
    reply_markup: { force_reply: true, input_field_placeholder: 'اكتب ردك هنا' },
  });

async function onCallback(env, q) {
  const chat = q.message.chat.id;
  const mid = q.message.message_id;
  const d = await getData();
  const [k, v] = (q.data || '').split(':');
  let m = null;
  if (k === 'menu') m = { text: WELCOME, reply_markup: mainMenu(env) };
  else if (k === 'cats') m = catsMenu(d);
  else if (k === 'cat') m = catList(v, d);
  else if (k === 's') { const s = d.skills.find((x) => x.slug === v); if (s) { m = skillCard(s, d, env); track(env, 'v:' + v); } }
  else if (k === 'kit') { const x = d.kits.find((y) => y.slug === v); if (x) { m = kitCard(x, d, env); track(env, 'v:' + v); } }
  else if (k === 'how') m = { text: HOW, reply_markup: mainMenu(env) };
  else if (k === 'courses') m = coursesMenu(d);
  else if (k === 'c') { const c = (d.courses || []).find((y) => y.slug === v); if (c) { m = courseCard(c, env); track(env, 'v:' + v); } }
  await tg(env, 'answerCallbackQuery', { callback_query_id: q.id });
  if (k === 'rep') return isAdmin(env, chat) && /^\d+$/.test(v || '') ? askReply(env, chat, v) : null;
  if (k === 'sug') { const x = d.kits.find((y) => y.slug === v); return x ? askSuggest(env, chat, x) : null; }
  if (k === 'req') return askRequest(env, chat);
  if (m) {
    const r = await tg(env, 'editMessageText', {
      chat_id: chat, message_id: mid, text: m.text, parse_mode: 'HTML',
      reply_markup: m.reply_markup, disable_web_page_preview: true,
    });
    if (!r.ok) await send(env, chat, m);
  }
}

function sendPost(env, chat, p) {
  if (p.photo) return tg(env, 'sendPhoto', { chat_id: chat, photo: p.photo, caption: p.text.slice(0, 1024) });
  return tg(env, 'sendMessage', { chat_id: chat, text: p.text, link_preview_options: { is_disabled: true } });
}

async function runSchedule(env, when) {
  if (!env.CHANNEL_ID) return;
  const due = (await getPosts()).filter((p) => !p.manual && Math.abs(p.t - when) < 20 * 60 * 1000);
  const admins = String(env.ADMIN_ID || '').split(/[,\s]+/).filter(Boolean);
  for (const p of due) {
    const r = await sendPost(env, env.CHANNEL_ID, p);
    if (!r.ok) for (const a of admins) await tg(env, 'sendMessage', { chat_id: a, text: `⚠️ ما قدرت أنشر منشور ${p.at} في القناة: ${r.description || ''}` });
  }
}

export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil(runSchedule(env, event.scheduledTime));
  },

  async fetch(req, env, ctx) {
    env = Object.assign({}, env, { __ctx: ctx });
    const url = new URL(req.url);
    if (!env.BOT_TOKEN) return new Response('BOT_TOKEN ناقص: أضفه من Settings → Variables and Secrets', { status: 500 });

    if (url.pathname === '/setup') {
      const secret = await secretFor(env);
      const hook = await tg(env, 'setWebhook', {
        url: `${url.origin}/hook`, secret_token: secret,
        allowed_updates: ['message', 'callback_query'], drop_pending_updates: true,
      });
      await tg(env, 'setMyCommands', {
        commands: [
          { command: 'start', description: 'القائمة الرئيسية' },
          { command: 'skills', description: 'كل المهارات' },
          { command: 'kits', description: 'الحقائب' },
          { command: 'courses', description: 'دورات زاهي' },
          { command: 'request', description: 'اطلب مهارة' },
          { command: 'help', description: 'طريقة التثبيت' },
        ],
      });
      const me = await tg(env, 'getMe', {});
      return Response.json({ webhook: hook, bot: me.result && me.result.username });
    }

    if (url.pathname === '/hook' && req.method === 'POST') {
      if (req.headers.get('X-Telegram-Bot-Api-Secret-Token') !== (await secretFor(env))) {
        return new Response('forbidden', { status: 403 });
      }
      const u = await req.json();
      try {
        if (u.message) await onMessage(env, u.message);
        else if (u.callback_query) await onCallback(env, u.callback_query);
      } catch (e) {
        console.log('error', e && e.stack);
      }
      return new Response('ok');
    }
    return new Response('Zahi Skills bot ✓');
  },
};

export { norm, findMatch, courseCard, coursesMenu };
