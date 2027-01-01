# How-To Guides for ScratchBird Studio

*Documentation last reviewed: 31 December 2026, against the source code and the list of findings. Not tried in a running program that day.*

These guides show some tasks in ScratchBird Studio (Studio for short), one step at a time. They are written for people who know a little SQL.

Studio is not released yet. The labels in the guides were compared with the source on the date above, but the steps were not followed in the program that day. Many pictures are still missing, and their places are marked *Screenshot to be added*. The pictures that are there show the earlier name, ScratchRobin.

**PostgreSQL opens an older tree and older forms first.** For the PostgreSQL guides, right-click the server and choose **Browse with the provider tree**.

---

## Building queries

- [CTE, recursive CTE and window queries in the visual builder](visual-builder-cte-and-window-queries.md): build a query in stages, walk through a hierarchy, add window functions, and filter on their results.

---

## Custom types, domains and constraints

- [Overview of the six databases](custom-datatypes-and-domains-overview.md): what each database has, and which form to use.
- [PostgreSQL domains and custom types](postgresql-domains-and-custom-types.md): domains with several rules, and `ENUM`, `COMPOSITE` and `RANGE` types.
- [Firebird domains and their constraints](firebird-domains-and-constraints.md): text, array and `BLOB` domains, and changing a rule.
- [DuckDB custom types and constraints](duckdb-custom-types-and-constraints.md): `ENUM`, `STRUCT`, `UNION`, `ARRAY`, `MAP` and `ALIAS` types.

---

## Sequences and automatic keys

- [Overview of the six databases](sequences-generators-and-identities-overview.md): what each database has, with examples for MySQL and SQLite.
- [PostgreSQL sequences and identity columns](postgresql-sequences-and-identities.md)
- [Firebird generators, sequences and identity columns](firebird-generators-sequences-and-identities.md)
- [MariaDB sequences and `AUTO_INCREMENT`](mariadb-sequences-and-auto-increment.md)
- [DuckDB sequences and default identifiers](duckdb-sequences-and-constraints.md)
