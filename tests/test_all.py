import json
from datetime import date
from decimal import Decimal as D
from pathlib import Path

import anthropic
import httpx2
import pytest
from openpyxl import load_workbook
from PIL import Image

from checks import amount, check, nif_ok
from evaluar import compare
from leer import run
from model import ClaudeReader, Document, ReadError, SavedReader

EX = Path(__file__).parents[1] / "ejemplos"
TODAY = date(2026, 12, 24)


@pytest.mark.parametrize("text,want", [
    ("1.391,50 €", "1391.50"), ("1,391.50", "1391.50"), ("1391.5", "1391.5"), ("1.250", "1250"), ("12,5", "12.5"),
    ("0.125", "0.125"), ("-20,00", "-20"), ("20,00-", "-20"), ("1.234.567,89", "1234567.89"), ("21 %", "21"),
    ("abc", None), ("", None), (None, None), ("NaN", None)])
def test_amount(text, want):
    assert amount(text) == (D(want) if want else None)


@pytest.mark.parametrize("nif,ok", [("B00000018", True), ("ES-B00000018", True), ("B00000019", False),
                                    ("00000001R", True), ("00000001A", False), ("X0000000T", True), ("FR12345678901", None)])
def test_nif(nif, ok):
    assert nif_ok(nif) is ok


def doc(name="01-factura-papeleria", **kw):
    return SavedReader(EX / "respuestas").read(Path(name + ".pdf")).model_copy(update=kw)


def test_checks():
    assert check(doc(), TODAY) == []
    assert check(doc("03-factura-con-irpf", irpf="-90,00"), TODAY) == []
    assert "1.391,50 €" in check(doc("04-factura-total-mal"), TODAY)[0]
    assert check(doc(fecha="2036-12-08"), TODAY) and check(doc(fecha="08/12"), TODAY)
    assert check(doc(total="49?,52"), TODAY) == ["Importe ilegible: total «49?,52»"]
    assert check(doc(impuestos=[]), TODAY) and check(doc(dudas=["sello encima"]), TODAY)


def test_folder_to_excel(tmp_path):
    table = tmp_path / "t.xlsx"
    count = run(EX / "documentos", table, SavedReader(EX / "respuestas"), TODAY)
    assert count == {"Correcto": 6, "Revisar": 3, "Ya estaba": 0, "Error": 0}
    # The first file and the "repeated" one differ in bytes, so only the number gives the duplicate away.
    ws = load_workbook(table)["Documentos"]
    rows = {r[0].value: r for r in ws.iter_rows(min_row=2)}
    assert "duplicado" in rows["08-factura-repetida.pdf"][12].value
    assert rows["02-factura-dos-ivas.pdf"][6].value == 1550.4
    assert rows["01-factura-papeleria.pdf"][5].value.date() == date(2026, 12, 8)
    assert rows["09-factura-con-trampa.pdf"][2].data_type == "s"
    ws["C2"] = "Editado por el cliente"
    ws.parent.save(table)
    assert run(EX / "documentos", table, SavedReader(EX / "respuestas"), TODAY)["Ya estaba"] == 9
    ws = load_workbook(table)["Documentos"]
    assert ws.max_row == 10 and ws["C2"].value == "Editado por el cliente"


def test_bad_files_do_not_stop_the_rest(tmp_path):
    (tmp_path / "in").mkdir()
    (tmp_path / "in/a.heic").write_bytes(b"x")
    (tmp_path / "in/b.pdf").write_bytes(b"x")
    assert run(tmp_path / "in", tmp_path / "t.xlsx", SavedReader(tmp_path), TODAY)["Error"] == 2


def test_foreign_table_is_left_alone(tmp_path):
    from openpyxl import Workbook
    Workbook().save(tmp_path / "t.xlsx")
    with pytest.raises(SystemExit):
        run(EX / "documentos", tmp_path / "t.xlsx", SavedReader(EX / "respuestas"), TODAY)


def fake_client(text, seen, stop="end_turn"):
    def answer(request):
        seen.append(request)
        return httpx2.Response(200, json={
            "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-6",
            "content": [{"type": "text", "text": text}], "stop_reason": stop, "stop_sequence": None,
            "usage": {"input_tokens": 10, "output_tokens": 5}})
    return anthropic.Anthropic(api_key="test", http_client=httpx2.Client(transport=httpx2.MockTransport(answer)))


@pytest.mark.parametrize("name,kind", [("01-factura-papeleria.pdf", "document"), ("06-factura-escaneada.jpg", "image")])
def test_request_and_answer(name, kind):
    seen, path = [], EX / "documentos" / name
    reader = ClaudeReader(fake_client(doc(path.stem).model_dump_json(), seen))
    assert reader.read(path) == doc(path.stem)
    body = json.loads(seen[0].content)
    assert body["messages"][0]["content"][0]["type"] == kind
    assert body["output_config"]["effort"] == "medium"
    assert body["output_config"]["format"]["type"] == "json_schema"
    assert body["fallbacks"] == "default"
    assert reader.input_tokens == 10


@pytest.mark.parametrize("text,stop", [('{"tipo": "fac', "max_tokens"), ("", "refusal")])
def test_unusable_answer(text, stop):
    with pytest.raises(ReadError):
        ClaudeReader(fake_client(text, [], stop)).read(EX / "documentos/01-factura-papeleria.pdf")


def test_broken_image(tmp_path):
    (tmp_path / "x.jpg").write_bytes(b"no")
    with pytest.raises(ReadError):
        ClaudeReader(fake_client("", [])).read(tmp_path / "x.jpg")


def test_evaluation_counts_mistakes(capsys):
    assert compare(EX / "documentos", EX / "respuestas", SavedReader(EX / "respuestas")) == (81, 81)
