#!/usr/bin/env python3
"""Aplicação web local para navegar no catálogo Meus Animes."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, render_template, request

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import meus_animes as core  # noqa: E402

CATALOG_JSON = ROOT / "dados" / "catalogo_animes.json"
REMOVED_PAGES_PATH = ROOT / "dados" / "removidos_paginas.json"
CONFIG_PATH = ROOT / "config" / "taxonomia.json"

app = Flask(__name__, template_folder="templates", static_folder="static")
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024


def read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except (OSError, json.JSONDecodeError):
        return default


def write_json_atomic(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", encoding="utf-8") as file:
        json.dump(value, file, ensure_ascii=False, indent=2)
        file.write("\n")
    temp.replace(path)


def load_catalog() -> list[dict[str, Any]]:
    rows = read_json(CATALOG_JSON, [])
    if not isinstance(rows, list):
        return []
    return [row for row in rows if isinstance(row, dict)]


def load_removed() -> dict[str, list[int]]:
    raw = read_json(REMOVED_PAGES_PATH, {})
    if not isinstance(raw, dict):
        return {}
    result: dict[str, list[int]] = {}
    for page_id, values in raw.items():
        if not isinstance(page_id, str) or not isinstance(values, list):
            continue
        result[page_id] = sorted({
            int(value) for value in values
            if str(value).isdigit() and int(value) > 0
        })
    return result


def year_of(anime: dict[str, Any]) -> int | None:
    value = str(anime.get("ano_temporada") or "")
    match = re.search(r"\b(19|20)\d{2}\b", value)
    return int(match.group(0)) if match else None


TIPO_ORDEM = {
    "tv": 0,
    "ona": 1,
    "ova": 2,
    "special": 3,
    "movie": 4,
}


def prioridade_tipo(anime: dict[str, Any]) -> int:
    """Ordem visual: TV, ONA, OVA, Especial, Movie; desconhecidos por último."""
    tipo = str(anime.get("tipo") or "").strip().casefold()
    tipo = {
        "especial": "special",
        "tv special": "special",
        "film": "movie",
    }.get(tipo, tipo)
    return TIPO_ORDEM.get(tipo, len(TIPO_ORDEM))


def chave_ordenacao_anime(anime: dict[str, Any]) -> tuple[int, int, str]:
    """Ordena primeiro pelo tipo; dentro do tipo, ano mais recente e título."""
    return (
        prioridade_tipo(anime),
        -(year_of(anime) or 0),
        core.normalizar(anime.get("titulo_romanizado") or ""),
    )


def page_definitions(cfg: dict[str, Any]) -> dict[str, dict[str, str]]:
    folders = cfg.get("pastas", {}).get(
        "subpastas", ["Principal", "Romance", "Vampiro", "Lobisomem", "Demonio"]
    )
    pages: dict[str, dict[str, str]] = {}
    for gender in ["Homem", "Mulher"]:
        for folder in folders:
            page_id = f"{gender}/{folder}"
            pages[page_id] = {
                "id": page_id,
                "name": folder,
                "group": gender,
                "label": f"{gender} · {folder}",
            }
    for page_id, label, group in [
        ("Revisar_genero", "Revisar gênero", "Revisão"),
        ("Revisar_idioma", "Revisar idioma", "Revisão"),
        ("Fora_do_escopo", "Fora do escopo", "Outros"),
        ("Excluidos", "Excluídos", "Outros"),
    ]:
        pages[page_id] = {
            "id": page_id, "name": label, "group": group, "label": label
        }
    return pages


def build_page_rows(
    catalog: list[dict[str, Any]] | None = None,
    removed: dict[str, list[int]] | None = None,
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, dict[str, str]]]:
    catalog = load_catalog() if catalog is None else catalog
    removed = load_removed() if removed is None else removed
    cfg = read_json(CONFIG_PATH, {})
    definitions = page_definitions(cfg)
    pages: dict[str, list[dict[str, Any]]] = {key: [] for key in definitions}

    folders = cfg.get("pastas", {}).get(
        "subpastas", ["Principal", "Romance", "Vampiro", "Lobisomem", "Demonio"]
    )
    for anime in catalog:
        classification = anime.get("classificacao")
        approved = anime.get("pastas_aprovadas") or []
        gender = anime.get("genero_personagem", "Revisar_genero")

        if classification == "Excluido":
            pages["Excluidos"].append(anime)
        elif not approved:
            pages["Fora_do_escopo"].append(anime)
        elif gender not in {"Homem", "Mulher"}:
            pages["Revisar_genero"].append(anime)
        else:
            for folder in approved:
                page_id = f"{gender}/{folder}"
                if folder in folders and page_id in pages:
                    pages[page_id].append(anime)

        if anime.get("idioma_original") == "unknown":
            pages["Revisar_idioma"].append(anime)

    for page_id, rows in pages.items():
        pages[page_id] = core.filtrar_removidos_pagina(rows, page_id, removed)
        pages[page_id].sort(key=chave_ordenacao_anime)
    return pages, definitions


def serialize_anime(anime: dict[str, Any]) -> dict[str, Any]:
    genres_mal = anime.get("generos_mal") or []
    genres_anilist = anime.get("generos_anilist") or []
    themes = anime.get("temas_mal") or []
    demographics = anime.get("demografia_mal") or []
    return {
        "mal_id": int(anime.get("mal_id") or 0),
        "title": anime.get("titulo_romanizado") or "Título não informado",
        "english_title": anime.get("titulo_ingles") or "",
        "year": year_of(anime),
        "season": str(anime.get("temporada") or ""),
        "year_season": str(anime.get("ano_temporada") or ""),
        "type": str(anime.get("tipo") or ""),
        "episodes": anime.get("episodios"),
        "status": str(anime.get("status") or ""),
        "rating": str(anime.get("classificacao_etaria") or ""),
        "genres_mal": genres_mal if isinstance(genres_mal, list) else [],
        "genres_anilist": genres_anilist if isinstance(genres_anilist, list) else [],
        "themes": themes if isinstance(themes, list) else [],
        "demographics": demographics if isinstance(demographics, list) else [],
        "language": str(anime.get("idioma_original") or ""),
        "country": str(anime.get("pais_origem") or ""),
        "production_type": str(anime.get("tipo_animacao_origem") or ""),
        "mal_url": anime.get("url_mal") or "",
        "anilist_url": anime.get("url_anilist") or "",
    }


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/pages")
def api_pages():
    pages, definitions = build_page_rows()
    items = []
    for page_id, definition in definitions.items():
        rows = pages[page_id]
        years = sorted({year_of(row) for row in rows if year_of(row)}, reverse=True)
        items.append({
            **definition,
            "count": len(rows),
            "years": years,
        })
    return jsonify({
        "pages": items,
        "catalog_count": len(load_catalog()),
        "has_catalog": CATALOG_JSON.exists(),
    })


@app.get("/api/animes")
def api_animes():
    page_id = request.args.get("page_id", "Homem/Principal")
    pages, definitions = build_page_rows()
    if page_id not in definitions:
        return jsonify({"error": "Página não encontrada."}), 404

    rows = pages[page_id]
    query = request.args.get("q", "").strip().casefold()
    year_text = request.args.get("year", "todos")
    if year_text != "todos":
        try:
            selected_year = int(year_text)
        except ValueError:
            return jsonify({"error": "Ano inválido."}), 400
        rows = [row for row in rows if year_of(row) == selected_year]

    if query:
        def matches(row: dict[str, Any]) -> bool:
            searchable = " ".join([
                str(row.get("titulo_romanizado") or ""),
                str(row.get("titulo_ingles") or ""),
                " ".join(row.get("generos_mal") or []),
                " ".join(row.get("generos_anilist") or []),
                " ".join(row.get("temas_mal") or []),
                " ".join(row.get("demografia_mal") or []),
            ]).casefold()
            return query in searchable
        rows = [row for row in rows if matches(row)]

    try:
        page_number = max(1, int(request.args.get("page", "1")))
    except ValueError:
        page_number = 1
    page_size = 40
    total = len(rows)
    page_count = max(1, (total + page_size - 1) // page_size)
    page_number = min(page_number, page_count)
    start = (page_number - 1) * page_size
    selected = rows[start:start + page_size]
    return jsonify({
        "page": definitions[page_id],
        "items": [serialize_anime(row) for row in selected],
        "total": total,
        "page_number": page_number,
        "page_count": page_count,
        "page_size": page_size,
        "years": sorted({year_of(row) for row in pages[page_id] if year_of(row)}, reverse=True),
    })


@app.post("/api/remove")
def api_remove():
    data = request.get_json(silent=True) or {}
    page_id = data.get("page_id")
    mal_id = data.get("mal_id")
    if not isinstance(page_id, str) or not page_id:
        return jsonify({"error": "Página inválida."}), 400
    try:
        mal_id = int(mal_id)
    except (TypeError, ValueError):
        return jsonify({"error": "ID de anime inválido."}), 400
    if mal_id <= 0:
        return jsonify({"error": "ID de anime inválido."}), 400

    pages, definitions = build_page_rows()
    if page_id not in definitions:
        return jsonify({"error": "Página não encontrada."}), 404
    if not any(int(row.get("mal_id") or 0) == mal_id for row in pages[page_id]):
        return jsonify({"error": "Este anime não está mais nesta página."}), 404

    removed = load_removed()
    ids = set(removed.get(page_id, []))
    ids.add(mal_id)
    removed[page_id] = sorted(ids)
    write_json_atomic(REMOVED_PAGES_PATH, removed)

    new_count = len(pages[page_id]) - 1
    return jsonify({
        "ok": True,
        "page_id": page_id,
        "mal_id": mal_id,
        "remaining": new_count,
    })


@app.get("/api/health")
def health():
    return jsonify({"ok": True, "catalog_exists": CATALOG_JSON.exists()})


def main() -> None:
    host = os.environ.get("MEUS_ANIMES_HOST", "127.0.0.1")
    port = int(os.environ.get("MEUS_ANIMES_PORT", "8000"))
    print(f"Meus Animes disponível em http://{host}:{port}")
    app.run(host=host, port=port, debug=False)


if __name__ == "__main__":
    main()
