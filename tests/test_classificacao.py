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
