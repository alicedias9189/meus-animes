#!/usr/bin/env python3
"""Aplica formatação centralizada a vários arquivos ODS usando LibreOffice UNO."""

from __future__ import annotations

import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

try:
    import uno
    from com.sun.star.beans import PropertyValue
except ImportError as exc:
    raise SystemExit(
        "Módulo UNO não encontrado. Instale com: sudo apt install python3-uno"
    ) from exc


def property_value(name: str, value):
    prop = PropertyValue()
    prop.Name = name
    prop.Value = value
    return prop


def available_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def connect_to_office(port: int):
    local_context = uno.getComponentContext()
    resolver = local_context.ServiceManager.createInstanceWithContext(
        "com.sun.star.bridge.UnoUrlResolver", local_context
    )
    connection = (
        f"uno:socket,host=127.0.0.1,port={port};urp;StarOffice.ComponentContext"
    )
    last_error = None
    for _ in range(80):
        try:
            context = resolver.resolve(connection)
            manager = context.ServiceManager
            desktop = manager.createInstanceWithContext(
                "com.sun.star.frame.Desktop", context
            )
            return desktop
        except Exception as exc:
            last_error = exc
            time.sleep(0.25)
    raise RuntimeError(f"Não foi possível conectar ao LibreOffice: {last_error}")


def format_one(desktop, path: Path) -> None:
    url = uno.systemPathToFileUrl(str(path.resolve()))
    doc = desktop.loadComponentFromURL(
        url,
        "_blank",
        0,
        (
            property_value("Hidden", True),
            property_value("ReadOnly", False),
            property_value("UpdateDocMode", 3),
        ),
    )
    if doc is None:
        raise RuntimeError(f"LibreOffice não abriu {path}")

    try:
        sheet = doc.Sheets.getByIndex(0)
        cursor = sheet.createCursor()
        cursor.gotoEndOfUsedArea(True)
        end = cursor.RangeAddress
        last_col = max(0, int(end.EndColumn))
        last_row = max(0, int(end.EndRow))

        used = sheet.getCellRangeByPosition(0, 0, last_col, last_row)
        used.HoriJustify = uno.Enum(
            "com.sun.star.table.CellHoriJustify", "CENTER"
        )
        used.VertJustify = uno.Enum(
            "com.sun.star.table.CellVertJustify", "CENTER"
        )
        used.IsTextWrapped = True
        used.CharHeight = 10

        headers = sheet.getCellRangeByPosition(0, 0, last_col, 0)
        headers.CharWeight = 150.0
        headers.CharColor = 0x1F2937
        headers.CellBackColor = 0xE8EEF7
        headers.IsTextWrapped = True

        names = [
            sheet.getCellByPosition(col, 0).String.strip().lower()
            for col in range(last_col + 1)
        ]
        widths = {
            "titulo_romanizado": 5200,
            "titulo_ingles": 5200,
            "categorias": 4600,
            "generos": 7200,
            "tema_mal": 5600,
            "demografia_mal": 4200,
            "ano_temporada": 2600,
            "tipo": 2500,
            "episodios": 1800,
            "status": 2600,
            "data_inicio": 2600,
            "data_fim": 2600,
            "classificacao_etaria": 3000,
            "idioma_original": 2600,
            "pais_origem": 2200,
            "tipo_animacao_origem": 4200,
            "origem_status": 4200,
        }
        for col, name in enumerate(names):
            column = sheet.getColumns().getByIndex(col)
            column.Width = widths.get(name, 3500)

        # Linha de cabeçalho ligeiramente mais alta para os nomes das colunas.
        sheet.getRows().getByIndex(0).Height = 850
        doc.store()
    finally:
        doc.close(True)


def main() -> int:
    paths = [Path(item).expanduser().resolve() for item in sys.argv[1:]]
    paths = [path for path in paths if path.exists()]
    if not paths:
        return 0

    office = shutil.which("libreoffice") or shutil.which("soffice")
    if not office:
        raise SystemExit("LibreOffice não encontrado.")

    port = available_port()
    with tempfile.TemporaryDirectory(prefix="meus_animes_uno_") as temp:
        profile = (Path(temp) / "profile").resolve()
        profile.mkdir()
        process = subprocess.Popen(
            [
                office,
                f"-env:UserInstallation={profile.as_uri()}",
                "--headless",
                "--norestore",
                "--nodefault",
                "--nofirststartwizard",
                f"--accept=socket,host=127.0.0.1,port={port};urp;StarOffice.ServiceManager",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            desktop = connect_to_office(port)
            for path in paths:
                format_one(desktop, path)
                print(f"[ODS] Centralizado: {path.name}")
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
