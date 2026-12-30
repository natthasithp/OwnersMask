"""Words that name nobody, and the shapes of names, addresses and numbers. General Thai and English only; what is yours goes in settings.json."""
import re

THAI = re.compile(r"[ก-๙]")
CJK = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]")
# characters nobody sees, and the tone marks: in a text a name may have the first or lack the second
INV = "[\u00ad\u200b-\u200f\u2060\ufeff]"
# between the words of a name: any blank, a written-out line break, an HTML blank
GAP = r"(?:\s|\\+[nrt]|&nbsp;|%s)+" % INV
GAPS = re.compile("(" + GAP + ")")
UNSEEN = INV + "{0,3}"                              # a few only: a mail can hold thousands in a row
TONE = "[่้๊๋]"
FOLD = re.compile(INV + "|" + TONE)
FORM = re.compile(r"บริษัท|ห้างหุ้นส่วนจำกัด|จำกัด|\(มหาชน\)|\(?สำนักงานใหญ่\)?|\b(?:Company|Limited|Co|Ltd|Inc|LLC|GmbH|BV|B\.V)\b[.,]*", re.I)
# a name of two or three letters is a firm only beside one of these
_AFTER = r"(?i:company|co|corporation|corp|limited|ltd|inc|llc|gmbh|b\.?v)(?![A-Za-z]|-[A-Za-z])|จำกัด|\(มหาชน\)"
_FRONT = ("บริษัท", "บจก.", "หจก.", "ห้างหุ้นส่วนจำกัด")
TITLE = re.compile(r"^\s*(?:นางสาว|นาย|นาง|คุณ|น\.ส\.|พี่)\s*\S+")
HONORIFIC = re.compile(r"^\s*(?:นางสาว|นาย|นาง|คุณ|น\.ส\.|พี่|Mrs?\.?|Ms\.?)\s+")
LEAD = ("โรงสี", "ท่าข้าว", "มูลนิธิ", "ห้างหุ้นส่วนจำกัด", "บริษัท")
COMMON = frozenset("""บริษัท จำกัด มหาชน สำนักงานใหญ่ ห้างหุ้นส่วน ห้างหุ้นส่วนจำกัด ประเทศไทย ไทยแลนด์ กำแพงเพชร ประจวบคีรีขันธ์ พระราม เฉลิมพระเกียรติ
 ซัพพลาย เซอร์วิส ลูกค้า อาหารสัตว์ ฟาร์ม ฟู้ด ร้าน แอนด์ เทคโนโลยี อินเตอร์เนชั่นแนล อุตสาหกรรม องค์การมหาชน วิสาหกิจชุมชน โรงสี ท่าข้าว
 international thailand bangkok group market trading trade food foods farm organic company limited supplier customer""".split())
PUBLIC = ("สำนักงาน", "ศูนย์วิจัย", "สถาบัน", "มหาวิทยาลัย", "วิทยาเขต", "องค์การ", "สหกรณ์", "กลุ่ม", "ชมรม", "โครงการ")
# senders that are no person and no customer: a mailbox's job, a program
NOBODY = re.compile(r"\b(?:service|services|desk|support|store|cloud|team|mail|notification|no-?reply|test)\b|ทดสอ|ระบบ")
ADDRESS_WORD = re.compile(r"(?:เลขที่|หมู่ที่?|หมู่|ม\.|ถนน|ถ\.|ซอย|ซ\.|ตำบล|ต\.|อำเภอ|อ\.|แขวง|เขต|จังหวัด|จ\.|ชั้น|อาคาร|ห้อง|หมู่บ้าน|No\.?|Moo|Soi|Road|Rd\.?"
                          r"|Street|St\.?|Floor|Fl\.?|Building|District|Province|Thailand)[,.]?", re.I)
# a mail system's own return addresses are long, and carry the real one behind "=_", "=+" or "=-"
MAIL = re.compile(r"(?:(?<![\w.+%-])|(?<==[_+-]))[A-Za-z0-9][\w.+-]{0,160}@[A-Za-z0-9-]{1,60}(?:\.[A-Za-z0-9-]+)+")
MACHINE = re.compile(r"^(?:no-?_?reply|noreply|mailer-daemon|bounce|notifications?)\b", re.I)
NOT_A_MAIL = re.compile(r"(?:^|[@.])(?:example\.(?:com|org|net)|example|invalid|test|local)$|@[\d.]+$|\.(?:py|js|ts|sh|json|service|timer|md|git|png|jpg)$", re.I)
SHARED = re.compile(r"(?:^|\.)(?:gmail|googlemail|yahoo|hotmail|outlook|live|naver|hinet|icloud|qq|163)\.|\.(?:go|or|ac|mi)\.th$")
ROLE = frozenset(("info", "sales", "sale", "purchase", "contact", "admin", "office", "cs", "service", "export", "import"))
BR = r"(?<=\\[nrt])"
# "0 6.." inside a row of figures is no mobile: a PDF holds such tables
MOBILE = re.compile(r"(?:(?<![0-9A-Za-z_/-])(?<![0-9]\.)|" + BR + r")(?:\(?\+?66\)?[ .\u00a0-]{0,2}(?:\(0\)[ ]?)?|\(0\)[ ]?|\(?0(?:[ ](?:(?<![0-9] 0 )|(?=[0-9](?:[ .()\u00a0–-]{0,3}[0-9]){8}(?![ ]?[0-9]))))?)[689](?:[ .()\u00a0–-]{0,3}[0-9]){8}(?![0-9A-Za-z])")
LINE_ID = r"[UCR][0-9a-f]{32}(?![0-9a-f])"
# non-ASCII text as \u0e..: JSON writes one backslash, a database dump of that JSON two, JSON inside JSON more. Plain letters and line breaks between belong to it
_BESIDE = r"[0-9A-Za-z/ .,()&-]"
ESCAPED = re.compile(r"(?<!\\)(\\+)u[0-9a-fA-F]{4}(?:" + _BESIDE + r"{0,30}\1(?:u[0-9a-fA-F]{4}|[nrt]))*" + _BESIDE + "{0,30}")
BEFORE = r"(?:\\[A-Za-mo-qsu-z])?((?:(?<!\\)%s[nrt]|" + _BESIDE + r")*)\Z"      # %s = the backslashes of the run
# Thai bank accounts (3-1-5-1) and national ID numbers, also when they stand in no list
_DASH = r" ?[-\u2010-\u2015\u2212] ?"
ACCOUNT = re.compile(r"(?<![\d.\-/])\d{3}" + _DASH + r"\d" + _DASH + r"\d{5}" + _DASH + r"\d(?![\d\-])")
NEAR_BANK = re.compile(r"(?i)(?:ธนาคาร|บัญชี|กสิกร|กรุงไทย|ไทยพาณิชย์|กรุงศรี|ออมสิน|ธ\.ก\.ส|KBANK|SCB|KTB|BBL|BAY|TTB|GSB|BAAC|PromptPay|พร้อมเพย์|account|acct|bank)"
                       r"[^\n]{0,80}?(?<![\w.\-/])(\d{3}[ -]?\d[ -]?\d{5}[ -]?\d|\d{10,12}|\d{3}[ -]\d{6}[ -]?\d)(?![\w\-/])")
# in a file name the number hangs on the bank's name (slip-kbank-0123456789.jpg)
JOINED = re.compile(r"(?i)(?<![A-Za-z])((?:kbank|scb|ktb|bbl|bay|ttb|gsb|baac|promptpay|account|acct|bank)[-_]{1,2})(\d{10})(?!\d)")
ANY = re.compile(r"[\s\S]*")
CARD = re.compile(r"(?<![\w.\-])(?:\d{13}|\d-\d{4}-\d{5}-\d{2}-\d)(?![\w\-])")


def glued(text, at):
    """how many letters at this place belong to the code in front of them: the n of a written-out \\n, the u0e01 of a \\u0e01"""
    if text[at - 1:at] != "\\":
        return 0
    m = re.compile(r"u[0-9a-fA-F]{4}|[nrt]").match(text, at)
    return len(m.group()) if m else 0


def folded(t):
    """for the quick look only: small letters, nothing unseen, no tone marks"""
    return FOLD.sub("", t.lower()).replace("ํา", "ำ")


def letters(word, tones=False):
    """a word → patterns of its letters; something unseen may stand between two; tones = a tone mark may be missing (another one may not stand there)"""
    out, i = [], 0
    while i < len(word):
        c, one = word[i], word[i:i + 1]
        if re.match(TONE, c) and word[i + 1:i + 2] == "ำ":        # น้ำ is typed น ้ ำ, น ้ ํ า or น ํ ้ า
            q, one = "?" if tones else "", word[i:i + 2]
            p = "(?:%s%s(?:ำ|ํา)|ํ%s%sา)" % (c, q, c, q)
        elif re.match(TONE, c):
            p = "(?:%s|(?!%s))" % (c, TONE) if tones else c
        else:
            p = "(?:ำ|ํา)" if c == "ำ" else re.escape(c)
        out.append((p, one))
        i += len(one)
    return out


def loose(phrase, tones=False, joined=True):
    """a whole name as a pattern; its words may stand over a line break, joined by _ or -, or run together"""
    words = [UNSEEN.join(p for p, _ in letters(x, tones)) for x in phrase.split()]
    if len(words) == 1:
        return words[0]
    apart = GAP.join(words)
    if not joined or len(re.sub(r"\W", "", phrase)) < 8:                       # a mail sender (a trade site too), or too short to be sure
        return apart
    return r"(?:%s|(?:(?<![A-Za-z])|(?<=\\[nrt]))%s(?![A-Za-z]))" % (apart, "[_-]?".join(words))


def beside_form(name):
    """a firm's name too short to say anything alone (ABC, S&P): found only with its kind of company behind it or in front, which stays"""
    ways = sorted({name, name.upper(), name.title()}, key=lambda x: (x != name, x))      # in small letters it is an ordinary word
    one = "(?:%s)" % "|".join(GAP.join(UNSEEN.join(p for p, _ in letters(x)) for x in way.split()) for way in ways)
    behind = r"(?=(?:%s|[,(_-]){0,3}(?:%s))" % (GAP[:-1], _AFTER)
    front = "(?:%s)" % "|".join("(?<=%s%s)" % (re.escape(x), blank) for x in _FRONT for blank in ("", r"\s"))
    return r"(?:(?<![0-9A-Za-zก-๎&])|(?<=\\[nrt])|(?<=บริษัท))%s%s|%s%s(?![0-9A-Za-zก-๎])" % (one, behind, front, one)


def begins(word):
    """a Thai word: its first five letters are enough, written as they are; with a tone mark missing the whole word is needed"""
    have, tail, n = [], [], 0
    for p, c in letters(word):
        (have if n < 5 else tail).append(p)
        n += len(c)
    tail = "".join("(?:%s%s" % (UNSEEN, p) for p in tail) + ")?" * len(tail)
    short = UNSEEN.join(have) + tail
    return "(?:%s|%s)" % (short, loose(word, True)) if re.search(TONE, word) else short


def digits(s):
    return re.sub(r"\D", "", s)


def check_digit(d12):
    return str((11 - sum(int(d12[i]) * (13 - i) for i in range(12)) % 11) % 10)


def id_ok(d):
    """a Thai ID or company tax number: 13 digits, the last one checks the others"""
    return len(d) == 13 and d[0] != "9" and check_digit(d[:12]) == d[12]
