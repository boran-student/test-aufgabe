# Primax Invoice Extractor

## Projektbeschreibung

Dieses Repository enthält ein **Python-Kommandozeilenwerkzeug**, das aus Rechnungs-PDFs lesbaren Text mit **PyMuPDF** extrahiert, ihn an ein **Sprachmodell (LLM)** übergibt und strukturierte **JSON-Daten** zu den Lieferantenfeldern `supplier`, `invoice_number`, `invoice_date`, `iban` und `vat_id` ausgibt.

Es handelt sich um einen **Prototyp** für eine **Aufgabenstellung zur KI-gestützten Rechnungsextraktion**: bewusst schlank gehalten, ohne Datenbank und ohne Web-Oberfläche.

## Verwendete Modelle

- Ist **`OPENAI_API_KEY`** gesetzt, wird standardmäßig **OpenAI** (`gpt-4o-mini`, anpassbar über `OPENAI_MODEL`) genutzt.
- Ist nur **`ANTHROPIC_API_KEY`** gesetzt, wird **Anthropic** (`claude-3-5-sonnet-latest`, anpassbar über `ANTHROPIC_MODEL`) verwendet.
- Sind **beide** Schlüssel gesetzt, hat **OpenAI Vorrang**.

## Einrichtung (Setup)

1. **Python 3.11+** wird empfohlen.

2. Virtuelle Umgebung anlegen (empfohlen):

   ```bash
   cd primax-invoice-extractor
   python3.11 -m venv .venv
   source .venv/bin/activate   # Windows: .venv\Scripts\activate
   ```

3. Abhängigkeiten installieren:

   ```bash
   pip install -r requirements.txt
   ```

4. **`cp .env.example .env`** ausführen, mindestens einen API-Schlüssel eintragen und die Datei **speichern** (eine leere oder nicht gespeicherte `.env` wird nicht geladen).

   Beispielinhalt für `.env`:

   ```env
   OPENAI_API_KEY=sk-...
   ANTHROPIC_API_KEY=
   OPENAI_MODEL=gpt-4o-mini
   ANTHROPIC_MODEL=claude-3-5-sonnet-latest
   ```

## Test-PDFs (`samples/`)

Im Repository befinden sich **keine** Rechnungs-PDFs — nur der leere Ordner **`samples/`** (über `.gitkeep` versioniert). **Legen Sie Ihre eigenen PDF-Dateien lokal** in diesen Ordner und übergeben Sie beim Aufruf den **Pfad zur Datei**. Dateinamen mit Leerzeichen in Anführungszeichen setzen.

Beispiel, nachdem `meine-rechnung.pdf` in `samples/` liegt:

```bash
python main.py "samples/meine-rechnung.pdf"
```

So bleiben mögliche vertrauliche Belege aus dem Git-Verlauf fern; jede Person fügt ihre Testdateien selbst hinzu.

## Ausführung

Im Projektverzeichnis `primax-invoice-extractor`:

```bash
python main.py "samples/beispiel-rechnung.pdf"
```

JSON zusätzlich in eine Datei schreiben:

```bash
python main.py "samples/beispiel-rechnung.pdf" --save output/ergebnis.json
```

## Ausgabeformat

Die Ausgabe ist ein **JSON-Objekt** mit genau den fünf Feldern oben. Nach der Extraktion werden die Werte **in Python normalisiert** (einheitliches Format): z. B. Datum als **ISO `YYYY-MM-DD`**, **IBAN** ohne Leerzeichen und in Großbuchstaben, **USt-IdNr.** ohne Leerzeichen und in Großbuchstaben, Lieferantenname getrimmt und mit zusammengefassten Leerzeichen.

**Beispiel** (fiktive Werte, **IBAN und USt-IdNr. anonymisiert**):

```json
{
  "supplier": "Beispiel GmbH",
  "invoice_number": "2026-12345",
  "invoice_date": "2026-03-27",
  "iban": "DE00XXXXXXXXXXXXXXXXXXXX00",
  "vat_id": "DE123XXXXXX"
}
```

Fehlende oder unsichere Felder erscheinen als `null`.

## Vorgehen (Ansatz)

1. Text aus dem PDF lesen und leicht bereinigen.  
2. Den Text zusammen mit dem System-Prompt an das konfigurierte LLM senden.  
3. Die Antwort als JSON parsen (bei Bedarf mit einfacher Reparatur).  
4. **Normalisierung und Validierung** in Code (nicht allein im Modell), anschließend Ausgabe über die CLI.

## Fehlerbehebung („No LLM API key found“)

- Prüfen, ob der Schlüssel **wirklich auf der Festplatte** steht: `wc -c .env` — bleibt die Datei sehr klein, wurde der lange Schlüssel oft **nicht gespeichert**; `.env` speichern oder Alternativen nutzen.
- **Alternative Datei:** `primax-invoice-extractor/.openai_api_key` (gitignored) mit **nur einer Zeile** mit dem Secret, ohne Präfix `OPENAI_API_KEY=`, z. B.:  
  `printf '%s\n' 'sk-ihr-schluessel' > .openai_api_key`
- **Nur in der Shell:** `export OPENAI_API_KEY='sk-...'` und danach `python main.py "samples/..."`  
- Die Anwendung lädt `.env` mit `override=True` und liest bei leerem Schlüssel optional die Datei `.openai_api_key`.

## Einschränkungen

- Die **Qualität** hängt vom LLM und von der PDF-Textqualität ab; rein gescannte Bilder ohne OCR liefern oft wenig oder keinen brauchbaren Text.
- **Keine Dublettenerkennung**, **keine manuelle Prüf-Oberfläche**, **kein DATEV-Export** in diesem Prototyp.
- Auslegung auf **deutsche/europäische Rechnungen**; der Prompt trennt **Aussteller** und **Empfänger** (z. B. Primax GmbH als Kunde).

## Projektstruktur

| Pfad | Rolle |
|------|--------|
| `main.py` | CLI (`argparse`) |
| `extractor.py` | Orchestrierung der Pipeline |
| `llm_client.py` | Auswahl OpenAI / Anthropic |
| `models.py` | Pydantic `InvoiceData` |
| `utils.py` | PDF-Text, Bereinigung, JSON-Reparatur, **Ausgabe-Normalisierung** |
| `prompts/invoice_extraction_prompt.txt` | Extraktionsanweisungen |
| `samples/` | Eigene Test-PDFs hier ablegen (nicht im Repository enthalten) |
| `output/` | Optional für `--save` |

## Hinweis für den produktiven Einsatz

Dieses Projekt ist ein **Evaluierungs-Prototyp**. Für den Live-Betrieb wären typischerweise z. B. OCR, Monitoring, Speicherung in einer Staging-Datenbank, Freigabeprozesse und Anbindungen an E-Mail oder DMS zu ergänzen.
