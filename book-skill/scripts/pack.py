#!/usr/bin/env python3
"""يفحص مجلد المهارة الناتجة ويضغطه zip · من كتاب لمهارة

  python3 pack.py <مجلد-المهارة>

يتأكد من: SKILL.md موجود، فيه name و description، الاسم حروف إنجليزية صغيرة وشرطات،
الوصف أقل من 1024 حرف، وكل ملف مذكور في SKILL.md موجود.
"""
import re, sys, zipfile
from pathlib import Path

def main():
    if len(sys.argv) < 2: sys.exit(__doc__)
    d = Path(sys.argv[1]); s = d / "SKILL.md"; errs = []
    if not s.exists(): sys.exit("ما فيه SKILL.md")
    t = s.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---", t, re.S)
    if not m: sys.exit("SKILL.md لازم يبدأ بـ --- ... ---")
    fm = m.group(1)
    name = re.search(r"^name:\s*(.+)$", fm, re.M); desc = re.search(r"^description:\s*(>\s*\n)?(.*?)(?=^\w+:|\Z)", fm, re.M | re.S)
    if not name: errs.append("ناقص name")
    elif not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name.group(1).strip()): errs.append("name لازم حروف إنجليزية صغيرة وأرقام وشرطات")
    if not desc: errs.append("ناقص description")
    else:
        dl = len(" ".join(desc.group(2).split()))
        if dl > 1024: errs.append(f"description طويل ({dl} حرف، الحد 1024)")
    for ref in set(re.findall(r"`((?:chapters|references|scripts|assets)/[^`\s]+)`", t)):
        if "*" not in ref and "<" not in ref and not (d / ref).exists(): errs.append(f"ملف مذكور وما هو موجود: {ref}")
    if errs: print("❌ " + "\n❌ ".join(errs)); sys.exit(1)
    z = d.with_suffix(".zip")
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(d.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts: zf.write(f, f.relative_to(d.parent))
    print(f"✅ {z} ({z.stat().st_size // 1024} KB)")

if __name__ == "__main__":
    main()
