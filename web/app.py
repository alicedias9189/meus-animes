#!/usr/bin/env python3
"""Aplicação web local para navegar no catálogo Meus Animes."""

from __future__ import annotations

import json
import os
import re
import sys
import time
import threading
import unicodedata

import requests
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
NOT_FOUND_PATH = ROOT / "dados" / "animes_nao_encontrados.json"
SEEN_SYNOPSIS_PATH = ROOT / "dados" / "animes_sinopses_vistas.json"
DECIDE_LATER_PATH = ROOT / "dados" / "animes_decidir_depois.json"
SYNOPSIS_WORKER_LOCK = threading.Lock()
SYNOPSIS_CACHE_LOCK = threading.Lock()
SYNOPSIS_WORKER_STARTED = False
CONFIG_PATH = ROOT / "config" / "taxonomia.json"
SYNOPSIS_CACHE_PATH = ROOT / "dados" / "sinopses_pt.json"
EUREKA_API = "https://eurekanimes.com.br/api"
DATAANDAPIS_API = "https://anime.dataandapis.com/v1/anime"
TMDB_API = "https://api.themoviedb.org/3"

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


def load_not_found() -> dict[str, list[int]]:
    """IDs marcados como sem sinopse, separados por página do catálogo."""
    raw = read_json(NOT_FOUND_PATH, {})
    if isinstance(raw, list):
        # Migra o formato global antigo, preservando a marcação em cada página
        # onde o anime realmente aparece.
        migrated: dict[str, list[int]] = {}
        legacy_ids = {int(v) for v in raw if str(v).isdigit() and int(v) > 0}
        if legacy_ids:
            catalog = load_catalog()
            cfg = read_json(CONFIG_PATH, {})
            folders = cfg.get("pastas", {}).get(
                "subpastas", ["Principal", "Romance", "Vampiro", "Lobisomem", "Demonio"]
            )
            for anime in catalog:
                mal_id = int(anime.get("mal_id") or 0)
                if mal_id not in legacy_ids:
                    continue
                memberships: list[str] = []
                classification = anime.get("classificacao")
                approved = anime.get("pastas_aprovadas") or []
                gender = anime.get("genero_personagem", "Revisar_genero")
                if classification == "Excluido":
                    memberships.append("Excluidos")
                elif not approved:
                    memberships.append("Fora_do_escopo")
                elif gender not in {"Homem", "Mulher"}:
                    memberships.append("Revisar_genero")
                else:
                    memberships.extend(
                        f"{gender}/{folder}" for folder in approved if folder in folders
                    )
                if anime.get("idioma_original") == "unknown":
                    memberships.append("Revisar_idioma")
                for page_id in memberships:
                    migrated.setdefault(page_id, []).append(mal_id)
            migrated = {key: sorted(set(values)) for key, values in migrated.items()}
            write_json_atomic(NOT_FOUND_PATH, migrated)
        return migrated
    if not isinstance(raw, dict):
        return {}
    result: dict[str, list[int]] = {}
    for page_id, values in raw.items():
        if isinstance(values, list):
            ids = sorted({int(v) for v in values if str(v).isdigit() and int(v) > 0})
            if ids:
                result[str(page_id)] = ids
    return result


def load_deferred() -> dict[int, str]:
    """Obras temporariamente guardadas para decisão posterior, com página de origem."""
    raw = read_json(DECIDE_LATER_PATH, {})
    if not isinstance(raw, dict):
        return {}
    result: dict[int, str] = {}
    for key, value in raw.items():
        try:
            mal_id = int(key)
        except (TypeError, ValueError):
            continue
        if mal_id > 0 and isinstance(value, str):
            result[mal_id] = value
    return result


def load_seen_synopses() -> set[int]:
    """IDs dos animes cuja sinopse o usuário já revisou; estado global por obra."""
    raw = read_json(SEEN_SYNOPSIS_PATH, [])
    if not isinstance(raw, list):
        return set()
    return {int(value) for value in raw if str(value).isdigit() and int(value) > 0}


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
        ("Decidir_depois", "Decidir depois", "Decisão"),
    ]:
        pages[page_id] = {
            "id": page_id, "name": label, "group": group, "label": label
        }

    # Cada página/pasta possui sua própria subpágina de não encontrados.
    for page_id, definition in list(pages.items()):
        if page_id == "Decidir_depois":
            continue
        missing_id = f"{page_id}::Nao_encontrados"
        pages[missing_id] = {
            "id": missing_id,
            "name": "↳ Não encontrados",
            "group": definition["group"],
            "label": f'{definition["label"]} · Não encontrados',
            "parent_id": page_id,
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

    deferred = load_deferred()
    deferred_ids = set(deferred)
    catalog_by_id = {int(row.get("mal_id") or 0): row for row in catalog}
    pages["Decidir_depois"] = [catalog_by_id[mid] for mid in deferred_ids if mid in catalog_by_id]
    pages["Decidir_depois"].sort(key=chave_ordenacao_anime)

    not_found_by_page = load_not_found()
    base_page_ids = [
        page_id for page_id in definitions
        if page_id != "Decidir_depois" and not page_id.endswith("::Nao_encontrados")
    ]
    for page_id in base_page_ids:
        original_rows = pages[page_id]
        marked = set(not_found_by_page.get(page_id, []))
        missing_page_id = f"{page_id}::Nao_encontrados"
        pages[missing_page_id] = [
            row for row in original_rows
            if int(row.get("mal_id") or 0) in marked
        ]
        pages[page_id] = [
            row for row in original_rows
            if int(row.get("mal_id") or 0) not in deferred_ids
        ]
        pages[page_id] = core.filtrar_removidos_pagina(pages[page_id], page_id, removed)
        pages[page_id].sort(key=chave_ordenacao_anime)
        pages[missing_page_id].sort(key=chave_ordenacao_anime)

    for page_id in definitions:
        if page_id not in base_page_ids and not page_id.endswith("::Nao_encontrados"):
            pages[page_id] = core.filtrar_removidos_pagina(pages[page_id], page_id, removed)
            pages[page_id].sort(key=chave_ordenacao_anime)
    return pages, definitions


def serialize_anime(anime: dict[str, Any], not_found_ids: set[int] | None = None, seen_ids: set[int] | None = None) -> dict[str, Any]:
    genres_mal = anime.get("generos_mal") or []
    genres_anilist = anime.get("generos_anilist") or []
    themes = anime.get("temas_mal") or []
    demographics = anime.get("demografia_mal") or []
    return {
        "mal_id": int(anime.get("mal_id") or 0),
        "in_not_found": int(anime.get("mal_id") or 0) in (not_found_ids or set()),
        "synopsis_seen": int(anime.get("mal_id") or 0) in (seen_ids or set()),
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

    seen_ids = load_seen_synopses()
    rows.sort(key=lambda row: (int(row.get("mal_id") or 0) in seen_ids, chave_ordenacao_anime(row)))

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
    not_found_map = load_not_found()
    parent_id = definitions[page_id].get("parent_id", page_id)
    not_found_ids = set(not_found_map.get(parent_id, []))
    return jsonify({
        "page": definitions[page_id],
        "items": [serialize_anime(row, not_found_ids, seen_ids) for row in selected],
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


def normalize_title(value: Any) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()


def normalize_type(value: Any) -> str:
    raw = str(value or "").strip().casefold()
    return {"especial": "special", "tv special": "special", "film": "movie"}.get(raw, raw)


PORTUGUESE_WORDS = {
    "um", "uma", "uns", "umas", "de", "do", "da", "dos", "das", "em",
    "no", "na", "nos", "nas", "por", "para", "com", "sem", "que", "ou",
    "mas", "ao", "aos", "sua", "seu", "suas", "seus", "ele", "ela",
    "eles", "elas", "quando", "onde", "como", "mais", "tambem", "durante",
    "apos", "entre", "sobre", "pelo", "pela", "pelos", "pelas", "esta",
    "este", "estao", "foi", "sao", "tem", "tendo", "jovem", "garoto",
    "garota", "mundo", "historia", "vida", "porem", "enquanto", "porque",
    "nao", "num", "numa", "nuns", "numas", "seu", "sua", "isso", "essa",
    "esse", "essas", "esses", "aquele", "aquela", "aqueles", "aquelas",
    "ser", "sendo", "pode", "podem", "muito", "muitos", "muitas", "todo",
    "toda", "todos", "todas", "apenas", "algum", "alguma", "alguns",
    "algumas", "ate", "desde", "entao", "ja", "ainda", "mesmo", "mesma",
    "propria", "proprio", "conhece", "conhecer", "descobre", "precisa",
    "decide", "acaba", "passa", "torna", "começa", "comeca", "junto",
    "juntos", "amigo", "amigos", "familia", "pessoa", "pessoas",
}
ENGLISH_WORDS = {
    "the", "a", "an", "and", "or", "but", "of", "to", "in", "on", "at",
    "for", "with", "without", "from", "by", "as", "is", "are", "was",
    "were", "be", "been", "being", "his", "her", "their", "its", "he",
    "she", "they", "him", "them", "who", "which", "when", "where",
    "what", "while", "after", "before", "this", "that", "these", "those",
    "young", "boy", "girl", "world", "story", "life", "season", "one",
    "two", "three", "new", "old", "man", "woman", "people", "has", "have",
    "had", "will", "would", "can", "could", "may", "might", "their",
    "there", "then", "than", "into", "out", "up", "down", "from", "they",
}
SEQUEL_PLACEHOLDER = re.compile(
    r"^\s*(?:segunda|terceira|quarta|quinta|sexta)\s+temporada\s+de\b"
    r"|^\s*(?:the\s+)?(?:second|third|fourth|fifth|sixth)\s+season\s+of\b"
    r"|^\s*(?:sequel\s+to|continua[cç][aã]o\s+de|sequ[eê]ncia\s+de)\b",
    re.IGNORECASE,
)


def is_portuguese_synopsis(value: Any) -> bool:
    """Validação conservadora para evitar que textos em inglês sejam rotulados pt-BR."""
    text = str(value or "").strip()
    if len(text) < 45 or SEQUEL_PLACEHOLDER.search(text):
        return False
    raw_words = re.findall(r"[a-záàâãéêíóôõúüç]+", text.casefold())
    words = [
        "".join(char for char in unicodedata.normalize("NFKD", word)
                if not unicodedata.combining(char))
        for word in raw_words
    ]
    if len(words) < 8:
        return False

    # Palavras curtas compartilhadas entre idiomas não contam como evidência.
    ambiguous = {"a", "as", "o", "os", "e", "se", "no", "na"}
    portuguese_hits = [
        word for word in words
        if word in PORTUGUESE_WORDS and word not in ambiguous
    ]
    english_hits = [word for word in words if word in ENGLISH_WORDS]
    portuguese_score = len(portuguese_hits)
    english_score = len(english_hits)
    unique_pt_hits = len(set(portuguese_hits))
    has_pt_specific = bool(re.search(r"[ãõç]", text.casefold()))

    # Exige mais evidência do que dois termos isolados, especialmente em
    # descrições longas nas quais palavras coincidentes podem aparecer por acaso.
    minimum_hits = max(3, (len(words) + 24) // 25)
    enough_portuguese = (
        unique_pt_hits >= 3
        and portuguese_score >= minimum_hits
        and portuguese_score > english_score
        and portuguese_score / len(words) >= 0.035
    )
    return enough_portuguese or (
        has_pt_specific
        and unique_pt_hits >= 2
        and portuguese_score >= 3
        and portuguese_score > english_score
    )


def jikan_get(path: str) -> dict[str, Any] | None:
    """Consulta Jikan sob demanda; falhas não impedem as outras fontes."""
    try:
        # Jikan aplica limite de frequência; esta pausa mantém as consultas
        # sequenciais abaixo do limite usual da API.
        time.sleep(0.4)
        response = requests.get(f"https://api.jikan.moe/v4/{path.lstrip('/')}", timeout=15)
        response.raise_for_status()
        payload = response.json()
        data = payload.get("data") if isinstance(payload, dict) else None
        return data if isinstance(data, dict) else None
    except (requests.RequestException, ValueError, TypeError):
        return None


def find_first_season_mal_id(mal_id: int) -> int:
    """Segue relações explícitas de prequela e prioriza a primeira série de TV."""
    current = int(mal_id)
    first_tv_id = None
    visited = {current}
    for _ in range(8):
        try:
            time.sleep(0.4)
            response = requests.get(
                f"https://api.jikan.moe/v4/anime/{current}/relations", timeout=15
            )
            response.raise_for_status()
            payload = response.json()
            relations = payload.get("data", []) if isinstance(payload, dict) else []
        except (requests.RequestException, ValueError, TypeError):
            break
        if not isinstance(relations, list):
            relations = []
        prequels = []
        for relation in relations:
            if not isinstance(relation, dict) or str(relation.get("relation", "")).casefold() != "prequel":
                continue
            entries = relation.get("entry") or []
            prequels.extend(
                entry for entry in entries
                if isinstance(entry, dict)
                and entry.get("type") == "anime"
                and str(entry.get("mal_id", "")).isdigit()
            )
        if not prequels:
            break

        candidates = []
        for entry in prequels:
            candidate_id = int(entry["mal_id"])
            if candidate_id in visited:
                continue
            detail = jikan_get(f"anime/{candidate_id}/full") or {}
            candidates.append((candidate_id, str(detail.get("type") or "").casefold()))

        if not candidates:
            break
        # A relação Prequel é a evidência de continuidade. Entre várias
        # entradas, escolhe TV primeiro; caso não exista, segue a primeira.
        candidates.sort(key=lambda item: (0 if item[1] == "tv" else 1, item[0]))
        next_id, next_type = candidates[0]
        visited.add(next_id)
        current = next_id
        if next_type == "tv":
            first_tv_id = next_id

    return first_tv_id or current


def anime_for_mal_id(mal_id: int, fallback: dict[str, Any]) -> dict[str, Any]:
    """Monta os títulos e metadados da obra-base usando a ficha do Jikan."""
    detail = jikan_get(f"anime/{mal_id}/full") or {}
    aired = detail.get("aired") if isinstance(detail.get("aired"), dict) else {}
    aired_from = str(aired.get("from") or "")
    year = detail.get("year") or (int(aired_from[:4]) if aired_from[:4].isdigit() else None)
    return {
        **fallback,
        "mal_id": mal_id,
        "titulo_romanizado": detail.get("title") or fallback.get("titulo_romanizado"),
        "titulo_ingles": detail.get("title_english") or fallback.get("titulo_ingles"),
        "ano_temporada": year or fallback.get("ano_temporada"),
        "tipo": detail.get("type") or fallback.get("tipo"),
    }


def find_eureka_synopsis(anime: dict[str, Any]) -> dict[str, Any] | None:
    """Primeira fonte: Eureka Animes, somente quando a descrição está em português."""
    candidates = [anime.get("titulo_romanizado"), anime.get("titulo_ingles")]
    candidates = [value for value in candidates if str(value or "").strip()]
    if not candidates:
        return None
    search_title = str(candidates[0]).strip()
    wanted_titles = {normalize_title(value) for value in candidates}
    exact = []
    for query_title in candidates:
        time.sleep(2.0)
        response = requests.get(
            EUREKA_API + "/anime/search",
            params={"q": str(query_title).strip(), "per_page": 25},
            timeout=15,
        )
        response.raise_for_status()
        payload = response.json()
        results = payload.get("data", []) if isinstance(payload, dict) else []
        for item in results:
            if not isinstance(item, dict):
                continue
            available = [item.get("title"), item.get("title_english"), item.get("title_pt")]
            available.extend(item.get("title_synonyms") or [])
            if wanted_titles.intersection(normalize_title(value) for value in available if value):
                if item not in exact:
                    exact.append(item)
        if exact:
            break
    if not exact:
        return None
    year = year_of(anime)
    anime_type = normalize_type(anime.get("tipo"))

    def candidate_score(item: dict[str, Any]) -> tuple[int, int]:
        year_match = int(bool(year and item.get("year") and int(item["year"]) == year))
        type_match = int(bool(anime_type and normalize_type(item.get("type")) == anime_type))
        return (year_match, type_match)

    exact.sort(key=candidate_score, reverse=True)
    if len(exact) > 1 and candidate_score(exact[0]) == candidate_score(exact[1]):
        return None
    chosen = exact[0]
    identifier = chosen.get("id") or chosen.get("slug")
    if not identifier:
        return None
    time.sleep(2.0)
    detail_response = requests.get(f"{EUREKA_API}/anime/{identifier}", timeout=15)
    detail_response.raise_for_status()
    detail_payload = detail_response.json()
    detail = detail_payload.get("data", {}) if isinstance(detail_payload, dict) else {}
    synopsis = str(detail.get("synopsis") or "").strip()
    if not is_portuguese_synopsis(synopsis):
        return None
    slug = detail.get("slug") or chosen.get("slug")
    from datetime import datetime
    return {
        "texto": synopsis,
        "fonte": "Eureka Animes",
        "fonte_url": f"https://eurekanimes.com.br/anime/{slug}" if slug else "https://eurekanimes.com.br/",
        "titulo_fonte": detail.get("title_pt") or detail.get("title") or search_title,
        "obtido_em": datetime.now().astimezone().isoformat(timespec="seconds"),
    }


def save_synopsis_cache_entry(mal_id: int, entry: dict[str, Any]) -> None:
    """Atualiza uma única obra sem sobrescrever sinopses gravadas por outra requisição."""
    with SYNOPSIS_CACHE_LOCK:
        cache = read_json(SYNOPSIS_CACHE_PATH, {})
        if not isinstance(cache, dict):
            cache = {}
        cache[str(mal_id)] = entry
        write_json_atomic(SYNOPSIS_CACHE_PATH, cache)


def process_synopsis_queue() -> None:
    """Busca sinopses do Eureka em sequência e persiste cada obra antes da próxima."""
    pages, definitions = build_page_rows()
    page_ids = [key for key in definitions if not key.endswith("::Nao_encontrados") and key != "Decidir_depois"]
    visited: set[int] = set()
    for page_id in page_ids:
        for anime in pages.get(page_id, []):
            mal_id = int(anime.get("mal_id") or 0)
            if mal_id <= 0 or mal_id in visited:
                continue
            visited.add(mal_id)
            cache = read_json(SYNOPSIS_CACHE_PATH, {})
            if not isinstance(cache, dict):
                cache = {}
            cached = cache.get(str(mal_id))
            if isinstance(cached, dict) and (
                cached.get("status") == "nao_encontrada"
                or (cached.get("texto") and cached.get("fonte") in {"Eureka Animes", "Sinopse adicionada manualmente"})
            ):
                continue
            save_synopsis_cache_entry(mal_id, {"mal_id": mal_id, "status": "buscando", "fonte": "Eureka Animes"})
            try:
                result = find_eureka_synopsis(anime)
                if result:
                    result.update({"mal_id": mal_id, "idioma": "pt-BR", "status": "encontrada"})
                    save_synopsis_cache_entry(mal_id, result)
                else:
                    save_synopsis_cache_entry(mal_id, {"mal_id": mal_id, "status": "nao_encontrada", "fonte": "Eureka Animes"})
            except (requests.RequestException, ValueError, TypeError) as error:
                save_synopsis_cache_entry(mal_id, {"mal_id": mal_id, "status": "pendente", "erro": str(error)})
            time.sleep(3.0)


def start_synopsis_worker() -> None:
    global SYNOPSIS_WORKER_STARTED
    with SYNOPSIS_WORKER_LOCK:
        if SYNOPSIS_WORKER_STARTED:
            return
        SYNOPSIS_WORKER_STARTED = True
    threading.Thread(target=process_synopsis_queue, name="eureka-synopsis-worker", daemon=True).start()


@app.before_request
def ensure_synopsis_worker() -> None:
    start_synopsis_worker()


def find_anilist_synopsis(mal_id: int) -> dict[str, Any] | None:
    """Segunda fonte: descrição do AniList, somente se estiver em português."""
    query = """
    query ($malId: Int) {
      Media(idMal: $malId, type: ANIME) {
        id
        title { romaji english }
        description(asHtml: false)
      }
    }
    """
    try:
        response = requests.post(
            "https://graphql.anilist.co",
            json={"query": query, "variables": {"malId": mal_id}},
            timeout=20,
        )
        response.raise_for_status()
        payload = response.json()
        media = (payload.get("data") or {}).get("Media") or {}
        synopsis = str(media.get("description") or "").strip()
        if not is_portuguese_synopsis(synopsis):
            return None
        from datetime import datetime
        return {
            "texto_pt": synopsis,
            "fonte": "AniList",
            "fonte_url": f"https://anilist.co/anime/{media.get('id')}" if media.get("id") else "https://anilist.co/",
            "titulo_fonte": (media.get("title") or {}).get("romaji") or "",
            "obtido_em": datetime.now().astimezone().isoformat(timespec="seconds"),
        }
    except (requests.RequestException, ValueError, TypeError):
        return None


def find_kitsu_synopsis(anime: dict[str, Any]) -> dict[str, Any] | None:
    """Fonte complementar gratuita: Kitsu, com título/ano/tipo validados."""
    titles = [
        str(value).strip()
        for value in (anime.get("titulo_romanizado"), anime.get("titulo_ingles"))
        if str(value or "").strip()
    ]
    if not titles:
        return None

    anime_type = normalize_type(anime.get("tipo"))
    type_map = {
        "tv": {"tv"},
        "ona": {"ona"},
        "ova": {"ova"},
        "movie": {"movie"},
        "special": {"special"},
    }
    expected_types = type_map.get(anime_type)
    year = year_of(anime)
    candidates: dict[str, dict[str, Any]] = {}

    for title in dict.fromkeys(titles):
        try:
            response = requests.get(
                "https://kitsu.io/api/edge/anime",
                params={"filter[text]": title, "page[limit]": 20},
                headers={"Accept": "application/vnd.api+json"},
                timeout=20,
            )
            response.raise_for_status()
            payload = response.json()
            data = payload.get("data", []) if isinstance(payload, dict) else []
        except (requests.RequestException, ValueError, TypeError):
            continue

        for item in data if isinstance(data, list) else []:
            if not isinstance(item, dict) or not item.get("id"):
                continue
            attributes = item.get("attributes") or {}
            available = [
                attributes.get("canonicalTitle"),
                *(attributes.get("titles") or {}).values(),
            ]
            if not {
                normalize_title(value) for value in available if value
            }.intersection(normalize_title(value) for value in titles):
                continue

            subtype = normalize_type(attributes.get("subtype"))
            if expected_types and subtype not in expected_types:
                continue
            start_date = str(attributes.get("startDate") or "")
            result_year = int(start_date[:4]) if re.match(r"^\d{4}", start_date) else None
            if year and result_year != year:
                continue
            candidates[str(item["id"])] = attributes

    if len(candidates) != 1:
        return None

    kitsu_id, attributes = next(iter(candidates.items()))
    synopsis = str(attributes.get("synopsis") or "").strip()
    if not is_portuguese_synopsis(synopsis):
        return None

    from datetime import datetime
    return {
        "texto": synopsis,
        "fonte": "Kitsu",
        "fonte_url": f"https://kitsu.io/anime/{kitsu_id}",
        "titulo_fonte": attributes.get("canonicalTitle") or "",
        "obtido_em": datetime.now().astimezone().isoformat(timespec="seconds"),
    }


def find_jikan_synopsis(mal_id: int) -> dict[str, Any] | None:
    """Terceira fonte: sinopse da ficha MAL via Jikan, sem aceitar inglês."""
    detail = jikan_get(f"anime/{mal_id}/full") or {}
    synopsis = str(detail.get("synopsis") or "").strip()
    if not is_portuguese_synopsis(synopsis):
        return None
    from datetime import datetime
    return {
        "texto_pt": synopsis,
        "fonte": "MyAnimeList (Jikan)",
        "fonte_url": f"https://myanimelist.net/anime/{mal_id}",
        "titulo_fonte": detail.get("title") or "",
        "obtido_em": datetime.now().astimezone().isoformat(timespec="seconds"),
    }


def find_tmdb_synopsis(anime: dict[str, Any]) -> dict[str, Any] | None:
    """Busca sinopse pt-BR no TMDB com correspondência exata de título e ano."""
    token = os.environ.get("TMDB_API_TOKEN", "").strip()
    if not token:
        return None

    anime_type = str(anime.get("tipo") or "").casefold()
    media_type = "movie" if anime_type in {"movie", "film", "filme"} else "tv"
    year = year_of(anime)
    titles = [
        anime.get("titulo_romanizado"),
        anime.get("titulo_ingles"),
    ]
    titles = list(dict.fromkeys(
        str(value).strip() for value in titles if str(value or "").strip()
    ))
    if not titles:
        return None

    headers = {
        "Authorization": f"Bearer {token}",
        "accept": "application/json",
    }
    candidates: dict[int, dict[str, Any]] = {}
    for title in titles:
        try:
            response = requests.get(
                f"{TMDB_API}/search/{media_type}",
                params={
                    "query": title,
                    "language": "en-US",
                    **({"first_air_date_year": year} if year and media_type == "tv" else {}),
                    **({"year": year} if year and media_type == "movie" else {}),
                    "include_adult": "false",
                },
                headers=headers,
                timeout=20,
            )
            response.raise_for_status()
            results = response.json().get("results", [])
        except (requests.RequestException, ValueError, TypeError, AttributeError):
            continue

        for item in results if isinstance(results, list) else []:
            if not isinstance(item, dict) or not item.get("id"):
                continue
            name_fields = (
                [item.get("name"), item.get("original_name")]
                if media_type == "tv"
                else [item.get("title"), item.get("original_title")]
            )
            normalized_names = {
                normalize_title(value) for value in name_fields if value
            }
            if not normalized_names.intersection(normalize_title(t) for t in titles):
                continue

            date_field = "first_air_date" if media_type == "tv" else "release_date"
            date_text = str(item.get(date_field) or "")
            result_year = int(date_text[:4]) if re.match(r"^\d{4}", date_text) else None
            if year and result_year != year:
                continue
            candidates[int(item["id"])] = item

    # Mais de um registro exato no mesmo ano é ambíguo: não arrisca associação.
    if len(candidates) != 1:
        return None

    tmdb_id, match = next(iter(candidates.items()))
    try:
        translations_response = requests.get(
            f"{TMDB_API}/{media_type}/{tmdb_id}/translations",
            headers=headers,
            timeout=20,
        )
        translations_response.raise_for_status()
        translations = translations_response.json().get("translations", [])
    except (requests.RequestException, ValueError, TypeError, AttributeError):
        return None

    synopsis = ""
    for translation in translations if isinstance(translations, list) else []:
        if (
            str(translation.get("iso_639_1") or "").casefold() == "pt"
            and str(translation.get("iso_3166_1") or "").upper() == "BR"
        ):
            data = translation.get("data") or {}
            synopsis = str(data.get("overview") or "").strip()
            if synopsis:
                break

    if not is_portuguese_synopsis(synopsis):
        return None

    from datetime import datetime
    return {
        "texto": synopsis,
        "fonte": "TMDB",
        "fonte_url": f"https://www.themoviedb.org/{media_type}/{tmdb_id}",
        "titulo_fonte": match.get("name") or match.get("title") or "",
        "obtido_em": datetime.now().astimezone().isoformat(timespec="seconds"),
    }


def find_dataandapis_synopsis(anime: dict[str, Any], mal_id: int) -> dict[str, Any] | None:
    """Fonte opcional: catálogo Data & APIs; exige correspondência exata pelo MAL ID."""
    api_key = os.environ.get("DATAANDAPIS_API_KEY", "").strip()
    if not api_key:
        return None

    headers = {"X-Api-Key": api_key}
    titles = [anime.get("titulo_romanizado"), anime.get("titulo_ingles")]
    for title in dict.fromkeys(str(value).strip() for value in titles if str(value or "").strip()):
        try:
            response = requests.get(
                DATAANDAPIS_API,
                params={"q": title, "lang": "pt", "page": 1, "pageSize": 50},
                headers=headers,
                timeout=20,
            )
            response.raise_for_status()
            payload = response.json()
            items = payload.get("items", []) if isinstance(payload, dict) else []
        except (requests.RequestException, ValueError, TypeError):
            continue

        match = None
        for item in items if isinstance(items, list) else []:
            ids = item.get("ids") if isinstance(item, dict) else {}
            if not isinstance(ids, dict):
                continue
            try:
                if int(ids.get("myanimelist") or 0) == int(mal_id):
                    match = item
                    break
            except (TypeError, ValueError):
                continue
        if not match or not match.get("animeId"):
            continue

        try:
            detail_response = requests.get(
                f"{DATAANDAPIS_API}/{int(match['animeId'])}",
                params={"lang": "pt"},
                headers=headers,
                timeout=20,
            )
            detail_response.raise_for_status()
            detail = detail_response.json()
        except (requests.RequestException, ValueError, TypeError):
            continue

        synopsis = str(detail.get("description") or "").strip()
        locale = str(detail.get("locale") or "").casefold().replace("-", "_")
        translated = detail.get("descriptionTranslated") is True or locale.startswith("pt")
        if not synopsis or not translated or not is_portuguese_synopsis(synopsis):
            continue

        from datetime import datetime
        return {
            "texto": synopsis,
            "fonte": "Data & APIs (tradução automática)",
            "fonte_url": f"https://dataandapis.com/pt/apis/anime",
            "titulo_fonte": detail.get("name") or title,
            "obtido_em": datetime.now().astimezone().isoformat(timespec="seconds"),
        }
    return None


def find_english_synopsis(mal_id: int) -> dict[str, Any] | None:
    """Último recurso: mantém a sinopse original em inglês, sem traduzi-la."""
    detail = jikan_get(f"anime/{mal_id}/full") or {}
    synopsis = str(detail.get("synopsis") or "").strip()
    if len(synopsis) < 35 or is_portuguese_synopsis(synopsis):
        return None
    from datetime import datetime
    return {
        "texto": synopsis,
        "fonte": "MyAnimeList (Jikan)",
        "fonte_url": f"https://myanimelist.net/anime/{mal_id}",
        "titulo_fonte": detail.get("title") or "",
        "obtido_em": datetime.now().astimezone().isoformat(timespec="seconds"),
        "idioma": "en",
    }


def find_synopsis_with_fallback(anime: dict[str, Any], source_mal_id: int) -> dict[str, Any] | None:
    """Prioriza sinopses em português; se não houver, mantém o original em inglês."""
    source_anime = anime_for_mal_id(source_mal_id, anime) if source_mal_id != int(anime.get("mal_id") or 0) else anime
    attempts = (
        lambda: find_eureka_synopsis(source_anime),
        lambda: find_tmdb_synopsis(source_anime),
        lambda: find_dataandapis_synopsis(source_anime, source_mal_id),
        lambda: find_anilist_synopsis(source_mal_id),
        lambda: find_kitsu_synopsis(source_anime),
        lambda: find_jikan_synopsis(source_mal_id),
    )
    for attempt in attempts:
        try:
            result = attempt()
        except (requests.RequestException, ValueError, TypeError):
            result = None
        if result and is_portuguese_synopsis(result.get("texto") or result.get("texto_pt")):
            result["texto"] = result.get("texto") or result.get("texto_pt")
            result["mal_id_sinopse"] = source_mal_id
            result["titulo_sinopse"] = source_anime.get("titulo_romanizado") or ""
            return result
    return find_english_synopsis(source_mal_id)


@app.post("/api/decidir-depois")
def api_decidir_depois():
    data = request.get_json(silent=True) or {}
    try:
        mal_id = int(data.get("mal_id"))
    except (TypeError, ValueError):
        return jsonify({"error": "ID de anime inválido."}), 400
    action = str(data.get("action") or "add").casefold()
    deferred = load_deferred()
    if not any(int(row.get("mal_id") or 0) == mal_id for row in load_catalog()):
        return jsonify({"error": "Anime não encontrado no catálogo."}), 404
    if action == "add":
        page_id = str(data.get("page_id") or "")
        pages, definitions = build_page_rows()
        if page_id not in definitions or page_id == "Decidir_depois" or page_id.endswith("::Nao_encontrados"):
            return jsonify({"error": "Página de origem inválida."}), 400
        if not any(int(row.get("mal_id") or 0) == mal_id for row in pages.get(page_id, [])):
            return jsonify({"error": "Este anime não pertence à página atual."}), 404
        deferred[mal_id] = page_id
    elif action == "remove":
        if mal_id not in deferred:
            return jsonify({"error": "Anime não está na lista Decidir depois."}), 404
        deferred.pop(mal_id, None)
    else:
        return jsonify({"error": "Ação inválida."}), 400
    write_json_atomic(DECIDE_LATER_PATH, {str(key): value for key, value in deferred.items()})
    return jsonify({"ok": True, "mal_id": mal_id, "deferred": mal_id in deferred})


@app.post("/api/nao-encontrados")
def api_not_found():
    data = request.get_json(silent=True) or {}
    try:
        mal_id = int(data.get("mal_id"))
    except (TypeError, ValueError):
        return jsonify({"error": "ID de anime inválido."}), 400
    if mal_id <= 0:
        return jsonify({"error": "ID de anime inválido."}), 400

    catalog = load_catalog()
    if not any(int(row.get("mal_id") or 0) == mal_id for row in catalog):
        return jsonify({"error": "Anime não encontrado no catálogo."}), 404

    page_id = str(data.get("page_id") or "")
    action = str(data.get("action") or "add").casefold()
    if action not in {"add", "remove"}:
        return jsonify({"error": "Ação inválida."}), 400

    pages, definitions = build_page_rows()
    if page_id not in definitions or page_id.endswith("::Nao_encontrados"):
        return jsonify({"error": "Página inválida."}), 400
    if not any(int(row.get("mal_id") or 0) == mal_id for row in pages.get(page_id, [])):
        return jsonify({"error": "Este anime não pertence a esta página."}), 404

    mapping = load_not_found()
    ids = set(mapping.get(page_id, []))
    if action == "add":
        ids.add(mal_id)
    else:
        ids.discard(mal_id)
    if ids:
        mapping[page_id] = sorted(ids)
    else:
        mapping.pop(page_id, None)
    write_json_atomic(NOT_FOUND_PATH, mapping)
    return jsonify({
        "ok": True,
        "mal_id": mal_id,
        "page_id": page_id,
        "in_not_found": mal_id in ids,
        "count": len(ids),
    })


@app.post("/api/sinopses-vistas")
def api_seen_synopses():
    data = request.get_json(silent=True) or {}
    action = str(data.get("action") or "toggle").casefold()
    seen_ids = load_seen_synopses()

    if action == "toggle":
        try:
            mal_id = int(data.get("mal_id"))
        except (TypeError, ValueError):
            return jsonify({"error": "ID de anime inválido."}), 400
        if mal_id <= 0 or not any(int(row.get("mal_id") or 0) == mal_id for row in load_catalog()):
            return jsonify({"error": "Anime não encontrado no catálogo."}), 404
        if mal_id in seen_ids:
            seen_ids.remove(mal_id)
        else:
            seen_ids.add(mal_id)
        write_json_atomic(SEEN_SYNOPSIS_PATH, sorted(seen_ids))
        return jsonify({"ok": True, "mal_id": mal_id, "synopsis_seen": mal_id in seen_ids})

    if action == "mark_filtered":
        page_id = str(data.get("page_id") or "")
        pages, definitions = build_page_rows()
        if page_id not in definitions:
            return jsonify({"error": "Página inválida."}), 400
        rows = pages[page_id]
        year_text = str(data.get("year") or "todos")
        if year_text != "todos":
            try:
                selected_year = int(year_text)
            except ValueError:
                return jsonify({"error": "Ano inválido."}), 400
            rows = [row for row in rows if year_of(row) == selected_year]
        query = str(data.get("q") or "").strip().casefold()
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
        ids = {int(row.get("mal_id") or 0) for row in rows if int(row.get("mal_id") or 0) > 0}
        before = len(seen_ids)
        seen_ids.update(ids)
        write_json_atomic(SEEN_SYNOPSIS_PATH, sorted(seen_ids))
        return jsonify({"ok": True, "marked": len(seen_ids) - before, "matched": len(ids), "total_seen": len(seen_ids)})

    return jsonify({"error": "Ação inválida."}), 400


@app.get("/api/animes/<int:mal_id>/sinopse")
def api_synopsis(mal_id: int):
    if not any(int(row.get("mal_id") or 0) == mal_id for row in load_catalog()):
        return jsonify({"error": "Anime não encontrado no catálogo."}), 404
    cache = read_json(SYNOPSIS_CACHE_PATH, {})
    cached = cache.get(str(mal_id), {}) if isinstance(cache, dict) else {}
    if isinstance(cached, dict) and cached.get("texto") and cached.get("fonte") in {"Eureka Animes", "Sinopse adicionada manualmente"}:
        return jsonify({**cached, "status": "encontrada"})
    if isinstance(cached, dict) and cached.get("status") == "nao_encontrada":
        return jsonify({"status": "nao_encontrada"})
    return jsonify({"status": "pendente"}), 202


@app.post("/api/animes/<int:mal_id>/sinopse")
def api_save_manual_synopsis(mal_id: int):
    data = request.get_json(silent=True) or {}
    synopsis = str(data.get("texto") or "").strip()
    if len(synopsis) < 30:
        return jsonify({"error": "A sinopse precisa ter pelo menos 30 caracteres."}), 400
    if not any(int(row.get("mal_id") or 0) == mal_id for row in load_catalog()):
        return jsonify({"error": "Anime não encontrado no catálogo."}), 404
    cache = read_json(SYNOPSIS_CACHE_PATH, {})
    if not isinstance(cache, dict):
        cache = {}
    from datetime import datetime
    result = {"mal_id": mal_id, "texto": synopsis, "fonte": "Sinopse adicionada manualmente", "fonte_url": "", "idioma": "pt-BR", "status": "encontrada", "obtido_em": datetime.now().astimezone().isoformat(timespec="seconds")}
    save_synopsis_cache_entry(mal_id, result)
    return jsonify(result)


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
