> **مثال للوضع ب.** مشروع حقيقي مجهول الاسم: Laravel 12 + Filament 4 + Inertia/Vue. ما كان فيه CLAUDE.md، بس فيه مستند معماري ٩٠٠+ سطر و README.
> **الطول:** ٧٦ سطر · **كل قاعدة** تحققت منها في الكود قبل كتابتها.
> **مثال على القاعدة ٣:** المستند يقول «كل زر `min-h-11`»، والكود ما فيه ولا زر عليه هذا الصنف، لأنه موجود داخل `.btn` في `app.css`. فصارت القاعدة «استخدم `.btn`».

---

# CLAUDE.md · موقع مجتمع مشجعين

موقع جماهيري عربي (RTL فقط) لمتابعة لاعب: عداد أهداف، مباريات، توقعات ونقاط، ملفات مشجعين، تعليقات، اشتراكات بريد، PWA.
**الحزمة:** Laravel 12 · Filament 4 (لوحة `/admin`) · Inertia 2 + Vue 3 (`<script setup lang="ts">`) · Tailwind 3 · MySQL · Pest 4.
**الفكرة:** Laravel يملك كل شي (المسارات والصلاحيات والتحقق والبيانات)، وVue يعرض اللي يجيه عبر Inertia بس. ما فيه API منفصل، وما فيه Pinia.

## الأوامر
- تشغيل محلي كامل: `composer dev` (الخادم + الطابور + السجلات + Vite). الموقع `http://project.test`
- بناء الواجهة: `npm run build` (= `vue-tsc && vite build`، **يفشل عند أي خطأ أنواع**)
- الاختبارات: `./vendor/bin/pest` (على قاعدة `app_testing`، لازم تكون موجودة بـ utf8mb4)
- تنسيق PHP: `vendor/bin/pint`
- الجدولة محليًا: `php artisan schedule:work`
- فحص جاهزية الخادم: `php artisan app:doctor`

## وين كل شي
- `app/Http/Controllers/` متحكمات رفيعة: تحقق ← Service ← `Inertia::render` أو `back()`
- `app/Services/` منطق الأعمال كله (`PredictionService`، `GoalLedgerService`، `UserModerationService`، `SettingsService`، `AuditLogger`…)
- `app/Policies/UserPolicy.php` صلاحيات العمليات على الأعضاء
- `app/Filament/Resources/<X>/` مورد لكل جدول: `Pages/` + `Schemas/` + `Tables/`
- `resources/js/Pages/<Area>/` صفحة Inertia لكل مسار · `Components/` مكونات مشتركة · `lib/` دوال مساعدة
- `resources/css/app.css` ملف التنسيق الوحيد (أصناف `.card` و`.btn`…)
- `routes/web.php` ثلاث كتل: عامة / مشاركة (`auth` + `participant` + throttle) / حساب (`auth` + `noindex`)
- `routes/auth.php` الدخول والتسجيل مع حدود المحاولات · `routes/console.php` الجدولة
- `config/site.php` القيم الافتراضية لإعدادات اللوحة · `deploy/` سكربتات النشر

## قواعد دائمة
- **كل مسار له اسم ومتحكم**، بدون closures (عشان `route:cache`)، وكل معامل مقيّد (`whereNumber`…).
- **المنطق في `app/Services`**، مو في المتحكم ولا في مكون Vue.
- **البيانات للواجهة عبر `toPublicArray()` أو قائمة بيضاء.** لا تمرر موديل كامل لـ Inertia. البريد ما يوصل لأي صفحة عامة أبدًا.
- **الإعدادات تُقرأ عبر `SettingsService::get()`**، وأي إعداد جديد له قيمة افتراضية في `config/site.php`.
- **التحقق** بـ `$request->validate([...], [رسائل عربية])`. أخطاء المنطق الأعمق: `ValidationException::withMessages()` من الـ Service.
- **رسائل النجاح والخطأ** بـ `back()->with('success'|'error', '...')` (يعرضها `FlashToast.vue`).
- **قبل ما تكتب مكوّن جديد** دوّر في `Components/` و`app.css`. لا ألوان أو مقاسات حرفية خارج الرموز.

## الأمان (لا تتنازل عنها)
- **أي مسار يغيّر بيانات** يكون داخل مجموعة الـ middleware المناسبة، **وأي عملية حساسة تمر عبر Policy أو `Gate::authorize` في الخادم** حتى لو الزر مخفي في الواجهة.
- **`role` و`banned_at` مو ضمن `$fillable`** وتتغير فقط عبر `UserModerationService`. لا تضيفها لـ `$fillable` ولا تستخدم `$request->all()` في `create`/`update`.
- **كل إجراء إداري يُسجَّل** بـ `AuditLogger::log(...)`.
- **صفحات وموارد Filament** لازم فيها `canViewAny()` أو `canAccess()` صريحة.
- **رفع الصور من الواجهة** عبر `ImageUploadService` بس (يعيد الترميز لـ WebP باسم عشوائي). لا تحفظ ملف مرفوع كما هو.
- **مسار جديد لنموذج عام أو دخول؟** ضيف له `throttle`.
- **لا `v-html`** على أي نص من مستخدم.
- **لا تقرأ `.env` ولا تطبع قيمه.** إعدادات الإنتاج في `deploy/env.production.template`.

## قاعدة البيانات
- **ملف ترحيل لكل وحدة وظيفية** (مو لكل جدول)، بأطوال حقول صريحة وفهارس على أعمدة الفلترة.
- **لا تعدّل ترحيل منشور.** أي تغيير = ترحيل جديد.
- **العلاقات المتعددة** عبر `Relation::morphMap` بأسماء قصيرة ثابتة (`'user'`، `'comment'`) في `AppServiceProvider`.
- **الحفظ اللي فيه تنافس على الوقت** (مثل إغلاق التوقع عند بداية المباراة) داخل `DB::transaction` مع `lockForUpdate()`.
- **الأوقات تُخزن UTC.** الإدارة تُدخل بتوقيت `ADMIN_TIMEZONE` (الرياض افتراضيًا)، والزائر يشوف بتوقيت جهازه.
- **سجل الأهداف ما يُحذف منه شي مؤكد.** التصحيح بـ «عكس الهدف» أو «تعديل موثق». و«تأكيد الهدف» هو وحده اللي يطلق `GoalConfirmed` والبريد.

## الواجهة والعربية
- `<html lang="ar" dir="rtl">` ثابت. لا أنماط اتجاه يدوية؛ Tailwind يتبع `dir`.
- **الحقول اللاتينية** (بريد، اسم مستخدم، أرقام) تاخذ `dir="ltr"` على العنصر نفسه.
- **الجوال أولًا:** اكتب لعرض 360px ثم `sm:` و`lg:`، وما فيه تمرير أفقي للصفحة.
- **الأزرار بصنف `.btn` والحقول بصنف الحقل في `app.css`**: فيهم مقاس اللمس (`min-h-11`) وحجم الخط (`text-base`) جاهز. لا تبني زر من الصفر.
- **الصور المولّدة بالعربي** (بطاقات المشاركة) تُشكَّل بـ ar-php قبل GD.

## البيئة والنشر (فخاخ معروفة)
- **الإنتاج cPanel مشترك بدون SSH.** أي أمر على الخادم يكون عبر Cron مؤقت، ولا تقترح خطوات تحتاج Terminal.
- **الطابور والجلسات والكاش** كلها بمشغّل `database`. Cron واحد يشغّل `schedule:run`، وهو اللي يشغّل الطابور.
- **مجلد public مختلف على الخادم:** `bootstrap/app.php` يقرأ `APP_PUBLIC_PATH`. لا تغيّر هذا المنطق.
- **Service Worker يشتغل على HTTPS بس**، فما راح يتسجّل على `http://project.test`. هذا طبيعي مو عطل.
- **البريد محليًا** `MAIL_MAILER=log`، والرسائل تنكتب في `storage/logs/laravel.log`.
- **حزمة التحديث:** `deploy/build-update.ps1`، وبعد الرفع `app:post-deploy`. **لا تنشر بنفسك.**

## قبل ما تقول «خلصت»
1. `vendor/bin/pint` ثم `./vendor/bin/pest` ثم `npm run build`، والثلاثة ينجحون.
2. أي ميزة فيها صلاحيات: اختبار Pest يثبت إن العضو العادي **ممنوع**، مو بس إن المدير مسموح.
3. افتح الصفحة على 360px و1280px وجرّب النموذج ورسائل الخطأ.
4. لو غيّرت شي يخالف هذا الملف، قل وش اختلف وليش.

## مراجع (اقرأها عند الحاجة، مو كل جلسة)
- البنية ونظام التصميم بالتفصيل: `PROJECT_ARCHITECTURE_AND_DESIGN_REFERENCE.md` (٩٠٠+ سطر)
- التشغيل والمزامنة والبريد: `README.md` · النشر: `deploy/DEPLOY.md`
