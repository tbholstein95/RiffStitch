# Handy SQL queries

Open your `riffstitch.db` in [DB Browser for SQLite](https://sqlitebrowser.org/), go to the
**Execute SQL** tab, and paste any of these. (The database location is listed in the
[README](../README.md#where-your-data-lives).)

Tags are stored lowercase, so search for `'chill'`, not `'Chill'`.

## Every track with its tags

```sql
SELECT tr.file_name,
       GROUP_CONCAT(tg.name, ', ') AS tags,
       tr.file_path
FROM tracks tr
LEFT JOIN track_tags tt ON tt.track_id = tr.id
LEFT JOIN tags tg       ON tg.id = tt.tag_id
GROUP BY tr.id
ORDER BY tr.file_name;
```

## Tracks with one tag

```sql
SELECT tr.file_name, tr.file_path
FROM tracks tr
JOIN track_tags tt ON tt.track_id = tr.id
JOIN tags tg       ON tg.id = tt.tag_id
WHERE tg.name = 'chill'
ORDER BY tr.file_name;
```

## Tracks with ALL of several tags (AND)

Change the list and the number at the end (how many tags are in the list).

```sql
SELECT tr.file_name, tr.file_path
FROM tracks tr
JOIN track_tags tt ON tt.track_id = tr.id
JOIN tags tg       ON tg.id = tt.tag_id
WHERE tg.name IN ('synthwave', 'chill')
GROUP BY tr.id
HAVING COUNT(DISTINCT tg.id) = 2;
```

## Tracks with ANY of several tags (OR)

```sql
SELECT DISTINCT tr.file_name, tr.file_path
FROM tracks tr
JOIN track_tags tt ON tt.track_id = tr.id
JOIN tags tg       ON tg.id = tt.tag_id
WHERE tg.name IN ('guitar', 'piano');
```

## Tracks with one tag but not another

```sql
SELECT tr.file_name
FROM tracks tr
WHERE tr.id IN (SELECT tt.track_id FROM track_tags tt JOIN tags tg ON tg.id = tt.tag_id
                WHERE tg.name = 'chill')
  AND tr.id NOT IN (SELECT tt.track_id FROM track_tags tt JOIN tags tg ON tg.id = tt.tag_id
                    WHERE tg.name = 'demo');
```

## Tag usage counts

```sql
SELECT tg.name, COUNT(tt.track_id) AS tracks
FROM tags tg
LEFT JOIN track_tags tt ON tt.tag_id = tg.id
GROUP BY tg.id
ORDER BY tracks DESC, tg.name;
```

## Tracks with no tags

```sql
SELECT tr.file_name, tr.file_path
FROM tracks tr
WHERE NOT EXISTS (SELECT 1 FROM track_tags tt WHERE tt.track_id = tr.id);
```

## Tags that often appear together

```sql
SELECT a.name AS tag, b.name AS with_tag, COUNT(*) AS tracks
FROM track_tags x
JOIN track_tags y ON y.track_id = x.track_id AND y.tag_id > x.tag_id
JOIN tags a ON a.id = x.tag_id
JOIN tags b ON b.id = y.tag_id
GROUP BY a.id, b.id
ORDER BY tracks DESC
LIMIT 20;
```

## Recently added tracks

```sql
SELECT file_name, added_at
FROM tracks
ORDER BY added_at DESC
LIMIT 20;
```

> **Editing data by hand?** Use the app (or `riffstitch-cli`) for renames and deletes where
> you can: it normalizes tag names and merges duplicates for you. If you edit in DB Browser,
> run `PRAGMA foreign_keys = ON;` first so deletes cascade to `track_tags`.
