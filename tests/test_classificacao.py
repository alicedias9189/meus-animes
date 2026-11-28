from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import meus_animes as app

CFG = app.load_json(ROOT / "config" / "taxonomia.json", {})


def make_anime(genres=None, tags=None, language="ja", gender="Homem"):
    return {
        "mal_id": 1, "titulo_romanizado": "Teste",
        "generos_mal": genres or ["Action", "Fantasy"],
        "temas_mal": [], "demografia_mal": [], "generos_anilist": [],
        "tags_anilist": [{"nome": t, "categoria": "Theme", "adulto": False} for t in (tags or [])],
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


def test_comedy_even_as_secondary_is_excluded():
    result = app.avaliar_anime(make_anime(genres=["Action", "Comedy", "Fantasy"]), CFG)
    assert result["classificacao"] == "Excluido"


def test_school_tag_is_excluded():
    assert app.avaliar_anime(make_anime(tags=["School"]), CFG)["classificacao"] == "Excluido"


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
