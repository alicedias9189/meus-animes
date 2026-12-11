import json
import unittest
from unittest.mock import patch

from web import app as web_app


class SynopsisLanguageTests(unittest.TestCase):
    def test_accepts_portuguese_synopsis(self):
        text = (
            "Uma jovem que vive em um mundo fantástico descobre poderes especiais "
            "e parte em uma jornada para proteger seus amigos."
        )
        self.assertTrue(web_app.is_portuguese_synopsis(text))

    def test_rejects_english_synopsis(self):
        text = (
            "A young boy who lives in a small town discovers a hidden power "
            "and begins a journey with his friends."
        )
        self.assertFalse(web_app.is_portuguese_synopsis(text))

    def test_rejects_sequel_placeholder(self):
        self.assertFalse(
            web_app.is_portuguese_synopsis(
                "Segunda temporada de uma série sobre jovens aventureiros."
            )
        )

    @patch("web.app.time.sleep")
    @patch("web.app.requests.get")
    def test_eureka_search_returns_only_a_valid_portuguese_synopsis(self, get, sleep):
        class FakeResponse:
            def __init__(self, payload):
                self.payload = payload

            def raise_for_status(self):
                return None

            def json(self):
                return self.payload

        get.side_effect = [
            FakeResponse({
                "data": [{
                    "id": 44,
                    "slug": "sousou-no-frieren",
                    "title": "Sousou no Frieren",
                    "year": 2023,
                    "type": "TV",
                }]
            }),
            FakeResponse({
                "data": {
                    "title": "Sousou no Frieren",
                    "title_pt": "Frieren e a Jornada para o Além",
                    "slug": "sousou-no-frieren",
                    "synopsis": (
                        "Uma elfa maga inicia uma nova jornada após o fim da aventura "
                        "e passa a compreender melhor os sentimentos humanos."
                    ),
                }
            }),
        ]

        result = web_app.find_eureka_synopsis({
            "titulo_romanizado": "Sousou no Frieren",
            "titulo_ingles": "Frieren: Beyond Journey's End",
            "ano_temporada": "2023 fall",
            "tipo": "TV",
        })

        self.assertIsNotNone(result)
        self.assertEqual(result["fonte"], "Eureka Animes")
        self.assertTrue(web_app.is_portuguese_synopsis(result["texto"]))
        self.assertEqual(get.call_count, 2)
        self.assertEqual(sleep.call_count, 2)

    @patch("web.app.time.sleep")
    @patch("web.app.requests.get")
    def test_eureka_does_not_associate_an_unmatched_title(self, get, sleep):
        class FakeResponse:
            def raise_for_status(self):
                return None

            def json(self):
                return {"data": [{"id": 45, "title": "Outro anime", "year": 2020, "type": "TV"}]}

        get.return_value = FakeResponse()
        result = web_app.find_eureka_synopsis({
            "titulo_romanizado": "Titulo sem correspondencia",
            "titulo_ingles": "No matching title",
            "ano_temporada": "2020 fall",
            "tipo": "TV",
        })
        self.assertIsNone(result)
        self.assertEqual(get.call_count, 2)


class SynopsisQueueTests(unittest.TestCase):
    @patch("web.app.time.sleep")
    @patch("web.app.find_eureka_synopsis")
    @patch("web.app.build_page_rows")
    def test_queue_processes_pages_in_order_and_saves_each_result(
        self, build_pages, find_synopsis, sleep
    ):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        pages = {
            "Homem/Principal": [{"mal_id": 1, "titulo_romanizado": "Primeiro", "classificacao": "Aprovado", "pastas_aprovadas": ["Principal"]}],
            "Homem/Romance": [{"mal_id": 2, "titulo_romanizado": "Segundo", "classificacao": "Aprovado", "pastas_aprovadas": ["Romance"]}],
            "Mulher/Principal": [{"mal_id": 3, "titulo_romanizado": "Terceiro", "classificacao": "Aprovado", "pastas_aprovadas": ["Principal"]}],
            "Excluidos": [{"mal_id": 4, "titulo_romanizado": "Barrado", "classificacao": "Excluido", "pastas_aprovadas": []}],
            "Fora_do_escopo": [{"mal_id": 5, "titulo_romanizado": "Sem categoria", "classificacao": "Fora_do_escopo", "pastas_aprovadas": []}],
        }
        definitions = {key: {"id": key} for key in pages}
        build_pages.return_value = (pages, definitions)
        find_synopsis.side_effect = [
            {"texto": "Sinopse em português um", "fonte": "Eureka Animes"},
            {"texto": "Sinopse em português dois", "fonte": "Eureka Animes"},
            {"texto": "Sinopse em português três", "fonte": "Eureka Animes"},
        ]

        with TemporaryDirectory() as directory:
            cache_path = Path(directory) / "sinopses_pt.json"
            with patch.object(web_app, "SYNOPSIS_CACHE_PATH", cache_path):
                web_app.process_synopsis_queue()
                cache = json.loads(cache_path.read_text(encoding="utf-8"))

        self.assertEqual(
            [call.args[0]["mal_id"] for call in find_synopsis.call_args_list],
            [1, 2, 3],
        )
        self.assertEqual(
            [cache[str(mal_id)]["status"] for mal_id in [1, 2, 3]],
            ["encontrada", "encontrada", "encontrada"],
        )
        self.assertEqual(sleep.call_count, 3)
        self.assertNotIn("4", cache)
        self.assertNotIn("5", cache)


if __name__ == "__main__":
    unittest.main()
