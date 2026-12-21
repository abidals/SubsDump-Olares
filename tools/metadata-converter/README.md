# metadata-converter

Tooling for the **data reconciliation** step SubsDump needs before it can
serve searches: the app imports a `Subscene_Metadata.sql` dump (an `all_subs`
table) and resolves each row's `fileLink` against a subtitle ZIP tree.

Some community Subscene archives ship a per-language **JSON** metadata file
instead of the SQL dump, and their ZIP trees may not line up with it. These
scripts verify and, if needed, bridge that gap — fully local, read-only on
your data.

## `overlap_analysis.py`

Joins a per-language JSON metadata file against the extracted ZIP tree and
reports coverage before any conversion is attempted.

```sh
python3 overlap_analysis.py   # edit TREE / JSONF paths at the top
```

It reports:

- ZIP files in the tree and unique subscene IDs parsed from their names
  (`<dir>_<lang>-<subscene_id>.zip`)
- JSON entries and unique `subscene_id` values
- the intersection, and coverage in **both** directions
- ID ranges on each side (a mismatched range means different releases)

**Verified real-world result (Arabic archive, 2024-05 release):** 287,949 ZIPs,
100.0% of tree ZIPs covered by the JSON metadata (305,888 entries; the JSON is
a superset). ID ranges identical → same release. Conclusion: a converter is
viable when no SQL dump ships with the archive.

## `build_metadata_sql.py` (planned)

If the archive ships JSON but no SQL: scan the tree for `subscene_id →
fileLink`, stream the JSON, and emit `Subscene_Metadata.sql`
(`CREATE TABLE all_subs` + batched inserts) with the column set the importer
expects: `id, title, imdb, date, author_name, lang, comment, releases,
subscene_link, fileLink`. Field mapping:

| JSON | all_subs |
|---|---|
| `subscene_id` | `id` |
| `title` | `title` |
| `imdb` (URL `tt…`) | `imdb` (int) |
| `date` (`M/D/YYYY h:MM AM`) | `date` (datetime) |
| `author` | `author_name` |
| `language` (lowercased) | `lang` |
| `comment` | `comment` |
| `releases` (list) | `releases` (JSON text) |
| `original` | `subscene_link` |
| tree-relative ZIP path | `fileLink` |

Rows whose ZIP is missing from the tree are omitted (they would show
"Unavailable" anyway). The script is added once a concrete archive has been
inspected end-to-end; the analysis above is the validated first half.

## Preferred path

If your archive ships the original `Subscene_Metadata.sql`, use it directly —
the converter is a fallback for JSON-only archives.