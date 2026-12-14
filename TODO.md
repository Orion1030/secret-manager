Should have an option to set the path to store the db.
so it will read from that path's db and store there

---

✅ DONE — Implemented via `Config.set_custom_db_path()` / `Config.get_custom_db_path()`
(persisted in `%APPDATA%/SecretManager/settings.json`) and a "Change Database
Location..." button on the login screen (`LoginDialog.on_change_db_location`).
When changed, the app closes the old DB connection, opens/initializes the
schema at the new path, and re-shows login or first-time setup accordingly.
