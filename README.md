# Invoice Reader

Command-line tool that turns a folder of supplier invoices and delivery notes (PDF or photo) into an Excel table. Claude reads each document, plain code verifies the figures, and anything doubtful is marked for a person to review.

[Documentación en español](README.es.md)

## What it does

1. Takes PDF, JPG, PNG or WEBP files from a folder
2. Sends each document to the Claude API and gets structured data back, validated with Pydantic
3. Checks the result without AI: VAT per rate, withholding tax, total, Spanish tax ID control character, date and missing fields
4. Detects duplicates by supplier and document number
5. Appends the rows to an Excel file and marks each one `Correcto` or `Revisar`, with the reason

## Stack

Python · Claude API (structured outputs) · Pydantic · openpyxl · Pillow · pytest

## Quick start

The demo needs no API key. It uses prepared answers, so it shows the checks and the Excel output, not the reading.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python leer.py ejemplos/documentos -o demo.xlsx --demo ejemplos/respuestas
```

```text
Correcto   01-factura-papeleria.pdf
Correcto   02-factura-dos-ivas.pdf
Correcto   03-factura-con-irpf.pdf
Revisar    04-factura-total-mal.pdf  (El total es 1.319,50 €, pero la suma da 1.391,50 €)
Correcto   05-albaran-sin-precios.pdf
Correcto   06-factura-escaneada.jpg
Revisar    07-factura-sin-numero.pdf  (Falta el número)
Revisar    08-factura-repetida.pdf  (Posible duplicado de 01-factura-papeleria.pdf)
Correcto   09-factura-con-trampa.pdf
```

With the API (paid):

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
python leer.py FOLDER -o table.xlsx
```

## Design

- **The model reads, the code decides.** The prompt asks for figures exactly as printed, mistakes included. Arithmetic lives in `checks.py`, so a wrong total is reported instead of silently corrected.
- **Documents are untrusted input.** The prompt tells the model to ignore instructions printed in a document, and text from documents is never written to Excel as a formula.
- **Nothing is paid for twice.** The table is saved after every document, and files already in it are skipped by content hash. Manual edits in the table are kept.
- **The reader is replaceable.** `Reader` is a one-method protocol, which is how the demo and the tests run without the API.

| File | Role |
| --- | --- |
| `leer.py` | Command line and main loop |
| `model.py` | Data model, prompt and Claude client |
| `checks.py` | Amount parsing and verification |
| `sheet.py` | Excel output |
| `evaluar.py` | Compares the model's reading with known answers, field by field |

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The tests cover the checks, the Excel output and the API request format, with a mocked API. Reading accuracy with the live model is measured separately and has not been published yet:

```bash
python evaluar.py ejemplos/documentos ejemplos/respuestas
```

## Limits

- One file is one document. Split PDFs that contain several invoices.
- HEIC photos must be converted to JPG.
- A misread supplier name or number that looks plausible is not detected.
- Documents are sent to the Anthropic API. Check its data retention terms before processing real ones.

All companies, tax IDs and figures in `ejemplos/` are invented. `python ejemplos.py` generates them again.
