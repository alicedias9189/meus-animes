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
    monkeypatch.setattr(web_app, "NOT_FOUND_PATH", tmp_path / "animes_nao_encontrados.json")
    monkeypatch.setattr(web_app, "DECIDE_LATER_PATH", tmp_path / "animes_decidir_depois.json")
    monkeypatch.setattr(web_app, "SEEN_SYNOPSIS_PATH", tmp_path / "animes_sinopses_vistas.json")
    monkeypatch.setattr(web_app, "SYNOPSIS_CACHE_PATH", tmp_path / "sinopses_pt.json")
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

def test_synopsis_endpoint_returns_only_saved_eureka_or_manual_text(monkeypatch, tmp_path):
    anime = sample_anime(901, "Sousou no Frieren", year=2023)
    setup_web_paths(monkeypatch, tmp_path, [anime])
    cache_path = tmp_path / "sinopses_pt.json"
    cache_path.write_text(json.dumps({
        "901": {
            "mal_id": 901,
            "texto": "Uma elfa maga inicia uma nova jornada após o fim da aventura.",
            "fonte": "Eureka Animes",
            "idioma": "pt-BR",
            "status": "encontrada",
        }
    }), encoding="utf-8")
    web_app.app.config.update(TESTING=True)
    response = web_app.app.test_client().get("/api/animes/901/sinopse")
    assert response.status_code == 200
    assert response.get_json()["fonte"] == "Eureka Animes"
    assert response.get_json()["status"] == "encontrada"


def test_synopsis_endpoint_reports_pending_without_other_source_fallback(monkeypatch, tmp_path):
    anime = sample_anime(902, "Titulo sem sinopse")
    setup_web_paths(monkeypatch, tmp_path, [anime])
    web_app.app.config.update(TESTING=True)
    response = web_app.app.test_client().get("/api/animes/902/sinopse")
    assert response.status_code == 202
    assert response.get_json()["status"] == "pendente"


def test_manual_synopsis_is_saved_and_returned(monkeypatch, tmp_path):
    anime = sample_anime(903, "Anime com sinopse manual")
    setup_web_paths(monkeypatch, tmp_path, [anime])
    web_app.app.config.update(TESTING=True)
    client = web_app.app.test_client()
    synopsis = (
        "Uma jovem aventureira descobre um poder raro e parte em uma jornada "
        "para proteger seus amigos e conhecer um mundo desconhecido."
    )
    saved = client.post("/api/animes/903/sinopse", json={"texto": synopsis})
    loaded = client.get("/api/animes/903/sinopse")
    assert saved.status_code == 200
    assert saved.get_json()["fonte"] == "Sinopse adicionada manualmente"
    assert loaded.status_code == 200
    assert loaded.get_json()["texto"] == synopsis


def test_decide_later_moves_anime_and_can_restore_it(monkeypatch, tmp_path):
    anime = sample_anime(904, "Anime para decidir depois")
    setup_web_paths(monkeypatch, tmp_path, [anime])
    web_app.app.config.update(TESTING=True)
    client = web_app.app.test_client()
    moved = client.post("/api/decidir-depois", json={"page_id": "Homem/Principal", "mal_id": 904, "action": "add"})
    pages, _ = web_app.build_page_rows()
    assert moved.status_code == 200
    assert pages["Homem/Principal"] == []
    assert [row["mal_id"] for row in pages["Decidir_depois"]] == [904]
    restored = client.post("/api/decidir-depois", json={"page_id": "Decidir_depois", "mal_id": 904, "action": "remove"})
    pages, _ = web_app.build_page_rows()
    assert restored.status_code == 200
    assert [row["mal_id"] for row in pages["Homem/Principal"]] == [904]
    assert pages["Decidir_depois"] == []


def test_not_found_list_survives_page_removal(monkeypatch, tmp_path):
    anime = sample_anime(905, "Anime sem sinopse")
    setup_web_paths(monkeypatch, tmp_path, [anime])
    web_app.NOT_FOUND_PATH.write_text(json.dumps({"Homem/Principal": [905]}), encoding="utf-8")
    pages, _ = web_app.build_page_rows([anime], {"Homem/Principal": [905]})
    assert pages["Homem/Principal"] == []
    assert [row["mal_id"] for row in pages["Homem/Principal::Nao_encontrados"]] == [905]
