"""python leer.py CARPETA [-o tabla.xlsx] [--demo CARPETA_CON_RESPUESTAS]"""
import argparse
import hashlib
from datetime import date
from pathlib import Path

import anthropic

from checks import check
from model import SUPPORTED, ClaudeReader, Reader, ReadError, SavedReader
from sheet import Sheet


def run(folder: Path, table: Path, reader: Reader, today: date) -> dict[str, int]:
    count = {"Correcto": 0, "Revisar": 0, "Ya estaba": 0, "Error": 0}
    sheet = Sheet(table)
    for path in sorted(p for p in folder.iterdir() if p.is_file() and not p.name.startswith(".")):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()[:32]
        note = ""
        if path.suffix.lower() not in SUPPORTED:
            state, note = "Error", "Formato no admitido. Usa PDF, JPG, PNG o WEBP"
        elif digest in sheet.hashes:
            state = "Ya estaba"
        else:
            try:
                doc = reader.read(path)
            except ReadError as e:
                state, note = "Error", str(e)
            else:
                reasons = check(doc, today)
                if first := sheet.duplicate_of(doc):
                    reasons.append(f"Posible duplicado de {first}")
                sheet.add(path.name, digest, doc, reasons)
                sheet.save()  # after each document: a crash never loses paid work
                state, note = ("Revisar" if reasons else "Correcto"), "; ".join(reasons)
        count[state] += 1
        print(f"{state:<10} {path.name}" + (f"  ({note})" if note else ""))
    return count


def main() -> None:
    ap = argparse.ArgumentParser(description="Pasa facturas y albaranes a Excel.")
    ap.add_argument("carpeta", type=Path)
    ap.add_argument("-o", "--tabla", type=Path, default=Path("documentos.xlsx"))
    ap.add_argument("--demo", type=Path, metavar="CARPETA", help="usa respuestas preparadas, sin IA ni clave")
    a = ap.parse_args()
    if not a.carpeta.is_dir():
        ap.error(f"no existe la carpeta {a.carpeta}")
    if a.demo:
        print("MODO DEMO: las respuestas están preparadas, la IA no lee nada.\n")
    try:
        reader = SavedReader(a.demo) if a.demo else ClaudeReader()
        count = run(a.carpeta, a.tabla, reader, date.today())
    except (anthropic.AuthenticationError, TypeError) as e:
        if isinstance(e, TypeError) and "authentication" not in str(e):
            raise
        raise SystemExit("Falta la clave de la IA o no es válida. Mira el README.")
    except anthropic.APIError as e:
        raise SystemExit(f"La IA no responde: {e.message}\nLo ya leído está guardado. Vuelve a ejecutar el mismo comando.")
    except PermissionError:
        raise SystemExit(f"No puedo guardar {a.tabla}. Ciérralo en Excel y repite.")
    print("\n" + ", ".join(f"{k}: {v}" for k, v in count.items()))
    if isinstance(reader, ClaudeReader):
        print(f"Tokens: {reader.input_tokens} de entrada, {reader.output_tokens} de salida")


if __name__ == "__main__":
    main()
