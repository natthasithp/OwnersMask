# OwnersMask

OwnersMask replaces personal data in database dumps with consistent synthetic values and verifies the result with an independent counter.

Tests benefit from realistic data, but personal data must not leave the production environment. OwnersMask reads the real names, addresses and numbers from the dumps and replaces them everywhere, including free text
and JSON. The same customer receives the same synthetic name in every table. A separate program then counts the remaining values. If a number, an address or an identifier is still real, the copy is not
released under its final name.

## Features

- Input: plain dumps of PostgreSQL and of MariaDB or MySQL, also several related dumps in one run
- Output: dumps that load in the same way as the originals
- Consistent, key-dependent replacement across tables and databases, with preserved format
- Detection of misspelled, abbreviated and encoded names
- Support for Thai text and a preset for ERPNext
- Independent verification (`ownersmask check`)
- Python API for text that accompanies the data

## Install

```bash
python3 -m venv ~/.ownersmask/venv
~/.ownersmask/venv/bin/pip install ownersmask
~/.ownersmask/venv/bin/ownersmask setup ~/.ownersmask/mask
```

Linux, Python 3.10 or newer, no other dependencies.

`setup` writes a key and a first `settings.json`, and never touches them again. The key decides the made-up values: the same key gives the same copy every
time. **Whoever has the key can test a guess against the copy, so it stays where the real data is.**

## Quick start

Dumps that belong together are masked in one run:

```bash
pg_dump mydb > pg.sql
mariadb-dump --single-transaction --hex-blob erp > erp.sql
ownersmask run ~/.ownersmask/mask/settings.json pg.sql erp.sql --out clean/ --show left.json
```

Synthetic example table, with `customers.name` as a `firm` field and `customers.address` as an `address` field:

```
before   7  Bluewater Mills Co., Ltd.   88/123 Sugar Hill Road   call BLUEWATER MILLS about the lorry
         8  บริษัท ฟ้าครามสดใส จำกัด       9/12 ถนนฟ้าคราม           ฟ้าครามสดไส จ่ายวันศุกร์
         9  QZX Company                 4/56 Lantern Lane        QZX Co., Ltd. pays on Friday

after    7  Tpaunelim Dawvv Co., Ltd.   95/689 Gepub Sabt Road   call TPAUNELIM DAWVV about the lorry
         8  บริษัท จ้าอชาทอคใย จำกัด       0/23 รชพอ้าขหาถ           จ้าอชาทอคไส จ่ายวันศุกร์
         9  HLH Company                 2/04 Hefhahb Gisa        HLH Co., Ltd. pays on Friday
```

The misspelled name in the second note is detected as well. `left.json` lists the real names that remain in the copy. It contains real data and must not be shared; it should be
reviewed after the first runs.

`ownersmask check SETTINGS --before DUMP... --after DUMP...` only counts. Both commands end with 0 when the copy is clean, 1 when a value that must go is
still there, and 2 when something could not be read.

From Python, for texts that go with the copy:

```python
from ownersmask.learn import mask_from, settings

mask, _, _ = mask_from(["pg.sql"], settings("settings.json"))
mask.text("Dear Bluewatre Mills")      # 'Dear Tpaunelho Dawvv'
mask.left("Dear Bluewater Mills")      # ['a name']: something real is in it. [] = nothing found
```

## Configuration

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

- **Values are collected from the dumps.** Names, addresses and numbers from the fields you name; mail addresses and LINE ids wherever they stand. Mobile numbers, Thai bank
  accounts and Thai ID and tax numbers with a right check digit are changed even when they stand in no list.
- **Matching is independent of notation**: over a line break, as `\u0e01` with any number of backslashes, percent-encoded, in capitals or small letters, with an unseen character in it,
  joined by `_` or run together, a Thai name in its short form or with a tone mark missing. (The unseen character and the tone mark: names only, not addresses.
  The name of a mail sender only with its words apart.)
- **Misspelled names are detected**, with one letter wrong, missing, too many or changed over, and **short names after a title**: คุณต้น, Khun Anna. A list of Thai words
  and place names keeps ordinary words out of it.
- **A synthetic value keeps the format of the original.** Same length, same kind of letters; a tax number keeps a right check digit; a short name still begins the long one. Made-up mobile
  numbers carry `000` in the middle, tax numbers begin with `09999` or `1000000`.
- **Processing is fail-closed.** An unreadable row, a line that cannot be reproduced completely or a truncated dump results in no copy.
- **Verification is independent.** `check` shares no list and no pattern with the masker and reads the real values from the original dumps. A counter that shares the
  matching of the masker reports 0 for every value that the masker misses.

## Limitations

- **The result is not anonymized in the legal sense.** Amounts, dates, products and patterns of behavior are retained. A person familiar with the business may identify a customer from them. The copy must be shared only with trusted recipients.
- **Single everyday names stay.** A first name under 7 letters without a title, a name that is also an ordinary word, a district: changing them would change ordinary text too.
- **Names that stand in no field and no list** are not found: for example a driver mentioned in a note or an unlisted nickname.
- **A misspelling is found when it is one slip away** from a listed name of 7 letters or more, and does not make ordinary words. Two slips, shorter names, a wrong first letter
  that sounds different, and in foreign names any wrong letter that sounds different, stay.
- **A firm with a name of two or three letters** is found only beside its kind of company (`QZX Co., Ltd.`, `บริษัท QZX`). The letters alone, or the name in small letters (`qzx company`), stay.
- **A firm called by one ordinary word** cannot be told from that word. It stays; a name of two or more ordinary words is found as a whole.
- **Names do not stop a copy, they are only counted**, because some are ordinary words. Addresses with a house number, contacts' phones and mails, tax and bank numbers, and ids do stop it.
- **Text only.** Pictures, PDFs, and files packed as base64 or `--hex-blob` pass as they are. Leave those columns or files out.
- **Two mobile numbers can become the same one** (4 digits are free). A unique index on such a column may refuse the copy.
- **Plain dumps only**: `COPY` for PostgreSQL, no custom format, no `--inserts`; one database for each MariaDB dump. Account and ID shapes are Thai; for another country, name the fields.
- **Passwords in running text** need OwnersSecret. Without it only the columns you empty are safe.

## Measurements

Measured on 28 December 2026 with version 0.1.0 on production data of the maintainer: a PostgreSQL dump of 63 MB and an ERPNext dump of 73 MB, masked in one run.

| Real values from the named fields | Still in the copy, as `check` counts |
|---|---|
| tax and bank numbers, contacts' phones and mails, addresses with a house number, LINE ids | 0 |
| names of customers, suppliers, contacts and mail senders | about 1 in 10 before everyday words and names of services are excluded; a stricter manual review left 19 single words |

Both copies load, the PostgreSQL one with the same tables and number of rows. The ledger still balances to the same sum, and all JSON of the change history
is valid. The run took about 3 to 7 minutes with three processes, depending on the load of the machine, and 130 MB of memory for the largest process.

Comparison of 0.2.0 and 0.2.1 on 30 December 2026, on a list of 499 customers, suppliers and contacts of the maintainer. Each name was inserted into a sentence in its recorded
spelling, and longer names additionally with two letters transposed:

| | 0.2.0 | 0.2.1 |
|---|---|---|
| names still readable | 37 | 36 |
| names with two letters transposed, still readable | 39 | 39 |
| source code files changed incorrectly, of 80 | 0 | 0 |

The 36 remaining names are short or common first names of contacts; none is a customer. The difference between the versions is one firm with a very short name, the case
addressed by 0.2.1.

**The tool was developed with the same data**, so a lower detection rate is to be expected in the first run on other data. `--show` lists the remaining names for this purpose.

## Production use

The package is used on the maintainer's production system at every point where text leaves the server:

- The nightly tests run on GitHub-hosted machines. Names of customers and contacts in code and test data are replaced before the copy is uploaded.
- Commits and pushes that contain a real name, address or number are rejected.
- The gateway to the AI models obtains its list of names from this package, which keeps these names from models that are not permitted to receive them.

These functions call the Python classes with lists from ERPNext. The `ownersmask` command is not part of the nightly operation; it has been tested on copies of the two production databases
([Measurements](#measurements)).

## Releases

Every version is first published as a release candidate, numbered `rc1` and upwards. pip installs a candidate only if the exact version or `--pre` is
specified. The candidate is deployed on the maintainer's production system. If no fault occurs, the same code is published as the final version; otherwise a
corrected candidate follows. This procedure has been in effect since 29 December 2026; 0.2.1 is the first version released under it.

Changes per version are listed in the [CHANGELOG](https://github.com/natthasithp/OwnersMask/blob/main/CHANGELOG.md).

## The Owners packages

Each one installs and works on its own.

- [OwnersAsk](https://github.com/natthasithp/OwnersAsk): delegates a task to a lower-cost model and returns one size-capped, draft-only packet
- [OwnersEdit](https://github.com/natthasithp/OwnersEdit): selects which past edits the next AI draft may use, separated by recipient
- [OwnersFix](https://github.com/natthasithp/OwnersFix): checks a fix generated by an AI agent for weakened tests and protected paths before it is merged
- [OwnersMask](https://github.com/natthasithp/OwnersMask): replaces personal data in PostgreSQL and MariaDB dumps with consistent synthetic values
- [OwnersNumbers](https://github.com/natthasithp/OwnersNumbers): verifies that every figure in a text occurs in its sources
- [OwnersRead](https://github.com/natthasithp/OwnersRead): converts books and documents into source-checked, searchable notes
- [OwnersSecret](https://github.com/natthasithp/OwnersSecret): masks secret values in the tool output of an AI coding agent
- [OwnersTrace](https://github.com/natthasithp/OwnersTrace): counts the library functions that a test run executes
- [OwnersUpdate](https://github.com/natthasithp/OwnersUpdate): updates a Docker Compose service and restores version and data when a check fails
- [OwnersWord](https://github.com/natthasithp/OwnersWord): permits agent actions only on an order typed by the owner

MIT licensed.

## Development

```bash
pip install -e ".[test]"
pytest
```

Undetected values are best reported as an additional line in `REAL` or `AROUND` in the tests, **with synthetic data**.

`thai_words.txt.gz` holds the Thai word list of [PyThaiNLP](https://github.com/PyThaiNLP/pythainlp) (`words_th.txt`, CC0) and the official names of Thailand's
provinces, districts and subdistricts.
