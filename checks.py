"""Checks done by plain code, never by the AI."""
import re
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from model import Document

CENT = Decimal("0.01")
TOLERANCE = Decimal("0.02")  # rounding per line


def amount(text: str | None) -> Decimal | None:
    """'1.391,50 €', '1,391.50', '1391.5', '-20,00' -> Decimal. None if it is not a clear number."""
    if text is None:
        return None
    s = re.sub(r"[€%\s\u00a0\u202f]|EUR", "", text, flags=re.I).replace("−", "-")
    if s.endswith("-"):
        s = "-" + s[:-1]
    if "," in s and "." in s:
        dec = max(s.rfind(","), s.rfind("."))
        s = re.sub(r"[.,]", "", s[:dec]) + "." + s[dec + 1:]
    elif re.fullmatch(r"-?[1-9]\d{0,2}([.,]\d{3})+", s) and "," not in s:
        s = s.replace(".", "")
    else:
        s = s.replace(",", ".")
    try:
        n = Decimal(s)
    except InvalidOperation:
        return None
    return n if n.is_finite() else None


def clean_nif(nif: str | None) -> str:
    s = re.sub(r"[^A-Z0-9]", "", (nif or "").upper())
    return s[2:] if s.startswith("ES") and len(s) == 11 else s


def nif_ok(nif: str) -> bool | None:
    """True or False for a Spanish NIF, None if it does not look like one."""
    s = clean_nif(nif)
    if m := re.fullmatch(r"([XYZ\d])(\d{7})([A-Z])", s):
        n = int(str("XYZ".find(m[1]) if m[1] in "XYZ" else m[1]) + m[2])
        return "TRWAGMYFPDXBNJZSQVHLCKE"[n % 23] == m[3]
    if m := re.fullmatch(r"[A-HJNP-SUVW](\d{7})([0-9A-J])", s):
        d = [int(c) for c in m[1]]
        t = sum(d[1::2]) + sum(sum(divmod(2 * x, 10)) for x in d[::2])
        c = -t % 10
        return m[2] in (str(c), "JABCDEFGHI"[c])
    return None


def parse_date(text: str | None) -> date | None:
    try:
        return date.fromisoformat(text or "")
    except ValueError:
        return None


def eur(n: Decimal) -> str:
    return f"{n:,.2f} €".translate(str.maketrans(",.", ".,"))


def check(d: Document, today: date) -> list[str]:
    """Reasons for a person to look at the document. Empty list = everything fits."""
    out = [f"Duda de lectura: {x}" for x in d.dudas]
    for name, label in (("proveedor", "el proveedor"), ("numero", "el número"), ("fecha", "la fecha")):
        if not getattr(d, name):
            out.append(f"Falta {label}")
    day = parse_date(d.fecha)
    if d.fecha and not day:
        out.append(f"Fecha no válida: {d.fecha}")
    elif day and not today - timedelta(days=5 * 365) <= day <= today + timedelta(days=31):
        out.append(f"Fecha poco probable: {day:%d/%m/%Y}")
    if d.tipo == "otro":
        out.append("No parece factura, albarán ni pedido")

    invoice = d.tipo in ("factura", "abono")
    if d.nif and nif_ok(d.nif) is False:
        out.append(f"El NIF {d.nif} no es correcto")
    elif invoice and not d.nif:
        out.append("Falta el NIF del proveedor")

    values = {"recargo": d.recargo, "IRPF": d.irpf, "total": d.total}
    for t in d.impuestos:
        values |= {f"base {t.porcentaje}": t.base, f"IVA {t.porcentaje}": t.cuota}
    unreadable = [f"{k} «{v}»" for k, v in values.items() if v and amount(v) is None]
    if unreadable:
        out.append("Importe ilegible: " + ", ".join(unreadable))
    total = amount(d.total)
    if invoice and total is None and not unreadable:
        out.append("Falta el total")

    complete = bool(d.impuestos) and all(
        amount(t.base) is not None and amount(t.cuota) is not None for t in d.impuestos)
    for t in d.impuestos:
        b, p, c = amount(t.base), amount(t.porcentaje), amount(t.cuota)
        if None not in (b, p, c) and abs((b * p / 100).quantize(CENT) - c) > TOLERANCE:
            out.append(f"El {t.porcentaje} de {eur(b)} no es {eur(c)}")
    if complete and total is not None and not unreadable:
        expected = (sum(amount(t.base) + amount(t.cuota) for t in d.impuestos)
                    + (amount(d.recargo) or 0) - abs(amount(d.irpf) or 0))
        if abs(expected - total) > TOLERANCE:
            out.append(f"El total es {eur(total)}, pero la suma da {eur(expected)}")
    elif invoice and not complete and not unreadable:
        out.append("No hay desglose de IVA para comprobar el total")
    return out
