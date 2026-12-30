# OwnersMask

Turns a database dump into a copy with made-up people in it, and then counts what is left.

Tests are worth most on real data, and real data must not leave the house. OwnersMask reads the real names, addresses and numbers out of your dumps and
replaces them everywhere, also in notes and in JSON. The same customer has the same made-up name in every table. A second program then counts. If it
finds a number, an address or an id that is still real, the copy does not get its name.

It takes dumps of PostgreSQL and MariaDB or MySQL, also several that belong together, and gives back dumps that load the same way. It knows Thai and
ERPNext.

In our own system it stands wherever text leaves the server:

- Every night our tests run on GitHub's machines. The names of customers and contacts in the code and the test data are replaced before that copy goes out.
- A commit or push with a real name, address or number in it is refused.
- The gateway in front of our AI models takes its list of names from here, so that they do not reach a model that may not see them.

For this we call the Python classes with lists from our own ERPNext. We do not run the `ownersmask` command every night; it is tested on copies of our two
databases ([Measured](#measured)).

## Install

```bash
python3 -m venv ~/.ownersmask/venv
~/.ownersmask/venv/bin/pip install ownersmask
~/.ownersmask/venv/bin/ownersmask setup ~/.ownersmask/mask
```

Linux, Python 3.10 or newer, no other dependencies.

`setup` writes a key and a first `settings.json`, and never touches them again. The key decides the made-up values: the same key gives the same copy every
time. **Whoever has the key can test a guess against the copy, so it stays where the real data is.**

## Example

Make the dumps and mask them. Give all dumps that belong together in one go:

```bash
pg_dump mydb > pg.sql
mariadb-dump --single-transaction --hex-blob erp > erp.sql
ownersmask run ~/.ownersmask/mask/settings.json pg.sql erp.sql --out clean/ --show left.json
```

A small invented table, with `customers.name` as a `firm` field and `customers.address` as an `address` field:

```
before   7  Bluewater Mills Co., Ltd.   88/123 Sugar Hill Road   call BLUEWATER MILLS about the lorry
         8  บริษัท ฟ้าครามสดใส จำกัด       9/12 ถนนฟ้าคราม           ฟ้าครามสดไส จ่ายวันศุกร์
         9  QZX Company                 4/56 Lantern Lane        QZX Co., Ltd. pays on Friday

after    7  Tpaunelim Dawvv Co., Ltd.   95/689 Gepub Sabt Road   call TPAUNELIM DAWVV about the lorry
         8  บริษัท จ้าอชาทอคใย จำกัด       0/23 รชพอ้าขหาถ           จ้าอชาทอคไส จ่ายวันศุกร์
         9  HLH Company                 2/04 Hefhahb Gisa        HLH Co., Ltd. pays on Friday
```

The name in the second note is misspelled and is found all the same. `left.json` holds the real names that are still in the copy, for your eyes only. Look
at it after the first runs.

`ownersmask check SETTINGS --before DUMP... --after DUMP...` only counts. Both commands end with 0 when the copy is clean, 1 when a value that must go is
still there, and 2 when something could not be read.

From Python, for texts that go with the copy:

```python
from ownersmask.learn import mask_from, settings

mask, _, _ = mask_from(["pg.sql"], settings("settings.json"))
mask.text("Dear Bluewatre Mills")      # 'Dear Tpaunelho Dawvv'
mask.left("Dear Bluewater Mills")      # ['a name']: something real is in it. [] = nothing found
```

## Settings

Fields are written `table.column`, for ERPNext `tabCustomer.customer_name`. A field of yours that is in no dump stops the run, so a renamed column does not pass unseen.

| Key | What goes there |
|---|---|
| `presets` | `["erpnext"]` knows where ERPNext keeps names, addresses, numbers, passwords and sessions |
| `fields` | where the real values stand, by kind: `firm` · `person` (family names) · `first` · `nick` (nicknames, changed only behind a title) · `sender` (whole names only) · `place` (address lines that may hold a name) · `address` · `mail` · `phone` · `number` (tax, bank, ID). They are then changed everywhere, not only in that field |
| `names` | names that stand in no table |
| `own` | what stays: your `names`, `domains`, `mails`, `phones`, `numbers`; `everyday` words that are also somebody's name; `common_words`, `services`. `exact_names_only` leaves misspellings and short names behind a title alone. `nobody_patterns` are senders that are a program or an office. `listed_numbers_only` leaves numbers alone that only look like an account or ID, for source code. `keep_account_digits` keeps the last digits of bank accounts, `id_patterns` adds the ids of your chat system |
| `empty_tables`, `empty_columns`, `empty_columns_like` | rows and columns that do not go into the copy at all |
| `remove_text` | columns whose text becomes `(removed)`: what customers wrote themselves |
| `empty_when`, `set_columns` | empty a column when it holds a pattern; set a column to a value, such as switching off webhooks |
| `secrets` | a folder of [OwnersSecret](https://github.com/natthasithp/OwnersSecret), if passwords and keys in running text are to go too. Needs `ownerssecret` installed |

## How it works

- **It learns from the dumps.** Names, addresses and numbers from the fields you name; mail addresses and LINE ids wherever they stand. Mobile numbers, Thai bank
  accounts and Thai ID and tax numbers with a right check digit are changed even when they stand in no list.
- **It finds a value however it is written**: over a line break, as `\u0e01` with any number of backslashes, percent-encoded, in capitals or small letters, with an unseen character in it,
  joined by `_` or run together, a Thai name in its short form or with a tone mark missing. (The unseen character and the tone mark: names only, not addresses.
  The name of a mail sender only with its words apart.)
- **It finds a misspelled name**, one letter wrong, missing, too many or changed over, and **a short name behind a title**: คุณต้น, Khun Anna. A list of Thai words
  and place names keeps ordinary words out of it.
- **A made-up value keeps its shape.** Same length, same kind of letters; a tax number keeps a right check digit; a short name still begins the long one. Made-up mobile
  numbers carry `000` in the middle, tax numbers begin with `09999` or `1000000`.
- **It stops rather than guess.** A row it cannot read, a line that does not come back whole, a dump that ends too early: no copy.
- **A second program counts.** `check` shares no list and no pattern with the masker. It reads the real values from the untouched dumps itself. Our own first counter
  shared the cleaner's matching, and said 0 where the cleaner was blind.

## Limits

- **It is no anonymisation in the legal sense.** Amounts, dates, products and habits stay. Someone who knows your business may recognise a customer by them. Give the copy only to those you trust with that.
- **Single everyday names stay.** A first name under 7 letters without a title, a name that is also an ordinary word, a district: changing them would change ordinary text too.
- **Names that stand in no field and no list** are not found: a driver mentioned in a note, a nickname nobody wrote down.
- **A misspelling is found when it is one slip away** from a listed name of 7 letters or more, and does not make ordinary words. Two slips, shorter names, a wrong first letter
  that sounds different, and in foreign names any wrong letter that sounds different, stay.
- **A firm with a name of two or three letters** is found only beside its kind of company (`QZX Co., Ltd.`, `บริษัท QZX`). The letters alone stay.
- **A firm called by one ordinary word** cannot be told from that word. It stays; a name of two or more ordinary words is found as a whole.
- **Names do not stop a copy, they are only counted**, because some are ordinary words. Addresses with a house number, contacts' phones and mails, tax and bank numbers, and ids do stop it.
- **Text only.** Pictures, PDFs, and files packed as base64 or `--hex-blob` pass as they are. Leave those columns or files out.
- **Two mobile numbers can become the same one** (4 digits are free). A unique index on such a column may refuse the copy.
- **Plain dumps only**: `COPY` for PostgreSQL, no custom format, no `--inserts`; one database for each MariaDB dump. Account and ID shapes are Thai; for another country, name the fields.
- **Passwords in running text** need OwnersSecret. Without it only the columns you empty are safe.

## Measured

On 28 December 2026 with version 0.1.0, on our own real data: a PostgreSQL dump of 63 MB and an ERPNext dump of 73 MB, masked together.

| Real values from the named fields | Still in the copy, as `check` counts |
|---|---|
| tax and bank numbers, contacts' phones and mails, addresses with a house number, LINE ids | 0 |
| names of customers, suppliers, contacts and mail senders | about 1 in 10 before our own everyday words and services are taken off; a stricter look by hand left 19 single words |

Both copies load, the PostgreSQL one with the same tables and number of rows. The ledger still balances to the same sum, and all JSON of the change history
is valid. It took about 3 to 7 minutes with three processes, depending on what else the computer did, and 130 MB of memory for the largest process.

On 30 December 2026, 0.2.0 against 0.2.1 on our own lists of 499 customers, suppliers and contacts. Each name was put into a sentence as it is written on
file, and the longer ones also with two letters changed over:

| | 0.2.0 | 0.2.1 |
|---|---|---|
| names still readable | 37 | 36 |
| names with two letters changed over, still readable | 39 | 39 |
| files of our own code changed by mistake, of 80 | 0 | 0 |

The 36 are first names of contacts, short or everyday ones, and no customer is among them. The one that is gone is the firm with a very short name that
0.2.1 was made for.

**The tool was improved with this very data**, so expect less from the first run on yours. That is what `--show` is for.

## Releases

A new version is published as a trial first, with a number that ends in `rc1`. pip gives you a trial only when you ask for it, by that exact number or
with `--pre`. We run the trial on our own server. If nothing breaks, the same code is published as the real version. If something does, we fix it and
publish the next trial. We started this on 29 December 2026, and 0.2.1 is the first version that went this way.

What changed in each version is in the [CHANGELOG](https://github.com/natthasithp/OwnersMask/blob/main/CHANGELOG.md).

## The Owners packages

Each one installs and works on its own.

- [OwnersAsk](https://github.com/natthasithp/OwnersAsk): hands a whole task to a cheaper model and returns one small packet
- [OwnersEdit](https://github.com/natthasithp/OwnersEdit): picks which past edits the next AI draft may see
- [OwnersFix](https://github.com/natthasithp/OwnersFix): checks a fix an AI made by itself before it goes in
- [OwnersMask](https://github.com/natthasithp/OwnersMask): turns a database dump into a copy with made-up people in it
- [OwnersNumbers](https://github.com/natthasithp/OwnersNumbers): checks that every figure in a text stands in its sources
- [OwnersRead](https://github.com/natthasithp/OwnersRead): turns books and documents into checked, searchable notes
- [OwnersSecret](https://github.com/natthasithp/OwnersSecret): hides secret values in what an AI coding agent reads back
- [OwnersTrace](https://github.com/natthasithp/OwnersTrace): counts the library functions your tests really call
- [OwnersUpdate](https://github.com/natthasithp/OwnersUpdate): updates a Docker Compose service, and rolls it back with its data when the check fails
- [OwnersWord](https://github.com/natthasithp/OwnersWord): lets an AI agent act only on an order the owner typed

MIT licensed.

## Development

```bash
pip install -e ".[test]"
pytest
```

A value you found left is best reported as one more line in `REAL` or `AROUND` in the tests, **made up**.

`thai_words.txt.gz` holds the Thai word list of [PyThaiNLP](https://github.com/PyThaiNLP/pythainlp) (`words_th.txt`, CC0) and the official names of Thailand's
provinces, districts and subdistricts.
