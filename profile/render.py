#!/usr/bin/env python3
"""Animated SVG profile cards for the GitHub profile README.

Run:  python profile/render.py            (live data when GITHUB_TOKEN is set, else labeled sample data)
      STATIC=1 python profile/render.py   (renders the final frame of every animation, no motion)

Everything a card needs is embedded in the SVG (subset fonts as base64 WOFF, logo paths,
the avatar), so it works inside GitHub's <img> sandbox: no JavaScript, no external requests.
Edit the CONFIG block below to change your details.
"""
import os, io, re, json, math, base64, random, datetime as dt
import urllib.request, urllib.error
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools import subset

ROOT = Path(__file__).resolve().parent
OUT = Path(os.environ["OUT_DIR"]) if os.environ.get("OUT_DIR") else ROOT / "cards"
STATIC = os.environ.get("STATIC") == "1"
TOKEN = os.environ.get("GITHUB_TOKEN")

# ----------------------------------------------------------------------------- CONFIG
USER = os.environ.get("PROFILE_USER", "ashaydeshpande31")
NAME = "Ashay A.S. Deshpande"
ROLES = ["Aspiring Full Stack Developer", "Cloud Builder", "Frontend Developer", "Problem Solver"]
LOCATION = "Amravati, Maharashtra, India"
COLLEGE = "B.Tech IT, Sipna College of Engineering & Technology (2025-2029)"
LEARNING = "DSA, CS fundamentals, AWS cloud, Git branching and PRs"
STATUS = "building"
EMAIL = os.environ.get("PROFILE_EMAIL", "")  # only used for the mailto link, which the README sets itself
LINKEDIN = "https://www.linkedin.com/in/ashay-deshpande-554683387"

# Tools shown on the three 3D rings (slug must exist in icons.json). 12 per ring.
STACK = [
    ("// frontend", "#D9A441", ["html5", "css", "javascript", "typescript", "react", "vite",
                                "tailwindcss", "nextdotjs", "threedotjs", "greensock", "framer", "sass"]),
    ("// backend and data", "#F0D59A", ["python", "django", "nodedotjs", "express", "flask", "mysql",
                                        "postgresql", "mongodb", "sqlite", "firebase", "supabase", "cplusplus"]),
    ("// cloud and tools", "#7FB59C", ["aws", "git", "github", "vercel", "render", "docker",
                                       "linux", "githubactions", "figma", "postman", "netlify", "vscode"]),
]
STACK_LABEL = {"html5": "HTML5", "css": "CSS", "javascript": "JavaScript", "typescript": "TypeScript", "react": "React",
               "vite": "Vite", "tailwindcss": "Tailwind", "nextdotjs": "Next.js", "threedotjs": "Three.js",
               "greensock": "GSAP", "framer": "Framer", "sass": "Sass", "python": "Python", "django": "Django",
               "nodedotjs": "Node.js", "express": "Express", "flask": "Flask", "mysql": "MySQL",
               "postgresql": "PostgreSQL", "mongodb": "MongoDB", "sqlite": "SQLite", "firebase": "Firebase",
               "supabase": "Supabase", "cplusplus": "C++", "aws": "AWS", "git": "Git", "github": "GitHub",
               "vercel": "Vercel", "render": "Render", "docker": "Docker", "linux": "Linux",
               "githubactions": "Actions", "figma": "Figma", "postman": "Postman", "netlify": "Netlify",
               "vscode": "VS Code"}

# Tech orbiting the avatar in the header
ORBIT = ["react", "javascript", "python", "django", "tailwindcss", "git", "aws", "vite"]

# Competitive programming. Set username/count when you have them (count=None shows a dash).
PLATFORMS = [
    dict(slug="leetcode", name="LeetCode", user=None, count=None, unit="problems solved", color="tang",
         url="https://leetcode.com"),
    dict(slug="codechef", name="CodeChef", user=None, count=None, unit="problems solved", color="blush",
         url="https://www.codechef.com"),
    dict(slug="geeksforgeeks", name="GeeksforGeeks", user=None, count=None, unit="problems solved", color="sage",
         url="https://www.geeksforgeeks.org"),
    dict(slug="hackerrank", name="HackerRank", user="ashay_deshpande1", count=None, unit="problems solved",
         color="butter", url="https://www.hackerrank.com/profile/ashay_deshpande1"),
]

PROJECTS = [
    dict(name="sipna-aws-club-website", desc="Cinematic site for the AWS Student Builder Group at Sipna with a boot intro, circuit-board animation and an events and team system.",
         lang=("JavaScript", "#F7DF1E"), tech=["react", "vite", "tailwindcss", "greensock", "threedotjs"], color="tang",
         url="https://sipnaaws-club.vercel.app"),
    dict(name="certify-app", desc="Certificate automation for event organisers: upload a participant list and Certify emails the certificates from your own Gmail.",
         lang=("Python", "#3776AB"), tech=["python", "django", "google", "render"], color="blush",
         url=f"https://github.com/{USER}/certify-app"),
    dict(name="kaushal-setu", desc="Team delta-X entry for Smart India Hackathon 2026 (Smart Education): linking skill programs with real industry needs.",
         lang=("JavaScript", "#F7DF1E"), tech=["react", "nodedotjs", "git"], color="sage",
         url=f"https://github.com/{USER}"),
    dict(name="portfolio", desc="Bold, minimal personal portfolio in plain HTML and CSS with outlined typography and a clean list of social links.",
         lang=("HTML", "#E34F26"), tech=["html5", "css", "github"], color="butter",
         url=f"https://github.com/{USER}/portfolio"),
]

LINKS = [
    ("gmail", "Email", f"mailto:{EMAIL}"),
    ("linkedin", "LinkedIn", LINKEDIN),
    ("github", "GitHub", f"https://github.com/{USER}"),
    ("leetcode", "LeetCode", "https://leetcode.com"),
    ("codechef", "CodeChef", "https://www.codechef.com"),
    ("geeksforgeeks", "GeeksforGeeks", "https://www.geeksforgeeks.org"),
    ("hackerrank", "HackerRank", "https://www.hackerrank.com/profile/ashay_deshpande1"),
]
FOOTER_TEXT = "Thanks for stopping by - let's build something that scales."

# ----------------------------------------------------------------------------- THEME
BG, BORDER, TEXT, MUTED = "#0F1012", "#26292E", "#F4EFE6", "#A29C94"
TANG, BUTTER, SAGE, BLUSH = "#D9A441", "#F0D59A", "#7FB59C", "#D7A0A6"
ACC = {"tang": TANG, "butter": BUTTER, "sage": SAGE, "blush": BLUSH}
HEAT = ["#1A1C20", "#26362F", "#3F6B58", "#7FB59C", "#F0D59A", "#D9A441"]
W, HALF = 1280, 630
MW = 420          # canvas width of the phone layouts
MOB = False       # set while the phone versions are being drawn
EASE_OUT = "cubic-bezier(.2,.8,.2,1)"
ICONS = json.loads((ROOT / "icons.json").read_text())


# ----------------------------------------------------------------------------- small helpers
def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def f2(x):
    s = f"{x:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgb2hex(c):
    return "#%02X%02X%02X" % tuple(max(0, min(255, int(round(v)))) for v in c)


def mix(a, b, t):
    A, B = hex2rgb(a), hex2rgb(b)
    return rgb2hex([A[i] + (B[i] - A[i]) * t for i in range(3)])


def shade(h, f):  # f<0 darker, f>0 lighter
    return mix(h, "#000000", -f) if f < 0 else mix(h, "#FFFFFF", f)


def luminance(h):
    r, g, b = [v / 255 for v in hex2rgb(h)]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def brand_color(h):  # darken very light brand colours so they read on the cream ball
    return shade(h, -0.45) if luminance(h) > 0.55 else h


def fmt(n):
    n = int(n)
    if n >= 10000: return f"{n / 1000:.0f}k"
    if n >= 1000: return f"{n / 1000:.1f}k".replace(".0k", "k")
    return str(n)


def sm(markup):  # SMIL only when animating
    return "" if STATIC else markup


def pct_keys(pairs):
    """pairs: list of (percent, css-declaration-string) -> keyframe body"""
    return "".join(f"{f2(p)}%{{{d}}}" for p, d in pairs)


# ----------------------------------------------------------------------------- fonts
FONT_SEARCH = {
    "bg500": ("bricolage-grotesque", "latin-500-normal.woff", ["BricolageGrotesque-Regular.ttf"]),
    "bg700": ("bricolage-grotesque", "latin-700-normal.woff", ["BricolageGrotesque-Bold.ttf"]),
    "bg800": ("bricolage-grotesque", "latin-800-normal.woff", ["BricolageGrotesque-Bold.ttf"]),
    "fm": ("fragment-mono", "latin-400-normal.woff", ["DMMono-Regular.ttf", "JetBrainsMono-Regular.ttf"]),
}
FONT_DIRS = [ROOT / "fonts", ROOT / ".fonts" / "node_modules" / "@fontsource", Path("/mnt/skills/examples/canvas-design/canvas-fonts")]
FONT_CSS = {"bg500": ("BG", 500), "bg700": ("BG", 700), "bg800": ("BG", 800), "fm": ("FM", 400)}


class Font:
    def __init__(self, path):
        self.path = path
        self.tt = TTFont(str(path))
        self.upem = self.tt["head"].unitsPerEm
        self.cmap = self.tt.getBestCmap()
        self.hmtx = self.tt["hmtx"]

    def adv(self, ch):
        g = self.cmap.get(ord(ch))
        return self.hmtx[g][0] if g else self.upem * 0.55

    def width(self, text, size, ls=0.0):
        return sum(self.adv(c) for c in text) * size / self.upem + ls * len(text)

    def subset_b64(self, chars):
        opts = subset.Options()
        opts.flavor = "woff"
        opts.layout_features = []
        opts.hinting = False
        opts.name_IDs = []
        opts.notdef_outline = False
        f = subset.load_font(str(self.path), opts)
        sub = subset.Subsetter(opts)
        sub.populate(text="".join(sorted(chars)) + " ")
        sub.subset(f)
        buf = io.BytesIO()
        subset.save_font(f, buf, opts)
        return base64.b64encode(buf.getvalue()).decode()


_FONTS = {}
FONT_SOURCES_USED = {}


def font(key):
    if key in _FONTS:
        return _FONTS[key]
    pkg, fname, fallbacks = FONT_SEARCH[key]
    path = None
    for d in FONT_DIRS:
        cand = d / pkg / "files" / f"{pkg}-{fname}"
        if cand.exists():
            path = cand
            break
        cand = d / f"{pkg}-{fname}"
        if cand.exists():
            path = cand
            break
    if path is None:
        for d in FONT_DIRS:
            for fb in fallbacks:
                if (d / fb).exists():
                    path = d / fb
                    break
            if path:
                break
    if path is None:
        raise SystemExit(f"No font found for {key}. Run: npm install --prefix profile/.fonts @fontsource/bricolage-grotesque @fontsource/fragment-mono")
    FONT_SOURCES_USED[key] = path.name
    _FONTS[key] = Font(path)
    return _FONTS[key]


def tw(text, key, size, ls=0.0):
    return font(key).width(text, size, ls)


def wrap(text, key, size, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if tw(t, key, size) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


# ----------------------------------------------------------------------------- icons
def icon(slug, x, y, size, fill=None, extra=""):
    ic = ICONS[slug]
    fill = fill or ic["color"]
    rule = ' fill-rule="evenodd"' if ic.get("evenodd") else ""
    return (f'<path transform="translate({f2(x)} {f2(y)}) scale({f2(size / 24)})" d="{ic["d"]}" fill="{fill}"{rule} {extra}/>')


# ----------------------------------------------------------------------------- Card
class Card:
    def __init__(self, name, w, h, title, uses_data=False, desc=""):
        self.name, self.w, self.h, self.title, self.desc = ("m-" + name if MOB else name), w, h, title, desc
        self.uses_data = uses_data
        self.defs, self.css, self.body = [], [], []
        self.chars = {k: set() for k in FONT_SEARCH}
        self._uid = 0

    def uid(self, p="i"):
        self._uid += 1
        return f"{self.name[:3]}{p}{self._uid}"

    def add(self, s):
        self.body.append(s)

    def d(self, s):
        self.defs.append(s)

    def style(self, s):
        if not STATIC:
            self.css.append(s)

    def text(self, x, y, t, key="bg700", size=16, fill=TEXT, anchor="start", extra="", ls=0.0):
        t = str(t)
        self.chars[key].update(t)
        fam, wt = FONT_CSS[key]
        fb = "sans-serif" if fam == "BG" else "monospace"
        lsa = f' letter-spacing="{f2(ls)}"' if ls else ""
        return (f'<text x="{f2(x)}" y="{f2(y)}" font-family="{fam},{fb}" font-weight="{wt}" font-size="{f2(size)}" '
                f'fill="{fill}" text-anchor="{anchor}"{lsa} {extra}>{esc(t)}</text>')

    def width(self, t, key, size, ls=0.0):
        return tw(t, key, size, ls)

    def reg(self, key, t):  # register chars used outside text()
        self.chars[key].update(str(t))

    def frame(self, x=0, y=0, w=None, h=None, fill=BG):
        w = w or self.w
        h = h or self.h
        return (f'<rect x="{f2(x + .5)}" y="{f2(y + .5)}" width="{f2(w - 1)}" height="{f2(h - 1)}" rx="18" '
                f'fill="{fill}" stroke="{BORDER}" stroke-width="1"/>')

    def svg(self, sample=False):
        faces = []
        for key, chars in self.chars.items():
            if not chars:
                continue
            fam, wt = FONT_CSS[key]
            b64 = font(key).subset_b64(chars)
            faces.append(f"@font-face{{font-family:{fam};font-weight:{wt};src:url(data:font/woff;base64,{b64}) format('woff')}}")
        css = "".join(faces) + "".join(self.css)
        if not STATIC:
            css += (".still{display:none}@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}"
                    ".anim{display:none}.still{display:inline}}")
        tag = ""
        if sample and self.uses_data:
            self.reg("fm", "sample data")
            tag = self.text(self.w - 16, self.h - 12, "sample data", "fm", 10, MUTED, "end", 'opacity=".7"')
        head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" '
                f'height="{self.h}" role="img" aria-labelledby="t d">'
                f'<title id="t">{esc(self.title)}</title><desc id="d">{esc(self.desc or self.title)}</desc>')
        return (head + f"<defs>{''.join(self.defs)}</defs><style>{css}</style>"
                + "".join(self.body) + tag + "</svg>")

    def save(self, sample=False):
        OUT.mkdir(parents=True, exist_ok=True)
        data = self.svg(sample)
        assert "&" not in re.sub(r"&(amp|lt|gt|quot|#\d+);", "", data), f"unescaped & in {self.name}"
        (OUT / f"{self.name}.svg").write_text(data, encoding="utf-8")
        print(f"  {self.name}.svg  {len(data) / 1024:.0f} KB")


# ----------------------------------------------------------------------------- data
GQL = """query($login:String!){user(login:$login){name login createdAt avatarUrl
followers{totalCount}
repositories(ownerAffiliations:OWNER,isFork:false,first:100,orderBy:{field:STARGAZERS,direction:DESC}){totalCount
nodes{stargazerCount languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}
pullRequests{totalCount} issues{totalCount}
repositoriesContributedTo(first:1,contributionTypes:[COMMIT,ISSUE,PULL_REQUEST,REPOSITORY]){totalCount}
contributionsCollection{totalCommitContributions restrictedContributionsCount
contributionCalendar{totalContributions weeks{contributionDays{date contributionCount weekday}}}}}}"""


def http(url, data=None, headers=None, timeout=25):
    req = urllib.request.Request(url, data=data, headers=headers or {"User-Agent": "profile-cards"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def live_user():
    body = json.dumps({"query": GQL, "variables": {"login": USER}}).encode()
    raw = http("https://api.github.com/graphql", body,
               {"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json", "User-Agent": "profile-cards"})
    js = json.loads(raw)
    if "errors" in js or not js.get("data", {}).get("user"):
        raise RuntimeError(js.get("errors"))
    return js["data"]["user"]


def scrape_achievements():
    """Best effort scrape of github.com/USER?tab=achievements -> [(name, tier)]"""
    html = http(f"https://github.com/{USER}?tab=achievements").decode("utf8", "ignore")
    out, seen = [], set()
    for m in re.finditer(r'alt="Achievement: ([^"]+)"', html):
        name = m.group(1).strip()
        if name in seen:
            continue
        seen.add(name)
        seg = html[m.end(): m.end() + 900]
        t = re.search(r">\s*x(\d+)\s*<", seg)
        out.append((name, int(t.group(1)) if t else 1))
    return out


def fetch_avatar(size=240):
    try:
        return http(f"https://avatars.githubusercontent.com/{USER}?s={size}&v=4")
    except Exception as e:
        print("  avatar fetch failed:", e)
        return None


def sample_calendar():
    rnd = random.Random(31)
    end = dt.date.today()
    start = end - dt.timedelta(days=end.weekday() + 1 + 52 * 7)  # a Sunday, 53 columns
    days, d = [], start
    while d <= end:
        base = 0.35 + 0.5 * ((d - start).days / 371)
        c = 0
        if rnd.random() < base:
            c = int(rnd.expovariate(1 / 3.2)) + 1
            if rnd.random() < 0.04: c += rnd.randint(6, 14)
        days.append({"date": d.isoformat(), "count": c})
        d += dt.timedelta(days=1)
    return days


def calendar_days(user):
    weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [{"date": x["date"], "count": x["contributionCount"]} for w in weeks for x in w["contributionDays"]]


def build_grid(days):
    """53 columns x 7 rows (Sunday first). Entries are None before the first / after the last day."""
    first = dt.date.fromisoformat(days[0]["date"])
    off = (first.weekday() + 1) % 7
    cells = [None] * off + days
    cols = []
    for i in range(0, len(cells), 7):
        col = cells[i:i + 7]
        cols.append(col + [None] * (7 - len(col)))
    return cols[-53:] if len(cols) > 53 else cols


def streaks(days):
    total = sum(d["count"] for d in days)
    best, best_rng, run, run_start = 0, None, 0, None
    for i, d in enumerate(days):
        if d["count"] > 0:
            if run == 0: run_start = i
            run += 1
            if run > best:
                best, best_rng = run, (days[run_start]["date"], d["date"])
        else:
            run = 0
    i = len(days) - 1
    if days[i]["count"] == 0: i -= 1  # today may not be done yet
    cur = 0
    end = days[i]["date"] if i >= 0 else None
    while i >= 0 and days[i]["count"] > 0:
        cur += 1
        i -= 1
    cur_rng = (days[i + 1]["date"], end) if cur else None
    return dict(total=total, cur=cur, cur_rng=cur_rng, best=best, best_rng=best_rng,
                first=days[0]["date"], last=days[-1]["date"])


def rank_of(stats):
    """GitHub-readme-stats flavoured grade: weighted, log-ish score -> letter."""
    s = (stats["commits"] * 1.0 + stats["prs"] * 5 + stats["issues"] * 3 + stats["stars"] * 4
         + stats["followers"] * 2 + stats["repos"] * 1.5)
    score = 100 * (1 - 1 / (1 + (s / 900) ** 0.9))
    for lim, g in ((90, "S"), (75, "A+"), (55, "A"), (40, "A-"), (25, "B+"), (0, "B")):
        if score >= lim:
            return g, round(score)
    return "B", round(score)


def get_data():
    d = {"sample": True, "login": USER, "name": NAME, "avatar": None, "achievements": None}
    user = None
    if TOKEN:
        try:
            user = live_user()
        except Exception as e:
            print("  GraphQL failed, using sample data:", e)
    if user:
        d["sample"] = False
        days = calendar_days(user)
        repos = user["repositories"]["nodes"]
        lang = {}
        for r in repos:
            for e in r["languages"]["edges"]:
                lang[e["node"]["name"]] = lang.get(e["node"]["name"], 0) + e["size"]
        cc = user["contributionsCollection"]
        d.update(
            created=user["createdAt"][:10], followers=user["followers"]["totalCount"],
            stars=sum(r["stargazerCount"] for r in repos), repos=user["repositories"]["totalCount"],
            contributed=user["repositoriesContributedTo"]["totalCount"], prs=user["pullRequests"]["totalCount"],
            issues=user["issues"]["totalCount"], commits=cc["totalCommitContributions"] + cc["restrictedContributionsCount"],
            languages=sorted(lang.items(), key=lambda kv: -kv[1]), days=days)
        try:
            d["achievements"] = scrape_achievements() or None
        except Exception as e:
            print("  achievements scrape failed:", e)
        d["avatar"] = fetch_avatar()
    else:
        days = sample_calendar()
        d.update(created=(dt.date.today() - dt.timedelta(days=400)).isoformat(), followers=12, stars=7, repos=9,
                 contributed=4, prs=6, issues=2, commits=sum(x["count"] for x in days) - 40,
                 languages=[("JavaScript", 48210), ("Python", 31200), ("HTML", 22100), ("CSS", 15300),
                            ("TypeScript", 6100), ("Shell", 1900)], days=days)
        d["avatar"] = fetch_avatar()
    if not d["achievements"]:
        d["achievements"] = [("Pull Shark", 2), ("YOLO", 1), ("Quickdraw", 1), ("Starstruck", 1)]
        d["ach_sample"] = True
    d["streak"] = streaks(d["days"])
    d["rank"] = rank_of(d)
    d["year"] = sum(x["count"] for x in d["days"])
    d["age_years"] = max(0.1, (dt.date.today() - dt.date.fromisoformat(d["created"])).days / 365.25)
    d["grid"] = build_grid(d["days"])
    return d


def level(count, mx):
    if count <= 0: return 0
    return max(1, min(5, math.ceil(count / max(mx, 1) * 5)))


# ----------------------------------------------------------------------------- avatar
def make_avatar_image(data, size=240):
    """Returns a PIL image (RGB). Falls back to a clearly generic gradient with initials."""
    from PIL import Image, ImageDraw, ImageFont
    mine = ROOT / "avatar.jpg"  # your own photo wins over the GitHub avatar
    if mine.exists():
        return Image.open(mine).convert("RGB").resize((size, size), Image.LANCZOS), False
    if data["avatar"]:
        try:
            return Image.open(io.BytesIO(data["avatar"])).convert("RGB").resize((size, size), Image.LANCZOS), False
        except Exception as e:
            print("  avatar decode failed:", e)
    im = Image.new("RGB", (size, size), BG)
    px = im.load()
    c1, c2 = hex2rgb(TANG), hex2rgb(BUTTER)
    for y in range(size):
        for x in range(size):
            t = (x + y) / (2 * size)
            px[x, y] = tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))
    dr = ImageDraw.Draw(im)
    try:
        ft = ImageFont.truetype(str(font("bg800").path), int(size * 0.5))
    except Exception:
        ft = ImageFont.load_default()
    dr.text((size / 2, size / 2), "AD", font=ft, fill=BG, anchor="mm")
    return im, True


# ----------------------------------------------------------------------------- shared svg bits
LINE_ICONS = {
    "pin": '<path d="M12 21s-6.5-6-6.5-11a6.5 6.5 0 0 1 13 0c0 5-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.4"/>',
    "cap": '<path d="M2 9l10-5 10 5-10 5z"/><path d="M6 11.5V16c0 1.5 3 3 6 3s6-1.5 6-3v-4.5"/><path d="M22 9v6"/>',
    "book": '<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M4 19a2 2 0 0 1 2-2h13"/>',
}


def line_icon(name, x, y, size, color, delay=0.0, c=None):
    anim = "" if STATIC else f' style="animation:draw 1.1s {delay}s both"'
    s = size / 24
    inner = LINE_ICONS[name].replace("<path ", '<path pathLength="1" stroke-dasharray="1" ').replace("<circle ", '<circle pathLength="1" stroke-dasharray="1" ')
    return (f'<g transform="translate({f2(x)} {f2(y)}) scale({f2(s)})" fill="none" stroke="{color}" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round"{anim}>{inner}</g>')


def base_css(c):
    c.style("@keyframes draw{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}"
            "@keyframes up{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}"
            "@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}")


def on_dark(h):
    return mix(h, "#FFFFFF", 0.55) if luminance(h) < 0.16 else h


def weekly_sums(days, n=52):
    sums = [sum(x["count"] for x in days[i:i + 7]) for i in range(0, len(days), 7)]
    return sums[-n:] if len(sums) >= n else [0] * (n - len(sums)) + sums


# ----------------------------------------------------------------------------- 1 HEADER
def typewriter(c, x0, ty, fs):
    """Cycling roles typed out with a block cursor (SMIL, plus a still twin for reduced motion)."""
    adv = tw("M", "fm", fs)
    c.add(c.text(x0, ty, ">", "fm", fs, TANG))
    tx0 = x0 + adv * 1.6
    slot, T = 4.0, 4.0 * len(ROLES)
    roles_svg = []
    for i, role in enumerate(ROLES):
        n = len(role)
        t0 = i * slot + 0.15
        steps = [(t0 + 1.5 * k / n, k + 1) for k in range(n)]
        hold_end = i * slot + slot - 0.15
        evs = [(0.0, 0)] + steps + [(hold_end, 0)]
        cid = c.uid("ty")
        if STATIC:
            if i == 0:
                roles_svg.append(c.text(tx0, ty, role, "fm", fs, BUTTER))
            continue
        # keyTimes must be strictly increasing, start at 0 and end at 1
        ts = [t for t, _ in evs]
        vals = [w * adv for _, w in evs]
        ts.append(T)
        vals.append(0)
        kts = ";".join(f"{t / T:.4f}" for t in ts)
        c.d(f'<clipPath id="{cid}"><rect x="{f2(tx0)}" y="{ty - fs}" height="{fs + 10}" width="0">'
            f'<animate attributeName="width" dur="{T}s" repeatCount="indefinite" calcMode="discrete" keyTimes="{kts}" values="{";".join(f2(v) for v in vals)}"/></rect></clipPath>')
        roles_svg.append(f'<g clip-path="url(#{cid})">{c.text(tx0, ty, role, "fm", fs, BUTTER)}</g>')
    if not STATIC:
        c.add('<g class="anim">' + "".join(roles_svg))
    else:
        c.add("".join(roles_svg))
    if not STATIC:
        # one cursor following the current typed width
        # one width per time step, across all roles
        pts = []
        for i, role in enumerate(ROLES):
            n = len(role)
            t0 = i * slot + 0.15
            pts += [(i * slot, 0)] + [(t0 + 1.5 * k / n, (k + 1) * adv) for k in range(n)] + [(i * slot + slot - 0.15, 0)]
        pts = sorted({t: w for t, w in pts}.items())
        if pts[0][0] != 0: pts.insert(0, (0.0, 0))
        kts = ";".join(f"{t / T:.4f}" for t, _ in pts) + ";1"
        vals = ";".join(f2(tx0 + w) for _, w in pts) + f";{f2(tx0)}"
        c.add(f'<rect class="cur" x="{f2(tx0)}" y="{ty - fs + 3}" width="{f2(adv)}" height="{fs + 2}" rx="2" fill="{TANG}">'
              f'<animate attributeName="x" dur="{T}s" repeatCount="indefinite" calcMode="discrete" keyTimes="{kts}" values="{vals}"/></rect>')
        c.style(".cur{animation:blink 1s steps(1) infinite}")
        c.add("</g>")
        c.add(f'<g class="still">{c.text(tx0, ty, ROLES[0], "fm", fs, BUTTER)}<rect x="{f2(tx0 + tw(ROLES[0], "fm", fs))}" y="{ty - fs + 3}" width="{f2(adv)}" height="{fs + 2}" rx="2" fill="{TANG}"/></g>')
    else:
        c.add(f'<rect x="{f2(tx0 + tw(ROLES[0], "fm", fs))}" y="{ty - fs + 3}" width="{f2(adv)}" height="{fs + 2}" rx="2" fill="{TANG}"/>')



def card_header(D):
    c = Card("01-header", MW if MOB else W, 1120 if MOB else 440, f"{NAME} - GitHub profile header",
             uses_data=True, desc="Animated header: contribution halo around the avatar, orbiting tech logos and a typewriter of roles.")
    base_css(c)
    cx, cy, R = (210, 214, 92) if MOB else (230, 220, 100)
    HR0, HAMP, orr = (114, 30, 176) if MOB else (122, 34, 188)
    c.add(c.frame())

    # --- avatar image
    im, fallback = make_avatar_image(D, 240)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=82, optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode()
    c.d(f'<clipPath id="avc"><circle cx="{cx}" cy="{cy}" r="{R}"/></clipPath>')

    # --- halo of 52 weekly bars (heat colours)
    wk = weekly_sums(D["days"])
    mx = max(wk) or 1
    halo = []
    for i, v in enumerate(wk):
        a = i / 52 * math.tau - math.pi / 2
        ln = 7 + HAMP * math.sqrt(v / mx)
        r0, r1 = HR0, HR0 + ln
        col = HEAT[level(v, mx)] if v else "#2A2D32"
        if v and level(v, mx) == 1: col = "#3F6B58"
        dly = f"animation-delay:{f2(i * 0.02)}s" if not STATIC else ""
        halo.append(f'<line pathLength="1" class="hb" x1="{f2(cx + r0 * math.cos(a))}" y1="{f2(cy + r0 * math.sin(a))}" '
                    f'x2="{f2(cx + r1 * math.cos(a))}" y2="{f2(cy + r1 * math.sin(a))}" stroke="{col}" stroke-width="3.4" '
                    f'stroke-linecap="round" stroke-dasharray="1" style="{dly}"/>')
    c.style(".hb{animation:hb 14s linear infinite both}"
            "@keyframes hb{0%{stroke-dashoffset:1}9%{stroke-dashoffset:0}84%{stroke-dashoffset:0}92%{stroke-dashoffset:1}100%{stroke-dashoffset:1}}")
    c.add(f'<g>{"".join(halo)}</g>')

    # --- soft glow + spinning gradient ring
    c.d(f'<linearGradient id="ring" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{TANG}"/><stop offset=".5" stop-color="{BUTTER}"/><stop offset="1" stop-color="{SAGE}"/></linearGradient>'
        '<filter id="blur8" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="8"/></filter>')
    c.style(".ring{transform-origin:%dpx %dpx;animation:spin 8s linear infinite}@keyframes spin{to{transform:rotate(360deg)}}" % (cx, cy))
    c.add(f'<circle class="ring" cx="{cx}" cy="{cy}" r="{R + 8}" fill="none" stroke="url(#ring)" stroke-width="9" opacity=".35" filter="url(#blur8)"/>')
    c.add(f'<circle class="ring" cx="{cx}" cy="{cy}" r="{R + 8}" fill="none" stroke="url(#ring)" stroke-width="5" stroke-dasharray="520 120" stroke-linecap="round"/>')
    c.add(f'<circle cx="{cx}" cy="{cy}" r="{R + 8}" fill="none" stroke="{BORDER}" stroke-width="1" opacity=".8"/>')

    # --- tiles -> photo
    c.add(f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="#17191C"/>')
    if not STATIC:
        cell = 8.4 * R / 100
        sm_img = im.resize((2 * R, 2 * R))
        px = sm_img.load()
        rnd = random.Random(7)
        tiles = []
        n = int(R / cell) + 1
        for gy in range(-n, n + 1):
            for gx in range(-n, n + 1):
                tx, ty = gx * cell, gy * cell
                if math.hypot(tx, ty) > R - 1: continue
                ix, iy = int(min(2 * R - 1, max(0, R + tx))), int(min(2 * R - 1, max(0, R + ty)))
                col = rgb2hex(px[ix, iy])
                ang = rnd.uniform(0, math.tau)
                dist = rnd.uniform(140, 300)
                dx, dy = dist * math.cos(ang), dist * math.sin(ang) * 0.8
                tiles.append(f'<rect class="tl" x="{f2(cx + tx - cell / 2)}" y="{f2(cy + ty - cell / 2)}" width="{f2(cell + .5)}" height="{f2(cell + .5)}" '
                             f'fill="{col}" opacity="0" style="--dx:{f2(dx)}px;--dy:{f2(dy)}px;--r:{f2(rnd.uniform(-220, 220))}deg;animation-delay:{f2(rnd.uniform(0, 1.2))}s"/>')
        c.style(".tl{transform-box:fill-box;transform-origin:center;animation:tl 14s infinite both}"
                "@keyframes tl{0%{transform:translate(var(--dx),var(--dy)) rotate(var(--r)) scale(.4);opacity:0}"
                "9%{transform:none;opacity:1}27%{transform:none;opacity:1}31%{transform:none;opacity:0}62%{transform:none;opacity:0}"
                "62.1%{transform:none;opacity:1}66%{transform:none;opacity:1}"
                "77%{transform:translate(var(--dx),var(--dy)) rotate(var(--r)) scale(.4);opacity:0}"
                "100%{transform:translate(var(--dx),var(--dy)) rotate(var(--r)) scale(.4);opacity:0}}"
                ".ph{animation:ph 14s linear infinite}@keyframes ph{0%,28%{opacity:0}34%,72%{opacity:1}79%,100%{opacity:0}}"
                ".scan{animation:scan 14s linear infinite;opacity:0}"
                "@keyframes scan{0%,35%{transform:translateX(-170px);opacity:0}37%{opacity:1}49%{opacity:1}50%,100%{transform:translateX(170px);opacity:0}}")
        c.add(f'<g clip-path="url(#avc)">{"".join(tiles)}</g>')
    c.add(f'<image class="ph" href="data:image/jpeg;base64,{b64}" x="{cx - R}" y="{cy - R}" width="{2 * R}" height="{2 * R}" clip-path="url(#avc)" preserveAspectRatio="xMidYMid slice"/>')
    if not STATIC:
        c.d('<linearGradient id="scanG" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".38"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
        c.add(f'<g clip-path="url(#avc)"><rect class="scan" x="{cx - 28}" y="{cy - R - 10}" width="56" height="{2 * R + 20}" fill="url(#scanG)" transform="skewX(-12)" style="transform-box:fill-box"/></g>')

    # --- orbit of tech logos
    c.add(f'<circle cx="{cx}" cy="{cy}" r="{orr}" fill="none" stroke="#3A3D43" stroke-width="1.2" stroke-dasharray="2 7" stroke-linecap="round"/>')
    c.style(".orb{transform-origin:%dpx %dpx;animation:spin 36s linear infinite}.ctr{transform-origin:0 0;animation:spin 36s linear infinite reverse}" % (cx, cy))
    items = []
    for k, slug in enumerate(ORBIT):
        a = k / len(ORBIT) * math.tau - math.pi / 2
        x, y = cx + orr * math.cos(a), cy + orr * math.sin(a)
        col = on_dark(ICONS[slug]["color"])
        items.append(f'<g transform="translate({f2(x)} {f2(y)})"><g class="ctr"><circle r="19" fill="#17191C" stroke="{BORDER}" stroke-width="1.2"/>'
                     f'{icon(slug, -11, -11, 22, col)}</g></g>')
    c.add(f'<g class="orb">{"".join(items)}</g>')

    # --- status bubble
    c.style(".bub{animation:bob 4s ease-in-out infinite}@keyframes bob{0%,100%{transform:translateY(0)}50%{transform:translateY(-5px)}}"
            ".dot{animation:blink 1.6s steps(1) infinite}")
    sw = tw(STATUS, "fm", 12) + 38
    c.add(f'<g class="bub"><rect x="{cx + 70}" y="{cy + 112}" width="{f2(sw)}" height="28" rx="14" fill="#17191C" stroke="{BORDER}"/>'
          f'<circle class="dot" cx="{cx + 86}" cy="{cy + 126}" r="4.5" fill="{SAGE}"/>'
          + c.text(cx + 98, cy + 130, STATUS, "fm", 12, TEXT) + "</g>")

    # --- right side
    if not MOB:
        x0 = 490
        prompt_y = 64
        c.add(c.text(x0, prompt_y, "-/github", "fm", 17, MUTED)
              + c.text(x0 + tw("-/github ", "fm", 17), prompt_y, "$", "fm", 17, TANG)
              + c.text(x0 + tw("-/github $ ", "fm", 17), prompt_y, "whoami", "fm", 17, TEXT))
        size = 70
        maxw = W - x0 - 36
        if tw(NAME, "bg800", size) > maxw:
            size = int(70 * maxw / tw(NAME, "bg800", 70))
        c.add(c.text(x0 - 2, 148, NAME, "bg800", size, TEXT, extra='style="animation:up .8s .1s both"' if not STATIC else ""))

        # typewriter
        typewriter(c, x0, 210, 27)

        # info lines with drawn icons
        rows = [("pin", LOCATION, BLUSH), ("cap", COLLEGE, BUTTER), ("book", "Learning: " + LEARNING, SAGE)]
        for i, (ic, txt, col) in enumerate(rows):
            yy = 262 + i * 36
            c.add(line_icon(ic, x0, yy - 17, 22, col, 0.5 + i * 0.25))
            c.add(c.text(x0 + 36, yy, txt, "bg500", 18, TEXT, extra=f'style="animation:up .7s {0.5 + i * .2}s both"' if not STATIC else ""))

        # stats
        stats = [(D["followers"], "followers", TANG), (D["stars"], "stars earned", BUTTER),
                 (D["repos"], "public repos", SAGE), (D["year"], "contributions / year", BLUSH)]
        sx = x0
        for i, (v, lab, col) in enumerate(stats):
            c.add(f'<g style="animation:up .7s {0.9 + i * .12}s both">' if not STATIC else "<g>")
            c.add(c.text(sx, 398, fmt(v), "bg800", 42, col) + c.text(sx, 420, lab.upper(), "fm", 11, MUTED, ls=1.2) + "</g>")
            sx += max(tw(lab.upper(), "fm", 11, 1.2), tw(fmt(v), "bg800", 42)) + 46
    else:
        x0 = 28
        y = 452
        c.add(c.text(x0, y, "-/github", "fm", 15, MUTED)
              + c.text(x0 + tw("-/github ", "fm", 15), y, "$", "fm", 15, TANG)
              + c.text(x0 + tw("-/github $ ", "fm", 15), y, "whoami", "fm", 15, TEXT))
        for i, l in enumerate(wrap(NAME, "bg800", 60, MW - 2 * x0)):
            c.add(c.text(x0 - 2, 522 + i * 62, l, "bg800", 60, TEXT, extra='style="animation:up .8s .1s both"' if not STATIC else ""))
        typewriter(c, x0, 654, 19)
        y = 704
        rows = [("pin", LOCATION, BLUSH), ("cap", COLLEGE, BUTTER), ("book", "Learning: " + LEARNING, SAGE)]
        for i, (ic, txt, col) in enumerate(rows):
            lines = wrap(txt, "bg500", 15, MW - x0 - 36 - 24)
            c.add(line_icon(ic, x0, y - 16, 21, col, 0.5 + i * 0.25))
            for k, l in enumerate(lines):
                c.add(c.text(x0 + 34, y + k * 21, l, "bg500", 15, TEXT, extra=f'style="animation:up .7s {0.5 + i * .2}s both"' if not STATIC else ""))
            y += len(lines) * 21 + 18
        stats = [(D["followers"], "followers", TANG), (D["stars"], "stars earned", BUTTER),
                 (D["repos"], "public repos", SAGE), (D["year"], "contributions / year", BLUSH)]
        for i, (v, lab, col) in enumerate(stats):
            sx, sy = x0 + (i % 2) * 190, y + 38 + (i // 2) * 88
            c.add((f'<g style="animation:up .7s {0.9 + i * .12}s both">' if not STATIC else "<g>")
                  + c.text(sx, sy, fmt(v), "bg800", 44, col) + c.text(sx, sy + 24, lab.upper(), "fm", 12, MUTED, ls=1.1) + "</g>")
    c.save(D["sample"] or fallback)


# ----------------------------------------------------------------------------- 1b PHOTO CARD
def card_photo(D):
    p = ROOT / "photo.jpg"
    if not p.exists():
        print("  profile/photo.jpg not found, skipping photo card")
        return
    from PIL import Image
    H = 500
    c = Card("01b-photo", W, H, f"{NAME} at work", desc="A photo of me working on my laptop, with a short introduction.")
    base_css(c)
    c.add(c.frame())
    px, py, pw, ph = 36, 36, 428, 428
    im = Image.open(p).convert("RGB").resize((pw, ph), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=82, optimize=True)
    c.d(f'<clipPath id="phc"><rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="22"/></clipPath>'
        f'<linearGradient id="phr" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{TANG}"/><stop offset=".5" stop-color="{BUTTER}"/><stop offset="1" stop-color="{SAGE}"/></linearGradient>')
    c.style(".phw{transform-box:fill-box;transform-origin:center;animation:phw 1s cubic-bezier(.2,.8,.2,1) both}"
            "@keyframes phw{from{opacity:0;transform:scale(.96)}to{opacity:1;transform:none}}"
            ".fl3{animation:fl3 5s ease-in-out infinite}@keyframes fl3{0%,100%{transform:translateY(0)}50%{transform:translateY(-6px)}}")
    c.add(f'<g class="fl3"><g class="phw"><rect x="{px - 5}" y="{py - 5}" width="{pw + 10}" height="{ph + 10}" rx="27" fill="none" stroke="url(#phr)" stroke-width="3"/>'
          f'<image href="data:image/jpeg;base64,{base64.b64encode(buf.getvalue()).decode()}" x="{px}" y="{py}" width="{pw}" height="{ph}" clip-path="url(#phc)" preserveAspectRatio="xMidYMid slice"/></g></g>')
    x0 = 530

    def up(d):
        return "" if STATIC else f'style="animation:up .8s {d}s both"'
    c.add(c.text(x0, 96, "// me at work", "fm", 16, TANG, extra=up(.2)))
    c.add(c.text(x0, 168, "Hi, I'm Ashay.", "bg800", 64, TEXT, extra=up(.3)))
    para = ("Second-year IT student at Sipna College of Engineering & Technology in Amravati. "
            "I like building things that move: React frontends, Django backends and a growing love for the cloud.")
    for i, l in enumerate(wrap(para, "bg500", 22, W - x0 - 56)):
        c.add(c.text(x0, 222 + i * 34, l, "bg500", 22, TEXT, extra=up(.45 + i * .1)))
    chips = [("pin", LOCATION, BLUSH), ("cap", "B.Tech Information Technology, 2025-2029", BUTTER),
             ("book", "Learning DSA, AWS and Git workflows", SAGE)]
    for i, (ic, t, col) in enumerate(chips):
        yy = 340 + i * 44
        c.add(line_icon(ic, x0, yy - 20, 26, col, .8 + i * .2))
        c.add(c.text(x0 + 40, yy, t, "bg500", 20, MUTED, extra=up(.8 + i * .15)))
    c.save(False)


# ----------------------------------------------------------------------------- 2 ABOUT (chat)
CHAT = [
    ("Hey! Who are you?", False),
    ("I'm Ashay, a second-year IT student at Sipna College of Engineering & Technology in Amravati, aiming to become a full stack developer.", True),
    ("What do you build?", False),
    ("Frontends with React, Vite, Tailwind, GSAP and Three.js, Django on the backend, and I'm learning AWS. Right now: the Sipna AWS Club site, Certify and our Smart India Hackathon entry.", True),
    ("What are you learning next?", False),
    ("DSA, CS fundamentals like DBMS, OS and networks, plus Git branching and pull requests. Smart Study Monitor and open source with GSSoC are up next.", True),
    ("How can I reach you?", False),
    ("Email or LinkedIn, the buttons are at the bottom of this page. I usually reply in a commit.", True),
]


def card_about(D):
    fs, lh, pad = (16, 23, 14) if MOB else (18, 25, 16)
    maxbub = 330 if MOB else 600
    CW = MW if MOB else W
    c = Card("02-about", CW, 10, f"About {NAME}: a chat with the profile owner", desc="A chat window where questions and answers appear one by one.")
    base_css(c)
    # layout
    head_h = 84 if MOB else 92
    y = head_h + 14
    msgs = []
    for txt, mine in CHAT:
        lines = wrap(txt, "bg500", fs, maxbub - 2 * pad)
        bw = max(tw(l, "bg500", fs) for l in lines) + 2 * pad
        bh = len(lines) * lh + 2 * pad - 6
        msgs.append(dict(lines=lines, bw=bw, bh=bh, y=y, mine=mine))
        y += bh + 16
    H = int(y + 20)
    c.h = H
    T = 22.0
    c.add(c.frame())
    # header
    ax, ay = (48, 42) if MOB else (56, 46)
    im, fb = make_avatar_image(D, 96)
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=80)
    c.d(f'<clipPath id="mav"><circle cx="{ax}" cy="{ay}" r="24"/></clipPath>')
    c.add(f'<image href="data:image/jpeg;base64,{base64.b64encode(buf.getvalue()).decode()}" x="{ax - 24}" y="{ay - 24}" width="48" height="48" clip-path="url(#mav)"/>'
          f'<circle cx="{ax}" cy="{ay}" r="25" fill="none" stroke="{TANG}" stroke-width="2"/>'
          f'<circle cx="{ax + 18}" cy="{ay + 18}" r="7" fill="{BG}"/><circle class="dot" cx="{ax + 18}" cy="{ay + 18}" r="5" fill="{SAGE}"/>')
    c.style(".dot{animation:blink 2.2s steps(1) infinite}")
    c.add(c.text(92, 42, D["name"], "bg700", 20 if MOB else 22, TEXT) + c.text(92, 64, "online . usually replies in a commit", "fm", 12 if MOB else 13, MUTED))
    c.add(f'<line x1="24" y1="{head_h}" x2="{CW - 24}" y2="{head_h}" stroke="{BORDER}"/>')
    # messages
    for i, m in enumerate(msgs):
        start = 0.7 + i * 2.55 + (0.9 if i else 0)  # time the bubble pops
        start = 0.9 + i * 2.5
        x = (CW - (20 if MOB else 40) - m["bw"]) if m["mine"] else (20 if MOB else 40)
        fill = TANG if m["mine"] else "#24272C"
        tcol = BG if m["mine"] else TEXT
        by = m["y"]
        grp = [f'<rect x="{f2(x)}" y="{f2(by)}" width="{f2(m["bw"])}" height="{f2(m["bh"])}" rx="18" fill="{fill}"/>']
        for li, l in enumerate(m["lines"]):
            grp.append(c.text(x + pad, by + pad + 15 + li * lh - 3, l, "bg500", fs, tcol))
        corner = (f'<path d="M{f2(x + m["bw"] - 16)} {f2(by + m["bh"] - 18)}h16v18z" fill="{fill}" opacity="0"/>')
        pop = f"b{i}"
        # typing dots sit where the bubble will appear
        dx0 = x + 22 if not m["mine"] else x + m["bw"] - 22 - 40
        dy0 = by + 20
        tdots = []
        for k in range(3):
            tdots.append(f'<circle class="td" cx="{f2(dx0 + k * 14)}" cy="{f2(dy0)}" r="4" fill="{"#8a857d"}" style="animation-delay:{k * .15}s"/>')
        tbub = (f'<rect x="{f2(dx0 - 14)}" y="{f2(dy0 - 14)}" width="{54 + 0}" height="28" rx="14" fill="#24272C"/>')
        if STATIC:
            c.add("<g>" + "".join(grp) + "</g>")
        else:
            a0 = max(0.0, start - 0.95)
            p = lambda t: t / T * 100
            c.style(f"@keyframes {pop}{{0%,{f2(p(start))}%{{opacity:0;transform:translateY(12px) scale(.94)}}{f2(p(start + .35))}%{{opacity:1;transform:none}}"
                    f"93%{{opacity:1;transform:none}}98%,100%{{opacity:0;transform:none}}}}"
                    f"@keyframes t{pop}{{0%,{f2(p(a0))}%{{opacity:0}}{f2(p(a0 + .1))}%{{opacity:1}}{f2(p(start - .05))}%{{opacity:1}}{f2(p(start))}%,100%{{opacity:0}}}}")
            c.add(f'<g style="transform-box:fill-box;transform-origin:{"right" if m["mine"] else "left"} bottom;animation:{pop} {T}s linear infinite both">' + "".join(grp) + "</g>")
            c.add(f'<g style="animation:t{pop} {T}s linear infinite both;opacity:0">{tbub}{"".join(tdots)}</g>')
    c.style(".td{animation:tdb .9s ease-in-out infinite;transform-box:fill-box;transform-origin:center}@keyframes tdb{0%,60%,100%{transform:translateY(0)}30%{transform:translateY(-5px)}}")
    c.save(False)


# ----------------------------------------------------------------------------- 3 TECH STACK (3D rings)
def ball_defs(c):
    c.d('<radialGradient id="ball" cx=".36" cy=".3" r=".85"><stop offset="0" stop-color="#FFFFFF"/><stop offset=".45" stop-color="#EDE5D6"/><stop offset="1" stop-color="#B7AD9E"/></radialGradient>'
        '<radialGradient id="rim" cx=".5" cy=".5" r=".5"><stop offset=".78" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#5a5040" stop-opacity=".55"/></radialGradient>'
        '<radialGradient id="spec" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#fff" stop-opacity=".95"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>'
        '<radialGradient id="shad" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#000" stop-opacity=".55"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>')


def ball(c, slug, r=27):
    col = brand_color(ICONS[slug]["color"])
    s = r * 1.1
    return (f'<ellipse cx="2" cy="{r + 7}" rx="{r * .95}" ry="{r * .28}" fill="url(#shad)"/>'
            f'<circle r="{r}" fill="url(#ball)"/>'
            + icon(slug, -s / 2, -s / 2 + 1, s, col)
            + f'<circle r="{r}" fill="url(#rim)"/>'
            f'<ellipse cx="{-r * .3}" cy="{-r * .48}" rx="{r * .42}" ry="{r * .24}" fill="url(#spec)" transform="rotate(-25 {-r * .3} {-r * .48})"/>')


def card_stack(D):
    H = 640 if MOB else 720
    CW = MW if MOB else W
    BS = 0.74 if MOB else 1.0
    c = Card("03-stack", CW, H, "Tech stack on three rotating 3D rings",
             desc="36 tools as glossy 3D balls orbiting on three tilted rings.")
    base_css(c)
    c.add(c.frame())
    ball_defs(c)
    c.add(c.text(28 if MOB else 48, 56, "Tech stack", "bg800", 30, TEXT) + c.text(28 if MOB else 48, 82, "36 tools, three rings, always spinning" if not MOB else "36 tools, 3 spinning rings", "fm", 13 if not MOB else 12, MUTED))
    cx = CW / 2
    rings = [(228, 540, 62, -4, 34), (413, 480, 58, 3, 30), (598, 540, 62, -3, 34)]  # cy, rx, ry, tilt, period
    if MOB:
        rings = [(196, 172, 38, -4, 34), (366, 150, 36, 3, 30), (536, 172, 38, -3, 34)]
    N = 12
    uses = []
    for ri, ((title, tcol, slugs), (cy, rx, ry, tilt, per)) in enumerate(zip(STACK, rings)):
        dirn = 1 if ri % 2 == 0 else -1
        c.d(f'<clipPath id="bk{ri}"><rect x="{-rx - 80}" y="{-ry - 90}" width="{2 * rx + 160}" height="{ry + 90}"/></clipPath>'
            f'<clipPath id="fr{ri}"><rect x="{-rx - 80}" y="0" width="{2 * rx + 160}" height="{ry + 90}"/></clipPath>')
        S = 24  # samples per revolution
        for k, slug in enumerate(slugs):
            ph = k / N
            tr, sc, op = [], [], []
            for s in range(S + 1):
                a = ph * math.tau + dirn * s / S * math.tau
                x, y = rx * math.cos(a), ry * math.sin(a)
                depth = (math.sin(a) + 1) / 2  # 1 = front
                tr.append(f"{f2(x)} {f2(y)}")
                sc.append(f2((.66 + .56 * depth) * BS))
                op.append(f2(.42 + .58 * depth))
            gid = f"t{ri}_{k}"
            x0, y0 = rx * math.cos(ph * math.tau), ry * math.sin(ph * math.tau)
            d0 = (math.sin(ph * math.tau) + 1) / 2
            anim = ""
            if not STATIC:
                kt = ";".join(f"{s / S:.4f}" for s in range(S + 1))
                dur = per
                anim = (f'<animateTransform attributeName="transform" type="translate" dur="{dur}s" repeatCount="indefinite" values="{";".join(tr)}" keyTimes="{kt}"/>'
                        f'<animate attributeName="opacity" dur="{dur}s" repeatCount="indefinite" values="{";".join(op)}" keyTimes="{kt}"/>')
                inner_anim = f'<animateTransform attributeName="transform" type="scale" dur="{dur}s" repeatCount="indefinite" values="{";".join(sc)}" keyTimes="{kt}"/>'
            else:
                inner_anim = ""
            bl = ball(c, slug)
            c.d(f'<g id="{gid}" transform="translate({f2(x0)} {f2(y0)})" opacity="{f2(.42 + .58 * d0)}">{anim}<g transform="scale({f2((.66 + .56 * d0) * BS)})">{inner_anim}{bl}</g></g>')
            if not STATIC:  # still twin, shown instead when the viewer prefers reduced motion
                c.d(f'<g id="{gid}s" transform="translate({f2(x0)} {f2(y0)})" opacity="{f2(.42 + .58 * d0)}"><g transform="scale({f2((.66 + .56 * d0) * BS)})">{bl}</g></g>')
            uses.append((ri, gid))
        # label for the ring
        c.reg("fm", title)
    # draw order: back halves of every ring, then fronts (each in an animated and a still version)
    def layer(ri, tilt, cy, clip, suffix):
        return (f'<g transform="translate({f2(cx)} {cy}) rotate({tilt})"><g clip-path="url(#{clip}{ri})">'
                + "".join(f'<use href="#{g}{suffix}"/>' for r_, g in uses if r_ == ri) + "</g></g>")

    def both(ri, tilt, cy, clip):
        if STATIC:
            return layer(ri, tilt, cy, clip, "")
        return f'<g class="anim">{layer(ri, tilt, cy, clip, "")}</g><g class="still">{layer(ri, tilt, cy, clip, "s")}</g>'
    for ri, ((title, tcol, slugs), (cy, rx, ry, tilt, per)) in enumerate(zip(STACK, rings)):
        c.add(f'<g transform="translate({f2(cx)} {cy}) rotate({tilt})"><ellipse rx="{rx}" ry="{ry}" fill="none" stroke="{tcol}" stroke-opacity=".28" stroke-width="1.5" stroke-dasharray="3 9" stroke-linecap="round"/></g>')
        c.add(both(ri, tilt, cy, "bk"))
    for ri, ((title, tcol, slugs), (cy, rx, ry, tilt, per)) in enumerate(zip(STACK, rings)):
        c.add(both(ri, tilt, cy, "fr"))
    for ri, ((title, tcol, slugs), (cy, rx, ry, tilt, per)) in enumerate(zip(STACK, rings)):
        w = tw(title, "fm", 15) + 22
        c.add(f'<rect x="{cx - w / 2 if MOB else 38}" y="{cy - ry - (52 if MOB else 58)}" width="{f2(w)}" height="28" rx="14" fill="{BG}" fill-opacity=".92" stroke="{BORDER}"/>'
              + c.text((cx - w / 2 + 11) if MOB else 49, cy - ry - (33 if MOB else 39), title, "fm", 15, tcol))
    c.save(False)


# ----------------------------------------------------------------------------- 4a GITHUB STATS (iso bars + coin)
def card_stats(D):
    c = Card("04a-stats", MW if MOB else HALF, 650 if MOB else 430, "GitHub stats as isometric 3D bars with a rank coin", uses_data=True,
             desc="Log-scaled isometric bars for commits, pull requests, issues, stars, followers and repositories next to a gold rank coin.")
    base_css(c)
    c.add(c.frame())
    c.add(c.text(32, 52, "GitHub Stats", "bg800", 28, TEXT) + c.text(32, 76, "bars are log-scaled", "fm", 12, MUTED))
    items = [("commits", D["commits"], TANG), ("PRs", D["prs"], BUTTER), ("issues", D["issues"], SAGE),
             ("stars", D["stars"], BLUSH), ("followers", D["followers"], TANG), ("repos", D["repos"], BUTTER)]
    a, b = 24, 13.9  # iso diamond half width / half height
    base_y, maxh, step, x0 = (330, 200, 64, 52) if MOB else (352, 200, 62, 62)
    LS = 13 if MOB else 11
    lg = [math.log10(1 + v) for _, v, _ in items]
    top = max(max(lg), 1e-6)
    # isometric floor grid
    gl = []
    for k in range(-1, 8):
        px = x0 - 40 + k * 56
        gl.append(f'<path d="M{px} {base_y + 38} l{a * 5} {-b * 5}" />')
        gl.append(f'<path d="M{px} {base_y - 40} l{-a * 1.6} {b * 1.6}" />')
    c.add(f'<g stroke="{BORDER}" stroke-width="1" fill="none" opacity=".9">'
          + "".join(f'<path d="M{x0 - 44 + k * 62} {base_y + 30} l{a * 3} {-b * 3}"/>' for k in range(0, 7))
          + "".join(f'<path d="M{x0 - 44 + k * 62 + 0} {base_y + 30} l{-a * 3} {-b * 3}"/>' for k in range(1, 7))
          + "</g>")
    c.style("@keyframes sy{0%,5%{transform:scaleY(0)}32%{transform:scaleY(1)}86%{transform:scaleY(1)}94%,100%{transform:scaleY(0)}}"
            "@keyframes ty{0%,5%{transform:translateY(var(--h))}32%{transform:none}86%{transform:none}94%,100%{transform:translateY(var(--h))}}"
            "@keyframes pv{0%,30%{opacity:0;transform:translateY(10px) scale(.6)}36%{opacity:1;transform:translateY(-4px) scale(1.15)}40%{opacity:1;transform:none}86%{opacity:1;transform:none}92%,100%{opacity:0}}"
            ".sy,.ty{animation-duration:12s;animation-iteration-count:infinite;animation-fill-mode:both;animation-timing-function:cubic-bezier(.2,.9,.25,1.05)}"
            ".sy{animation-name:sy;transform-origin:0 var(--by)}.ty{animation-name:ty}"
            ".pv{animation:pv 12s linear infinite both;transform-box:fill-box;transform-origin:center bottom}")
    for i, ((lab, v, col), l) in enumerate(zip(items, lg)):
        h = max(14, maxh * l / top)
        bx = x0 + i * step
        by = base_y
        dly = f"animation-delay:{f2(i * 0.14)}s;" if not STATIC else ""
        sty = f'style="--h:{f2(h)}px;--by:{by}px;{dly}"'
        lc, rc, tc = shade(col, -0.18), shade(col, -0.42), shade(col, 0.28)
        # faces drawn at full height; animation grows them from the floor
        left = f'<polygon class="sy" {sty} points="{bx - a},{by} {bx},{by + b} {bx},{by + b - h} {bx - a},{by - h}" fill="{lc}"/>'
        right = f'<polygon class="sy" {sty} points="{bx},{by + b} {bx + a},{by} {bx + a},{by - h} {bx},{by + b - h}" fill="{rc}"/>'
        topf = (f'<polygon class="ty" {sty} points="{bx - a},{by - h} {bx},{by - b - h} {bx + a},{by - h} {bx},{by + b - h}" fill="{tc}"/>')
        c.add(f'<ellipse cx="{bx + 6}" cy="{by + 6}" rx="{a + 8}" ry="{b + 4}" fill="#000" opacity=".35"/>' + left + right + topf)
        c.add(f'<g class="pv" style="{dly}">' + c.text(bx, by - h - b - 12, fmt(v), "bg800", 20 if MOB else 19, col, "middle") + "</g>")
        c.add(c.text(bx, by + b + 24, lab, "fm", LS, MUTED, "middle"))
    # ---- rank coin
    ccx, ccy, cr = (210, 500, 70) if MOB else (520, 205, 62)
    grade, score = D["rank"]
    c.d('<radialGradient id="gold" cx=".35" cy=".3" r=".9"><stop offset="0" stop-color="#FFF1B8"/><stop offset=".45" stop-color="#F0D59A"/><stop offset="1" stop-color="#B9831A"/></radialGradient>'
        '<linearGradient id="goldrim" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFE9A0"/><stop offset="1" stop-color="#9A6A12"/></linearGradient>'
        '<radialGradient id="cshad" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#000" stop-opacity=".55"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>')
    c.style((".flip{transform-origin:ORGpx;animation:flip 12s linear infinite}"
            "@keyframes flip{0%,40%{transform:scaleX(1)}50%,90%{transform:scaleX(-1)}100%{transform:scaleX(1)}}"
            ".fr{animation:fr 12s steps(1) infinite}.bk{animation:bk 12s steps(1) infinite}"
            "@keyframes fr{0%{opacity:1}45%{opacity:0}95%{opacity:1}}@keyframes bk{0%{opacity:0}45%{opacity:1}95%{opacity:0}}"
            ".edge{animation:edge 12s linear infinite;opacity:0}"
            "@keyframes edge{0%,42%{opacity:0}45%{opacity:1}48%,92%{opacity:0}95%{opacity:1}98%,100%{opacity:0}}").replace("ORG", f"{ccx}px {ccy}"))
    c.add(f'<ellipse cx="{ccx + 4}" cy="{ccy + cr + 22}" rx="{cr * .9}" ry="10" fill="url(#cshad)"/>')

    def face(back=False):
        s = []
        s.append(f'<circle cx="{ccx}" cy="{ccy}" r="{cr}" fill="url(#goldrim)"/>')
        s.append(f'<circle cx="{ccx}" cy="{ccy}" r="{cr - 6}" fill="url(#gold)"/>')
        s.append(f'<circle cx="{ccx}" cy="{ccy}" r="{cr - 14}" fill="none" stroke="#9A6A12" stroke-opacity=".5" stroke-width="1.5" stroke-dasharray="2 5"/>')
        if not back:
            s.append(c.text(ccx + 1.5, ccy + 29.5, grade, "bg800", 58, "#FFF4C6", "middle", 'opacity=".7"'))
            s.append(c.text(ccx, ccy + 28, grade, "bg800", 58, "#6B4A0C", "middle"))
            s.append(c.text(ccx, ccy - 34, "RANK", "fm", 11, "#6B4A0C", "middle", ls=2))
        else:
            s.append(c.text(ccx, ccy - 34, "SCORE", "fm", 11, "#6B4A0C", "middle", ls=2))
            s.append(c.text(ccx, ccy + 20, str(score), "bg800", 56, "#6B4A0C", "middle"))
            s.append(c.text(ccx, ccy + 40, "/ 100", "fm", 12, "#6B4A0C", "middle"))
        s.append(f'<ellipse cx="{ccx - 22}" cy="{ccy - 36}" rx="26" ry="11" fill="#fff" opacity=".28" transform="rotate(-28 {ccx - 22} {ccy - 36})"/>')
        return "".join(s)
    if STATIC:
        c.add(f'<g>{face()}</g>')
    else:
        c.add(f'<g class="flip"><g class="fr">{face()}</g><g class="bk" opacity="0"><g transform="translate({2 * ccx} 0) scale(-1 1)">{face(True)}</g></g>'
              f'<rect class="edge" x="{ccx - 5}" y="{ccy - cr}" width="10" height="{2 * cr}" rx="4" fill="#B9831A"/></g>')
    c.add(c.text(ccx, ccy + cr + 38, "overall grade", "fm", 14 if MOB else 12, MUTED, "middle"))
    c.save(D["sample"])


# ----------------------------------------------------------------------------- 4b LANGUAGES (3D donut)
LANG_PAL = [TANG, BUTTER, SAGE, BLUSH, "#E8B08A", "#C9B27A", "#6FAF77", "#D98597"]


def card_languages(D):
    c = Card("04b-languages", MW if MOB else HALF, 640 if MOB else 430, "Most used languages as a tilted 3D donut", uses_data=True,
             desc="A tilted 3D donut chart of the most used languages by bytes of code, with a percentage legend.")
    base_css(c)
    c.add(c.frame())
    c.add(c.text(32, 52, "Most Used Languages", "bg800", 28, TEXT) + c.text(32, 76, "by bytes of code", "fm", 12, MUTED))
    langs = D["languages"][:6]
    other = sum(b for _, b in D["languages"][6:])
    if other: langs = langs + [("Other", other)]
    tot = sum(b for _, b in langs) or 1
    cx, cy, rx, ry, irx, iry, dep = (210, 200, 150, 80, 78, 42, 28) if MOB else (190, 236, 138, 74, 72, 38, 26)
    c.add(f'<ellipse cx="{cx + 6}" cy="{cy + dep + 18}" rx="{rx + 12}" ry="{ry * .5 + 4}" fill="#000" opacity=".4"/>')

    def pt(r1, r2, ang, dy=0):
        return cx + r1 * math.cos(ang), cy + r2 * math.sin(ang) + dy

    def arc(r1, r2, a0, a1, sweep, dy=0, move=True):
        x0, y0 = pt(r1, r2, a0, dy)
        x1, y1 = pt(r1, r2, a1, dy)
        large = 1 if abs(a1 - a0) > math.pi else 0
        pre = f"M{f2(x0)} {f2(y0)}" if move else f"L{f2(x0)} {f2(y0)}"
        return f"{pre}A{r1} {r2} 0 {large} {sweep} {f2(x1)} {f2(y1)}"
    ang = -math.pi / 2
    T = 10.0
    groups = []
    for i, (name, byt) in enumerate(langs):
        span = byt / tot * math.tau
        a0, a1 = ang, ang + max(span, 0.02)
        ang += span
        col = LANG_PAL[i % len(LANG_PAL)]
        parts = []
        # inner far wall (visible through the hole): angles in [pi, 2pi] i.e. sin<0
        for lo, hi, kind in ((math.pi, math.tau, "in"),):
            for k in (0, 1):  # a slice may wrap past 2pi
                u0, u1 = max(a0, lo + k * math.tau), min(a1, hi + k * math.tau)
                if u1 > u0 + 1e-4:
                    parts.append(f'<path d="{arc(irx, iry, u0, u1, 1)}L{f2(pt(irx, iry, u1, dep)[0])} {f2(pt(irx, iry, u1, dep)[1])}'
                                 f'{arc(irx, iry, u1, u0, 0, dep, move=False)}Z" fill="{shade(col, -.55)}"/>')
        # outer front wall: angles in [0, pi]
        for k in (-1, 0, 1):
            u0, u1 = max(a0, 0 + k * math.tau), min(a1, math.pi + k * math.tau)
            if u1 > u0 + 1e-4:
                parts.append(f'<path d="{arc(rx, ry, u0, u1, 1)}L{f2(pt(rx, ry, u1, dep)[0])} {f2(pt(rx, ry, u1, dep)[1])}'
                             f'{arc(rx, ry, u1, u0, 0, dep, move=False)}Z" fill="{shade(col, -.38)}"/>')
        # top face (annular sector)
        big = 1 if (a1 - a0) > math.pi else 0
        o0, o1, i0, i1 = pt(rx, ry, a0), pt(rx, ry, a1), pt(irx, iry, a0), pt(irx, iry, a1)
        top = (f'M{f2(o0[0])} {f2(o0[1])}A{rx} {ry} 0 {big} 1 {f2(o1[0])} {f2(o1[1])}L{f2(i1[0])} {f2(i1[1])}'
               f'A{irx} {iry} 0 {big} 0 {f2(i0[0])} {f2(i0[1])}Z')
        parts.append(f'<path d="{top}" fill="{col}" stroke="{BG}" stroke-width="1.5" stroke-linejoin="round"/>')
        inner = "".join(parts)
        if i == 0 and not STATIC:
            inner = f'<g class="lift">{inner}</g>'
        if STATIC:
            groups.append(f"<g>{inner}</g>")
        else:
            groups.append(f'<g class="ld" style="animation-delay:{f2(i * 0.18)}s">{inner}</g>')
    c.style(f".ld{{animation:ld {T}s cubic-bezier(.3,1.3,.5,1) infinite both}}"
            "@keyframes ld{0%{transform:translateY(-70px);opacity:0}10%{transform:translateY(0);opacity:1}88%{transform:none;opacity:1}95%,100%{transform:translateY(-30px);opacity:0}}"
            f".lift{{animation:lift {T}s ease-in-out infinite}}"
            "@keyframes lift{0%,40%{transform:none}50%{transform:translateY(-14px)}62%,100%{transform:none}}")
    c.add("".join(groups))
    # legend
    lx, ly = (40, 340) if MOB else (372, 128)
    for i, (name, byt) in enumerate(langs):
        col = LANG_PAL[i % len(LANG_PAL)]
        yy = ly + i * 38
        pc = byt / tot * 100
        c.add(f'<rect x="{lx}" y="{yy - 13}" width="14" height="14" rx="4" fill="{col}"/>'
              + c.text(lx + 24, yy, name, "bg700", 18, TEXT)
              + c.text((MW - 40) if MOB else (HALF - 32), yy, f"{pc:.1f}%", "fm", 16, MUTED, "end"))
    c.save(D["sample"])


def dstr(iso, year=True):
    d = dt.date.fromisoformat(iso)
    return f"{d.strftime('%b')} {d.day}" + (f", {d.year}" if year else "")


def rng(r):
    if not r or not r[0]: return "no streak yet"
    return f"{dstr(r[0], r[0][:4] != r[1][:4])} - {dstr(r[1])}"


# ----------------------------------------------------------------------------- 5 STREAK
def card_streak(D):
    H = 730 if MOB else 330
    c = Card("05-streak", MW if MOB else W, H, "Contribution streaks", uses_data=True,
             desc="Total contributions, current streak and longest streak with date ranges.")
    base_css(c)
    c.add(c.frame())
    st = D["streak"]
    cols = [213, 640, 1067]
    if MOB:
        for y in (232, 528):
            c.add(f'<line x1="40" y1="{y}" x2="{MW - 40}" y2="{y}" stroke="{BORDER}"/>')
    else:
        for x in (426, 853):
            c.add(f'<line x1="{x}" y1="46" x2="{x}" y2="{H - 46}" stroke="{BORDER}"/>')
    tr = lambda i: (f'<g transform="translate({210 - cols[i]} {(-30, 215, 450)[i]})">' if MOB else "<g>")
    # total
    c.add(tr(0) + (f'<g style="animation:up .8s .1s both">' if not STATIC else "<g>"))
    c.add(c.text(cols[0], 168, fmt(st["total"]) if st["total"] >= 100000 else f'{st["total"]:,}', "bg800", 92, BUTTER, "middle"))
    c.add(c.text(cols[0], 212, "Total contributions", "bg700", 22, TEXT, "middle"))
    c.add(c.text(cols[0], 244, f'{dstr(st["first"], True)} - {dstr(st["last"])}', "fm", 13, MUTED, "middle") + "</g></g>")
    # current streak ring + flame
    c.add(tr(1))
    cx, cy, r = cols[1], 150, 84
    prog = min(1.0, st["cur"] / max(st["best"], 1)) if st["cur"] else 0
    c.add(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#24272C" stroke-width="12"/>')
    c.style(f".rg{{animation:rg 8s ease-in-out infinite both}}@keyframes rg{{0%{{stroke-dasharray:0 100}}35%,88%{{stroke-dasharray:{f2(prog * 100)} 100}}96%,100%{{stroke-dasharray:0 100}}}}"
            ".fl{transform-box:fill-box;transform-origin:center bottom;animation:fl 1.1s ease-in-out infinite}"
            ".fl2{transform-box:fill-box;transform-origin:center bottom;animation:fl 0.8s ease-in-out infinite reverse}"
            "@keyframes fl{0%,100%{transform:scale(1,1) rotate(-2deg)}50%{transform:scale(.93,1.1) rotate(2.5deg)}}")
    c.add(f'<circle class="rg" cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{TANG}" stroke-width="12" stroke-linecap="round" '
          f'pathLength="100" stroke-dasharray="{f2(prog * 100)} 100" transform="rotate(-90 {cx} {cy})"/>')
    flame = ("M12 1.5c.9 3.6 5.2 5.8 5.2 11a5.2 5.2 0 0 1-10.4 0c0-2.2 1-3.7 2.2-4.8.2 1.6.9 2.5 2 2.8C10.2 7.8 10.6 4.4 12 1.5z")
    c.add(f'<circle cx="{cx}" cy="{cy - r}" r="26" fill="{BG}"/>')
    c.add(f'<g transform="translate({cx - 36} {cy - r - 36}) scale(3)"><path class="fl" d="{flame}" fill="{TANG}"/>'
          f'<path class="fl2" transform="translate(5.4 8.2) scale(.55)" d="{flame}" fill="{BUTTER}"/></g>')
    c.add(c.text(cx, cy + 22, str(st["cur"]), "bg800", 76, TEXT, "middle"))
    c.add(c.text(cx, cy + 62, "days", "fm", 13, MUTED, "middle"))
    c.add(c.text(cx, 270, "Current streak", "bg700", 22, TANG, "middle") + c.text(cx, 296, rng(st["cur_rng"]), "fm", 13, MUTED, "middle") + "</g>")
    # longest
    c.add(tr(2) + (f'<g style="animation:up .8s .3s both">' if not STATIC else "<g>"))
    c.add(c.text(cols[2], 168, str(st["best"]), "bg800", 92, SAGE, "middle"))
    c.add(c.text(cols[2], 212, "Longest streak", "bg700", 22, TEXT, "middle"))
    c.add(c.text(cols[2], 244, rng(st["best_rng"]), "fm", 13, MUTED, "middle") + "</g></g>")
    c.save(D["sample"])


# ----------------------------------------------------------------------------- 6 CONTRIBUTION TETRIS
def card_tetris(D):
    H = 360 if MOB else 420
    CW = MW if MOB else W
    c = Card("06-tetris", CW, H, "Contribution Tetris", uses_data=True,
             desc="The last year of contributions as blocks that a gantry crane drops column by column, then clears.")
    base_css(c)
    c.add(c.frame())
    grid = D["grid"][-25:] if MOB else D["grid"]
    ncol = len(grid)
    pitch, cs = (14, 11) if MOB else (22, 18)
    gx, gy = (50, 170) if MOB else (74, 196)
    T = 16.0
    allc = [d["count"] for col in grid for d in col if d] if MOB else [d["count"] for d in D["days"]]
    mx = max(allc) or 1
    c.add(c.text(28 if MOB else 36, 52, "Contribution Tetris", "bg800", 30, TEXT)
          + c.text(28 if MOB else 36, 76, "last ~6 months, dropped by a crane" if MOB else f'{D["year"]:,} contributions in the last year. Watch the crane drop them in.', "fm", 12 if MOB else 13, MUTED))
    # month + weekday labels
    last_m = -9
    for ci, col in enumerate(grid):
        first = next((d for d in col if d), None)
        if first and ci - last_m >= (4 if MOB else 3) and gx + ci * pitch < (CW - 56 if MOB else W):
            dd = dt.date.fromisoformat(first["date"])
            if dd.day <= 7 or ci == 0:
                c.add(c.text(gx + ci * pitch, gy - 12, dd.strftime("%b"), "fm", 11, MUTED))
                last_m = ci
    for ri, lab in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        c.add(c.text(gx - 8, gy + ri * pitch + cs - 4, lab, "fm", 11, MUTED, "end"))
    # cells
    claw_y = 150
    cells, mask_path, colcol = [], [], []
    peak = None
    kf = []
    for ci, col in enumerate(grid):
        s = 0.5 + ci * 0.11
        land, bounce, settle = s + 0.4, s + 0.5, s + 0.6
        e = 12.2 + ci * 0.02
        p = lambda t: f2(t / T * 100)
        kf.append(f"@keyframes k{ci}{{0%,{p(s)}%{{transform:translateY(var(--ty));opacity:0}}{p(s + .03)}%{{opacity:1;transform:translateY(var(--ty));animation-timing-function:cubic-bezier(.55,0,.9,.6)}}"
                  f"{p(land)}%{{transform:none;animation-timing-function:ease-out}}{p(bounce)}%{{transform:translateY(-7px);animation-timing-function:ease-in}}"
                  f"{p(settle)}%{{transform:none}}{p(e)}%{{transform:none;opacity:1;animation-timing-function:ease-out}}"
                  f"{p(e + .5)}%{{transform:scale(1.45);opacity:1}}{p(e + .9)}%,100%{{transform:scale(0);opacity:0}}}}")
        best_lv, best_cnt = 0, -1
        for ri, d in enumerate(col):
            if not d: continue
            lv = level(d["count"], mx)
            if d["count"] > best_cnt: best_cnt = d["count"]
            best_lv = max(best_lv, lv)
            x, y = gx + ci * pitch, gy + ri * pitch
            ty = claw_y - y
            dly = f"animation-delay:{f2(ri * .03)}s;" if not STATIC else ""
            cells.append(f'<rect class="cl c{ci}" x="{x}" y="{y}" width="{cs}" height="{cs}" rx="{3 if MOB else 4}" fill="{HEAT[lv]}" style="--ty:{ty}px;{dly}"/>')
            mask_path.append(f"M{x} {y}h{cs}v{cs}h-{cs}z")
            if peak is None or d["count"] > peak[0]["count"]:
                peak = (d, ci, ri)
        colcol.append(HEAT[best_lv] if best_lv else HEAT[1])
    c.style(".cl{transform-box:fill-box;transform-origin:center;animation-duration:16s;animation-iteration-count:infinite;animation-fill-mode:both;animation-timing-function:linear}"
            + "".join(f".c{i}{{animation-name:k{i}}}" for i in range(ncol)) + "".join(kf))
    c.add("<g>" + "".join(cells) + "</g>")
    # light sweep through the squares (mask of the cells)
    if not STATIC:
        c.d(f'<mask id="gm" maskUnits="userSpaceOnUse" x="0" y="0" width="{CW}" height="{H}"><path d="{"".join(mask_path)}" fill="#fff"/></mask>'
            '<linearGradient id="sw" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".55"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
        c.style("@keyframes sw{0%,44%{transform:translateX(-200px);opacity:0}46%{opacity:1}62%{opacity:1}64%,100%{transform:translateX(CWXpx);opacity:0}}"
                ".sw{animation:sw 16s linear infinite}".replace("CWX", str(CW + 100)))
        c.add(f'<g mask="url(#gm)"><rect class="sw" x="0" y="{gy - 6}" width="170" height="{7 * pitch + 12}" fill="url(#sw)" transform="skewX(-18)" style="transform-box:fill-box"/></g>')
    # today pulse
    for ci in range(ncol - 1, -1, -1):
        idx = max((ri for ri, d in enumerate(grid[ci]) if d), default=None)
        if idx is not None:
            tx, ty_ = gx + ci * pitch, gy + idx * pitch
            break
    pulses = []
    for k in range(5):
        t0 = 7.6 + k * 0.9
        pulses.append(f"{f2(t0 / T * 100)}%{{opacity:.95;transform:scale(1)}}{f2((t0 + .8) / T * 100)}%{{opacity:0;transform:scale(2.3)}}")
    c.style("@keyframes pl{0%{opacity:0;transform:scale(1)}" + "".join(pulses) + "100%{opacity:0}}"
            ".pl{transform-box:fill-box;transform-origin:center;animation:pl 16s linear infinite;opacity:0}")
    c.add(f'<rect class="pl" x="{tx - 1}" y="{ty_ - 1}" width="{cs + 2}" height="{cs + 2}" rx="5" fill="none" stroke="{TANG}" stroke-width="2"/>')
    # busiest-day tooltip
    d, ci, ri = peak
    label = f'{d["count"]} contributions, {dstr(d["date"], False)}'
    tw_ = tw(label, "fm", 12) + 24
    bx = min(max(gx + ci * pitch + cs / 2 - tw_ / 2, 12), CW - 30 - tw_)
    by = gy + ri * pitch - 38
    c.style("@keyframes tip{0%,46%{opacity:0;transform:translateY(6px)}50%,76%{opacity:1;transform:none}80%,100%{opacity:0}}.tip{animation:tip 16s linear infinite both}")
    c.add(f'<g class="tip"><rect x="{f2(bx)}" y="{by}" width="{f2(tw_)}" height="26" rx="8" fill="#F4EFE6"/>'
          f'<path d="M{gx + ci * pitch + cs / 2 - 6} {by + 25}h12l-6 7z" fill="#F4EFE6"/>'
          + c.text(bx + 12, by + 17, label, "fm", 12, BG) + "</g>")
    # legend
    lgx = CW - 28 if MOB else W - 40
    c.add(c.text(lgx, gy + 7 * pitch + 36, "More", "fm", 12, MUTED, "end"))
    xx = lgx - tw("More", "fm", 12) - 12
    for lv in range(5, -1, -1):
        xx -= 22
        c.add(f'<rect x="{xx}" y="{gy + 7 * pitch + 24}" width="{cs - 2}" height="{cs - 2}" rx="4" fill="{HEAT[lv]}"/>')
    c.add(c.text(xx - 10, gy + 7 * pitch + 36, "Less", "fm", 12, MUTED, "end"))
    # gantry crane
    rail_y = 108
    x_first, x_last = gx + cs / 2, gx + (ncol - 1) * pitch + cs / 2
    c.add(f'<g stroke="#3A3D43" stroke-width="5" stroke-linecap="round"><line x1="{14 if MOB else 34}" y1="{rail_y + 8}" x2="{CW - 14 if MOB else W - 18}" y2="{rail_y + 8}"/>'
          f'<line x1="{18 if MOB else 38}" y1="{rail_y + 8}" x2="{18 if MOB else 38}" y2="{gy + 7 * pitch + 4}" stroke-width="4"/><line x1="{CW - 18 if MOB else W - 22}" y1="{rail_y + 8}" x2="{CW - 18 if MOB else W - 22}" y2="{gy + 7 * pitch + 4}" stroke-width="4"/></g>'
          f'<line x1="{14 if MOB else 34}" y1="{rail_y + 8}" x2="{CW - 14 if MOB else W - 18}" y2="{rail_y + 8}" stroke="#5a5e66" stroke-width="1.5" stroke-dasharray="3 8"/>')
    trol = (f'<g><rect x="-26" y="{rail_y - 8}" width="52" height="20" rx="5" fill="{BUTTER}"/>'
            f'<rect x="-26" y="{rail_y - 8}" width="52" height="7" rx="3" fill="#fff" opacity=".25"/>'
            f'<circle cx="-15" cy="{rail_y + 8}" r="4.5" fill="#26292E"/><circle cx="15" cy="{rail_y + 8}" r="4.5" fill="#26292E"/>'
            f'<line x1="0" y1="{rail_y + 12}" x2="0" y2="{claw_y - 8}" stroke="#8a8f98" stroke-width="2"/>'
            f'<g class="claw"><path d="M-14 {claw_y - 10}h28v6h-28z" fill="#8a8f98"/><path d="M-13 {claw_y - 5}q-5 7 0 13M13 {claw_y - 5}q5 7 0 13" stroke="#8a8f98" stroke-width="3" fill="none" stroke-linecap="round"/>'
            f'<g class="anim"><rect class="blk" x="-9" y="{claw_y - 1}" width="{cs}" height="{cs}" rx="4" fill="{colcol[0]}">')
    if not STATIC:
        kts = [min(0.999, (0.5 + ci * 0.11) / T) for ci in range(ncol)]
        kts[0] = 0.0
        trol += (f'<animate attributeName="fill" dur="{T}s" repeatCount="indefinite" calcMode="discrete" '
                 f'keyTimes="{";".join(f"{k:.4f}" for k in kts)}" values="{";".join(colcol)}"/>')
    trol += f'</rect></g><g class="still"><rect x="-9" y="{claw_y - 1}" width="{cs}" height="{cs}" rx="4" fill="{colcol[0]}"/></g></g></g>' if not STATIC else '</rect></g></g></g>'

    c.style(f".trol{{animation:trol {T}s linear infinite both}}@keyframes trol{{0%{{transform:translateX({x_first}px)}}3%{{transform:translateX({x_first}px)}}"
            f"{f2((0.5 + (ncol - 1) * 0.11 + .5) / T * 100)}%{{transform:translateX({x_last}px)}}52%{{transform:translateX({x_last}px)}}60%,100%{{transform:translateX({x_first}px)}}}}"
            f".claw{{animation:cb .9s ease-in-out infinite alternate}}@keyframes cb{{to{{transform:translateY(5px)}}}}"
            f".blk{{animation:bo {T}s linear infinite both}}@keyframes bo{{0%,{f2((0.5 + (ncol - 1) * 0.11 + .5) / T * 100)}%{{opacity:1}}{f2((0.5 + (ncol - 1) * 0.11 + .7) / T * 100)}%,97%{{opacity:0}}100%{{opacity:1}}}}")
    c.add(f'<g class="trol" transform="translate({0 if not STATIC else x_first} 0)">{trol}</g>' if not STATIC else f'<g transform="translate({x_first} 0)">{trol}</g>')
    c.save(D["sample"])


# ----------------------------------------------------------------------------- 7 CONTRIBUTION ACTIVITY (3D ribbon)
def card_activity(D):
    H = 500 if MOB else 440
    CW = MW if MOB else W
    c = Card("07-activity", CW, H, "Contribution activity for the last 60 days as a 3D ribbon", uses_data=True,
             desc="Daily contributions of the last 60 days as an extruded isometric ribbon with a dot riding the ridge.")
    base_css(c)
    c.add(c.frame())
    days = D["days"][-60:]
    n = len(days)
    cnt = [d["count"] for d in days]
    mx = max(cnt) or 1
    X0, X1, F = (44, 370, 440) if MOB else (120, 1190, 362)
    step = (X1 - X0) / (n - 1)
    maxh = 180 if MOB else 200
    Dv = (-20, -11) if MOB else (-34, -19)  # extrusion (depth) vector
    hs = [3 + (maxh - 3) * v / mx for v in cnt]
    P = [(X0 + i * step, F - hs[i]) for i in range(n)]
    tot, avg = sum(cnt), sum(cnt) / n
    c.add(c.text(28 if MOB else 36, 52, "Contribution Activity" if not MOB else "Activity", "bg800", 30, TEXT) + c.text(28 if MOB else 36, 76, "the last 60 days, one slice per day", "fm", 13, MUTED))
    # stat chips (right)
    chips = [(f"{tot}", "contributions", BUTTER), (f"{avg:.1f}", "per day", SAGE), (f"{mx}", "best day", TANG)]
    cxp = CW - 40
    cyp = 120 if MOB else 56
    for val, lab, col in reversed(chips):
        w_ = max(tw(val, "bg800", 30), tw(lab.upper(), "fm", 11, 1)) + 20
        cxp -= w_
        if MOB: cxp = {"best day": 276, "per day": 152, "contributions": 28}[lab]
        c.add(c.text(cxp, cyp, val, "bg800", 30, col) + c.text(cxp, cyp + 20, lab.upper(), "fm", 12 if MOB else 11, MUTED, ls=1))
        cxp -= 26
    # floor grid (isometric)
    g = []
    for k in range(0, 7):
        t = k / 6
        g.append(f"M{X0} {F + Dv[1] * 0 + 0} ")  # placeholder (kept simple)
    g = []
    for k in range(0, 7):
        ox, oy = Dv[0] * k / 6, Dv[1] * k / 6
        g.append(f"M{f2(X0 + ox)} {f2(F + oy)}H{f2(X1 + ox)}")
    for i in range(0, n, 5):
        x = X0 + i * step
        g.append(f"M{f2(x)} {F}l{Dv[0]} {Dv[1]}")
    g.append(f"M{f2(X1)} {F}l{Dv[0]} {Dv[1]}")
    c.add(f'<path d="{"".join(g)}" fill="none" stroke="#2A2D32" stroke-width="1"/>')
    # ribbon group: rises from the floor
    c.d(f'<linearGradient id="face" gradientUnits="userSpaceOnUse" x1="0" y1="{F - maxh}" x2="0" y2="{F}"><stop offset="0" stop-color="{TANG}"/><stop offset=".6" stop-color="#8a4a22"/><stop offset="1" stop-color="#241810"/></linearGradient>')
    roofs = []
    for i in range(n - 1):
        t = ((hs[i] + hs[i + 1]) / 2) / maxh
        col = mix(BUTTER, TANG, min(1, t * 1.15))
        a, b = P[i], P[i + 1]
        roofs.append(f'<polygon points="{f2(a[0])},{f2(a[1])} {f2(b[0])},{f2(b[1])} {f2(b[0] + Dv[0])},{f2(b[1] + Dv[1])} {f2(a[0] + Dv[0])},{f2(a[1] + Dv[1])}" fill="{col}" stroke="{shade(col, -.3)}" stroke-width=".6" stroke-linejoin="round"/>')
    face = "M" + " L".join(f"{f2(x)} {f2(y)}" for x, y in P) + f" L{f2(X1)} {F} L{f2(X0)} {F}Z"
    side = f'<polygon points="{f2(P[-1][0])},{f2(P[-1][1])} {f2(P[-1][0] + Dv[0])},{f2(P[-1][1] + Dv[1])} {f2(X1 + Dv[0])},{F + Dv[1]} {f2(X1)},{F}" fill="{shade(TANG, -.5)}"/>'
    c.style(".rise{transform-origin:0 %dpx;animation:rise 12s cubic-bezier(.2,.9,.25,1) infinite both}" % F
            + "@keyframes rise{0%,3%{transform:scaleY(.02);opacity:.2}20%{transform:scaleY(1);opacity:1}88%{transform:scaleY(1);opacity:1}95%,100%{transform:scaleY(.02);opacity:0}}"
            ".pk{animation:pk 12s linear infinite both}@keyframes pk{0%,19%{opacity:0;transform:translateY(8px)}24%,86%{opacity:1;transform:none}92%,100%{opacity:0}}")
    c.add(f'<g class="rise">{side}{"".join(roofs)}<path d="{face}" fill="url(#face)"/>'
          f'<path d="M{" L".join(f"{f2(x)} {f2(y)}" for x, y in P)}" fill="none" stroke="{BUTTER}" stroke-width="2" stroke-linejoin="round"/></g>')
    # dot riding the ridge
    ridge = "M" + " L".join(f"{f2(x)} {f2(y)}" for x, y in P)
    pk_i = max(range(n), key=lambda i: cnt[i])
    if STATIC:
        c.add(f'<circle cx="{f2(P[pk_i][0])}" cy="{f2(P[pk_i][1])}" r="6" fill="{TEXT}" stroke="{TANG}" stroke-width="3"/>')
    else:
        c.d(f'<path id="ridge" d="{ridge}"/>')
        c.add(f'<g class="still"><circle cx="{f2(P[pk_i][0])}" cy="{f2(P[pk_i][1])}" r="6" fill="{TEXT}" stroke="{TANG}" stroke-width="3"/></g>')
        c.add(f'<g class="anim" opacity="0"><circle r="14" fill="{BUTTER}" opacity=".25"/><circle r="6.5" fill="{TEXT}" stroke="{TANG}" stroke-width="3"/>'
              '<animateMotion dur="12s" repeatCount="indefinite" calcMode="linear" keyPoints="0;0;1;1" keyTimes="0;0.2;0.8;1"><mpath href="#ridge"/></animateMotion>'
              '<animate attributeName="opacity" dur="12s" repeatCount="indefinite" values="0;0;1;1;0;0" keyTimes="0;0.19;0.22;0.78;0.82;1"/></g>')
    # peak tag
    px_, py_ = P[pk_i]
    lab = f'peak: {mx} on {dstr(days[pk_i]["date"], False)}'
    tw_ = tw(lab, "fm", 13) + 26
    tx = min(max(px_ - tw_ / 2, 24 if MOB else 60), CW - (24 if MOB else 40) - tw_)
    c.add(f'<g class="pk"><line x1="{f2(px_)}" y1="{f2(py_ - 8)}" x2="{f2(px_)}" y2="{f2(py_ - 40)}" stroke="{TEXT}" stroke-dasharray="2 4"/>'
          f'<rect x="{f2(tx)}" y="{f2(py_ - 68)}" width="{f2(tw_)}" height="28" rx="14" fill="{TEXT}"/>'
          + c.text(tx + 13, py_ - 49, lab, "fm", 13, BG) + "</g>")
    # axis labels
    for i in (0, n // 2, n - 1):
        c.add(c.text(P[i][0], F + 34, dstr(days[i]["date"], False), "fm", 13 if MOB else 12, MUTED, "middle" if 0 < i < n - 1 else ("start" if i == 0 else "end")))
    c.save(D["sample"])


# ----------------------------------------------------------------------------- 8 TROPHY CABINET
METALS = {
    "gold": ("#FFF0B0", "#E0A93B", "#7A5210"),
    "silver": ("#FFFFFF", "#AEB5BF", "#565C66"),
    "bronze": ("#F8C79F", "#C77B3F", "#60340F"),
}
TIERS = ["bronze", "silver", "gold"]


def trophy_specs(D):
    return [("commits", D["commits"], (50, 250, 1000)), ("stars", D["stars"], (1, 10, 50)),
            ("pull requests", D["prs"], (1, 10, 50)), ("repos", D["repos"], (3, 15, 40)),
            ("followers", D["followers"], (1, 25, 100)), ("issues", D["issues"], (1, 10, 40)),
            ("years on GitHub", round(D["age_years"], 1), (0.5, 2, 5))]


def tier_of(v, th):
    t = 0
    if v >= th[1]: t = 1
    if v >= th[2]: t = 2
    return t


def card_trophies(D):
    H = 1560 if MOB else 450
    c = Card("08-trophies", MW if MOB else W, H, "Trophy cabinet: auto-ranked 3D trophies", uses_data=True,
             desc="Seven metal trophies ranked gold, silver or bronze from commits, stars, pull requests, repos, followers, issues and account age.")
    base_css(c)
    c.add(c.frame())
    c.add(c.text(28 if MOB else 36, 52, "Trophy Cabinet", "bg800", 30, TEXT) + c.text(28 if MOB else 36, 76, "ranked from your GitHub numbers" if MOB else "ranked automatically from your GitHub numbers", "fm", 13, MUTED))
    specs = trophy_specs(D)
    slot = (W - 60) / 7
    c.style("@keyframes bobt{0%,100%{transform:translateY(0)}50%{transform:translateY(-7px)}}.bobt{animation:bobt 3.8s ease-in-out infinite}"
            "@keyframes lamp{0%,100%{opacity:.75}50%{opacity:1}}.lamp{animation:lamp 4s ease-in-out infinite}"
            "@keyframes grow{0%{transform:scaleX(0)}30%,100%{transform:scaleX(1)}}.grow{transform-box:fill-box;transform-origin:left center;animation:grow 4s ease-out both}")
    c.d('<linearGradient id="cone" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFF3D6" stop-opacity=".2"/><stop offset="1" stop-color="#FFF3D6" stop-opacity=".02"/></linearGradient>'
        '<radialGradient id="tshad" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#000" stop-opacity=".6"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>')
    for i, (lab, v, th) in enumerate(specs):
        x = 30 + slot * (i + .5)
        oy = 0
        if MOB:
            x = (105, 315)[i % 2] if i < 6 else 210
            oy = 30 + (i // 2) * 360
            c.add(f'<g transform="translate(0 {oy})">')
        t = tier_of(v, th)
        tier = TIERS[t]
        hi, mid, lo = METALS[tier]
        gid = f"mg{i}"
        anim = "" if STATIC else (f'<animateTransform attributeName="gradientTransform" type="translate" from="0 0" to="176 0" dur="7s" begin="-{i * 1.1:.1f}s" repeatCount="indefinite"/>')
        c.d(f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="-44" y1="0" x2="44" y2="0" spreadMethod="reflect">'
            f'<stop offset="0" stop-color="{lo}"/><stop offset=".28" stop-color="{mid}"/><stop offset=".5" stop-color="{hi}"/><stop offset=".72" stop-color="{mid}"/><stop offset="1" stop-color="{lo}"/>{anim}</linearGradient>')
        # spotlight
        c.add(f'<g class="lamp"><polygon points="{f2(x - 9)},84 {f2(x + 9)},84 {f2(x + 88)},282 {f2(x - 88)},282" fill="url(#cone)"/>'
              f'<ellipse cx="{f2(x)}" cy="82" rx="16" ry="5" fill="#FFF3D6"/></g>')
        c.add(c.text(x, 112, lab.upper(), "fm", 12, MUTED, "middle", ls=1.4))
        ty0 = 142
        eng = tier.upper()
        c.reg("fm", eng)
        rim = hi
        stops = (f'<stop offset="0" stop-color="{lo}"/><stop offset=".28" stop-color="{mid}"/><stop offset=".5" stop-color="{hi}"/>'
                 f'<stop offset=".72" stop-color="{mid}"/><stop offset="1" stop-color="{lo}"/>')
        if not STATIC:
            c.d(f'<linearGradient id="{gid}s" gradientUnits="userSpaceOnUse" x1="-44" y1="0" x2="44" y2="0" spreadMethod="reflect">{stops}</linearGradient>')

        def make_cup(fill):
            return (f'<g class="bobt" style="animation-delay:{-i * .5}s"><g transform="translate({f2(x)} {ty0})">'
                    f'<path d="M-44 4C-72 6-72 50-38 60" fill="none" stroke="{fill}" stroke-width="7" stroke-linecap="round"/>'
                    f'<path d="M44 4C72 6 72 50 38 60" fill="none" stroke="{fill}" stroke-width="7" stroke-linecap="round"/>'
                    f'<path d="M-44 0H44C44 46 30 78 0 88C-30 78-44 46-44 0Z" fill="{fill}"/>'
                    f'<ellipse cy="0" rx="44" ry="8" fill="{rim}"/><ellipse cy="1.5" rx="38" ry="5.5" fill="{lo}" opacity=".85"/>'
                    f'<rect x="-7" y="84" width="14" height="30" fill="{fill}"/><ellipse cy="100" rx="13" ry="4" fill="{fill}"/>'
                    f'<path d="M-34 130L-24 112H24L34 130Z" fill="{fill}"/><rect x="-42" y="128" width="84" height="10" rx="3" fill="{fill}"/>'
                    f'<rect x="-42" y="128" width="84" height="3" rx="1.5" fill="#fff" opacity=".25"/>'
                    f'<text x="0.8" y="44.8" text-anchor="middle" font-family="FM,monospace" font-size="11" letter-spacing="2" fill="{hi}" opacity=".8">{eng}</text>'
                    f'<text x="0" y="44" text-anchor="middle" font-family="FM,monospace" font-size="11" letter-spacing="2" fill="{lo}">{eng}</text>'
                    f'<ellipse cx="-24" cy="28" rx="6" ry="17" fill="#fff" opacity=".22" transform="rotate(8 -24 28)"/></g></g>')
        cup = make_cup(f"url(#{gid})") if STATIC else f'<g class="anim">{make_cup(f"url(#{gid})")}</g><g class="still">{make_cup(f"url(#{gid}s)")}</g>'
        # pedestal (isometric box)
        a_, b_, hh, py = 68, 18, 58, 292
        c.add(f'<ellipse cx="{f2(x)}" cy="{py - 2}" rx="52" ry="9" fill="url(#tshad)"/>')
        c.add(cup)
        c.add(f'<polygon points="{f2(x - a_)},{py} {f2(x)},{py - b_} {f2(x + a_)},{py} {f2(x)},{py + b_}" fill="#3A3D43"/>'
              f'<polygon points="{f2(x - a_)},{py} {f2(x)},{py + b_} {f2(x)},{py + b_ + hh} {f2(x - a_)},{py + hh}" fill="#26292E"/>'
              f'<polygon points="{f2(x)},{py + b_} {f2(x + a_)},{py} {f2(x + a_)},{py + hh} {f2(x)},{py + b_ + hh}" fill="#1B1D21"/>'
              f'<polyline points="{f2(x - a_)},{py} {f2(x)},{py + b_} {f2(x + a_)},{py}" fill="none" stroke="{mid}" stroke-opacity=".6" stroke-width="1.5"/>')
        # value on the left face, tier on the right face (skewed to follow the faces)
        val = (f"{v:g}" if isinstance(v, float) else fmt(v))
        k = b_ / a_
        c.add(f'<g transform="translate({f2(x - a_ * .5)} {py + b_ * .5 + 36}) matrix(1 {f2(k)} 0 1 0 0)">' + c.text(0, 0, val, "bg800", 26, mid, "middle") + "</g>")
        c.add(f'<g transform="translate({f2(x + a_ * .5)} {py + b_ * .5 + 36}) matrix(1 {f2(-k)} 0 1 0 0)">' + c.text(0, 0, tier, "fm", 13, TEXT, "middle", ls=1) + "</g>")
        # progress to next tier
        lo_t = 0 if t == 0 else th[t]
        nxt = th[t + 1] if t < 2 else None
        prog = 1.0 if nxt is None else max(0.04, min(1.0, (v - lo_t) / (nxt - lo_t)))
        bw = 130
        c.add(f'<rect x="{f2(x - bw / 2)}" y="384" width="{bw}" height="7" rx="3.5" fill="#24272C"/>'
              f'<rect class="grow" x="{f2(x - bw / 2)}" y="384" width="{f2(bw * prog)}" height="7" rx="3.5" fill="{mid}"/>')
        cap = "top tier reached" if nxt is None else f"next: {TIERS[t + 1]} at {nxt:g}"
        c.add(c.text(x, 412, cap, "fm", 12 if MOB else 11, MUTED, "middle"))
        if MOB: c.add("</g>")
    c.save(D["sample"])


# ----------------------------------------------------------------------------- 9 ACHIEVEMENTS
GLYPHS = {
    "shark": '<path d="M3 16c5 0 8-6 9-12 2 5 6 8 9 9v3z"/><path d="M2 20q3-2 5 0t5 0 5 0 5 0"/>',
    "bolt": '<path d="M13 2L5 14h6l-1 8 8-12h-6z"/>',
    "clock": '<circle cx="12" cy="13" r="8"/><path d="M12 13V8M9 2h6M18 6l1.5-1.5"/>',
    "star": '<path d="M12 2l3 6.5 7 .9-5.2 4.8 1.4 7L12 17.8 5.8 21.2l1.4-7L2 9.4l7-.9z"/>',
    "brain": '<path d="M9 4a3 3 0 0 0-3 3 3 3 0 0 0-2 5 3 3 0 0 0 2 5 3 3 0 0 0 5 2V4a3 3 0 0 0-2 0z"/><path d="M15 4a3 3 0 0 1 3 3 3 3 0 0 1 2 5 3 3 0 0 1-2 5 3 3 0 0 1-5 2V4"/>',
    "pair": '<circle cx="8" cy="8" r="3"/><path d="M2 20c0-4 3-6 6-6s6 2 6 6"/><circle cx="17" cy="9" r="2.6"/><path d="M15 14.5c3-.6 7 1 7 5.5"/>',
    "snow": '<path d="M12 2v20M3.3 7l17.4 10M3.3 17L20.7 7M9 4l3 2 3-2M9 20l3-2 3 2"/>',
    "heart": '<path d="M12 21s-8-5-8-11a4.5 4.5 0 0 1 8-2.7A4.5 4.5 0 0 1 20 10c0 6-8 11-8 11z"/>',
    "branch": '<circle cx="6" cy="5" r="2.5"/><circle cx="6" cy="19" r="2.5"/><circle cx="18" cy="9" r="2.5"/><path d="M6 7.5v9M18 11.5c0 4-12 2-12 5"/>',
    "medal": '<circle cx="12" cy="9" r="6"/><path d="M8.5 14L6 22l6-3 6 3-2.5-8"/>',
}


def glyph_for(name):
    n = name.lower()
    for key, g in (("shark", "shark"), ("yolo", "bolt"), ("quickdraw", "clock"), ("star", "star"), ("galaxy", "brain"),
                   ("pair", "pair"), ("arctic", "snow"), ("heart", "heart"), ("sponsor", "heart"), ("sourcerer", "branch"),
                   ("merge", "branch"), ("developer program", "branch")):
        if key in n: return GLYPHS[g]
    return GLYPHS["medal"]


def hexpts(cx, cy, r):
    return " ".join(f"{f2(cx + r * math.cos(math.radians(60 * k - 90)))},{f2(cy + r * math.sin(math.radians(60 * k - 90)))}" for k in range(6))


def card_achievements(D):
    ach = D["achievements"][:8]
    n = len(ach)
    rows = (n + 1) // 2
    H = (100 + rows * 210) if MOB else 330
    c = Card("09-achievements", MW if MOB else W, H, "GitHub achievements", uses_data=True,
             desc="Hexagon badges for each GitHub achievement with tier chips.")
    base_css(c)
    c.add(c.frame())
    c.add(c.text(28 if MOB else 36, 52, "GitHub Achievements", "bg800", 28 if MOB else 30, TEXT)
          + c.text(28 if MOB else 36, 76, ("sample badges for now" if MOB else "sample badges until the workflow can read your achievements page") if D.get("ach_sample") else "earned on github.com", "fm", 13, MUTED))
    accs = [TANG, BUTTER, SAGE, BLUSH]
    pitch = 168
    x0 = W / 2 - (n - 1) * pitch / 2
    c.style(".hx{transform-box:fill-box;transform-origin:center;animation:hxin 12s cubic-bezier(.2,.9,.25,1.1) infinite both}"
            "@keyframes hxin{0%{transform:rotate(-240deg) scale(0);opacity:0}8%{transform:none;opacity:1}86%{transform:none;opacity:1}92%,100%{transform:rotate(120deg) scale(0);opacity:0}}"
            ".hf{transform-box:fill-box;transform-origin:center;animation:hxf 12s ease-in-out infinite both}"
            "@keyframes hxf{0%,40%{transform:scaleX(1)}44%{transform:scaleX(0)}48%,100%{transform:scaleX(1)}}")
    for i, (name, tierx) in enumerate(ach):
        x, y = (x0 + i * pitch, 160) if not MOB else ((105, 315)[i % 2], 190 + (i // 2) * 210)
        col = accs[i % 4]
        dly = f"animation-delay:{f2(i * .2)}s" if not STATIC else ""
        hf = f"animation-delay:{f2(i * 1.3)}s" if not STATIC else ""
        g = (f'<g class="hx" style="{dly}"><g class="hf" style="{hf}">'
             f'<polygon points="{hexpts(x, y, 58)}" fill="#17191C" stroke="{col}" stroke-width="3" stroke-linejoin="round"/>'
             f'<polygon points="{hexpts(x, y, 46)}" fill="{col}" fill-opacity=".1" stroke="{col}" stroke-opacity=".35" stroke-linejoin="round"/>'
             f'<g transform="translate({f2(x - 20)} {f2(y - 20)}) scale(1.67)" fill="none" stroke="{col}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{glyph_for(name)}</g>')
        if tierx > 1:
            lab = f"x{tierx}"
            g += (f'<rect x="{f2(x + 22)}" y="{f2(y + 28)}" width="38" height="24" rx="12" fill="{col}" stroke="{BG}" stroke-width="3"/>'
                  + c.text(x + 41, y + 45, lab, "bg800", 15, BG, "middle"))
        g += "</g></g>"
        c.add(g)
        c.add(c.text(x, y + 92, name, "bg700", 17 if MOB else 16, TEXT, "middle"))
    c.save(D["sample"] or D.get("ach_sample", False))


# ----------------------------------------------------------------------------- 10 COMPETITIVE PROGRAMMING
def shine(c, x, y, w, h, rx, uid, dly=0.0, dur=6.0):
    """A diagonal light sweep clipped to a rounded rect. Returns svg."""
    if STATIC: return ""
    c.d(f'<clipPath id="sc{uid}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"/></clipPath>')
    c.style(f".sh{{animation:sh {dur}s ease-in-out infinite}}@keyframes sh{{0%,55%{{transform:translateX(-{w}px);opacity:0}}60%{{opacity:1}}85%{{opacity:1}}92%,100%{{transform:translateX({w * 1.6}px);opacity:0}}}}")
    return (f'<g clip-path="url(#sc{uid})"><rect class="sh" x="{x}" y="{y - 20}" width="{w * .28}" height="{h + 40}" fill="url(#shg)" transform="skewX(-20)" '
            f'style="animation-delay:{dly}s;transform-box:fill-box"/></g>')


def shine_defs(c):
    c.d('<linearGradient id="shg" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".55"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')


def card_cp(D):
    H = (100 + 4 * 196) if MOB else 300
    c = Card("10-cp", MW if MOB else W, H, "Competitive programming profiles", desc="Four solid colour cards for LeetCode, CodeChef, GeeksforGeeks and HackerRank.")
    base_css(c)
    shine_defs(c)
    c.add(c.frame())
    c.add(c.text(28 if MOB else 36, 52, "Competitive Programming", "bg800", 27 if MOB else 30, TEXT) + c.text(28 if MOB else 36, 76, "problem solving across four platforms", "fm", 13 if not MOB else 12, MUTED))
    cw, gap, y0, ch = (380, 20, 100, 176) if MOB else (290, 20, 100, 176)
    xs = (MW - cw) / 2 if MOB else (W - (4 * cw + 3 * gap)) / 2
    targets = {"leetcode": 300, "codechef": 200, "geeksforgeeks": 300, "hackerrank": 150}
    c.style("@keyframes fl2{0%,100%{transform:translateY(0)}50%{transform:translateY(-5px)}}.cpf{animation:fl2 4.4s ease-in-out infinite}"
            "@keyframes bar{0%{transform:scaleX(0)}35%,100%{transform:scaleX(1)}}.pb{transform-box:fill-box;transform-origin:left center;animation:bar 3s ease-out both}")
    for i, p in enumerate(PLATFORMS):
        x = xs if MOB else xs + i * (cw + gap)
        y0 = 100 + i * 196 if MOB else 100
        col = ACC[p["color"]]
        known = p["user"] is not None
        cnt = p["count"]
        prog = 0 if cnt is None else min(1, cnt / targets[p["slug"]])
        inner = [f'<rect x="{f2(x)}" y="{y0}" width="{cw}" height="{ch}" rx="18" fill="{col}"/>']
        # big faded logo watermark
        c.d(f'<clipPath id="wm{i}"><rect x="{f2(x)}" y="{y0}" width="{cw}" height="{ch}" rx="18"/></clipPath>')
        inner.append(f'<g clip-path="url(#wm{i})"><g opacity=".16">{icon(p["slug"], x + cw - 150, y0 + ch - 150, 170, BG)}</g></g>')
        inner.append(c.text(x + 22, y0 + 42, p["name"], "bg800", 26, BG))
        handle = f'@{p["user"]}' if known else "add your username"
        inner.append(c.text(x + 22, y0 + 64, handle, "fm", 12, BG, extra='opacity=".75"'))
        val = "-" if cnt is None else fmt(cnt)
        inner.append(c.text(x + 22, y0 + 122, val, "bg800", 54, BG))
        inner.append(c.text(x + 22 + max(tw(val, "bg800", 54), 22) + 10, y0 + 120, p["unit"] if cnt is not None else "add your count", "fm", 12, BG, extra='opacity=".8"'))
        inner.append(f'<rect x="{f2(x + 22)}" y="{y0 + 142}" width="{cw - 44}" height="8" rx="4" fill="{BG}" fill-opacity=".18"/>'
                     f'<rect class="pb" x="{f2(x + 22)}" y="{y0 + 142}" width="{f2((cw - 44) * prog)}" height="8" rx="4" fill="{BG}"/>')
        inner.append(shine(c, x, y0, cw, ch, 18, f"cp{i}", i * .7))
        c.add(f'<g class="cpf" style="animation-delay:{-i * 1.1}s">' + "".join(inner) + "</g>")
    c.save(False)


# ----------------------------------------------------------------------------- 11 PROJECT CARDS
def card_project(i, p):
    PW = MW if MOB else HALF
    lines = wrap(p["desc"], "bg500", 17, PW - 70)
    nl = 3 if MOB else 2
    if len(lines) > nl:
        l2 = lines[nl - 1]
        while tw(l2 + "...", "bg500", 17) > PW - 70 and " " in l2:
            l2 = l2.rsplit(" ", 1)[0]
        lines = lines[:nl - 1] + [l2.rstrip(",.;:") + "..."]
    yo = 26 * (len(lines) - 2) if MOB else 0
    PH = 270 + yo
    c = Card(f"11-project-{i + 1}", PW, PH, f"Project: {p['name']}", desc=p["desc"])
    base_css(c)
    shine_defs(c)
    col = ACC[p["color"]]
    c.add(f'<rect x="1" y="1" width="{PW - 2}" height="{PH - 2}" rx="18" fill="{col}"/>')
    c.d(f'<clipPath id="pwm"><rect x="1" y="1" width="{PW - 2}" height="{PH - 2}" rx="18"/></clipPath>')
    c.add(f'<g clip-path="url(#pwm)"><g opacity=".1">{icon(p["tech"][0], PW - 190, 110 + yo // 2, 230, BG)}</g></g>')
    # repo glyph + name + public chip
    c.add(line_icon("book", 28, 26, 24, BG))
    c.add(c.text(62, 46, p["name"], "bg800", 24, BG))
    chip_x = 62 + tw(p["name"], "bg800", 24) + 14
    c.add(f'<rect x="{f2(chip_x)}" y="28" width="58" height="24" rx="12" fill="none" stroke="{BG}" stroke-opacity=".55" stroke-width="1.5"/>'
          + c.text(chip_x + 29, 45, "Public", "fm", 12, BG, "middle"))
    # two line description
    for k, l in enumerate(lines):
        c.add(c.text(32, 98 + k * 26, l, "bg500", 17, BG))
    # language pill
    lname, lcol = p["lang"]
    pw = tw(lname, "fm", 13) + 44
    c.add(f'<rect x="32" y="{158 + yo}" width="{f2(pw)}" height="30" rx="15" fill="{BG}" fill-opacity=".14"/>'
          f'<circle cx="50" cy="{173 + yo}" r="6" fill="{lcol}" stroke="{BG}" stroke-width="1.5"/>'
          + c.text(64, 178 + yo, lname, "fm", 13, BG))
    # tech logo chips
    cx = 32
    for slug in p["tech"][:6]:
        c.add(f'<circle cx="{cx + 19}" cy="{226 + yo}" r="19" fill="{BG}"/>' + icon(slug, cx + 19 - 11, 226 + yo - 11, 22, on_dark(ICONS[slug]["color"]) if slug not in ("github",) else "#F4EFE6"))
        cx += 44
    c.add(shine(c, 1, 1, PW - 2, PH - 2, 18, f"pj{i}", i * .9, 7))
    c.save(False)


# ----------------------------------------------------------------------------- 12 LINK BUTTONS + FOOTER
def card_button(i, slug, label, url):
    bw, bh = (100, 100) if MOB else (172, 92)
    c = Card(f"12-link-{i + 1}-{label.lower()}", bw, bh, f"{label} link button", desc=f"Link to {label}.")
    base_css(c)
    acc = [TANG, BUTTER, SAGE, BLUSH][i % 4]
    c.d(f'<linearGradient id="ul" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{acc}" stop-opacity="0"/><stop offset=".5" stop-color="{acc}"/><stop offset="1" stop-color="{acc}" stop-opacity="0"/></linearGradient>'
        '<filter id="gl" x="-30%" y="-300%" width="160%" height="700%"><feGaussianBlur stdDeviation="4"/></filter>')
    c.style("@keyframes glow{0%,100%{opacity:.55;transform:scaleX(.7)}50%{opacity:1;transform:scaleX(1)}}"
            ".glow{transform-box:fill-box;transform-origin:center;animation:glow 2.8s ease-in-out infinite}"
            "@keyframes hop{0%,100%{transform:translateY(0)}50%{transform:translateY(-3px)}}.hop{animation:hop 3.2s ease-in-out infinite}")
    c.add(f'<rect x="1" y="1" width="{bw - 2}" height="{bh - 2}" rx="16" fill="#17191C" stroke="{BORDER}"/>')
    col = on_dark(ICONS[slug]["color"]) if slug != "github" else TEXT
    if MOB:
        c.add(f'<g class="hop" style="animation-delay:{-i * .4}s">{icon(slug, bw / 2 - 28, 18, 56, col)}</g>')
    else:
        c.add(f'<g class="hop" style="animation-delay:{-i * .4}s">{icon(slug, bw / 2 - 15, 14, 30, col)}</g>')
        c.add(c.text(bw / 2, 66, label, "bg700", 15 if len(label) < 11 else 13.5, TEXT, "middle"))
    gy_ = 86 if MOB else 77
    c.add(f'<rect class="glow" x="{bw / 2 - 40}" y="{gy_}" width="80" height="3" rx="1.5" fill="{acc}" filter="url(#gl)" style="animation-delay:{-i * .35}s"/>'
          f'<rect x="{bw / 2 - 40}" y="{gy_ + .5}" width="80" height="2" rx="1" fill="url(#ul)"/>')
    c.save(False)


def card_footer(D):
    H = 130 if MOB else 120
    c = Card("12-footer", MW if MOB else W, H, "Footer", desc=FOOTER_TEXT)
    base_css(c)
    c.add(c.frame())
    fs = 24
    if MOB:
        fs = 15
        adv_ = tw("M", "fm", fs)
        words, lines_, cur_ = ("$ " + FOOTER_TEXT).split(" "), [], ""
        for w_ in words:
            if len(cur_ + " " + w_) * adv_ > MW - 56 and cur_:
                lines_.append(cur_); cur_ = w_
            else:
                cur_ = (cur_ + " " + w_).strip()
        lines_.append(cur_)
        ly0 = 58 if len(lines_) > 1 else 72
        for k, l_ in enumerate(lines_):
            if k == 0:
                c.add(c.text(28, ly0, "$", "fm", fs, TANG) + c.text(28 + adv_ * 2, ly0, l_[2:], "fm", fs, TEXT))
            else:
                c.add(c.text(28, ly0 + k * 28, l_, "fm", fs, TEXT))
        endx = 28 + adv_ * (len(lines_[-1]) + (0 if len(lines_) > 1 else 0))
        c.add(f'<rect class="cur" x="{f2(endx + adv_ * .4)}" y="{ly0 + (len(lines_) - 1) * 28 - fs + 3}" width="{f2(adv_)}" height="{fs + 2}" rx="2" fill="{TANG}"/>')
        c.style(".cur{animation:blink 1s steps(1) infinite}")
        c.save(False)
        return
    full = "$ " + FOOTER_TEXT
    n = len(full)
    adv = tw("M", "fm", fs)
    x0 = (W - adv * n) / 2
    y = 70
    c.add(c.text(x0, y, "$", "fm", fs, TANG) + c.text(x0 + adv * 2, y, FOOTER_TEXT, "fm", fs, TEXT) if STATIC else "")
    if not STATIC:
        T = 10.0
        t_end = 4.2
        ev = [(0.0, 2)] + [(0.2 + (t_end - .2) * k / (n - 2), k + 2) for k in range(1, n - 1)] + [(8.6, 0)]
        ev = sorted({t: w for t, w in ev}.items())
        kts = ";".join(f"{t / T:.4f}" for t, _ in ev) + ";1"
        cid = "ftc"
        c.d(f'<clipPath id="{cid}"><rect x="{f2(x0)}" y="{y - fs}" height="{fs + 12}" width="0"><animate attributeName="width" dur="{T}s" repeatCount="indefinite" calcMode="discrete" keyTimes="{kts}" '
            f'values="{";".join(f2(w * adv) for _, w in ev)};0"/></rect></clipPath>')
        c.add('<g class="anim">')
        c.add(f'<g clip-path="url(#{cid})">' + c.text(x0, y, "$", "fm", fs, TANG) + c.text(x0 + adv * 2, y, FOOTER_TEXT, "fm", fs, TEXT) + "</g>")
        c.add(f'<rect class="cur" x="{f2(x0)}" y="{y - fs + 3}" width="{f2(adv)}" height="{fs + 2}" rx="2" fill="{TANG}"><animate attributeName="x" dur="{T}s" repeatCount="indefinite" calcMode="discrete" keyTimes="{kts}" '
              f'values="{";".join(f2(x0 + w * adv) for _, w in ev)};{f2(x0)}"/></rect>')
        c.style(".cur{animation:blink 1s steps(1) infinite}")
        c.add("</g>")
        c.add(f'<g class="still">' + c.text(x0, y, "$", "fm", fs, TANG) + c.text(x0 + adv * 2, y, FOOTER_TEXT, "fm", fs, TEXT)
              + f'<rect x="{f2(x0 + adv * n)}" y="{y - fs + 3}" width="{f2(adv)}" height="{fs + 2}" rx="2" fill="{TANG}"/></g>')
    else:
        c.add(f'<rect x="{f2(x0 + adv * n)}" y="{y - fs + 3}" width="{f2(adv)}" height="{fs + 2}" rx="2" fill="{TANG}"/>')
    c.save(False)


def cards_misc(D):
    for i, p in enumerate(PROJECTS):
        card_project(i, p)
    for i, (slug, label, url) in enumerate(LINKS):
        card_button(i, slug, label, url)
    card_footer(D)



# ----------------------------------------------------------------------------- COMPOSE (pairs become one image so phones can swap them)
def _prefixed(inner, p):
    """Make ids, classes and keyframes of one card unique so several cards can share a document."""
    ids = set(re.findall(r'\bid="([^"]+)"', inner))
    inner = re.sub(r'\bid="([^"]+)"', lambda m: f'id="{p}{m.group(1)}"', inner)
    inner = re.sub(r'url\(#([^)]+)\)', lambda m: f'url(#{p}{m.group(1)})' if m.group(1) in ids else m.group(0), inner)
    inner = re.sub(r'href="#([^"]+)"', lambda m: f'href="#{p}{m.group(1)}"' if m.group(1) in ids else m.group(0), inner)
    classes = set()
    for m in re.finditer(r'\bclass="([^"]+)"', inner):
        classes.update(m.group(1).split())
    inner = re.sub(r'\bclass="([^"]+)"', lambda m: 'class="' + " ".join(p + k for k in m.group(1).split()) + '"', inner)
    kfs = set(re.findall(r'@keyframes\s+([\w-]+)', inner))

    def fix_style(m):
        css = m.group(2)
        for k in sorted(classes, key=len, reverse=True):
            css = re.sub(r'(?<![\w-])\.' + re.escape(k) + r'(?![\w-])', '.' + p + k, css)
        return m.group(1) + css + m.group(3)
    inner = re.sub(r'(<style[^>]*>)(.*?)(</style>)', fix_style, inner, flags=re.S)
    for k in sorted(kfs, key=len, reverse=True):
        inner = re.sub(r'@keyframes\s+' + re.escape(k) + r'(?![\w-])', f'@keyframes {p}{k}', inner)
        inner = re.sub(r'(animation(?:-name)?\s*:\s*)' + re.escape(k) + r'(?![\w-])', lambda m: m.group(1) + p + k, inner)
    return inner


def compose(out_name, title, parts, horizontal, gap=20):
    pieces, x, y, W_, H_ = [], 0, 0, 0, 0
    for i, name in enumerate(parts):
        raw = (OUT / f"{name}.svg").read_text(encoding="utf-8")
        head = re.match(r'<svg[^>]*>', raw).group(0)
        w = int(re.search(r'\bwidth="(\d+)"', head).group(1))
        h = int(re.search(r'\bheight="(\d+)"', head).group(1))
        inner = raw[len(head):raw.rindex("</svg>")]
        inner = re.sub(r'<title id="t">.*?</title><desc id="d">.*?</desc>', "", inner, flags=re.S)
        pieces.append(f'<svg x="{x}" y="{y}" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{_prefixed(inner, f"p{i}_")}</svg>')
        W_, H_ = (x + w, max(H_, h)) if horizontal else (max(W_, w), y + h)
        if horizontal: x += w + gap
        else: y += h + gap
        (OUT / f"{name}.svg").unlink()
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W_} {H_}" width="{W_}" height="{H_}" role="img" aria-label="{esc(title)}">'
           f'<title>{esc(title)}</title>' + "".join(pieces) + "</svg>")
    (OUT / f"{out_name}.svg").write_text(svg, encoding="utf-8")


def compose_all():
    compose("04-stats-languages", "GitHub stats and most used languages", ["04a-stats", "04b-languages"], True)
    compose("11-projects-a", "Projects", ["11-project-1", "11-project-2"], True)
    compose("11-projects-b", "Projects", ["11-project-3", "11-project-4"], True)
    compose("m-04-stats-languages", "GitHub stats and most used languages", ["m-04a-stats", "m-04b-languages"], False)
    compose("m-11-projects-a", "Projects", ["m-11-project-1", "m-11-project-2"], False)
    compose("m-11-projects-b", "Projects", ["m-11-project-3", "m-11-project-4"], False)

# ----------------------------------------------------------------------------- main
def main():
    print(f"profile cards for @{USER}  (static={STATIC}, live={'yes' if TOKEN else 'no'})")
    D = get_data()
    if D["sample"]:
        print("  using SAMPLE data (set GITHUB_TOKEN for real numbers)")
    global MOB
    for MOB in (False, True):
        for fn in CARDS:
            if MOB and fn.__name__ not in PHONE: continue
            fn(D)
    if not STATIC: compose_all()
    print("fonts:", FONT_SOURCES_USED)


PHONE = {"card_header", "card_about", "card_stack", "card_stats", "card_languages", "card_streak", "card_tetris", "card_activity", "card_trophies", "card_achievements", "card_cp", "cards_misc"}
CARDS = [card_header, card_about, card_stack, card_stats, card_languages, card_streak, card_tetris, card_activity, card_trophies, card_achievements, card_cp, cards_misc]

if __name__ == "__main__":
    main()
