from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import meus_animes as app

CFG = app.load_json(ROOT / "config" / "taxonomia.json", {})


def make_anime(genres=None, tags=None, language="ja", gender="Homem"):
    return {
        "mal_id": 1, "titulo_romanizado": "Teste",
        "generos_mal": genres if genres is not None else ["Action", "Fantasy"],
        "temas_mal": [], "demografia_mal": [], "generos_anilist": [],
        "tags_anilist": [
            dict(t) if isinstance(t, dict)
            else {"nome": t, "categoria": "Theme", "adulto": False}
            for t in (tags or [])
        ],
        "idioma_original": language, "classificacao_etaria": "PG-13",
        "genero_personagem": gender, "override": {}
    }


def test_chinese_original_is_excluded():
    result = app.avaliar_anime(make_anime(language="zh"), CFG)
    assert result["classificacao"] == "Excluido"
    assert "audio_original_chines" in result["motivos_exclusao"]


def test_romance_primary_gets_romance_folder():
    assert app.avaliar_anime(make_anime(genres=["Romance", "Fantasy"]), CFG)["classificacao"] == "Romance"


def test_secondary_romance_is_excluded():
    result = app.avaliar_anime(make_anime(genres=["Action", "Romance"]), CFG)
    assert result["classificacao"] == "Excluido"
    assert "romance_nao_e_genero_principal" in result["motivos_exclusao"]


def test_female_idols_tag_is_a_global_exclusion():
    result = app.avaliar_anime(make_anime(tags=["Idols (Female)"]), CFG)
    assert result["classificacao"] == "Excluido"
    assert any("idols (female)" in reason.lower() for reason in result["motivos_exclusao"])


def test_selective_exclusion_reclassifies_matching_nonexcluded_titles_only():
    selected = make_anime(tags=["Idols (Female)"])
    selected["classificacao"] = "Principal"
    already_excluded = make_anime(tags=["Idols (Female)"])
    already_excluded["classificacao"] = "Excluido"
    unrelated = make_anime(tags=["Magic"])
    unrelated["classificacao"] = "Principal"

    assert app.deve_reclassificar_anime(selected, "exclusoes", ["Idols (Female)"])
    assert not app.deve_reclassificar_anime(already_excluded, "exclusoes", ["Idols (Female)"])
    assert not app.deve_reclassificar_anime(unrelated, "exclusoes", ["Idols (Female)"])


def test_approval_mode_skips_gender_and_language_review_queues():
    eligible_oos = {
        "classificacao": "Fora_do_escopo",
        "genero_personagem": "Homem",
        "idioma_original": "ja",
    }
    gender_review = {
        "classificacao": "Principal",
        "genero_personagem": "Revisar_genero",
        "idioma_original": "ja",
    }
    language_review = {
        "classificacao": "Fora_do_escopo",
        "genero_personagem": "Mulher",
        "idioma_original": "unknown",
    }
    approved = {
        "classificacao": "Principal",
        "genero_personagem": "Homem",
        "idioma_original": "ja",
    }
    excluded = {
        "classificacao": "Excluido",
        "genero_personagem": "Homem",
        "idioma_original": "ja",
    }

    assert app.deve_reclassificar_anime(eligible_oos, "aprovacao")
    assert not app.deve_reclassificar_anime(gender_review, "aprovacao")
    assert not app.deve_reclassificar_anime(language_review, "aprovacao")
    assert not app.deve_reclassificar_anime(approved, "aprovacao")
    assert not app.deve_reclassificar_anime(excluded, "aprovacao")


def test_gender_mode_selects_gender_review_and_explicit_ids():
    review = {"mal_id": 12, "genero_personagem": "Revisar_genero"}
    confirmed = {"mal_id": 13, "genero_personagem": "Homem"}
    assert app.deve_reclassificar_anime(review, "genero")
    assert not app.deve_reclassificar_anime(confirmed, "genero")
    assert app.deve_reclassificar_anime(confirmed, "genero", mal_ids={13})


def test_language_mode_selects_unknown_language_and_explicit_ids():
    unknown = {"mal_id": 22, "idioma_original": "unknown"}
    known = {"mal_id": 23, "idioma_original": "ja"}
    assert app.deve_reclassificar_anime(unknown, "idioma")
    assert not app.deve_reclassificar_anime(known, "idioma")
    assert app.deve_reclassificar_anime(known, "idioma", mal_ids={23})


def test_complete_mode_selects_every_record():
    for item in [
        {"classificacao": "Excluido"},
        {"classificacao": "Fora_do_escopo"},
        {"classificacao": "Principal", "genero_personagem": "Revisar_genero"},
    ]:
        assert app.deve_reclassificar_anime(item, "completa")


def test_revenge_tag_excludes_otherwise_eligible_anime():
    for tag in ["Revenge", "Vingança", "Vinganca"]:
        result = app.avaliar_anime(make_anime(tags=[tag]), CFG)
        assert result["classificacao"] == "Excluido", tag
        assert any(
            "revenge" in reason.lower() or "vingan" in reason.lower()
            for reason in result["motivos_exclusao"]
        ), tag


def test_revenge_in_mal_theme_excludes_anime():
    anime = make_anime()
    anime["temas_mal"] = ["Revenge"]
    result = app.avaliar_anime(anime, CFG)
    assert result["classificacao"] == "Excluido"


def test_comedy_does_not_exclude_otherwise_eligible_anime():
    result = app.avaliar_anime(make_anime(genres=["Action", "Comedy", "Fantasy"]), CFG)
    assert result["classificacao"] == "Principal"
    assert "comedia_em_genero_mal" not in result["motivos_exclusao"]


def test_drama_is_a_desired_main_genre():
    result = app.avaliar_anime(make_anime(genres=["Drama"]), CFG)
    assert result["classificacao"] == "Principal"
    assert "Drama" in result["categorias_desejadas_encontradas"]


def test_school_tag_does_not_exclude_an_otherwise_eligible_anime():
    result = app.avaliar_anime(make_anime(tags=["School"]), CFG)
    assert result["classificacao"] == "Principal"
    assert not any(m.startswith("escolar:") for m in result["motivos_exclusao"])


def test_school_tag_alone_is_out_of_scope_not_excluded():
    result = app.avaliar_anime(make_anime(genres=[], tags=["School"]), CFG)
    assert result["classificacao"] == "Fora_do_escopo"
    assert result["motivos_exclusao"] == []


def test_school_is_not_in_global_exclusions():
    blocked = [app.normalizar(x) for x in CFG["classificacao"]["excluir_generos_e_temas"]]
    out_of_scope = [app.normalizar(x) for x in CFG["classificacao"]["categorias_fora_do_escopo"]]
    assert "school" not in blocked
    assert "school life" not in blocked
    assert "escolar" not in blocked
    assert "school" not in out_of_scope


def test_other_global_exclusions_still_apply_with_school_tag():
    result = app.avaliar_anime(make_anime(tags=["School", "Gore"]), CFG)
    assert result["classificacao"] == "Excluido"
    assert any("gore" in m.lower() for m in result["motivos_exclusao"])


def test_gore_anilist_tag_below_50_percent_does_not_exclude():
    result = app.avaliar_anime(
        make_anime(tags=[{"nome": "Gore", "categoria": "Theme", "relevancia": 49, "adulto": False}]),
        CFG
    )
    assert result["classificacao"] == "Principal"
    assert not any("gore" in reason.lower() for reason in result["motivos_exclusao"])


def test_gore_anilist_tag_at_50_percent_still_excludes():
    result = app.avaliar_anime(
        make_anime(tags=[{"nome": "Gore", "categoria": "Theme", "relevancia": 50, "adulto": False}]),
        CFG
    )
    assert result["classificacao"] == "Excluido"
    assert "gore_anilist_relevancia_50_maior_ou_igual_50" in result["motivos_exclusao"]


def test_gore_anilist_tag_above_50_percent_excludes():
    result = app.avaliar_anime(
        make_anime(tags=[{"nome": "Gore", "categoria": "Theme", "relevancia": 83, "adulto": False}]),
        CFG
    )
    assert result["classificacao"] == "Excluido"


def test_gore_anilist_tag_without_rank_is_excluded_conservatively():
    result = app.avaliar_anime(make_anime(tags=["Gore"]), CFG)
    assert result["classificacao"] == "Excluido"
    assert "gore_anilist_relevancia_indisponivel" in result["motivos_exclusao"]


def test_gore_from_non_anilist_source_remains_excluded():
    anime = make_anime(tags=[
        {"nome": "Gore", "categoria": "Theme", "relevancia": 20, "adulto": False}
    ])
    anime["categorias_externas"] = [
        {"fonte": "Fonte externa", "categorias_lista": ["Gore"]}
    ]
    result = app.avaliar_anime(anime, CFG)
    assert result["classificacao"] == "Excluido"
    assert "categoria_bloqueada:Gore_fonte_sem_rank_anilist" in result["motivos_exclusao"]


def test_guro_remains_a_global_exclusion():
    result = app.avaliar_anime(make_anime(tags=["Guro"]), CFG)
    assert result["classificacao"] == "Excluido"
    assert any("guro" in reason.lower() for reason in result["motivos_exclusao"])


def test_gore_threshold_is_configured_at_50_percent():
    assert CFG["classificacao"]["gore_relevancia_minima_para_excluir"] == 50
    assert "gore" not in [app.normalizar(x) for x in CFG["classificacao"]["excluir_generos_e_temas"]]


def test_classification_duration_formatting():
    assert app.formatar_duracao_classificacao(7.4) == "7,4 s"
    assert app.formatar_duracao_classificacao(65) == "1 min 05 s"
    assert app.formatar_duracao_classificacao(3661) == "1 h 01 min 01 s"


def test_new_candidate_themes_can_approve_principal():
    for tag in [
        "Reincarnation",
        "Kingdom Management",
        "Dungeon",
        "Swordplay",
        "Creature Taming",
    ]:
        result = app.avaliar_anime(make_anime(genres=[], tags=[tag]), CFG)
        assert result["classificacao"] == "Principal", tag
        assert tag in result["categorias_desejadas_encontradas"], tag


def test_contextual_themes_do_not_approve_alone():
    for tag in [
        "Royal Affairs",
        "Politics",
        "Survival",
        "Medicine",
        "Medical",
        "Healing",
        "Found Family",
    ]:
        result = app.avaliar_anime(make_anime(genres=[], tags=[tag]), CFG)
        assert result["classificacao"] == "Fora_do_escopo", tag
        assert result["pastas_aprovadas"] == [], tag


def test_healing_magic_uses_existing_magic_criterion():
    result = app.avaliar_anime(make_anime(genres=[], tags=["Healing Magic"]), CFG)
    assert result["classificacao"] == "Principal"
    assert "Healing Magic" in result["categorias_desejadas_encontradas"]


def test_contextual_themes_are_reported_when_main_criterion_exists():
    result = app.avaliar_anime(
        make_anime(genres=["Adventure"], tags=["Royal Affairs", "Found Family"]),
        CFG
    )
    assert result["classificacao"] == "Principal"
    assert "Adventure" in result["categorias_desejadas_encontradas"]
    assert "Royal Affairs" in result["categorias_desejadas_encontradas"]
    assert "Found Family" in result["categorias_desejadas_encontradas"]


def test_gender_tags():
    male = make_anime(tags=["Male Protagonist"], gender="")
    female = make_anime(tags=["Female Protagonist"], gender="")
    assert app.avaliar_anime(male, CFG)["genero_personagem"] == "Homem"
    assert app.avaliar_anime(female, CFG)["genero_personagem"] == "Mulher"


def test_romance_cross_species_human_form_exception():
    a = make_anime(genres=["Romance", "Fantasy"])
    a["override"] = {
        "romance_entre_racas_diferentes": True,
        "outra_raca_assume_forma_humana": True
    }
    assert app.avaliar_anime(a, CFG)["classificacao"] == "Romance"



def test_anilist_404_is_treated_as_missing_mapping_without_retries():
    cfg = {
        "api": {
            "base_url": "https://api.tenrai.org/v1",
            "anilist_url": "https://graphql.anilist.co",
            "timeout_seconds": 5,
            "retry_attempts": 5,
            "anilist_min_interval_seconds": 0
        }
    }
    client = app.ApiClient(cfg)
    calls = {"count": 0}

    class NotFoundResponse:
        status_code = 404
        headers = {}

    def fake_post(*args, **kwargs):
        calls["count"] += 1
        return NotFoundResponse()

    client.session.post = fake_post
    result = client.anilist(123456)

    assert result == {"__not_found__": True}
    assert calls["count"] == 1


def test_anilist_404_negative_result_is_cached():
    import sqlite3

    con = sqlite3.connect(":memory:")
    con.execute(
        "CREATE TABLE anilist_cache (mal_id INTEGER PRIMARY KEY, payload TEXT NOT NULL, fetched_at TEXT NOT NULL)"
    )

    class FakeApi:
        def __init__(self):
            self.calls = 0

        def anilist(self, mal_id):
            self.calls += 1
            return {"__not_found__": True}

    api = FakeApi()
    first = app.enriquecer_anilist(api, con, 123456)
    second = app.enriquecer_anilist(api, con, 123456)

    assert first == {"__not_found__": True}
    assert second == {"__not_found__": True}
    assert api.calls == 1
    con.close()



def test_missing_anilist_match_defaults_to_japanese_but_marks_assumption():
    anime = app.normalizar_anime(
        {"mal_id": 54321, "title": "Obra sem vínculo no AniList"},
        {"__not_found__": True},
        2010,
        "fall",
        CFG
    )
    assert anime["pais_origem"] == "JP"
    assert anime["idioma_original"] == "ja"
    assert anime["tipo_animacao_origem"] == "anime_japones_presumido"
    assert anime["origem_status"] == "pais_japones_assumido_por_padrao_mal"
    assert anime["anilist_status"] == "nao_encontrado"


def test_anilist_china_country_is_identified_as_donghua():
    anime = app.normalizar_anime(
        {"mal_id": 54322, "title": "Chinese animation"},
        {"countryOfOrigin": "CN", "title": {"romaji": "Chinese animation"}},
        2010,
        "fall",
        CFG
    )
    assert anime["pais_origem"] == "CN"
    assert anime["idioma_original"] == "zh"
    assert anime["tipo_animacao_origem"] == "donghua"
    assert anime["origem_status"] == "pais_confirmado_anilist"


def test_anilist_korea_country_is_not_marked_as_chinese():
    anime = app.normalizar_anime(
        {"mal_id": 54323, "title": "Korean animation"},
        {"countryOfOrigin": "KR", "title": {"romaji": "Korean animation"}},
        2010,
        "fall",
        CFG
    )
    assert anime["idioma_original"] == "ko"
    assert anime["tipo_animacao_origem"] == "animacao_coreana"
    result = app.avaliar_anime(anime, CFG)
    assert result["classificacao"] != "Excluido"
    assert "audio_original_chines" not in result["motivos_exclusao"]


def test_manual_origin_override_can_mark_chinese_animation():
    anime = make_anime()
    anime["override"] = {"pais_origem": "CN"}
    result = app.avaliar_anime(anime, CFG)
    assert result["pais_origem"] == "CN"
    assert result["idioma_original"] == "zh"
    assert result["tipo_animacao_origem"] == "donghua"
    assert result["classificacao"] == "Excluido"



def test_explicit_donghua_tag_overrides_japanese_default():
    anime = app.normalizar_anime(
        {"mal_id": 54324, "title": "Sem correspondência"},
        {"__not_found__": True},
        2010,
        "fall",
        CFG
    )
    anime["categorias_externas"] = [
        {"fonte": "Site de anime", "categorias_lista": ["Donghua"]}
    ]
    app.aplicar_origem_por_etiquetas(anime, CFG)
    assert anime["pais_origem"] == "CN"
    assert anime["idioma_original"] == "zh"
    assert anime["tipo_animacao_origem"] == "donghua"
    assert anime["origem_status"] == "pais_inferido_por_etiqueta_explicita"


def test_explicit_korean_animation_tag_is_not_donghua():
    anime = app.normalizar_anime(
        {"mal_id": 54325, "title": "Sem correspondência"},
        {"__not_found__": True},
        2010,
        "fall",
        CFG
    )
    anime["categorias_externas"] = [
        {"fonte": "Site de anime", "categorias_lista": ["Korean Animation"]}
    ]
    app.aplicar_origem_por_etiquetas(anime, CFG)
    assert anime["pais_origem"] == "KR"
    assert anime["idioma_original"] == "ko"
    assert anime["tipo_animacao_origem"] == "animacao_coreana"



def test_all_lgbtqia_subgenres_are_global_exclusions():
    excluded_tags = [
        "Boys' Love (BL)", "Shōnen-ai", "Yaoi", "Gei Comi", "Bara",
        "Girls' Love (GL)", "Shōjo-ai", "Yuri", "Class S",
        "Otokonoko", "Dansō", "Transgender Narratives",
        "Gender Bender", "Omegaverse", "Queer Slice of Life",
        "Queerbaiting"
    ]
    for tag in excluded_tags:
        result = app.avaliar_anime(make_anime(tags=[tag]), CFG)
        assert result["classificacao"] == "Excluido", tag
        assert result["pastas_aprovadas"] == [], tag


def test_user_named_transgender_reference_titles_are_excluded():
    for title in ["Wandering Son", "Hourou Musuko", "Zombieland Saga"]:
        anime = make_anime()
        anime["titulo_romanizado"] = title
        result = app.avaliar_anime(anime, CFG)
        assert result["classificacao"] == "Excluido", title
        assert "obra_excluida_por_titulo_manual" in result["motivos_exclusao"]


def test_excluded_theme_blocks_otherwise_approved_action_and_fantasy():
    result = app.avaliar_anime(make_anime(tags=["Omegaverse", "Vampire"]), CFG)
    assert result["classificacao"] == "Excluido"
    assert result["pastas_aprovadas"] == []


def test_main_folder_contains_only_approved_main_titles():
    result = app.avaliar_anime(make_anime(genres=["Action", "Fantasy"]), CFG)
    assert result["classificacao"] == "Principal"
    assert result["pastas_aprovadas"] == ["Principal"]


def test_race_and_romance_folders_are_separate_from_main():
    result = app.avaliar_anime(
        make_anime(genres=["Romance", "Fantasy"], tags=["Vampire"]),
        CFG
    )
    assert result["classificacao"] == "Romance"
    assert result["pastas_aprovadas"] == ["Romance", "Vampiro"]
    assert "Principal" not in result["pastas_aprovadas"]


def test_non_primary_race_title_does_not_enter_main_folder():
    result = app.avaliar_anime(
        make_anime(genres=["Action", "Fantasy"], tags=["Werewolf"]),
        CFG
    )
    assert result["classificacao"] == "Raca_isolada"
    assert result["pastas_aprovadas"] == ["Lobisomem"]
    assert "Principal" not in result["pastas_aprovadas"]


def test_phrase_matching_does_not_match_inside_unrelated_words():
    assert app.tem_termo(["Barakamon"], ["Bara"]) == []
    assert app.tem_termo(["Gei Comi / Bara"], ["Bara"]) == ["Gei Comi / Bara"]



def test_romantic_comedy_is_excluded_even_when_romance_is_primary():
    result = app.avaliar_anime(make_anime(genres=["Romantic Comedy", "Fantasy"]), CFG)
    assert result["classificacao"] == "Excluido"
    assert result["pastas_aprovadas"] == []



def test_adult_and_plus_18_tags_are_global_exclusions():
    for tag in ["+18", "18+", "Adult", "Adults Only", "Mature", "NSFW"]:
        result = app.avaliar_anime(make_anime(tags=[tag]), CFG)
        assert result["classificacao"] == "Excluido", tag
        assert result["pastas_aprovadas"] == [], tag


def test_uncertain_gender_is_not_in_root_principal_catalog():
    # The classification may identify Principal, but output selection requires
    # a Homem/Mulher folder to be resolvable.
    result = app.avaliar_anime(make_anime(gender=""), CFG)
    assert result["classificacao"] == "Principal"
    assert result["pastas_aprovadas"] == ["Principal"]
    assert result["genero_personagem"] == "Revisar_genero"



def test_ods_column_order_and_compact_category_header():
    assert app.ODS_FIELDS[:7] == [
        "titulo_romanizado",
        "titulo_ingles",
        "categorias",
        "generos",
        "tema_mal",
        "demografia_mal",
        "ano_temporada",
    ]
    assert "categorias_desejadas_encontradas" not in app.ODS_FIELDS


def test_ods_joins_mal_and_anilist_genres_with_source_labels():
    anime = {
        "mal_id": 90,
        "titulo_romanizado": "Teste",
        "titulo_ingles": "Test",
        "categorias_desejadas_encontradas": ["Action", "Fantasy"],
        "generos_mal": ["Action", "Adventure"],
        "generos_anilist": ["Fantasy", "Action"],
        "temas_mal": ["Dungeon", "Reincarnation"],
        "demografia_mal": ["Shounen"],
        "ano_temporada": 2010,
        "temporada": "fall",
        "url_mal": "https://myanimelist.net/anime/90",
        "motivos_exclusao": ["Horror"],
        "tags_anilist": [{"nome": "Male Protagonist"}],
    }
    row = app.linha_para_ods(anime, app.ODS_FIELDS)
    assert row["categorias"] == "Action; Fantasy"
    assert row["generos"] == "MAL\nAction, Adventure\n\nAniList\nFantasy, Action"
    assert row["tema_mal"] == "Dungeon; Reincarnation"
    assert row["demografia_mal"] == "Shounen"
    assert row["ano_temporada"] == "2010 fall"
    assert "mal_id" not in row
    assert "url_mal" not in row
    assert "motivos_exclusao" not in row
    assert "tags_anilist" not in row


def test_anilist_query_and_normalized_record_do_not_collect_extra_titles():
    assert "synonyms" not in app.ANILIST_QUERY.lower()
    assert "native" not in app.ANILIST_QUERY.lower()
    anime = app.normalizar_anime(
        {
            "mal_id": 90,
            "title": "Romanized title",
            "title_english": "English title",
            "title_japanese": "Japanese title",
            "title_synonyms": ["Other alias"],
            "genres": [],
            "themes": [],
        },
        {
            "title": {
                "romaji": "Romanized title",
                "english": "English title",
                "native": "Japanese title"
            },
            "synonyms": ["Other synonym"],
            "genres": []
        },
        2010,
        "fall",
        CFG
    )
    assert anime["titulo_romanizado"] == "Romanized title"
    assert anime["titulo_ingles"] == "English title"
    assert "titulo_portugues" not in anime
    assert "titulos_alternativos" not in anime
    assert "titulo_japones" not in anime



def test_auxiliary_ods_rows_keep_original_columns():
    row = {
        "mal_id": "456",
        "titulo": "Donghua example",
        "fonte": "site externo",
        "categorias": "Donghua; Fantasia",
        "tipo": "origem",
        "url": "https://example.com",
        "observacoes": ""
    }
    migrated = app.linha_para_ods(row, list(row.keys()))
    assert migrated == row



def test_mal_title_cleanup_drops_japanese_and_synonym_fields():
    payload = {
        "title": "Romanized",
        "title_english": "English",
        "title_japanese": "日本語タイトル",
        "title_synonyms": ["Alias", "Alternate"]
    }
    cleaned = app.limpar_titulos_extras_mal(payload)
    assert cleaned == {"title": "Romanized", "title_english": "English"}



def test_private_classification_columns_are_not_exported_to_ods():
    forbidden = {
        "mal_id", "id_mal", "personagem_referencia", "genero_personagem",
        "url_mal", "url_anilist", "motivos_revisao", "motivos_exclusao",
        "classificacao", "pastas_aprovadas", "genero_referencia",
        "racas_encontradas", "tags_anilist", "temporada"
    }
    assert forbidden.isdisjoint(set(app.ODS_FIELDS))


def test_new_folder_membership_detects_only_recent_entries():
    previous = {10, 20, 30}
    current = {20, 30, 40, 50}
    assert app.ids_novos_na_pasta(current, previous) == {40, 50}


def test_season_listing_is_cached_in_sqlite():
    import json
    import sqlite3

    con = sqlite3.connect(":memory:")
    con.execute(
        "CREATE TABLE season_cache (year INTEGER NOT NULL, season TEXT NOT NULL, "
        "payload TEXT NOT NULL, fetched_at TEXT NOT NULL, PRIMARY KEY(year, season))"
    )

    class FakeApi:
        def __init__(self):
            self.calls = 0

        def tenrai(self, path, params=None):
            self.calls += 1
            return {
                "data": [{"mal_id": 1001, "title": "Cached anime"}],
                "pagination": {"has_next_page": False},
            }

    api = FakeApi()
    first = app.coletar_temporada(api, 2010, "fall", 100, con)
    second = app.coletar_temporada(api, 2010, "fall", 100, con)

    assert first == second
    assert api.calls == 1
    cached = con.execute(
        "SELECT payload FROM season_cache WHERE year=2010 AND season='fall'"
    ).fetchone()
    assert json.loads(cached[0])[0]["mal_id"] == 1001
    con.close()


def test_rebuild_previous_classification_membership_from_catalog():
    catalog = [
        {
            "mal_id": 11, "classificacao": "Principal",
            "pastas_aprovadas": ["Principal"], "genero_personagem": "Homem",
            "idioma_original": "ja",
        },
        {
            "mal_id": 12, "classificacao": "Excluido",
            "pastas_aprovadas": [], "genero_personagem": "Mulher",
            "idioma_original": "ja",
        },
        {
            "mal_id": 13, "classificacao": "Principal",
            "pastas_aprovadas": ["Principal"], "genero_personagem": "Revisar_genero",
            "idioma_original": "unknown",
        },
    ]
    history = app.reconstruir_historico_classificacao(
        catalog, ["Principal", "Romance", "Vampiro"]
    )
    assert history["Homem/Principal"] == [11]
    assert history["dados/excluidos"] == [12]
    assert history["Revisar_genero"] == [13]
    assert history["dados/revisar_genero"] == [13]
    assert history["Revisar_idioma"] == [13]
    assert history["dados/revisar_idioma"] == [13]


def test_classification_removal_registry_filters_only_the_selected_page():
    rows = [
        {"mal_id": 501, "titulo_romanizado": "Removido"},
        {"mal_id": 502, "titulo_romanizado": "Mantido"},
    ]
    visible = app.filtrar_removidos_pagina(
        rows,
        "Homem/Principal",
        {"Homem/Principal": [501]},
    )
    assert [row["mal_id"] for row in visible] == [502]


def test_classification_removal_registry_supports_special_page_aliases():
    rows = [
        {"mal_id": 601, "titulo_romanizado": "Removido"},
        {"mal_id": 602, "titulo_romanizado": "Mantido"},
    ]
    visible = app.filtrar_removidos_pagina(
        rows,
        "Excluidos",
        {"dados/excluidos": [601]},
    )
    assert [row["mal_id"] for row in visible] == [602]



def test_custom_rule_can_match_nested_anilist_tag_and_exclude():
    anime = make_anime(tags=[{"nome": "Idols (Female)", "relevancia": 90}])
    rule = {"id": "1", "nome": "Excluir idols", "campo": "tags_anilist.nome",
            "operador": "contem", "valor": "Idols (Female)", "acao": "excluir"}
    assert app.regra_personalizada_corresponde(anime, rule)
    result = app.aplicar_regras_personalizadas(app.avaliar_anime(anime, CFG), [rule], CFG)
    assert result["classificacao"] == "Excluido"
    assert "1" in result["regras_personalizadas_aplicadas"]


def test_custom_rule_can_approve_matching_anime_into_folder():
    anime = make_anime(genres=["Comedy"], language="ja", gender="Homem")
    base = app.avaliar_anime(anime, CFG)
    rule = {"id": "2", "nome": "Aprovar comédia", "campo": "generos_mal",
            "operador": "contem", "valor": "Comedy", "acao": "aprovar", "destino": "Principal"}
    result = app.aplicar_regras_personalizadas(base, [rule], CFG)
    assert result["classificacao"] == "Principal"
    assert "Principal" in result["pastas_aprovadas"]


def test_custom_rule_exclusion_overrides_custom_approval():
    anime = make_anime(genres=["Comedy"], language="ja", gender="Homem")
    base = app.avaliar_anime(anime, CFG)
    rules = [
        {"id": "1", "campo": "generos_mal", "operador": "contem", "valor": "Comedy",
         "acao": "aprovar", "destino": "Principal"},
        {"id": "2", "campo": "titulo_romanizado", "operador": "existe",
         "acao": "excluir", "nome": "Bloqueio"}
    ]
    result = app.aplicar_regras_personalizadas(base, rules, CFG)
    assert result["classificacao"] == "Excluido"
    assert result["pastas_aprovadas"] == []


def test_custom_rule_numeric_comparison():
    anime = make_anime()
    anime["episodios"] = 24
    rule = {"campo": "episodios", "operador": "maior", "valor": "12"}
    assert app.regra_personalizada_corresponde(anime, rule)


def test_custom_rule_categories_include_mal_fields_anilist_names_and_categories():
    anime = make_anime(tags=[
        {"nome": "Magic", "categoria": "Theme-Fantasy"},
        {"nome": "Super Robot", "categoria": "Theme-Sci-Fi-Mecha"}
    ])
    anime["generos_mal"] = ["Action"]
    anime["temas_mal"] = ["Reincarnation"]
    anime["demografia_mal"] = ["Shounen"]
    values = app.valores_campo_regra(anime, "categorias")
    assert {"Action", "Reincarnation", "Shounen", "Magic",
            "Theme-Fantasy", "Super Robot", "Theme-Sci-Fi-Mecha"} <= set(values)


def test_anilist_tag_categories_do_not_change_legacy_classification_categories():
    anime = make_anime(tags=[
        {"nome": "Super Robot", "categoria": "Theme-Sci-Fi-Mecha"}
    ])
    legacy_values = app.todas_categorias(anime)
    rule_values = app.valores_campo_regra(anime, "categorias")
    assert "Theme-Sci-Fi-Mecha" not in legacy_values
    assert "Theme-Sci-Fi-Mecha" in rule_values


def test_custom_rule_categories_include_anilist_tag_names_and_categories():
    anime = make_anime(tags=[
        {"nome": "Super Robot", "categoria": "Theme-Sci-Fi-Mecha"},
        {"nome": "Idols (Male)", "categoria": "Theme-Music"}
    ])
    values = app.valores_campo_regra(anime, "categorias")
    assert "Super Robot" in values
    assert "Theme-Sci-Fi-Mecha" in values
    assert "Idols (Male)" in values
    assert "Theme-Music" in values
    assert len(values) == len(set(values))


def test_custom_rule_can_match_anilist_tag_category():
    anime = make_anime(tags=[
        {"nome": "Super Robot", "categoria": "Theme-Sci-Fi-Mecha"}
    ])
    rule = {"campo": "tags_anilist.categoria", "operador": "contem",
            "valor": "Mecha", "acao": "excluir"}
    assert app.regra_personalizada_corresponde(anime, rule)


def test_custom_rule_categories_match_mal_idols_theme_and_anilist_mecha_category():
    male_idols = make_anime()
    male_idols["temas_mal"] = ["Idols (Male)"]
    mecha = make_anime(tags=[
        {"nome": "Super Robot", "categoria": "Theme-Sci-Fi-Mecha"}
    ])
    assert app.regra_personalizada_corresponde(
        male_idols, {"campo": "categorias", "operador": "contem",
                     "valor": "Idols (Male)"}
    )
    assert app.regra_personalizada_corresponde(
        mecha, {"campo": "categorias", "operador": "contem", "valor": "Mecha"}
    )


def test_custom_rule_category_matching_is_case_insensitive():
    anime = make_anime(tags=[
        {"nome": "Super Robot", "categoria": "Theme-Sci-Fi-Mecha"}
    ])
    assert app.regra_personalizada_corresponde(
        anime, {"campo": "categorias", "operador": "contem", "valor": "mecha"}
    )


def test_custom_rule_theme_alias():
    anime = make_anime()
    anime["temas_mal"] = ["Isekai"]
    assert app.regra_personalizada_corresponde(
        anime, {"campo": "temas", "operador": "contem", "valor": "Isekai"}
    )


def test_custom_rule_demographic_alias():
    anime = make_anime()
    anime["demografia_mal"] = ["Seinen"]
    assert app.regra_personalizada_corresponde(
        anime, {"campo": "demografia", "operador": "igual", "valor": "Seinen"}
    )


def test_custom_rule_anilist_tags_alias():
    anime = make_anime(tags=["Idols (Female)"])
    assert app.regra_personalizada_corresponde(
        anime, {"campo": "tags_anilist", "operador": "contem", "valor": "Idols (Female)"}
    )
