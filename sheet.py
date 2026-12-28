"""Excel output. Rows are only added, so the client's own edits stay."""
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from checks import amount, clean_nif, parse_date
from model import Document

COLUMNS = [("Archivo", 26), ("Tipo", 10), ("Proveedor", 28), ("NIF", 13), ("Número", 16), ("Fecha", 12),
           ("Base", 12), ("IVA", 12), ("Recargo", 10), ("IRPF", 10), ("Total", 12), ("Estado", 11),
           ("Motivo", 60), ("Huella", 14)]
NAMES = [c for c, _ in COLUMNS]
YELLOW = PatternFill("solid", fgColor="FFE600")


class Sheet:
    def __init__(self, path: Path):
        self.path = path
        if path.exists():
            self.wb = load_workbook(path)
            if "Documentos" not in self.wb.sheetnames or \
                    [c.value for c in self.wb["Documentos"][1]][:len(NAMES)] != NAMES:
                raise SystemExit(f"{path} no es una tabla de este programa. Elige otro nombre de archivo.")
            self.ws = self.wb["Documentos"]
        else:
            self.wb = Workbook()
            self.ws = self.wb.active
            self.ws.title = "Documentos"
            self.ws.append(NAMES)
            self.ws.freeze_panes = "A2"
            for i, (_, width) in enumerate(COLUMNS, 1):
                self.ws.cell(1, i).font = Font(bold=True)
                self.ws.column_dimensions[get_column_letter(i)].width = width
            self.ws.column_dimensions[get_column_letter(len(COLUMNS))].hidden = True
        self.hashes, self.keys = set(), {}
        for row in self.ws.iter_rows(min_row=2, values_only=True):
            r = dict(zip(NAMES, row))
            if r["Huella"]:
                self.hashes.add(r["Huella"])
            if r["Número"]:
                self.keys.setdefault(self._key(r["Tipo"], r["NIF"], r["Proveedor"], r["Número"]), r["Archivo"])

    @staticmethod
    def _key(kind, nif, supplier, number):
        return kind, clean_nif(nif) or str(supplier or "").casefold().strip(), str(number).casefold().replace(" ", "")

    def duplicate_of(self, d: Document) -> str | None:
        return self.keys.get(self._key(d.tipo, d.nif, d.proveedor, d.numero)) if d.numero else None

    def add(self, name: str, digest: str, d: Document, reasons: list[str]) -> None:
        def total(field):
            v = [amount(getattr(t, field)) for t in d.impuestos]
            return sum(v) if v and None not in v else None
        self._row([name, d.tipo, d.proveedor, clean_nif(d.nif) or None, d.numero, parse_date(d.fecha),
                   total("base"), total("cuota"), amount(d.recargo), amount(d.irpf), amount(d.total),
                   "Revisar" if reasons else "Correcto", "; ".join(reasons), digest], bool(reasons))
        self.hashes.add(digest)
        if d.numero:
            self.keys.setdefault(self._key(d.tipo, d.nif, d.proveedor, d.numero), name)

    def _row(self, values, mark):
        r = self.ws.max_row + 1
        for i, v in enumerate(values, 1):
            c = self.ws.cell(r, i, v)
            if isinstance(v, str):
                c.data_type = "s"  # text from a document must never become a formula
            if NAMES[i - 1] == "Fecha":
                c.number_format = "DD/MM/YYYY"
            elif NAMES[i - 1] in ("Base", "IVA", "Recargo", "IRPF", "Total"):
                c.number_format = '#,##0.00 "€"'
            if mark and NAMES[i - 1] in ("Estado", "Motivo"):
                c.fill = YELLOW

    def save(self) -> None:
        tmp = self.path.with_name(f".{self.path.stem}.tmp.xlsx")
        self.wb.save(tmp)
        tmp.replace(self.path)
