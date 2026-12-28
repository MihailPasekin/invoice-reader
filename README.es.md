# Invoice Reader

Herramienta de línea de comandos que convierte una carpeta de facturas y albaranes de proveedores (PDF o foto) en una tabla de Excel. Claude lee cada documento, el código comprueba las cifras y lo dudoso queda marcado para que lo revise una persona.

[English documentation](README.md)

## Qué hace

1. Toma archivos PDF, JPG, PNG o WEBP de una carpeta
2. Envía cada documento a la API de Claude y recibe datos estructurados, validados con Pydantic
3. Comprueba el resultado sin IA: IVA por tipo, IRPF, total, carácter de control del NIF, fecha y campos que faltan
4. Detecta duplicados por proveedor y número de documento
5. Añade las filas a un Excel y marca cada una como `Correcto` o `Revisar`, con el motivo

## Uso

La demo no necesita clave de API. Usa respuestas preparadas: muestra las comprobaciones y el Excel, no la lectura.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python leer.py ejemplos/documentos -o demo.xlsx --demo ejemplos/respuestas
```

Con la API (de pago):

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
python leer.py CARPETA -o tabla.xlsx
```

## Diseño

- **El modelo lee, el código decide.** El modelo copia las cifras tal como están impresas, con sus errores. Las cuentas se hacen en `checks.py`, así que un total incorrecto se avisa y no se corrige en silencio.
- **Los documentos no son de confianza.** El modelo tiene orden de ignorar las instrucciones impresas en un documento, y su texto nunca se escribe en Excel como fórmula.
- **Nada se paga dos veces.** La tabla se guarda después de cada documento y los archivos ya incluidos se omiten. Los cambios hechos a mano se conservan.

## Pruebas

```bash
pip install -r requirements-dev.txt
pytest
```

Las pruebas cubren las comprobaciones, el Excel y el formato de la petición, con una API simulada. La precisión de lectura con el modelo real se mide aparte con `evaluar.py` y todavía no está publicada.

## Límites

- Cada archivo es un documento. Los PDF con varias facturas hay que separarlos.
- Las fotos HEIC hay que convertirlas a JPG.
- No se detecta un nombre o un número mal leído que parezca correcto.
- Los documentos se envían a la API de Anthropic. Revisa sus condiciones de conservación de datos antes de usar documentos reales.

Las empresas, los NIF y las cifras de `ejemplos/` son inventados.
