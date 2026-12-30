# Stellenkompass IT einrichten

1. Auf github.com ein neues Repository anlegen, z. B. `stellenkompass_it`, Sichtbarkeit **Public**, ohne README.
2. Unter **Settings > Pages** bei **Source** die Option **GitHub Actions** wählen.
3. Im Repository **Add file > Upload files** wählen und `index.html`, `stellen.js`, `update.py` und `README.md` hochladen. **Commit changes**.
4. **Add file > Create new file**, als Namen genau `.github/workflows/update.yml` eintippen, den Inhalt der Datei `update.yml` hineinkopieren, **Commit changes**.
5. Unter **Actions** warten, bis der Lauf grün ist. Die Adresse lautet dann `https://DEINNAME.github.io/stellenkompass_it/`.
6. Test der Aktualisierung: **Actions > Stellen aktualisieren > Run workflow**. Danach zeigt die Seite das heutige Datum.

Danach sucht GitHub jeden Dienstagmorgen selbst nach neuen Stellen. Für täglich in `update.yml` die Zeile `47 4 * * 2` in `47 4 * * *` ändern.

Status und Notizen bleiben im Browser der Person, die die Seite nutzt. Sie landen nicht auf GitHub.
Schlägt die Suche fehl, bleibt der letzte Stand online und der Lauf wird rot.
