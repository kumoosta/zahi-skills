# تحليل قاعدة البيانات: كاموستا

> **النوع:** قاعدة موجودة. حللتها من ملفات migrations والموديلات وملفات SQL اللي تنعدّل بها قاعدة الإنتاج
> **المصدر:** مشروع Laravel (٥٩ ملف migration + الموديلات + ملفات SQL للإنتاج)
> **ما تم لمسه:** قراءة فقط. ما اتصلت بقاعدة البيانات، وما انقرأ `.env`.

---

## ١. القاعدة في أرقام

| البند | العدد |
|---|---|
| جداول التطبيق | **٤١** (و١٣ جدول خاص بـ Laravel والصلاحيات) |
| علاقات بمفتاح أجنبي حقيقي (FK) | ٢٨ |
| أعمدة تشير لجدول ثاني **بدون** مفتاح أجنبي | ٥ |
| أعمدة JSON | ٢٨ |
| أكبر جدول بالأعمدة | `schools` (٤٢ عمود) |

## ٢. الخريطة: الجداول الأساسية

```mermaid
erDiagram
    cities ||--o{ schools : "فيها"
    schools ||--o{ school_programs : "تقدّم"
    schools |o--o{ gallery_photos : "صور"
    media |o..o{ schools : "logo_id / hero_image_id (بدون FK)"
    guides ||--o{ guide_categories : "cascade"
    guide_categories ||--o{ guide_pages : "cascade"
    guide_pages ||--o{ guide_page_relations : "مقالات ذات صلة"
    guide_pages ||--|| guide_page_views : "عداد"
    leads ||--o{ lead_activities : "سجل"
    users |o--o{ lead_activities : "مين سوّاها"
    users ||--o{ saved_tourism_plans : "خطط"
    users |o--o{ placement_attempts : "اختبارات"
    placement_tests ||--o{ placement_sections : ""
    placement_sections ||--o{ placement_questions : ""
    placement_tests ||--o{ placement_attempts : "cascade"
    booking_providers ||--o{ tourism_services : "cascade"
    tourist_destinations }o--o{ tourism_services : "destination_service"
    tourist_destinations |o--o{ tourist_destinations : "parent_id"
    analytics_sessions ||--o{ analytics_pageviews : ""
```

**الوحدات:**
- **المحتوى:** `pages` · `static_pages` · `redirects` · `not_found_logs` · `settings` · `media`
- **المعاهد:** `cities` · `schools` · `school_programs` · `gallery_*`
- **الدليل:** `guides` ← `guide_categories` ← `guide_pages` (+ `relations` و`views`)
- **العملاء:** `leads` · `lead_activities` · `consultation_clicks` · `wizard_questions` · `wizard_options`
- **السياحة:** `tourist_destinations` · `tourism_services` · `booking_providers` · `booking_clicks`
- **الأعضاء والاختبار:** `users` · `placement_*` · `saved_tourism_plans`
- **التسويق والتحليلات:** `newsletter_*` · `analytics_*` · `reels` · `testimonials`

---

## ٣. الملاحظات: مرتبة حسب الخطر 🔍

### 🔴 ١. حذف قسم من الدليل يمسح كل مقالاته
- **وش يصير:** `guide_pages.guide_category_id` و`guide_categories.guide_id` معمولة `cascadeOnDelete`. وفي لوحة التحكم فيه زر حذف للأقسام (`GuideCategoryResource`) وللأدلة (`GuideResource`).
- **الأثر:** ضغطة حذف وحدة على قسم تمسح كل المقالات اللي تحته بصمت، ومعها عدادات المشاهدات والروابط بينها. والمقالات هذي هي اللي تجيب الزيارات من قوقل.
- **الحل:** تغيير العلاقة إلى `restrictOnDelete`، يعني ما ينحذف قسم فيه مقالات، أو إضافة `SoftDeletes` للمقالات.

### 🔴 ٢. قاعدة الإنتاج تتعدّل يدويًا، وبعض التعديلات مو مسجلة
- **وش يصير:** الموقع على cPanel، والتعديلات تنفَّذ بملفات SQL في phpMyAdmin. الملفات الجديدة تضيف سطر في جدول `migrations`، مثل `deploy_2026_11_30_leads.sql`. لكن ملفات أقدم ما تضيفه: `production/2026_05_13_add_comparison_fields_to_schools.sql` و`2026_07_22_add_cover_path_guide_pages.sql` و`deploy_wizard.sql`.
- **الأثر:** لو أحد شغّل `php artisan migrate` على السيرفر، Laravel بيحاول يضيف أعمدة موجودة أصلًا ويوقف بخطأ في نص النشر. والأهم: **ما أحد يعرف بالضبط شكل قاعدة الإنتاج**.
- **التأكيد:** نقارن `SELECT migration FROM migrations` على الإنتاج مع ملفات `database/migrations`.
- **الحل:** ملف SQL واحد يسجّل الناقص في `migrations`، والقاعدة من اليوم: كل ملف SQL يدوي لازم يسجّل نفسه.

### 🟠 ٣. جدول التحليلات يكبر للأبد بدون فهرس على التاريخ
- **وش يصير:** كل زيارة صفحة تنحفظ سطر في `analytics_pageviews`، وما فيه أي حذف للقديم. ولوحة التحليلات تبحث بـ `whereDate('created_at', today())` (`Analytics.php:32`)، والعمود **ما عليه فهرس**. وحتى لو انضاف فهرس، `whereDate` ما يستفيد منه.
- **الأثر:** بعد كم شهر من الزيارات، صفحة التحليلات تبطّئ، وتثقّل السيرفر المشترك كله.
- **الحل:** إضافة فهرس `created_at`، واستبدال `whereDate` بـ `where('created_at', '>=', today())`، وأمر شهري يحذف أو يلخّص اللي أقدم من ٦ شهور.

### 🟠 ٤. الصور محفوظة بطريقتين
- **وش يصير:** المعاهد عندها `logo_id` و`hero_image_id` اللي تشير لجدول `media`، **وفي نفس الوقت** عندها `logo_path` و`hero_path` نص مباشر. والكود يستخدم الطريقتين: `SchoolController` يقرأ الاثنين.
- **وأعمدة `*_image_id`** (في `schools` و`cities` و`guides` و`guide_pages`) **ما عليها مفتاح أجنبي**. يعني لو انحذفت صورة من `media`، يظل الرقم يشير لشي مو موجود.
- **الأثر:** لو تغيّرت الصورة بطريقة وحدة، الثانية تظل قديمة، وتظهر الصورتين في أماكن مختلفة من الموقع.
- **الحل:** نختار طريقة وحدة. بما إن أغلب الكود الجديد يستخدم `*_path`، ننقل الباقي عليها ونوقف استخدام `*_image_id`.

### 🟠 ٥. «المقالات ذات الصلة» محفوظة بطريقتين
- **وش يصير:** `guide_pages.related_slugs` (JSON فيه روابط) **وجدول** `guide_page_relations`، والاثنين مستخدمين في `GuideController`.
- **الأثر:** المحرر يعدّل في مكان، والموقع يعرض من المكان الثاني.
- **الحل:** نعتمد الجدول، لأن فيه مفتاح أجنبي ويتنظف تلقائيًا لو انحذف مقال، ونلغي `related_slugs`.

### 🟡 ٦. اسم العمود يقول تاريخ، والقيمة نص
- `leads.start_date` نوعه `string`، والقيم فيه مثل `within_3m`. أي أحد يقرأ الاسم بيتوقع تاريخ، ويحاول يرتّب أو يفلتر عليه كتاريخ.
- **الحل:** تغيير الاسم إلى `start_window`. ولو تبي تاريخ فعلي، نحسبه من تاريخ إنشاء العميل.

### 🟡 ٧. حالات ومصادر العملاء بدون قيود في القاعدة
- `leads.status` و`leads.source_type` وإجابات المعالج كلها `string` حر، والقيم المسموحة موجودة في الكود بس (`Lead::STATUSES`). أي سكربت أو استيراد يقدر يكتب `Booked` بدل `booked`، فيختفي العميل من الفلاتر.
- **الحل:** قيد `CHECK`، أو Enum في PHP مع cast في الموديل.

### 🟡 ٨. حقل `users.type` شبه ميت، وصار «أدمن» للكل
- الـ migration اللي أضافته حوّل **كل المستخدمين الموجودين وقتها** إلى `admin` (`add_type_and_phone_to_users_table`)، والقيم المسموحة `admin` و`member` بس، بينما الأدوار الحقيقية ثلاثة: `admin` و`editor` و`agent`. ودالة `isAdmin()` ما تُستخدم في أي مكان.
- **الحل:** نعتمد أدوار Spatie بس، ونحذف `type` أو نخليه للتمييز بين «عضو» و«فريق».

### 🟡 ٩. عدّادين للمشاهدات
- `guide_page_views.view_count` و`analytics_pageviews` يحسبون نفس الشي بطريقتين، وأرقامهم بتختلف.

### 🟡 ١٠. السعر في مكانين
- `schools.price_from_usd` و`school_programs.price_per_week`. لو تغيّر سعر البرنامج، «السعر يبدأ من» في المقارنة يظل قديم.
- **الحل:** «يبدأ من» يُحسب من أقل سعر برنامج، أو على الأقل يطلع تنبيه في لوحة التحكم لو اختلفوا.

---

## ٤. أشياء ممتازة في القاعدة ✓
- `placement_attempts` تستخدم **UUID** كمفتاح، فما أحد يقدر يخمّن رابط نتيجة طالب ثاني.
- `schools.city_id` معمول `restrictOnDelete`: ما تنحذف مدينة فيها معاهد.
- `analytics_likes` عليها `unique` مركّب يمنع تكرار الإعجاب.
- البيانات العربية `utf8mb4` في كل مكان.

## ٥. أول ٣ إصلاحات
1. **حماية المقالات من الحذف المتسلسل** (🔴 ١)
2. **مزامنة جدول `migrations` على الإنتاج** (🔴 ٢)
3. **فهرس التاريخ وتنظيف التحليلات** (🟠 ٣)

## ٦. أسئلة ما تجاوب عليها الملفات
1. كم سطر حاليًا في `analytics_pageviews` على الإنتاج؟
2. هل `database/production/*.sql` كلها اتنفذت على الإنتاج، أو بعضها بس؟
3. هل فيه أحد يحذف أقسام الدليل من اللوحة، أو الحذف نادر؟
