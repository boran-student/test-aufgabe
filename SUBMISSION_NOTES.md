# Submission notes

## Short explanation (English)

This prototype is a **command-line tool** that extracts plain text from an invoice PDF using **PyMuPDF**, sends that text to a **hosted LLM** (OpenAI or Anthropic, with OpenAI preferred when both keys are configured), and returns **one JSON object** per run with the five required supplier-side fields. The prompt in `prompts/invoice_extraction_prompt.txt` stresses **issuer vs. recipient** and states explicitly that **Primax GmbH** is typically the **customer/recipient**, not the supplier—so `supplier`, `iban`, and `vat_id` must never be filled from Primax’s recipient block. **Pydantic** validates and lightly normalizes dates, IBAN spacing, and VAT strings; uncertain values are returned as JSON `null`. The design targets a **3-hour assignment**: minimal dependencies, no database, no UI, easy local run with `pip install` and API keys.

In **production**, the same extraction step could be **triggered from email → SharePoint / n8n / Power Automate** (e.g. file dropped in a folder or attachment received), calling this script or a packaged service and writing results to a staging store for review.

---

## Part 1 – Process (German)

**Wie gelangt die Rechnung ins System?**  
Typisch per E-Mail-Anhang, Upload-Portal oder automatischer Import aus einem Postfach; im Prototyp wird nur eine lokale PDF-Datei übergeben.

**Wie erfolgt die Extraktion?**  
Zuerst wird lesbarer Text aus dem PDF extrahiert (PyMuPDF), leicht bereinigt und zusammen mit einer festen Anweisung an ein LLM geschickt. Das Modell liefert strukturiertes JSON mit den fünf Feldern; anschließend validiert Pydantic und normalisiert Werte.

**Grober Ablauf von Eingang bis Ergebnis?**  
PDF liegt vor → Text extrahieren → LLM-Aufruf → JSON parsen und prüfen → normalisiertes JSON ausgeben (stdout oder Datei). In einem echten Prozess kämen danach Speicherung, Dublettenprüfung und Freigabe hinzu.

---

## Part 3 – Decisions (German)

**Dubletten erkennen?**  
Pragmatisch über die Kombination **Lieferant + Rechnungsnummer + Rechnungsdatum**; optional zusätzlich ein **Datei-Hash** (SHA-256), um identische Dateien zu erkennen.

**Fehlende oder unsichere Daten?**  
Felder werden als **`null`** ausgegeben; unsichere Werte werden nicht „erraten“. Ein **manueller Review** (Queue/UI) würde solche Fälle nachbearbeiten.

**Wo Daten speichern – und warum?**  
Strukturierte Felder in einer **SQL-Staging-Tabelle** (Suche, Reporting, Schnittstellen); das **Original-PDF** in **SharePoint** oder einem DMS (Revisionssicherheit, Vier-Augen-Prinzip, Ablage).

---

## Part 4 – Bonus (German)

**DATEV-Vorbereitung?**  
Beträge, Steuern, Währung, **Leistungs-/Rechnungsdatum**, **Fälligkeit**, **Zahlungsbedingungen** und **Lieferanten-Stamm-Mapping** (Kreditor) normalisieren und in ein DATEV-kompatibles Importformat (z. B. CSV/XML je nach Schnittstelle) bringen.

**Zusätzliche Felder?**  
Netto/Brutto, MwSt-Sätze und -Beträge, Währung, **Zahlungsziel**, **Bestellreferenz**, Bankverbindung vollständig (BIC), Lieferadresse falls relevant, und **Skonto** – je nach Prozessanforderung.
