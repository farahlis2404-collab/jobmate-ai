# Profile export collision: keyed-export proposal

Status: **Approved (Option A, `users.id`) and implemented in the working tree.** Not committed. No migration was run: old exports under `outputs/profiles/` are left untouched. Validation and changes are in `docs/phase2_5_f0_report.md`.

Written for: the project owner, for review before F1.

## 1. The problem

`slugify_profile_name` (`src/tools/profile_manager.py`) lowercases the input and replaces every run of non-alphanumeric characters with `-`. These three accounts therefore share one folder name, `a-b-x-com`:

- `a.b@x.com`
- `a-b@x.com`
- `a_b@x.com`

The slug is used as the **account boundary** for the analysis export, which is live:

| Path | Used by | Risk |
|---|---|---|
| `outputs/profiles/<slug>/<profile>.json` (`export_profile_for_analysis`, `src/services/profile_export.py:21`) | Find Jobs (`job_finder.py:222`) and Agent (`page_views.py:533`) read this file as the analysis profile. Both re-export from the database just before use. | **Yes.** Account A can read Account B's exported profile if B exports between A's export and A's read, and each export overwrites the other. |
| `outputs/profiles/<slug>/` (`page_views.py:251`, resume-profile parser output) | Resume profile parser | **Yes**, same shared folder, same clobbering. |
| `data/profiles/<slug>/` (`save_user_profile`, `user_profile_dir`) | Only `src/db/json_import.py` (one-time legacy import) | **Import only.** Two colliding accounts would be imported from one folder. |
| Profile **data** in the database (`src/services/profiles.py`) | UI profile page and saved profiles | **Not affected.** Rows are keyed by the owner's ID. |

The database is the source of truth. The `outputs/` exports are rewritten on demand before each use and are never read back as data.

## 2. Requirements from the review

- The export directory boundary is an **immutable, account-specific identifier**.
- The profile slug is **metadata only**, never a path boundary.

## 3. Identifier options

| Option | Identifier | Immutable? | Schema change | Notes |
|---|---|---|---|---|
| **A (recommended)** | `users.id` (integer primary key) | Yes. A primary key does not change. | None | Available now. Caveats: IDs are reassigned if the database is rebuilt (exports are regenerated, so this is harmless). SQLite can reuse the ID of a deleted highest-numbered row, so do not delete accounts without also clearing their exports. |
| B | `owner_key(email)` (already used by F0 for applications, uploads and the cache) | Only while the email never changes. The code has **no change-email feature**, but nothing in the schema prevents one being added. | None | Consistent with F0. Would need re-keying if email change is ever added. |
| C | Random UUID column on `users` | Yes | Schema v3 migration | Most robust. Needs a database migration, which F0 avoided. |

**Recommendation: Option A** for the export folder. It is the only option that meets the "immutable" requirement without a schema change. The F0 folders (applications, uploads, cache) keep `owner_key`. That leaves two per-account identifiers in the code. Unifying them later would be a separate decision (Option C would unify them cleanly).

## 4. Proposed layout

- **Export folder:** `outputs/users/<users.id>/profiles/`
- **File name:** `<canonical_profile_name>.json`, unchanged. This is the profile name inside the account's own folder, so collisions between profile names within one account remain intentional (`Resume Profile` and `resume_profile` are the same profile).
- **Metadata:** each exported JSON gets a `_export` header with the account ID, the profile name and the export time. The slug is recorded there, but nothing reads a path from it.
- **Slug function:** `slugify_profile_name` is kept for profile names only. It stops being used for account folders.

Code touched (for when you approve):
- `export_profile_for_analysis` takes the account ID (resolved from the signed-in email by `UserRepository.ensure`).
- Three call sites: `page_views.py:533`, `page_views.py:251`, `job_finder.py:222`.
- `EXPORT_ROOT` default changes from `outputs/profiles` to `outputs/users`.

Analysis workflows read files by path, so they need no change.

## 5. Migration

- **Exports: no migration.** They are regenerated from the database before each use. Old folders under `outputs/profiles/` are left untouched and simply stop being used. Nothing is lost, because the database is the source of truth.
- **Legacy `data/profiles/` import: not changed by this proposal.** The importer still maps folders by email slug. Before any future import, a separate check should list accounts whose emails share a slug and stop the import if any are found. This check reads only and writes nothing.
- **No database change** under Option A.

## 6. Rollback

- The change is a code change to three call sites and one function signature. Rollback is reverting that change.
- After rollback, the old `outputs/profiles/` folders are still present and untouched, so the previous behaviour returns exactly.
- Exports written to `outputs/users/<id>/profiles/` can be deleted without affecting any data, because they are regenerated.
- The database is not changed by either the change or its rollback.

## 7. Backward compatibility

- **Analysis results:** unchanged. The analysis reads the profile file it is given, whatever its path.
- **UI:** the same pages and labels. Only the file path behind the export changes.
- **Existing outputs:** old exports are not read. The first Find Jobs or Agent run after the change re-exports to the new path.
- **Single-user CLI:** the CLI's default profile path (`data/profiles/resume_profile.json`) is not an account export and is not changed.
- **Accounts with colliding emails:** each account gets its own folder once the change is in place. Until then, the risk in section 1 remains.

## 8. Known limitations even after the change

- Two sessions of the **same** account can still race on one export file. Both write the same content from the database, so the risk is a stale read during a profile edit, not a cross-account leak.
- Option A depends on `users.id` staying stable within a database. A rebuilt database gets new IDs. Exports are regenerated, so this is safe.

## 9. Test plan (after approval)

Red first:
1. Accounts `a.b@x.com` and `a-b@x.com` both export a profile named `main`. The two export files must be in different folders, and each must contain only its own account's contact name.
2. Account A's file is unchanged after account B exports.
3. Export paths contain no email text and no slug of the email.
4. Legacy `outputs/profiles/` is not written to and not deleted.

Then: full offline suite; two-account browser check on a scratch directory, with colliding emails added as a case.

## 10. Decisions needed

1. Approve Option A (`users.id`), or choose B (`owner_key`, consistent with F0) or C (UUID with a schema migration).
2. Approve the three call-site changes and the `EXPORT_ROOT` change.
3. Decide whether to add the legacy import collision check now or later.

Nothing in this document has been implemented, migrated or committed.
