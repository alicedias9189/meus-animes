#!/usr/bin/env python3
"""Centraliza e ajusta automaticamente a largura das colunas de arquivos ODS via LibreOffice UNO."""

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


def format_one(desktop, path: Path, highlighted_rows: list[int] | None = None) -> None:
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
        # Sem quebra automática: cada coluna será dimensionada para mostrar
        # o maior conteúdo de suas células e o cabeçalho em uma única linha.
        used.IsTextWrapped = False
        used.CharHeight = 10

        headers = sheet.getCellRangeByPosition(0, 0, last_col, 0)
        headers.CharWeight = 150.0
        headers.CharColor = 0x1F2937
        headers.CellBackColor = 0xE8EEF7
        headers.IsTextWrapped = False

        # Recalcula conteúdos antes do ajuste para também considerar células
        # cujo valor dependa de fórmulas (caso existam em planilhas futuras).
        doc.calculateAll()

        # OptimalWidth considera o texto do cabeçalho e o maior conteúdo da
        # coluna, evitando tanto cortes/quebras quanto larguras fixas excessivas.
        columns = sheet.getColumns()
        for col in range(last_col + 1):
            columns.getByIndex(col).OptimalWidth = True

        # Ajusta a altura de todas as linhas para exibir células com quebras
        # internas (como os blocos MAL e AniList na coluna de gêneros).
        used.Rows.OptimalHeight = True

        # Entradas recém-adicionadas a esta pasta ficam em azul e negrito.
        for row_index in highlighted_rows or []:
            if 0 <= row_index <= last_row:
                row_range = sheet.getCellRangeByPosition(0, row_index, last_col, row_index)
                row_range.CharColor = 0x1565C0
                row_range.CharWeight = 150.0

        doc.store()
    finally:
        doc.close(True)


def main() -> int:
    args = list(sys.argv[1:])
    highlighted_by_path: dict[str, list[int]] = {}
    if len(args) >= 2 and args[0] == "--new-rows-json":
        metadata_path = Path(args[1]).expanduser()
        if metadata_path.exists():
            import json
            highlighted_by_path = json.loads(metadata_path.read_text(encoding="utf-8"))
        args = args[2:]

    paths = [Path(item).expanduser().resolve() for item in args]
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
                format_one(desktop, path, highlighted_by_path.get(str(path.resolve()), []))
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
