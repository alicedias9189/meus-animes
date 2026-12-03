from __future__ import annotations

import json
from pathlib import Path

from web import app as web_app


def sample_anime(
    mal_id: int,
    title: str,
    *,
    gender: str = "Homem",
    approved: list[str] | None = None,
    classification: str = "Principal",
    language: str = "ja",
    year: int = 2010,
):
    return {
        "mal_id": mal_id,
        "titulo_romanizado": title,
        "titulo_ingles": title + " English",
        "ano_temporada": f"{year} fall",
        "temporada": "fall",
        "tipo": "TV",
        "generos_mal": ["Action", "Fantasy"],
        "generos_anilist": ["Adventure"],
        "temas_mal": ["Dungeon"],
        "demografia_mal": ["Shounen"],
        "idioma_original": language,
        "pais_origem": "JP",
        "tipo_animacao_origem": "anime_japones",
        "classificacao": classification,
        "pastas_aprovadas": approved if approved is not None else ["Principal"],
        "genero_personagem": gender,
        "url_mal": f"https://myanimelist.net/anime/{mal_id}",
        "url_anilist": "",
    }


def setup_web_paths(monkeypatch, tmp_path: Path, catalog: list[dict]):
    catalog_path = tmp_path / "catalogo_animes.json"
    removed_path = tmp_path / "removidos_paginas.json"
    catalog_path.write_text(json.dumps(catalog), encoding="utf-8")
    monkeypatch.setattr(web_app, "CATALOG_JSON", catalog_path)
    monkeypatch.setattr(web_app, "REMOVED_PAGES_PATH", removed_path)
    return catalog_path, removed_path


def test_build_pages_respects_classification_and_page_specific_removals():
    shared = sample_anime(
        101, "Anime compartilhado",
        approved=["Principal", "Vampiro"],
    )
    female = sample_anime(102, "Anime feminino", gender="Mulher")
    pages, _ = web_app.build_page_rows(
        [shared, female],
        {"Homem/Principal": [101]},
    )

    assert [row["mal_id"] for row in pages["Homem/Principal"]] == []
    assert [row["mal_id"] for row in pages["Homem/Vampiro"]] == [101]
    assert [row["mal_id"] for row in pages["Mulher/Principal"]] == [102]


def test_remove_endpoint_persists_only_for_the_selected_page(monkeypatch, tmp_path):
    shared = sample_anime(
        201, "Anime para remover",
        approved=["Principal", "Vampiro"],
    )
    setup_web_paths(monkeypatch, tmp_path, [shared])
    web_app.app.config.update(TESTING=True)
    client = web_app.app.test_client()

    response = client.post(
        "/api/remove",
        json={"page_id": "Homem/Principal", "mal_id": 201},
    )

    assert response.status_code == 200
    saved = json.loads(web_app.REMOVED_PAGES_PATH.read_text(encoding="utf-8"))
    assert saved == {"Homem/Principal": [201]}

    pages, _ = web_app.build_page_rows()
    assert pages["Homem/Principal"] == []
    assert [row["mal_id"] for row in pages["Homem/Vampiro"]] == [201]


def test_remove_endpoint_rejects_anime_not_in_selected_page(monkeypatch, tmp_path):
    anime = sample_anime(301, "Anime presente")
    setup_web_paths(monkeypatch, tmp_path, [anime])
    web_app.app.config.update(TESTING=True)
    client = web_app.app.test_client()

    response = client.post(
        "/api/remove",
        json={"page_id": "Mulher/Principal", "mal_id": 301},
    )

    assert response.status_code == 404
    assert not web_app.REMOVED_PAGES_PATH.exists()


def test_anime_api_searches_and_filters_by_year(monkeypatch, tmp_path):
    catalog = [
        sample_anime(401, "Fantasia de 2010", year=2010),
        sample_anime(402, "Aventura de 2011", year=2011),
    ]
    setup_web_paths(monkeypatch, tmp_path, catalog)
    web_app.app.config.update(TESTING=True)
    client = web_app.app.test_client()

    response = client.get(
        "/api/animes?page_id=Homem/Principal&year=2011&q=Aventura"
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["total"] == 1
    assert payload["items"][0]["mal_id"] == 402



def test_web_type_sorting_places_tv_ona_ova_special_movie_in_order():
    rows = [
        {"tipo": "Movie", "ano_temporada": "2025 fall", "titulo_romanizado": "Movie"},
        {"tipo": "Special", "ano_temporada": "2024 fall", "titulo_romanizado": "Special"},
        {"tipo": "OVA", "ano_temporada": "2023 fall", "titulo_romanizado": "OVA"},
        {"tipo": "ONA", "ano_temporada": "2022 fall", "titulo_romanizado": "ONA"},
        {"tipo": "TV", "ano_temporada": "2021 fall", "titulo_romanizado": "TV"},
    ]
    ordered = sorted(rows, key=web_app.chave_ordenacao_anime)
    assert [row["tipo"] for row in ordered] == ["TV", "ONA", "OVA", "Special", "Movie"]


def test_web_type_sorting_keeps_year_descending_inside_each_type():
    rows = [
        {"tipo": "TV", "ano_temporada": "2020 fall", "titulo_romanizado": "Older"},
        {"tipo": "TV", "ano_temporada": "2024 fall", "titulo_romanizado": "Newer"},
    ]
    ordered = sorted(rows, key=web_app.chave_ordenacao_anime)
    assert [row["titulo_romanizado"] for row in ordered] == ["Newer", "Older"]


def test_web_type_sorting_accepts_portuguese_and_tv_special_aliases():
    rows = [
        {"tipo": "Movie", "ano_temporada": "2022 fall", "titulo_romanizado": "Movie"},
        {"tipo": "Especial", "ano_temporada": "2023 fall", "titulo_romanizado": "Especial"},
        {"tipo": "TV Special", "ano_temporada": "2024 fall", "titulo_romanizado": "TV special"},
    ]
    ordered = sorted(rows, key=web_app.chave_ordenacao_anime)
    assert [row["titulo_romanizado"] for row in ordered] == ["TV special", "Especial", "Movie"]
