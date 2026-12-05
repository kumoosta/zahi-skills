// بوت مهارات زاهي ستوديو على تيليقرام · Cloudflare Worker
// المتغيرات (Settings → Variables and Secrets):
//   BOT_TOKEN    (Secret)  توكن البوت من BotFather
//   ADMIN_ID     (Text)    رقم حسابك في تيليقرام (يطلع لك من الأمر /myid)، عشان توصلك الطلبات
//   CHANNEL_URL  (Text، اختياري)  رابط القناة، مثل https://t.me/zahiskills
// بعد النشر افتح مرة وحدة: https://<اسم-الوركر>.workers.dev/setup

const DATA_URL = 'https://raw.githubusercontent.com/kumoosta/zahi-skills/main/bot/skills.json';
const REQ_MARK = '📝 اكتب طلبك';

const CATS = {
  design: '🎨 تصميم',
  marketing: '📈 تسويق ومحتوى',
  dev: '💻 برمجة',
  video: '🎬 فيديو موشن',
  other: '📚 مهارات ثانية',
};

const FALLBACK = __FALLBACK__;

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
    [{ text: '💻 حقيبة المبرمج', callback_data: 'kit:developer-kit' }, { text: '📚 كل المهارات', callback_data: 'cats' }],
    [{ text: '🛠️ كيف أثبّت؟', callback_data: 'how' }, { text: '💡 اطلب مهارة', callback_data: 'req' }],
  ];
  if (env.CHANNEL_URL) rows.push([{ text: '📢 القناة', url: env.CHANNEL_URL }]);
  return { inline_keyboard: rows };
}

const WELCOME =
  'هلا والله 👋\n' +
  'هنا مكتبة <b>مهارات Claude المجانية</b> من زاهي ستوديو.\n\n' +
  'اكتب اسم المهارة أو الكلمة اللي شفتها في الفيديو (مثل: <b>أمان</b>، <b>جداول</b>، <b>حقيبة</b>)، أو اختر من تحت 👇';

function skillCard(s, d) {
  const text =
    `<b>${esc(s.name)}</b>\n\n${esc(s.desc)}\n\n` +
    '<b>التثبيت:</b> حمّل الملف (لا تفك الضغط)، وفي Claude افتح ' +
    '<code>Customize</code> ← <code>Skills</code> ← <code>+</code> ← <code>Upload a skill</code>.';
  const kb = [
    [{ text: '⬇️ تحميل المهارة', url: s.url }],
    [{ text: 'تفاصيل على GitHub', url: `${d.repo}/tree/main/${s.slug}` }],
    [{ text: '↩️ القائمة', callback_data: 'menu' }],
  ];
  return { text, reply_markup: { inline_keyboard: kb } };
}

function kitCard(k, d) {
  const list = d.skills.filter((s) => s.cat === k.cat).map((s) => `• ${esc(s.name)}`).join('\n');
  const text =
    `${k.emoji} <b>${esc(k.name)}</b> · ${ar(k.count)} ${k.count > 10 ? 'مهارة' : 'مهارات'}\n\n${list}\n\n` +
    '<b>التثبيت في Claude Code (سطرين):</b>\n' +
    '<code>/plugin marketplace add kumoosta/zahi-skills</code>\n' +
    `<code>/plugin install ${k.slug}@zahi-skills</code>\n\n` +
    'وإذا كانت عندك قبل، حدّثها بـ <code>/plugin marketplace update zahi-skills</code>';
  const kb = [
    [{ text: 'المهارات وحدة وحدة', callback_data: `cat:${k.cat}` }],
    [{ text: 'تفاصيل على GitHub', url: `${d.repo}#readme` }],
    [{ text: '↩️ القائمة', callback_data: 'menu' }],
  ];
  return { text, reply_markup: { inline_keyboard: kb } };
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

async function onMessage(env, msg) {
  const chat = msg.chat.id;
  if (msg.chat.type !== 'private') return;
  const d = await getData();
  const text = (msg.text || '').trim();

  // طلب مهارة: رد على رسالة «اكتب طلبك»
  if (msg.reply_to_message && (msg.reply_to_message.text || '').startsWith(REQ_MARK)) {
    if (!text || text.length < 5) return send(env, chat, { text: 'اكتب طلبك بجملة أو جملتين 🙏' });
    if (env.ADMIN_ID) {
      const u = msg.from || {};
      const who = u.username ? '@' + u.username : esc([u.first_name, u.last_name].filter(Boolean).join(' '));
      await tg(env, 'sendMessage', {
        chat_id: env.ADMIN_ID,
        text: `💡 <b>طلب مهارة جديد</b>\nمن: ${who} (<code>${u.id}</code>)\n\n${esc(text.slice(0, 3500))}`,
        parse_mode: 'HTML',
      });
    }
    return send(env, chat, {
      text: 'وصل طلبك 🙌\nنختار كل أسبوع طلب أو طلبين نسويهم مجانًا، ونعلن عنهم في القناة. لا ترسل بيانات عملاء أو كلمات سر.',
      reply_markup: mainMenu(env),
    });
  }

  if (text.startsWith('/start')) {
    const p = text.split(' ')[1];
    if (p) {
      const k = d.kits.find((x) => x.slug === p);
      if (k) return send(env, chat, kitCard(k, d));
      const s = d.skills.find((x) => x.slug === p);
      if (s) return send(env, chat, skillCard(s, d));
    }
    return send(env, chat, { text: WELCOME, reply_markup: mainMenu(env) });
  }
  if (text === '/myid') return send(env, chat, { text: `رقمك: <code>${chat}</code>` });
  if (text === '/skills') return send(env, chat, catsMenu(d));
  if (text === '/kits') return send(env, chat, { text: 'اختر الحقيبة 👇', reply_markup: mainMenu(env) });
  if (text === '/request') return askRequest(env, chat);
  if (text === '/help') return send(env, chat, { text: HOW, reply_markup: mainMenu(env) });

  const m = findMatch(text, d);
  if (m && m.skill) return send(env, chat, skillCard(m.skill, d));
  if (m && m.kit) return send(env, chat, kitCard(m.kit, d));
  if (m && m.kits) return send(env, chat, { text: 'عندنا ٣ حقائب، اختر وحدة 👇', reply_markup: mainMenu(env) });
  return send(env, chat, { text: 'ما لقيت مهارة بهالاسم 🤔\nجرّب كلمة ثانية، أو اختر من القائمة:', reply_markup: mainMenu(env) });
}

const askRequest = (env, chat) =>
  tg(env, 'sendMessage', {
    chat_id: chat,
    text: `${REQ_MARK} في رد على هالرسالة 👇\nوش المهارة اللي تحتاجها؟ ووش مجال شغلك؟ وإذا عندك مثال، اذكره.`,
    reply_markup: { force_reply: true, input_field_placeholder: 'مثال: مهارة تكتب عروض أسعار لمكتب تصميم' },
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
  else if (k === 's') { const s = d.skills.find((x) => x.slug === v); if (s) m = skillCard(s, d); }
  else if (k === 'kit') { const x = d.kits.find((y) => y.slug === v); if (x) m = kitCard(x, d); }
  else if (k === 'how') m = { text: HOW, reply_markup: mainMenu(env) };
  await tg(env, 'answerCallbackQuery', { callback_query_id: q.id });
  if (k === 'req') return askRequest(env, chat);
  if (m) {
    const r = await tg(env, 'editMessageText', {
      chat_id: chat, message_id: mid, text: m.text, parse_mode: 'HTML',
      reply_markup: m.reply_markup, disable_web_page_preview: true,
    });
    if (!r.ok) await send(env, chat, m);
  }
}

export default {
  async fetch(req, env) {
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

export { norm, findMatch };
