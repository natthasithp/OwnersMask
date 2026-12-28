# Security

Please report a security problem privately through "Report a vulnerability" on the Security tab of the GitHub
repository, not in a public issue. **Never send real data, use made-up data.** These count as one: a real value that stays although it stands in a
field you named, a way to work back from a made-up value without the key, a copy that gets its final name although the check found something, and
anything in a dump that makes the program run code.

A new way to write a name or a number that is not recognised is welcome as a normal issue, with a small made-up example. The README lists what is
known to stay.

`ownersmask` opens no network connection and no database. It reads the dumps, `settings.json` and the key file, and writes only below `--out` and to
the file you name with `--show`.
