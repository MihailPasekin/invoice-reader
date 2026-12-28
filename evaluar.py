"""Measures how well the AI reads: compares it with the known answers. Uses the paid API.
python evaluar.py ejemplos/documentos ejemplos/respuestas"""
import re
import sys
from pathlib import Path

from checks import amount, clean_nif
from model import ClaudeReader, Document, ReadError, SavedReader


def fields(d: Document) -> dict:
    text = lambda s: re.sub(r"\W+", "", s or "").casefold()
    irpf = amount(d.irpf)
    return {"tipo": d.tipo, "proveedor": text(d.proveedor), "nif": clean_nif(d.nif), "numero": text(d.numero),
            "fecha": d.fecha, "total": amount(d.total), "recargo": amount(d.recargo),
            "irpf": abs(irpf) if irpf is not None else None,
            "impuestos": sorted((str(amount(t.base)), str(amount(t.porcentaje)), str(amount(t.cuota)))
                                for t in d.impuestos)}


def compare(docs: Path, truth: Path, reader) -> tuple[int, int]:
    good = total = 0
    for path in sorted(docs.iterdir()):
        want = fields(SavedReader(truth).read(path))
        try:
            got = fields(reader.read(path))
        except ReadError as e:
            print(f"{path.name}: {e}")
            got = {}
        bad = [k for k in want if k not in got or got[k] != want[k]]
        good, total = good + len(want) - len(bad), total + len(want)
        print(f"{path.name}: " + ("todo bien" if not bad else
              "; ".join(f"{k}: esperado {want[k]!r}, leído {got.get(k)!r}" for k in bad)))
    return good, total


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    g, t = compare(Path(sys.argv[1]), Path(sys.argv[2]), ClaudeReader())
    print(f"\nCampos correctos: {g} de {t}")
