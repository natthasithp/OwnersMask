# Changelog

## 0.2.1

- Finds a firm whose name is too short to be looked for alone (`QZX Company`, `Q&Z Co., Ltd.`, `บริษัท ฬอ จำกัด`): only with its kind of company behind it or in front. Alone, or in small letters, it stays.

## 0.2.0

- Finds a listed name with one slip in it: a letter wrong, missing, too many, or two changed over. The name must have 7 letters or more. A list of Thai words and place names decides what is an ordinary word.
- Finds a first name of any length when a title stands in front (คุณ, พี่, นาย, Khun, Mr. …), and nicknames from the new field kind `nick`.
- `exact_names_only` turns both off.
- `left()` no longer takes a time stamp for a mobile number when a per cent sign stands in the same text.

## 0.1.1

- `listed_numbers_only`: changes only the tax, bank and ID numbers of your lists. For source code, where a sample number in a test must stay.
- `nobody_patterns`: more senders that are a program or a mailbox's job, not a person.
- Starts several times faster with a long list of names: a pattern is built only when its first word is in the text.

## 0.1.0

First version: the cleaner that prepares one owner's own nightly test copies, made general. Reads the real values out of the dumps themselves, masks them
everywhere they stand, and counts what is left with a second program that shares no matching with the first.
