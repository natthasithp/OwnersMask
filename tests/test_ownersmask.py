"""Everything in here is made up: names, addresses, numbers."""
import json
import os
import re
import time

import pytest

from ownersmask import dump, words
from ownersmask.__main__ import main
from ownersmask.check import Check
from ownersmask.learn import settings
from ownersmask.mask import Mask

KEY = b"k" * 32
TAX = "01055" + "0" * 7
TAX += words.check_digit(TAX)
PHONE = "081" + "234" + "9876"
BANK = "-".join(("123", "4", "56780", "9"))
LINE = "U" + "0a1b2c3d" * 4
STREET = "88/123 หมู่ 4 ถนนฟ้าคราม"
KNOWN = {"firm": ["บริษัท ฟ้าครามสดใส จำกัด", "Sugar Hill Trading Company", "ห้าง สดใสค่ำฟ้า จำกัด"], "person": ["วงศ์ดาวเรืองฟ้า"], "sender": ["Somsak ดาวเรืองฟ้า"], "address": [STREET],
         "mail": ["nid@sugarhill.example.net.th", "made.up.buyer.of.this.test@naver.com"], "contact_mail": [], "number": [TAX, BANK], "phone": ["02-111-2222"], "id": [LINE]}


def mask(**own):
    return Mask(KNOWN, own, KEY)


def esc(t, slashes=1):
    return json.dumps(t)[1:-1].replace("\\", "\\" * slashes)


REAL = {
    "a Thai firm": "ฟ้าครามสดใส", "its short form": "ฟ้าคราม", "a person": "วงศ์ดาวเรืองฟ้า", "a foreign firm": "Sugar Hill", "in small letters": "sugar hill",
    "over a written-out line break": "Sugar\\nHill", "over one in JSON in a dump": "Sugar\\\\nHill", "in two scripts": "Somsak ดาวเรืองฟ้า", "a tone mark missing": "สดใสคำฟ้า", "a soft hyphen in it": "ฟ้าคร\u00adามสดใส", "run together": "SugarHill", "with _": "sugar_hill",
    "a street": STREET, "a mail": "made.up.buyer.of.this.test@naver.com",
    "a tax number": TAX, "with dashes": "-".join((TAX[0], TAX[1:5], TAX[5:10], TAX[10:12], TAX[12])), "a bank account": BANK, "a mobile": PHONE,
    "a mobile from abroad": "+66 " + PHONE[1:3] + " " + PHONE[3:6] + " " + PHONE[6:], "a landline": "02-111-2222", "a chat id": LINE,
}
AROUND = {"in a sentence": lambda x: "ถึง " + x + " ครับ", "behind a written-out line break": lambda x: "a\\n" + x + "\\nb", "as escaped JSON": lambda x: '"%s"' % esc(x),
          "as escaped JSON in a dump": lambda x: '"%s"' % esc(x, 2), "in a link": lambda x: "https://a.example/?q=" + "".join("%%%02X" % b for b in x.encode()) + "&b=1"}


@pytest.mark.parametrize("around", AROUND)
@pytest.mark.parametrize("what", REAL)
def test_found_however_it_is_written(what, around):
    x = REAL[what]
    if "\\" in x and around != "in a sentence":
        return
    m, t = mask(), AROUND[around](x)
    out = m.text(t)
    assert m.left(t) and x not in out and out != t
    assert not m.left(out), "something real is left"
    assert out == m.text(t) == Mask(KNOWN, {}, KEY).text(t), "the same every time"
    assert out != Mask(KNOWN, {}, b"z" * 32).text(t), "another key, another copy"
    assert m.text(out) == out, "a made-up value is left alone"


@pytest.mark.parametrize("street", ["88/123 หมู่ 4\nถนนฟ้าคราม", "88/123\nหมู่ 4 ถนนฟ้าคราม"])
@pytest.mark.parametrize("slashes", [1, 2, 4])
def test_a_line_break_in_the_middle_of_escaped_text(slashes, street):
    t = esc("ส่งที่ " + street + " 😀 \"ครับ\"", slashes)
    out = mask().text(t)
    assert not mask().left(out) and "88/123" not in out
    back = json.loads('"%s"' % out.replace("\\" * slashes, "\\"))
    assert "88/123" not in mask().text(esc(street, slashes))
    assert back.startswith("ส่งที่ ") and back.count("\n") == 1 and back.endswith(' 😀 "ครับ"')


def test_a_made_up_value_keeps_its_shape():
    m = mask()
    assert m.text("ฟ้าครามสดใส").startswith(m.text("ฟ้าคราม"))
    assert re.fullmatch(r"[A-Z][a-z]{4} [A-Z][a-z]{3}", m.text("Sugar Hill"))
    assert "หมู่" in m.text(STREET) and len(m.text(STREET)) == len(STREET)
    assert words.id_ok(m.text(TAX)) and m.text(TAX)[0] == "0"
    assert re.fullmatch(r"0?8\d000\d{4}|080000\d{4}", m.text(PHONE))
    assert re.fullmatch(r"999-\d-\d{5}-\d", m.text(BANK))
    assert mask(keep_account_digits=5).text(BANK) == "999-0-06780-9"
    assert m.text("a@b.co made.up.buyer.of.this.test@naver.com").startswith("a@b.co ") and m.text("made.up.buyer.of.this.test@naver.com").endswith("@naver.com")


@pytest.mark.parametrize("t", ["วันที่ 2026-12-28 09:15:00 ยอด 18,410.00 บาท", "version 3.14.1 build 1234567890", "ถนนฟ้าสาย 188/123", "the top of a hill, sugar", "สดไขคำฟ้า", "noreply@example.com", "", "\\N\t\\N"])
def test_nothing_real_stays_as_it_is(t):
    assert mask().text(t) == t


SLIP = {**KNOWN, "firm": [*KNOWN["firm"], "Mornington Gate Ltd"], "first": ["ต้น", "สมบัติ", "Anna"], "nick": ["เอก"]}


@pytest.mark.parametrize("t", ["วงศ์ดาวเรืองฟา", "วงษ์ดาวเรืองฟ้า", "วงศ์ดาวเรื่องฟ้า", "วงศ์ดาเวรืองฟ้า", "วงดาวเรืองฟ้า", "ฟ่าครามสดใส", "Morninton", "MORNIGNTON", "mornnington", "Morningtan",
                               "คุณต้น", "พี่ต้น ครับ", "คุณ สมบัติ มาแล้ว", "น้องเอก", "K.Anna", "Mr. Anna", "khun anna", "a\\nKhun Anna"])
@pytest.mark.parametrize("around", ["in a sentence", "as escaped JSON", "as escaped JSON in a dump", "in a link"])
def test_a_slip_in_a_name_and_a_short_name_behind_a_title(t, around):
    if "\\" in t and around != "in a sentence":
        return
    m, x = Mask(SLIP, {}, KEY), AROUND[around](t)
    out = m.text(x)
    assert t not in out and out != x and m.left(x) and not m.left(out) and m.text(out) == out
    assert t.startswith(("คุณ", "พี่", "น้อง", "K.", "Mr.", "khun", "a")) is (t[:2] in m.text(t)), "the title stays"


@pytest.mark.parametrize("t", ["ต้นไม้ เอกสาร สมบัติ Anna", "คุณสมบัติของสินค้า", "คุณเอกสาร", "ขอบคุณต้นทาง", "พี่ต้นไม้", "นายเอกชน", "เป้าต้น", "Mr. Annabel", "in the morning ton", "Horningtin", "ฟ้าผ่า ดาวเรือง"])
def test_ordinary_words_are_no_slip(t):
    m = Mask(SLIP, {}, KEY)
    assert m.text(t) == t and not m.left(t)


TINY = {**KNOWN, "firm": [*KNOWN["firm"], "QZX Company", "Q&Z Co., Ltd.", "บริษัท ฬอ จำกัด", "Food Company"]}


@pytest.mark.parametrize("t", ["QZX Company", "QZX Co., Ltd.", "Qzx Limited", "QZX, Inc.", "QZX_Company", "QZX\\nCompany", "บริษัท QZX จำกัด", "บริษัทQZX", "บจก.QZX", "Q&Z Company", "บริษัท ฬอ จำกัด", "บริษัทฬอจำกัด"])
@pytest.mark.parametrize("around", ["in a sentence", "as escaped JSON", "as escaped JSON in a dump", "in a link"])
def test_a_firm_with_a_very_short_name_beside_its_form(t, around):
    if "\\" in t and around != "in a sentence":
        return
    m, x = Mask(TINY, {}, KEY), AROUND[around](t)
    out = m.text(x)
    assert out != x and t not in out and m.left(x) and not m.left(out) and m.text(out) == out
    form = re.sub(r"(?i)qzx|q&z|ฬอ", " ", t)
    assert len(m.text(t)) == len(t) and all(p in m.text(t) for p in form.split()), "the kind of company stays"


@pytest.mark.parametrize("t", ["QZX", "the QZX file", "qzx company", "AQZX Company", "QZX-9 Company", "QZX co-operation", "QZX coming", "บริษัท QZXA", "Food Company", "ฬอ", "บริษัท ฬอง จำกัด"])
def test_a_very_short_name_alone_stays(t):
    m = Mask(TINY, {}, KEY)
    assert m.text(t) == t and not m.left(t)


def test_exact_names_only():
    t = "Morninton, คุณต้น, วงศ์ดาวเรื่องฟ้า"
    assert Mask(SLIP, {"exact_names_only": True}, KEY).text(t) == t and Mask(SLIP, {}, KEY).text(t) != t


def test_a_time_stamp_beside_a_per_cent_sign_is_no_mobile():
    t = "at 06.8" + "12345+07:00 done 100%25 of it"
    assert mask().text(t) == t and not mask().left(t) and mask().left("a%20" + PHONE)


def test_thousands_of_unseen_characters_take_no_time():
    start = time.monotonic()
    mask().text(("Sugar" + "\u200b" * 4000 + "\u200c\u00ad" * 4000 + " ฟ้า" + "\u200b" * 4000 + "\\\\" * 3000 + "\\n" * 3000) * 3)
    assert time.monotonic() - start < 5


def test_in_source_code_a_sample_number_stays():
    sample, code = "-".join(("987", "6", "54321", "0")), mask(listed_numbers_only=True)
    assert mask().text(sample) != sample and code.text(sample) == sample
    assert code.text(BANK) != BANK and code.text(TAX) != TAX and code.text(PHONE) != PHONE


def test_a_sender_that_is_a_program_stays():
    t = "from Somsak ดาวเรืองฟ้า today"
    assert mask().text(t) != t and mask(nobody_patterns=["^somsak"]).text(t) == t


def test_a_row_of_figures_holds_no_mobile():
    m, row, real = mask(), "278 0 6" + "11 556 556 0 722", "room 5 0 8" + "1 234 9876"
    assert m.text(row) == row and not m.left(row)
    assert m.text(real) != real and m.left(real)


def test_your_own_details_stay():
    m = Mask({**KNOWN, "own_address": [STREET]}, {"names": ["Sugar Hill Trading Company"], "phones": [PHONE], "numbers": [TAX], "domains": ["naver.com"]}, KEY)
    t = "Sugar Hill · %s · %s · %s · made.up.buyer.of.this.test@naver.com" % (STREET.replace("ฟ้าคราม", "ลอยลม"), PHONE, TAX)
    assert m.text(t) == t


def test_a_key_that_is_too_short_is_refused():
    with pytest.raises(ValueError):
        Mask(KNOWN, {}, b"short")


PG = """CREATE TABLE public.contacts (
    id integer NOT NULL,
    name text NOT NULL,
    note text,
    extra jsonb NOT NULL,
    token text
);
COPY public.contacts (id, name, note, extra, token) FROM stdin;
1\tบริษัท ฟ้าครามสดใส จำกัด\tโทร %s\\nที่ %s\t{"a": "%s"}\tabc
2\tSugar Hill Trading Company\t\\N\t{}\t\\N
\\.
COPY public.log (id, line) FROM stdin;
1\tsugar hill called
\\.
""" % (PHONE, STREET, esc("ฟ้าครามสดใส", 2))
MY = """CREATE TABLE `tabCustomer` (
  `name` varchar(140) NOT NULL,
  `customer_name` varchar(140) DEFAULT NULL,
  `tax_id` varchar(140) DEFAULT NULL,
  `api_secret` text DEFAULT NULL,
  PRIMARY KEY (`name`)
);
INSERT INTO `tabCustomer` VALUES ('C\\'1, (x)','บริษัท ฟ้าครามสดใส จำกัด','%s','s3'),('C2','Sugar Hill Trading Company',NULL,NULL);
CREATE TABLE `tabAddress` (
  `name` varchar(140) NOT NULL,
  `address_line1` varchar(240) DEFAULT NULL
);
INSERT INTO `tabAddress` VALUES
('A1','%s'),
('A2','45/6 หมู่ 9 ถนนบ้านเรา');
CREATE TABLE `tabDynamic Link` (
  `parent` varchar(140) DEFAULT NULL,
  `parenttype` varchar(140) DEFAULT NULL,
  `link_doctype` varchar(140) DEFAULT NULL
);
INSERT INTO `tabDynamic Link` VALUES ('A2','Address','Company');
CREATE TABLE `tabSessions` (
  `sid` varchar(255) DEFAULT NULL
);
INSERT INTO `tabSessions` VALUES ('x');
CREATE TABLE `tabCommunication` (
  `name` varchar(140) NOT NULL,
  `content` longtext DEFAULT NULL
);
INSERT INTO `tabCommunication` VALUES ('M1','hello');
""" % (TAX, STREET)


@pytest.fixture
def place(tmp_path):
    (tmp_path / "pg.sql").write_text(PG, encoding="utf-8")
    (tmp_path / "my.sql").write_text(MY, encoding="utf-8")
    assert main(["setup", str(tmp_path / "s")]) == 0
    st = {"presets": ["erpnext"], "key_file": "key", "fields": {"firm": ["contacts.name"]}, "own": {"names": ["บ้านเรา"]}, "empty_columns": ["contacts.token"]}
    (tmp_path / "s" / "settings.json").write_text(json.dumps(st), encoding="utf-8")
    return tmp_path


def go(place, *more):
    return main(["run", str(place / "s" / "settings.json"), str(place / "pg.sql"), str(place / "my.sql"), "--out", str(place / "out"), *more])


def test_two_dumps_become_one_consistent_copy(place, capsys):
    assert go(place) == 0
    pg, my = ((place / "out" / n).read_text("utf-8") for n in ("pg.sql", "my.sql"))
    for x in ("ฟ้าคราม", "Sugar", "sugar", STREET, PHONE, TAX, "88/123", esc("ฟ้าคราม")):
        assert x not in pg + my
    name = re.search(r"^1\tบริษัท (\S+) จำกัด", pg, re.M)[1]
    assert name in my and esc(name, 2) in pg
    assert "45/6 หมู่ 9 ถนนบ้านเรา" in my                            # the company's own address
    assert "('C\\'1, (x)'," in my and "('C2'," in my and "'s3'" not in my    # the row is whole, the secret column is empty
    assert "INSERT INTO `tabSessions`" not in my and "CREATE TABLE `tabSessions`" in my
    assert "('M1','(removed)');" in my and "\tabc\n" not in pg
    assert len([x for x in dump.lines(str(place / "out" / "my.sql"))]) and pg.count("\n") == PG.count("\n")
    assert "0 (0)" in capsys.readouterr().out
    assert os.stat(place / "out" / "pg.sql").st_mode & 0o077 == 0


def test_a_field_that_is_not_there_stops_the_run(place, capsys):
    p = place / "s" / "settings.json"
    st = json.loads(p.read_text("utf-8"))
    st["fields"]["firm"].append("contacts.old_name")
    p.write_text(json.dumps(st), encoding="utf-8")
    assert go(place) == 2 and "contacts.old_name" in capsys.readouterr().err and not (place / "out" / "pg.sql").exists()


def test_what_the_masker_misses_the_check_finds(place, monkeypatch, capsys):
    monkeypatch.setattr(Mask, "text", lambda self, t: t)
    assert go(place, "--show", str(place / "left.json")) == 1
    out = capsys.readouterr().out
    assert "NOT CLEAN" in out and TAX not in out and not (place / "out" / "pg.sql").exists() and (place / "out" / "pg.sql.part").exists()
    assert "ฟ้าครามสดใส" in (place / "left.json").read_text("utf-8")


def test_a_line_that_breaks_stops_the_run(place, monkeypatch):
    monkeypatch.setattr(Mask, "text", lambda self, t: t.replace("\\n", "\\s"))
    assert go(place) == 2 and not (place / "out" / "pg.sql").exists()


def test_a_dump_that_ends_too_early_is_refused(place):
    (place / "pg.sql").write_text(PG[:PG.index("2\tSugar")], encoding="utf-8")
    assert go(place) == 2


def test_the_check_shares_nothing_with_the_masker():
    src = open(Check.count.__code__.co_filename, encoding="utf-8").read()
    assert not re.search(r"from \.(?:words|mask)|import (?:words|mask)", src)


def test_an_unknown_setting_is_refused(tmp_path):
    (tmp_path / "settings.json").write_text('{"feilds": {}}', encoding="utf-8")
    with pytest.raises(Exception, match="feilds"):
        settings(str(tmp_path / "settings.json"))


@pytest.mark.parametrize("raw, copy, text", [(r"\N", True, None), (r"a\tb\\n", True, "a\tb\\n"), ("NULL", False, None), (r"'it\'s ''x'' \\'", False, "it's 'x' \\"), ("_binary 'a'", False, "a"), ("12.5", False, "12.5")])
def test_cells_are_read_as_the_database_reads_them(raw, copy, text):
    assert dump.value(raw, copy) == text
