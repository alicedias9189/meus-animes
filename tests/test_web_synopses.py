import unittest
from unittest.mock import Mock, patch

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


    @patch("web.app.find_jikan_synopsis")
    @patch("web.app.find_anilist_synopsis")
    @patch("web.app.find_eureka_synopsis")
    def test_uses_next_source_when_eureka_returns_english(self, eureka, anilist, jikan):
        eureka.return_value = {
            "texto_pt": "A young boy who lives in a small town discovers a hidden power."
        }
        anilist.return_value = {
            "texto_pt": (
                "Uma jovem que vive em um mundo fantástico descobre poderes especiais "
                "e parte em uma jornada para proteger seus amigos."
            ),
            "fonte": "AniList",
        }
        result = web_app.find_synopsis_with_fallback(
            {"mal_id": 123, "titulo_romanizado": "Obra", "titulo_ingles": "Title"},
            123,
        )
        self.assertEqual(result["fonte"], "AniList")
        self.assertTrue(web_app.is_portuguese_synopsis(result["texto_pt"]))
        jikan.assert_not_called()


class FirstSeasonTests(unittest.TestCase):
    @patch("web.app.jikan_get")
    @patch("web.app.requests.get")
    def test_follows_prequel_chain_and_returns_oldest_tv(self, jikan_get, get):
        def relation_response(prequel_id):
            response = Mock()
            response.raise_for_status.return_value = None
            response.json.return_value = {
                "data": [{
                    "relation": "Prequel",
                    "entry": [{
                        "mal_id": prequel_id,
                        "type": "anime",
                        "name": f"Prequel {prequel_id}",
                    }],
                }]
            }
            return response

        # A cadeia é 300 -> 200 -> 100; os três são séries de TV.
        get.side_effect = [
            relation_response(200),
            relation_response(100),
            Mock(**{
                "raise_for_status.return_value": None,
                "json.return_value": {"data": []},
            }),
        ]
        jikan_get.side_effect = [
            {"type": "TV"},
            {"type": "TV"},
        ]

        self.assertEqual(web_app.find_first_season_mal_id(300), 100)


if __name__ == "__main__":
    unittest.main()
