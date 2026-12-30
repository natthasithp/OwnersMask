# OwnersMask

**Turns a database dump into a copy with made-up people in it, and then counts what is left. If the count finds a number, an address or an id that is still real,
the copy does not get its name.**

Built for a one-person company run with AI agents. It is shaped by how one owner really uses it every day; if you work the same
way, it should fit you too.

Tests are worth most on real data, and real data must not leave the house. OwnersMask takes dumps of PostgreSQL and MariaDB or MySQL, also several that belong together,
and gives back dumps that load the same way. The same customer has the same made-up name in all of them, in every table, note and piece of JSON:

```
before   7  บริษัท ฟ้าครามสดใส จำกัด   08x-xxx-xxxx   {"note": "call Sugar Hill, 88/123 ถนนฟ้าคราม"}
after    7  บริษัท ค้าถวายขหใด จำกัด   080-000-5656   {"note": "call Heleb Sorc, 67/208 กพกจ้าหถาส"}
```

PostgreSQL · MariaDB / MySQL · knows Thai and ERPNext · Linux · Python 3.10+, no other dependencies · MIT licensed · alpha

## Set it up

```bash
python3 -m venv ~/.ownersmask/venv
~/.ownersmask/venv/bin/pip install ownersmask
~/.ownersmask/venv/bin/ownersmask setup ~/.ownersmask/mask
```

`setup` writes a key and a first `settings.json`, and never touches them again. The key decides the made-up values: the same key gives the same copy every night.
**Whoever has the key can test a guess against the copy, so it stays where the real data is.**

Then make the dumps and mask them. Give all dumps that belong together in one go:

```bash
pg_dump mydb > pg.sql
mariadb-dump --single-transaction --hex-blob erp > erp.sql
ownersmask run ~/.ownersmask/mask/settings.json pg.sql erp.sql --out clean/ --show left.json
```

`left.json` holds the real names that are still in the copy, for your eyes only. Look at it after the first runs.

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

From Python, for texts that go with the copy: `mask, _, _ = mask_from(["pg.sql"], settings("settings.json"))`, then `mask.text(t)`, and `mask.left(t)` as a gate.

## What it does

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

## What it does not do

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

On 28 December 2026, on the owner's real data: a PostgreSQL dump of 63 MB and an ERPNext dump of 73 MB, masked together with the settings of the house.

| Real values from the named fields | Still in the copy, as `check` counts |
|---|---|
| tax and bank numbers, contacts' phones and mails, addresses with a house number, LINE ids | 0 |
| names of customers, suppliers, contacts and mail senders | about 1 in 10 before the owner's own everyday words and services are taken off; a stricter look by hand left 19 single words |

Both copies load, the PostgreSQL one with the same tables and number of rows; the ledger still balances to the same sum, and all JSON of the change history is valid. Masking and
counting took about 3 to 7 minutes with three processes, depending on what else the computer did, and 130 MB of memory for the largest process. A third count, written apart from this package,
found nothing on any of these kinds that the owner's earlier cleaner had caught and this one missed.

**The tool was improved with this very data**, so expect less from the first run on yours. That is what `--show` is for.

## Family

[OwnersSecret](https://github.com/natthasithp/OwnersSecret) (hides secret values from an AI agent) · [OwnersWord](https://github.com/natthasithp/OwnersWord) ·
[OwnersFix](https://github.com/natthasithp/OwnersFix) · [OwnersAsk](https://github.com/natthasithp/OwnersAsk) · [OwnersNumbers](https://github.com/natthasithp/OwnersNumbers) ·
[OwnersEdit](https://github.com/natthasithp/OwnersEdit)

## Word list

`thai_words.txt.gz` holds the Thai word list of [PyThaiNLP](https://github.com/PyThaiNLP/pythainlp) (`words_th.txt`, CC0) and the official names of Thailand's provinces, districts and
subdistricts.

## Development

```
pip install -e ".[test]"
pytest
```

A value you found left is best reported as one more line in `REAL` or `AROUND` in the tests, **made up**.
