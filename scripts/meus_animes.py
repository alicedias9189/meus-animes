#!/usr/bin/env python3
"""Coleta e classifica animes do MyAnimeList usando Tenrai + AniList.

Uso:
  python scripts/meus_animes.py coletar --ano-inicial 2010 --ano-final 2026
  python scripts/meus_animes.py classificar
  python scripts/meus_animes.py tudo --ano-inicial 2010 --ano-final 2026

O script trabalha com metadados da obra, não pesquisa versões dubladas.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sqlite3
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

import requests

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "taxonomia.json"
OVERRIDES_PATH = ROOT / "config" / "overrides.json"
CUSTOM_RULES_PATH = ROOT / "config" / "regras_personalizadas.json"
DATA_DIR = ROOT / "dados"
DB_PATH = DATA_DIR / "cache.sqlite3"
CATALOG_JSON = DATA_DIR / "catalogo_animes.json"
CATALOG_ODS = DATA_DIR / "catalogo_completo.ods"
PRINCIPAL_ODS = ROOT / "catalogo_animes.ods"
ODS_PENDENTES_FORMATACAO: list[Path] = []
ODS_PENDENTES_NOVOS: dict[str, list[int]] = {}
CLASSIFICACAO_STATE = DATA_DIR / "historico_classificacao.json"
REMOVED_PAGES_PATH = DATA_DIR / "removidos_paginas.json"
SEASONS = ("winter", "spring", "summer", "fall")

ANILIST_QUERY = """query ($malId: Int) {
  Media(idMal: $malId, type: ANIME) {
    id idMal
    title { romaji english }
    genres
    tags { name category rank isAdult }
    countryOfOrigin format status
    startDate { year month day }
    endDate { year month day }
  }
}"""

ODS_FIELDS = [
    "titulo_romanizado",
    "titulo_ingles",
    "categorias",
    "generos",
    "tema_mal",
    "demografia_mal",
    "ano_temporada",
    "tipo",
    "episodios",
    "status",
    "data_inicio",
    "data_fim",
    "classificacao_etaria",
    "idioma_original",
    "pais_origem",
    "tipo_animacao_origem",
    "origem_status"
]


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
    tmp.replace(path)


def normalizar(valor: Any) -> str:
    texto = str(valor or "").strip().lower()
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = texto.replace("’", "'").replace("–", "-")
    return re.sub(r"\s+", " ", texto)


def chave_titulo(valor: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "", normalizar(valor))


def texto_lista(items: Any, attr: str = "name") -> list[str]:
    result = []
    if not isinstance(items, list):
        return result
    for item in items:
        if isinstance(item, str):
            name = item.strip()
        elif isinstance(item, dict):
            name = str(item.get(attr) or item.get("name") or "").strip()
        else:
            name = ""
        if name and name not in result:
            result.append(name)
    return result


def data_mal(value: Any) -> str:
    if not value:
        return ""
    if isinstance(value, str):
        return value[:10]
    if isinstance(value, dict):
        y, m, d = value.get("year"), value.get("month"), value.get("day")
        if y:
            if m and d:
                return f"{int(y):04d}-{int(m):02d}-{int(d):02d}"
            if m:
                return f"{int(y):04d}-{int(m):02d}"
            return str(y)
    return ""


def abrir_db() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.execute("CREATE TABLE IF NOT EXISTS anilist_cache (mal_id INTEGER PRIMARY KEY, payload TEXT NOT NULL, fetched_at TEXT NOT NULL)")
    con.execute("CREATE TABLE IF NOT EXISTS mal_cache (mal_id INTEGER PRIMARY KEY, payload TEXT NOT NULL, fetched_at TEXT NOT NULL)")
    con.execute("CREATE TABLE IF NOT EXISTS season_cache (year INTEGER NOT NULL, season TEXT NOT NULL, payload TEXT NOT NULL, fetched_at TEXT NOT NULL, PRIMARY KEY(year, season))")
    con.commit()
    return con


class ApiClient:
    def __init__(self, cfg: dict[str, Any], server_key: str | None = None):
        api = cfg["api"]
        self.base = api["base_url"].rstrip("/")
        self.anilist_url = api["anilist_url"]
        self.timeout = int(api.get("timeout_seconds", 30))
        self.retries = int(api.get("retry_attempts", 5))
        self.tenrai_delay = float(api.get("tenrai_min_interval_seconds", 0.30))
        self.anilist_delay = float(api.get("anilist_min_interval_seconds", 2.10))
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "meus-animes-personal-catalog/1.0",
            "Accept": "application/json",
        })
        if server_key:
            self.session.headers["X-Server-Key"] = server_key
        self.last_tenrai = 0.0
        self.last_anilist = 0.0

    def _get(self, url: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        wait = self.tenrai_delay - (time.monotonic() - self.last_tenrai)
        if wait > 0:
            time.sleep(wait)
        for attempt in range(self.retries):
            try:
                response = self.session.get(url, params=params, timeout=self.timeout)
                self.last_tenrai = time.monotonic()
                if response.status_code == 429:
                    time.sleep(max(float(response.headers.get("Retry-After", 5)), 1))
                    continue
                if response.status_code in (500, 502, 503, 504):
                    time.sleep(min(2 ** attempt, 30))
                    continue
                response.raise_for_status()
                data = response.json()
                if not isinstance(data, dict):
                    raise ValueError("A resposta da API não é um objeto JSON.")
                return data
            except (requests.RequestException, ValueError) as exc:
                if attempt == self.retries - 1:
                    raise RuntimeError(f"Falha consultando {url}: {exc}") from exc
                time.sleep(min(2 ** attempt, 20))
        raise RuntimeError(f"Falha após {self.retries} tentativas: {url}")

    def tenrai(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        return self._get(f"{self.base}/{path.lstrip('/')}", params)

    def anilist(self, mal_id: int) -> dict[str, Any] | None:
        wait = self.anilist_delay - (time.monotonic() - self.last_anilist)
        if wait > 0:
            time.sleep(wait)
        body = {"query": ANILIST_QUERY, "variables": {"malId": mal_id}}
        for attempt in range(self.retries):
            try:
                response = self.session.post(self.anilist_url, json=body, timeout=self.timeout)
                self.last_anilist = time.monotonic()
                if response.status_code == 404:
                    # AniList usa 404 quando não há obra correspondente ao ID informado.
                    # Isso não é falha transitória: não repetir a consulta.
                    return {"__not_found__": True}
                if response.status_code == 429:
                    # A documentação do AniList informa bloqueio temporário de 1 minuto.
                    # Respeita também Retry-After e X-RateLimit-Reset quando enviados.
                    wait_seconds = 60.0
                    try:
                        wait_seconds = max(wait_seconds, float(response.headers.get("Retry-After", 0)))
                    except (TypeError, ValueError):
                        pass
                    try:
                        reset_wait = float(response.headers.get("X-RateLimit-Reset", 0)) - time.time()
                        wait_seconds = max(wait_seconds, reset_wait)
                    except (TypeError, ValueError):
                        pass
                    time.sleep(max(wait_seconds, 1.0))
                    continue
                if response.status_code in (500, 502, 503, 504):
                    time.sleep(min(2 ** attempt, 30))
                    continue
                response.raise_for_status()
                raw = response.json()
                if raw.get("errors"):
                    raise RuntimeError(f"AniList GraphQL: {raw['errors']}")
                return (raw.get("data") or {}).get("Media")
            except (requests.RequestException, ValueError, RuntimeError) as exc:
                if attempt == self.retries - 1:
                    print(f"[AVISO] AniList falhou para MAL ID {mal_id}: {exc}", file=sys.stderr)
                    return None
                time.sleep(min(2 ** attempt, 20))
        return None


def cache_get(con: sqlite3.Connection, table: str, mal_id: int) -> dict[str, Any] | None:
    row = con.execute(f"SELECT payload FROM {table} WHERE mal_id=?", (mal_id,)).fetchone()
    if not row:
        return None
    try:
        return json.loads(row[0])
    except json.JSONDecodeError:
        return None


def cache_put(con: sqlite3.Connection, table: str, mal_id: int, payload: dict[str, Any]) -> None:
    con.execute(
        f"INSERT INTO {table}(mal_id,payload,fetched_at) VALUES(?,?,?) "
        f"ON CONFLICT(mal_id) DO UPDATE SET payload=excluded.payload,fetched_at=excluded.fetched_at",
        (mal_id, json.dumps(payload, ensure_ascii=False), datetime.now().isoformat(timespec="seconds")),
    )
    con.commit()


def payload_data(payload: dict[str, Any]) -> Any:
    return payload.get("data", payload)


def item_id(item: dict[str, Any]) -> int | None:
    try:
        return int(item.get("mal_id") or item.get("id"))
    except (TypeError, ValueError):
        return None


def coletar_temporada(
    api: ApiClient,
    ano: int,
    season: str,
    limit: int,
    con: sqlite3.Connection | None = None,
) -> list[dict[str, Any]]:
    if con is not None:
        cached = con.execute(
            "SELECT payload FROM season_cache WHERE year=? AND season=?",
            (ano, season),
        ).fetchone()
        if cached:
            try:
                print(f"[CACHE] Temporada {season} {ano}")
                return json.loads(cached[0])
            except json.JSONDecodeError:
                pass

    encontrados: dict[int, dict[str, Any]] = {}
    page = 1
    while page <= 500:
        payload = api.tenrai(f"seasons/{ano}/{season}", {"page": page, "limit": limit})
        data = payload_data(payload)
        if isinstance(data, dict):
            data = [data]
        if not isinstance(data, list) or not data:
            break
        for item in data:
            if isinstance(item, dict):
                mid = item_id(item)
                if mid:
                    limpar_titulos_extras_mal(item)
                    encontrados[mid] = item
        pagination = payload.get("pagination") or {}
        last_page = pagination.get("last_visible_page")
        if pagination.get("has_next_page") is False or (last_page and page >= int(last_page)) or len(data) < limit:
            break
        page += 1
    result = list(encontrados.values())
    if con is not None:
        con.execute(
            "INSERT INTO season_cache(year,season,payload,fetched_at) VALUES(?,?,?,?) "
            "ON CONFLICT(year,season) DO UPDATE SET payload=excluded.payload,fetched_at=excluded.fetched_at",
            (ano, season, json.dumps(result, ensure_ascii=False), datetime.now().isoformat(timespec="seconds")),
        )
        con.commit()
    return result


def limpar_titulos_extras_mal(data: dict[str, Any]) -> dict[str, Any]:
    """Descarta sinônimos e título japonês alternativo; conserva romanizado e inglês."""
    data.pop("title_synonyms", None)
    data.pop("title_japanese", None)
    return data


def enriquecer_mal(api: ApiClient, con: sqlite3.Connection, mal_id: int) -> dict[str, Any] | None:
    cached = cache_get(con, "mal_cache", mal_id)
    if cached:
        cleaned = limpar_titulos_extras_mal(cached)
        if cleaned != cached:
            cache_put(con, "mal_cache", mal_id, cleaned)
        return cleaned
    data = payload_data(api.tenrai(f"anime/{mal_id}/full"))
    if isinstance(data, dict):
        data = limpar_titulos_extras_mal(data)
        cache_put(con, "mal_cache", mal_id, data)
        return data
    return None


def enriquecer_anilist(api: ApiClient, con: sqlite3.Connection, mal_id: int) -> dict[str, Any] | None:
    cached = cache_get(con, "anilist_cache", mal_id)
    if cached:
        # Cache negativo evita consultar novamente IDs que o AniList não possui.
        return cached
    data = api.anilist(mal_id)
    if isinstance(data, dict):
        cache_put(con, "anilist_cache", mal_id, data)
        return data
    return None


def idioma_por_pais(pais: str, cfg: dict[str, Any] | None = None) -> str:
    """Infere o idioma provável a partir do país de produção.

    País de origem e faixa de áudio não são exatamente a mesma coisa; este
    campo é uma inferência para organizar o catálogo, não uma verificação do áudio.
    """
    pais = (pais or "").upper()
    origem_cfg = (cfg or {}).get("origem", {})
    mapping = origem_cfg.get("idioma_por_pais", {})
    if pais in mapping:
        return str(mapping[pais])
    return "unknown"


def tipo_animacao_por_pais(pais: str, cfg: dict[str, Any] | None = None) -> str:
    pais = (pais or "").upper()
    origem_cfg = (cfg or {}).get("origem", {})
    mapping = origem_cfg.get("tipo_animacao_por_pais", {})
    if pais in mapping:
        return str(mapping[pais])
    return f"animacao_de_outro_pais:{pais}" if pais else "anime_japones_presumido"



def aplicar_origem_por_etiquetas(anime: dict[str, Any], cfg: dict[str, Any]) -> dict[str, Any]:
    """Reconhece origem não japonesa quando uma fonte escreve isso explicitamente.

    A origem confirmada pelo AniList sempre tem prioridade. As etiquetas são
    usadas apenas quando o catálogo assumiu JP por falta de país no AniList.
    """
    if anime.get("origem_status") != "pais_japones_assumido_por_padrao_mal":
        return anime

    markers = cfg.get("origem", {}).get("marcadores_pais", {})
    categories = [normalizar(x) for x in todas_categorias(anime)]
    for country, terms in markers.items():
        matched = next(
            (term for term in terms if any(normalizar(term) == cat or normalizar(term) in cat for cat in categories)),
            None
        )
        if matched:
            country = str(country).upper()
            anime["pais_origem"] = country
            anime["idioma_original"] = idioma_por_pais(country, cfg)
            anime["tipo_animacao_origem"] = tipo_animacao_por_pais(country, cfg)
            anime["origem_status"] = "pais_inferido_por_etiqueta_explicita"
            anime["origem_etiqueta_detectada"] = matched
            break
    return anime


def normalizar_anime(mal: dict[str, Any], ani: dict[str, Any] | None, season_year: int, season: str, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    mal_id = item_id(mal) or item_id(mal.get("data", {}))
    mal = mal.get("data", mal) if isinstance(mal.get("data"), dict) else mal
    anilist_not_found = bool(ani and ani.get("__not_found__"))
    anilist_status = "nao_encontrado" if anilist_not_found else ("ok" if ani else "indisponivel_ou_nao_consultado")
    if anilist_not_found:
        ani = None
    ani_title = (ani or {}).get("title") or {}
    genres = texto_lista(mal.get("genres"))
    themes = texto_lista(mal.get("themes"))
    demographics = texto_lista(mal.get("demographics"))
    title = str(mal.get("title") or ani_title.get("romaji") or "").strip()
    title_english = str(mal.get("title_english") or ani_title.get("english") or "").strip()
    origem_cfg = (cfg or {}).get("origem", {})
    country = str((ani or {}).get("countryOfOrigin") or "").upper()
    if country:
        language = idioma_por_pais(country, cfg)
        production_type = tipo_animacao_por_pais(country, cfg)
        origin_status = "pais_confirmado_anilist"
    else:
        # Regra do catálogo: obras sazonais do MAL são japonesas por padrão,
        # exceto quando uma fonte identifica outro país ou o usuário corrige.
        country = str(origem_cfg.get("pais_padrao_sem_correspondencia", "JP")).upper()
        language = str(origem_cfg.get("idioma_padrao_sem_correspondencia", "ja"))
        production_type = tipo_animacao_por_pais(country, cfg)
        if production_type == "anime_japones":
            production_type = "anime_japones_presumido"
        origin_status = "pais_japones_assumido_por_padrao_mal"
    return {
        "mal_id": mal_id,
        "titulo_romanizado": title,
        "titulo_ingles": title_english,
        "tipo": str(mal.get("type") or (ani or {}).get("format") or ""),
        "episodios": mal.get("episodes"),
        "status": str(mal.get("status") or (ani or {}).get("status") or ""),
        "data_inicio": data_mal(mal.get("aired", {}).get("from") if isinstance(mal.get("aired"), dict) else mal.get("start_date")) or data_mal((ani or {}).get("startDate")),
        "data_fim": data_mal(mal.get("aired", {}).get("to") if isinstance(mal.get("aired"), dict) else mal.get("end_date")) or data_mal((ani or {}).get("endDate")),
        "ano_temporada": season_year,
        "temporada": season,
        "generos_mal": genres,
        "temas_mal": themes,
        "demografia_mal": demographics,
        "generos_anilist": texto_lista((ani or {}).get("genres")),
        "tags_anilist": [
            {"nome": t.get("name", ""), "categoria": t.get("category", ""), "relevancia": t.get("rank"), "adulto": t.get("isAdult")}
            for t in (ani or {}).get("tags", []) if isinstance(t, dict) and t.get("name")
        ],
        "categorias_externas": [],
        "idioma_original": language,
        "pais_origem": country,
        "tipo_animacao_origem": production_type,
        "origem_status": origin_status,
        "classificacao_etaria": str(mal.get("rating") or "").strip(),
        "genero_personagem": "",
        "personagem_referencia": "",
        "sinopse_mal_en": str(mal.get("synopsis") or "").strip(),
        "url_mal": f"https://myanimelist.net/anime/{mal_id}" if mal_id else "",
        "url_anilist": f"https://anilist.co/anime/{(ani or {}).get('id')}" if (ani or {}).get("id") else "",
        "motivos_revisao": [],
        "motivos_exclusao": [],
        "classificacao": "pendente",
        "anilist_status": anilist_status
    }


def comando_libreoffice() -> str:
    binary = shutil.which("libreoffice") or shutil.which("soffice")
    if not binary:
        raise RuntimeError(
            "LibreOffice não foi encontrado. Instale com: sudo apt install libreoffice-calc"
        )
    return binary


def ods_para_csv_temporario(path: Path, temp_dir: Path) -> Path:
    """Converte a primeira planilha ODS para CSV temporário apenas para leitura."""
    profile = temp_dir / "lo_profile"
    profile.mkdir(exist_ok=True)
    result = subprocess.run(
        [
            comando_libreoffice(), f"-env:UserInstallation={profile.as_uri()}",
            "--headless", "--norestore", "--nofirststartwizard", "--convert-to",
            "csv:Text - txt - csv (StarCalc):44,34,76,1",
            "--outdir", str(temp_dir), str(path)
        ],
        capture_output=True, text=True, timeout=120
    )
    output = temp_dir / f"{path.stem}.csv"
    if result.returncode != 0 or not output.exists():
        raise RuntimeError(
            f"Não foi possível ler {path.name} como ODS. "
            f"Detalhes: {(result.stderr or result.stdout).strip()}"
        )
    return output


def ler_csv_legado(path: Path) -> list[dict[str, str]]:
    """Leitor temporário apenas para migrar planilhas antigas para ODS."""
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def juntar_valores(values: Any) -> str:
    if not isinstance(values, list):
        return str(values or "")
    return "; ".join(str(value) for value in values if value)


def generos_por_fonte(anime: dict[str, Any]) -> str:
    partes = []
    mal = ", ".join(str(value) for value in anime.get("generos_mal", []) or [] if value)
    ani = ", ".join(str(value) for value in anime.get("generos_anilist", []) or [] if value)
    if mal:
        partes.append(f"MAL\n{mal}")
    if ani:
        partes.append(f"AniList\n{ani}")
    return "\n\n".join(partes)


def linha_para_ods(row: dict[str, Any], fields: list[str]) -> dict[str, Any]:
    """Aplica nomes curtos, junções e ordem amigável sem alterar o JSON interno."""
    if "generos_mal" not in row and "categorias_desejadas_encontradas" not in row:
        return {key: row.get(key) for key in fields}
    year = row.get("ano_temporada", "")
    season = str(row.get("temporada") or "").strip().lower()
    year_season = f"{year} {season}" if year and season else str(year or "")
    values = {
        "titulo_romanizado": row.get("titulo_romanizado", ""),
        "titulo_ingles": row.get("titulo_ingles", ""),
        "categorias": juntar_valores(row.get("categorias_desejadas_encontradas", [])),
        "generos": generos_por_fonte(row),
        "tema_mal": juntar_valores(row.get("temas_mal", [])),
        "demografia_mal": juntar_valores(row.get("demografia_mal", [])),
        "ano_temporada": year_season,
        "tipo": row.get("tipo", ""),
        "episodios": row.get("episodios", ""),
        "status": row.get("status", ""),
        "data_inicio": row.get("data_inicio", ""),
        "data_fim": row.get("data_fim", ""),
        "classificacao_etaria": row.get("classificacao_etaria", ""),
        "idioma_original": row.get("idioma_original", ""),
        "pais_origem": row.get("pais_origem", ""),
        "tipo_animacao_origem": row.get("tipo_animacao_origem", ""),
        "origem_status": row.get("origem_status", "")
    }
    return {key: values.get(key, row.get(key)) for key in fields}


def valor_para_planilha(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, bool):
        return "Sim" if value else "Não"
    return str(value)


def exportar_ods(
    path: Path,
    rows: list[dict[str, Any]],
    fields: list[str] | None = None,
    new_ids: set[int] | None = None,
) -> None:
    """Gera ODS; novas entradas ficam no topo e são sinalizadas pelo formatador."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if fields is None:
        fields = list(rows[0].keys()) if rows else list(ODS_FIELDS)
    fields = list(fields)
    new_ids = new_ids or set()
    # A ordenação é estável: apenas move as novidades para o topo e
    # preserva a ordem original dos demais registros.
    ordered_rows = sorted(
        rows,
        key=lambda row: 0 if int(row.get("mal_id") or 0) in new_ids else 1,
    )
    highlighted_rows = [
        index + 1
        for index, row in enumerate(ordered_rows)
        if int(row.get("mal_id") or 0) in new_ids
    ]
    if highlighted_rows:
        ODS_PENDENTES_NOVOS[str(path.resolve())] = highlighted_rows
    with tempfile.TemporaryDirectory(prefix="meus_animes_ods_write_") as tmp:
        temp_root = Path(tmp)
        source_dir = temp_root / "source"
        output_dir = temp_root / "output"
        source_dir.mkdir()
        output_dir.mkdir()
        csv_path = source_dir / f"{path.stem}.csv"
        with csv_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            for row in ordered_rows:
                writer.writerow({key: valor_para_planilha(value) for key, value in linha_para_ods(row, fields).items()})
        profile = temp_root / "lo_profile"
        profile.mkdir()
        result = subprocess.run(
            [
                comando_libreoffice(), f"-env:UserInstallation={profile.as_uri()}",
                "--headless", "--norestore", "--nofirststartwizard",
                "--convert-to", "ods:calc8", "--outdir", str(output_dir), str(csv_path)
            ],
            capture_output=True, text=True, timeout=180
        )
        generated = output_dir / f"{path.stem}.ods"
        if result.returncode != 0 or not generated.exists():
            raise RuntimeError(
                f"Não foi possível gerar {path.name}. "
                f"Detalhes: {(result.stderr or result.stdout).strip()}"
            )
        shutil.copy2(generated, path)
        ODS_PENDENTES_FORMATACAO.append(path.resolve())


def ler_planilha_ods(path_ods: Path, csv_legado: Path | None = None) -> list[dict[str, str]]:
    if path_ods.exists():
        with tempfile.TemporaryDirectory(prefix="meus_animes_ods_read_") as tmp:
            csv_path = ods_para_csv_temporario(path_ods, Path(tmp))
            with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
                return list(csv.DictReader(f))

    # Migração automática dos CSVs antigos: cria ODS e continua usando o novo formato.
    if csv_legado and csv_legado.exists():
        rows = ler_csv_legado(csv_legado)
        with csv_legado.open("r", encoding="utf-8-sig", newline="") as legacy_file:
            headers = next(csv.reader(legacy_file), [])
        exportar_ods(path_ods, rows, headers)
        print(f"[MIGRAÇÃO] {csv_legado.name} -> {path_ods.name}")
        return rows
    return []


def carregar_enriquecimentos():
    externas: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in ler_planilha_ods(DATA_DIR / "categorias_externas.ods", DATA_DIR / "categorias_externas.csv"):
        try:
            mid = int(row["mal_id"])
            row["categorias_lista"] = [x.strip() for x in (row.get("categorias") or "").split(";") if x.strip()]
            externas[mid].append(row)
        except (ValueError, KeyError):
            pass

    genders: dict[Any, dict[str, str]] = {}
    for row in ler_planilha_ods(DATA_DIR / "genero_personagem.ods", DATA_DIR / "genero_personagem.csv"):
        try:
            if row.get("mal_id", "").strip():
                genders[int(row["mal_id"])] = row
            elif row.get("titulo_romanizado", "").strip():
                genders["titulo:" + chave_titulo(row["titulo_romanizado"])] = row
        except (ValueError, KeyError):
            pass
    return externas, genders


def coletar(args: argparse.Namespace, cfg: dict[str, Any]) -> list[dict[str, Any]]:
    ano_final = args.ano_final or datetime.now().year
    ano_inicial = args.ano_inicial or int(cfg["coleta"].get("ano_inicial", 2010))
    limit = int(cfg["coleta"].get("itens_por_pagina", 100))
    con = abrir_db()
    api = ApiClient(cfg, os.getenv("TENRAI_SERVER_KEY"))

    # O catálogo existente é a fonte persistente. Uma nova coleta acrescenta
    # IDs ainda ausentes, sem apagar obras obtidas em execuções anteriores.
    existing = load_json(CATALOG_JSON, [])
    catalog_by_id: dict[int, dict[str, Any]] = {
        int(row["mal_id"]): row
        for row in existing
        if isinstance(row, dict) and str(row.get("mal_id", "")).isdigit()
    }
    initial_count = len(catalog_by_id)

    raw_by_id: dict[int, dict[str, Any]] = {}
    seasons = args.temporadas or cfg["coleta"].get("temporadas", list(SEASONS))
    for year in range(ano_inicial, ano_final + 1):
        for season in seasons:
            print(f"[COLETA] {season} {year}")
            try:
                items = coletar_temporada(api, year, season, limit, con)
            except Exception as exc:
                print(f"[AVISO] Falha em {season} {year}: {exc}", file=sys.stderr)
                continue
            for item in items:
                mid = item_id(item)
                if mid:
                    item["_season_year"] = year
                    item["_season"] = season
                    raw_by_id[mid] = item
            print(f"         {len(items)} itens; {len(raw_by_id)} IDs encontrados")

    externas, genders = carregar_enriquecimentos()
    overrides = load_json(OVERRIDES_PATH, {})
    ids_novos = [mid for mid in sorted(raw_by_id) if mid not in catalog_by_id]
    print(f"[COLETA] {len(ids_novos)} obras ainda não existentes; {len(catalog_by_id)} preservadas.")

    for index, mid in enumerate(ids_novos, 1):
        item = raw_by_id[mid]
        mal_detail: dict[str, Any] = item
        if args.detalhes_mal and cfg["coleta"].get("buscar_detalhes_mal", True):
            try:
                mal_detail = enriquecer_mal(api, con, mid) or item
            except Exception as exc:
                print(f"[AVISO] Detalhes MAL {mid}: {exc}", file=sys.stderr)
        ani = enriquecer_anilist(api, con, mid) if args.anilist and cfg["coleta"].get("enriquecer_anilist", True) else None
        anime = normalizar_anime(mal_detail, ani, int(item["_season_year"]), str(item["_season"]), cfg)
        if not anime.get("titulo_romanizado"):
            anime["titulo_romanizado"] = str(item.get("title") or f"MAL {mid}")
        anime["categorias_externas"] = externas.get(mid, [])
        aplicar_origem_por_etiquetas(anime, cfg)
        manual_gender = genders.get(mid) or genders.get("titulo:" + chave_titulo(anime["titulo_romanizado"])) or {}
        anime["genero_personagem"] = manual_gender.get("genero_personagem", "")
        anime["personagem_referencia"] = manual_gender.get("personagem", "")
        anime["override"] = overrides.get(str(mid), {})
        if anime["idioma_original"] == "unknown":
            anime["motivos_revisao"].append("idioma_do_pais_de_origem_nao_mapeado")
        catalog_by_id[mid] = anime

        if index % 50 == 0 or index == len(ids_novos):
            merged = sorted(catalog_by_id.values(), key=lambda row: int(row.get("mal_id") or 0))
            save_json(CATALOG_JSON, merged)
            print(f"[PROGRESSO] {index}/{len(ids_novos)} novos; catálogo total {len(merged)}")

    catalog = sorted(catalog_by_id.values(), key=lambda row: int(row.get("mal_id") or 0))
    save_json(CATALOG_JSON, catalog)
    exportar_ods(CATALOG_ODS, catalog, ODS_FIELDS)
    formatar_planilhas_pendentes()
    con.close()
    print(
        f"[OK] Catálogo preservado: {len(catalog)} obras "
        f"({len(catalog) - initial_count} adicionadas nesta execução)."
    )
    return catalog


def todas_categorias(anime: dict[str, Any]) -> list[str]:
    """Categorias históricas usadas pela classificação geral e pela origem."""
    result = []
    for field in ("generos_mal", "temas_mal", "demografia_mal", "generos_anilist"):
        for value in anime.get(field, []) or []:
            if value and value not in result:
                result.append(str(value))
    for tag in anime.get("tags_anilist", []) or []:
        name = tag.get("nome") if isinstance(tag, dict) else str(tag)
        if name and name not in result:
            result.append(name)
    for external in anime.get("categorias_externas", []) or []:
        for name in external.get("categorias_lista", []) or []:
            if name and name not in result:
                result.append(name)
    return result


def categorias_para_regras(anime: dict[str, Any]) -> list[str]:
    """Agrega todas as fontes para regras sem alterar a classificação padrão."""
    result = list(todas_categorias(anime))
    for tag in anime.get("tags_anilist", []) or []:
        if isinstance(tag, dict):
            category = str(tag.get("categoria") or "").strip()
            if category and category not in result:
                result.append(category)
    return result


def categorias_fora_tags_anilist(anime: dict[str, Any]) -> list[str]:
    """Categorias de outras fontes, sem as tags com rank do AniList."""
    result = []
    for field in ("generos_mal", "temas_mal", "demografia_mal", "generos_anilist"):
        for value in anime.get(field, []) or []:
            if value and value not in result:
                result.append(str(value))
    for external in anime.get("categorias_externas", []) or []:
        for name in external.get("categorias_lista", []) or []:
            if name and name not in result:
                result.append(str(name))
    return result


def avaliar_regra_gore(anime: dict[str, Any], rules: dict[str, Any]) -> list[str]:
    """Só bloqueia a tag AniList Gore a partir da relevância configurada (0–100)."""
    threshold = float(rules.get("gore_relevancia_minima_para_excluir", 50))
    motivos = []
    gore_tags = [
        tag for tag in anime.get("tags_anilist", []) or []
        if isinstance(tag, dict) and normalizar(tag.get("nome")) == "gore"
    ]

    for tag in gore_tags:
        relevance = tag.get("relevancia")
        try:
            relevance_value = float(relevance)
        except (TypeError, ValueError):
            relevance_value = None

        # Sem rank não é possível confirmar que a relevância está abaixo de 50.
        # Nesse caso, mantém o bloqueio por precaução.
        if relevance_value is None:
            motivos.append("gore_anilist_relevancia_indisponivel")
        elif relevance_value >= threshold:
            motivos.append(
                f"gore_anilist_relevancia_{relevance_value:g}_maior_ou_igual_{threshold:g}"
            )

    # Um rótulo Gore vindo do MAL ou de outra fonte continua sendo bloqueado:
    # somente a tag nativa do AniList tem o percentual/rank usado nesta regra.
    if tem_termo(categorias_fora_tags_anilist(anime), ["gore"]):
        motivos.append("categoria_bloqueada:Gore_fonte_sem_rank_anilist")

    return motivos


def tem_termo(categories: Iterable[str], terms: Iterable[str]) -> list[str]:
    """Compara etiquetas completas/frases sem falsos positivos por pedaços de palavra."""
    found = []
    normalized_terms = [normalizar(t) for t in terms if normalizar(t)]
    for value in categories:
        norm = normalizar(value)
        for term in normalized_terms:
            pattern = r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])"
            if re.search(pattern, norm):
                found.append(str(value))
                break
    return found


def principal_romance(anime: dict[str, Any], override: dict[str, Any]) -> bool:
    forced = override.get("categoria_principal") or override.get("primary_category")
    if forced:
        return normalizar(forced) == "romance"
    genres = [normalizar(x) for x in anime.get("generos_mal", []) or []]
    return bool(genres and genres[0] == "romance")


def inferir_genero(anime: dict[str, Any], override: dict[str, Any]) -> str:
    manual = normalizar(override.get("genero_personagem") or anime.get("genero_personagem") or "")
    if manual in {"homem", "masculino", "male", "m"}:
        return "Homem"
    if manual in {"mulher", "feminino", "female", "f"}:
        return "Mulher"
    if manual in {"indefinido", "nao binario", "agenero", "sem genero"}:
        return "Revisar_genero"
    tags = [normalizar(t.get("nome", "")) for t in anime.get("tags_anilist", []) if isinstance(t, dict)]
    male = any(t in {"male protagonist", "primarily male cast"} for t in tags)
    female = any(t in {"female protagonist", "primarily female cast"} for t in tags)
    if male and not female:
        return "Homem"
    if female and not male:
        return "Mulher"
    return "Revisar_genero"


def avaliar_anime(anime: dict[str, Any], cfg: dict[str, Any]) -> dict[str, Any]:
    rules = cfg["classificacao"]
    override = anime.get("override") or {}
    categories = todas_categorias(anime)
    mal_genres = anime.get("generos_mal", []) or []
    normalized_genres = [normalizar(x) for x in mal_genres]
    excluded, review = [], []

    if override.get("ignorar") is True or override.get("excluded") is True:
        excluded.append("exclusao_manual")
    if override.get("incluir") is True or override.get("include") is True:
        excluded = []

    manual_country = str(override.get("pais_origem") or "").upper()
    if manual_country:
        anime["pais_origem"] = manual_country
        anime["idioma_original"] = override.get("idioma_original") or idioma_por_pais(manual_country, cfg)
        anime["tipo_animacao_origem"] = tipo_animacao_por_pais(manual_country, cfg)
        anime["origem_status"] = "pais_corrigido_manualmente"
    elif override.get("idioma_original"):
        anime["idioma_original"] = str(override["idioma_original"]).lower()
        anime["origem_status"] = "idioma_corrigido_manualmente"

    language = str(override.get("idioma_original") or anime.get("idioma_original") or "unknown").lower()
    if language in rules.get("excluir_idiomas_originais", ["zh"]):
        excluded.append("audio_original_chines")
    elif language == "unknown":
        review.append("idioma_original_nao_verificado")
        if rules.get("exigir_idioma_original_verificado"):
            excluded.append("idioma_original_desconhecido")

    # Obras explicitamente indicadas pelo usuário como exemplos de narrativas a excluir.
    excluded_ids = {int(x) for x in rules.get("excluir_mal_ids", []) if str(x).isdigit()}
    title_candidates = [
        anime.get("titulo_romanizado", ""),
        anime.get("titulo_ingles", "")
    ]
    excluded_titles = rules.get("excluir_titulos", [])
    if int(anime.get("mal_id") or 0) in excluded_ids:
        excluded.append("obra_excluida_por_id_manual")
    elif tem_termo(title_candidates, excluded_titles):
        excluded.append("obra_excluida_por_titulo_manual")
    if tem_termo(title_candidates, ["idol"]):
        excluded.append("termo_bloqueado_titulo:idol")

    blocked = rules.get("excluir_generos_e_temas", [])
    blocked_matches = tem_termo(categories, blocked)
    blocked_matches = [x for x in blocked_matches if normalizar(x) != "romance"]
    excluded.extend(f"categoria_bloqueada:{x}" for x in blocked_matches)

    # A sinopse original do MAL é analisada em inglês, sem tradução. A busca
    # usa limites de palavra para não confundir Idol com iDOLM@STER/Devidol.
    synopsis = str(anime.get("sinopse_mal_en") or "").strip()
    synopsis_blocked = tem_termo([synopsis], [*blocked, "idol"]) if synopsis else []
    excluded.extend(f"termo_bloqueado_sinopse:{x}" for x in synopsis_blocked)
    excluded.extend(avaliar_regra_gore(anime, rules))

    romance_main = principal_romance(anime, override)
    romance_in_genres = any(g in {"romance", "romantic comedy"} for g in normalized_genres)
    if romance_in_genres and not romance_main and rules.get("romance_secundario_excluir", True):
        excluded.append("romance_nao_e_genero_principal")

    if rules.get("kids_excluir_automaticamente", True):
        if tem_termo(categories, ["kids", "kodomo", "for children", "infantil"]):
            excluded.append("kids_ou_kodomo")
    rating = normalizar(anime.get("classificacao_etaria", ""))
    adult_ratings = [normalizar(x) for x in rules.get(
        "excluir_classificacao_etaria",
        ["rx", "hentai", "r+", "18+", "r18", "adult", "nsfw"]
    )]
    if any(term and term in rating for term in adult_ratings) or "mild nudity" in rating:
        excluded.append("classificacao_adulta_mal")
    if any(bool(tag.get("adulto")) for tag in anime.get("tags_anilist", []) if isinstance(tag, dict)):
        excluded.append("tag_adulta_anilist")
    if rating in [normalizar(x) for x in rules.get("classificacao_kids_para_revisao", [])]:
        review.append("classificacao_pg_criancas_verificar_se_e_muito_infantil")

    cross_species = bool(override.get("romance_entre_racas_diferentes", override.get("cross_species_romance", False)))
    human_form = bool(override.get("outra_raca_assume_forma_humana", override.get("romance_human_form", False)))
    if romance_main and cross_species and not human_form:
        excluded.append("romance_entre_racas_diferentes_sem_excecao_humana")

    race_folders = []
    for folder, terms in rules.get("racas_isoladas", {}).items():
        if tem_termo(categories, terms) or (synopsis and tem_termo([synopsis], terms)):
            race_folders.append(folder)
    for folder in override.get("racas", []) or []:
        if folder in rules.get("racas_isoladas", {}) and folder not in race_folders:
            race_folders.append(folder)

    gender_folder = inferir_genero(anime, override)
    main_terms = rules.get("generos_principais", []) + rules.get("temas_desejados", [])
    main_matches = tem_termo(categories, main_terms)
    if any(normalizar(x) in {"alchemy", "alquimia"} for x in main_matches):
        primary = normalizar(override.get("categoria_principal") or (mal_genres[0] if mal_genres else ""))
        if primary in {"alchemy", "alquimia"}:
            main_matches = [x for x in main_matches if normalizar(x) not in {"alchemy", "alquimia"}]

    # Temas contextuais descrevem obras já compatíveis, mas não aprovam sozinhos.
    # Isso evita que política, sobrevivência ou found family sejam critérios amplos
    # sem um gênero ou tema principal que sustente a entrada em Principal.
    if main_matches:
        context_matches = tem_termo(categories, rules.get("temas_contextuais", []))
        main_matches.extend(x for x in context_matches if x not in main_matches)

    # A mesma política de exclusão vale para TODAS as pastas.
    # Um título pode aparecer em mais de uma pasta isolada (ex.: Romance e Vampiro),
    # mas nunca entra em Principal se for Romance principal ou tiver uma raça isolada.
    approved_folders: list[str] = []
    if not excluded:
        if romance_main:
            approved_folders.append("Romance")
        for folder in race_folders:
            if folder not in approved_folders:
                approved_folders.append(folder)
        if not approved_folders and main_matches:
            approved_folders.append("Principal")

    if excluded:
        category = "Excluido"
    elif "Romance" in approved_folders:
        category = "Romance"
    elif race_folders:
        category = "Raca_isolada"
    elif "Principal" in approved_folders:
        category = "Principal"
    else:
        category = "Fora_do_escopo"

    anime["motivos_exclusao"] = sorted(set(excluded))
    anime["motivos_revisao"] = sorted(set(review))
    anime["genero_personagem"] = gender_folder
    anime["classificacao"] = category
    anime["pastas_aprovadas"] = approved_folders
    anime["categorias_desejadas_encontradas"] = main_matches
    anime["racas_encontradas"] = race_folders
    anime["genero_principal_estimado"] = override.get("categoria_principal") or (mal_genres[0] if mal_genres else "")
    return anime


def escrever_lista_ods(path: Path, rows: list[dict[str, Any]]) -> None:
    """As listas de todas as pastas compartilham exatamente as mesmas colunas."""
    exportar_ods(path, rows, ODS_FIELDS)


def formatar_planilhas_pendentes() -> None:
    """Centraliza todas as células ODS geradas nesta execução em um único LibreOffice."""
    if not ODS_PENDENTES_FORMATACAO:
        return
    helper = ROOT / "scripts" / "formatar_ods.py"
    system_python = Path("/usr/bin/python3")
    if not system_python.exists():
        raise RuntimeError(
            "O Python do sistema não foi encontrado. Instale python3-uno com: "
            "sudo apt install python3-uno"
        )
    with tempfile.TemporaryDirectory(prefix="meus_animes_novos_") as temp:
        metadata = Path(temp) / "novas_linhas.json"
        metadata.write_text(json.dumps(ODS_PENDENTES_NOVOS, ensure_ascii=False), encoding="utf-8")
        command = [
            str(system_python), str(helper), "--new-rows-json", str(metadata),
            *[str(path) for path in ODS_PENDENTES_FORMATACAO],
        ]
        result = subprocess.run(command, capture_output=True, text=True, timeout=300)
    if result.returncode != 0:
        raise RuntimeError(
            "Não foi possível aplicar alinhamento central às planilhas ODS. "
            "Confira python3-uno (sudo apt install python3-uno). "
            f"Detalhes: {(result.stderr or result.stdout).strip()}"
        )
    ODS_PENDENTES_FORMATACAO.clear()
    ODS_PENDENTES_NOVOS.clear()


def arquivar_saidas_csv_legadas() -> None:
    """Move apenas relatórios gerados por versões antigas; nunca toca nos CSVs de entrada."""
    candidates = [
        DATA_DIR / "catalogo_animes.csv",
        DATA_DIR / "excluidos.csv",
        DATA_DIR / "fora_do_escopo.csv",
        DATA_DIR / "revisar_genero.csv",
        DATA_DIR / "revisar_idioma.csv",
        DATA_DIR / "relatorio_categorias_extras.csv",
        DATA_DIR / "titulos_portugues.csv",
        DATA_DIR / "titulos_portugues.ods",
        ROOT / "catalogo_animes.csv",
        *(ROOT / "biblioteca").rglob("animes.csv")
    ]
    for source in candidates:
        if not source.exists():
            continue
        destination = source.with_name(f"{source.stem}_legado{source.suffix}")
        counter = 2
        while destination.exists():
            destination = source.with_name(f"{source.stem}_legado_{counter}{source.suffix}")
            counter += 1
        shutil.move(str(source), str(destination))
        print(f"[ARQUIVO] {source.relative_to(ROOT)} -> {destination.relative_to(ROOT)}")


def gerar_relatorio_extras(animes: list[dict[str, Any]], cfg: dict[str, Any]) -> None:
    known = set(normalizar(x) for x in cfg["classificacao"].get("generos_principais", []))
    known.update(normalizar(x) for x in cfg["classificacao"].get("temas_desejados", []))
    known.update(normalizar(x) for x in cfg["classificacao"].get("temas_contextuais", []))
    for group in cfg["classificacao"].get("racas_isoladas", {}).values():
        known.update(normalizar(x) for x in group)
    known.update(normalizar(x) for x in cfg["classificacao"].get("excluir_generos_e_temas", []))
    known.update({"romance", "comedy", "comedia", "kids", "kodomo", "school", "escolar"})
    counts: Counter[tuple[str, str]] = Counter()
    examples: dict[tuple[str, str], set[str]] = defaultdict(set)
    for anime in animes:
        for tag in anime.get("tags_anilist", []) or []:
            if not isinstance(tag, dict):
                continue
            name = str(tag.get("nome") or "").strip()
            if name and normalizar(name) not in known:
                key = (name, str(tag.get("categoria") or "Tag AniList"))
                counts[key] += 1
                examples[key].add(anime.get("titulo_romanizado", ""))
        for ext in anime.get("categorias_externas", []) or []:
            for name in ext.get("categorias_lista", []) or []:
                if normalizar(name) not in known:
                    key = (name, str(ext.get("tipo") or "outro"))
                    counts[key] += 1
                    examples[key].add(str(ext.get("fonte") or "Fonte externa"))

    report_rows = []
    for (name, typ), count in sorted(counts.items(), key=lambda x: (-x[1], x[0][0].lower())):
        report_rows.append({
            "categoria_nova": name,
            "familia": typ,
            "quantidade_ocorrencias": count,
            "animes_ou_fontes_exemplo": " | ".join(sorted(x for x in examples[(name, typ)] if x)[:8])
        })
    exportar_ods(
        DATA_DIR / "relatorio_categorias_extras.ods",
        report_rows,
        ["categoria_nova", "familia", "quantidade_ocorrencias", "animes_ou_fontes_exemplo"]
    )
    with (DATA_DIR / "relatorio_categorias_extras.md").open("w", encoding="utf-8") as f:
        f.write("# Categorias extras encontradas\n\n")
        f.write("Tags de AniList e categorias de fontes externas ainda não contempladas na taxonomia. Revise antes de adicioná-las.\n\n")
        f.write("| Categoria | Família | Ocorrências | Exemplos |\n|---|---|---:|---|\n")
        for (name, typ), count in sorted(counts.items(), key=lambda x: (-x[1], x[0][0].lower())):
            ex = ", ".join(sorted(x for x in examples[(name, typ)] if x)[:4]).replace("|", "-")
            f.write(f"| {name} | {typ} | {count} | {ex} |\n")


def filtrar_removidos_pagina(
    rows: list[dict[str, Any]],
    page_id: str,
    removed_pages: dict[str, list[int]],
) -> list[dict[str, Any]]:
    """Aplica a lista persistente de remoções de uma página e seus aliases de saída."""
    aliases = {
        "Revisar_genero": "dados/revisar_genero",
        "Revisar_idioma": "dados/revisar_idioma",
        "Fora_do_escopo": "dados/fora_do_escopo",
        "Excluidos": "dados/excluidos",
    }
    blocked_values = list(removed_pages.get(page_id, []) or [])
    alias = aliases.get(page_id)
    if alias:
        blocked_values.extend(removed_pages.get(alias, []) or [])
    blocked = {
        int(value) for value in blocked_values
        if str(value).isdigit()
    }
    return [
        row for row in rows
        if int(row.get("mal_id") or 0) not in blocked
    ]


def ids_novos_na_pasta(current_ids: set[int], previous_ids: set[int]) -> set[int]:
    """Retorna apenas obras que entraram na pasta desde a classificação anterior."""
    return current_ids - previous_ids


def exportar_pasta_com_anos(
    path: Path,
    rows: list[dict[str, Any]],
    folder_key: str,
    novos_por_pasta: dict[str, set[int]],
) -> None:
    """Gera a planilha consolidada e uma planilha separada para cada ano."""
    new_ids = novos_por_pasta.get(folder_key, set())
    exportar_ods(path, rows, ODS_FIELDS, new_ids=new_ids)

    by_year: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        try:
            year = int(row.get("ano_temporada") or 0)
        except (TypeError, ValueError):
            continue
        if year:
            by_year[year].append(row)

    expected_year_files = set()
    for year, year_rows in sorted(by_year.items()):
        year_path = path.with_name(f"{path.stem}_{year}{path.suffix}")
        expected_year_files.add(year_path.resolve())
        exportar_ods(year_path, year_rows, ODS_FIELDS, new_ids=new_ids)

    # Remove somente planilhas anuais geradas anteriormente para anos que já
    # não possuem obras nesta pasta, evitando saídas antigas e desatualizadas.
    pattern = re.compile(rf"^{re.escape(path.stem)}_\d{{4}}{re.escape(path.suffix)}$")
    for old_file in path.parent.glob(f"{path.stem}_????{path.suffix}"):
        if pattern.fullmatch(old_file.name) and old_file.resolve() not in expected_year_files:
            old_file.unlink()


def reconstruir_historico_classificacao(
    animes: list[dict[str, Any]],
    subfolders: list[str],
) -> dict[str, list[int]]:
    """Recupera a última classificação do JSON legado na primeira execução com histórico."""
    members: dict[str, set[int]] = defaultdict(set)
    for anime in animes:
        try:
            mid = int(anime.get("mal_id") or 0)
        except (TypeError, ValueError):
            continue
        if not mid:
            continue

        classification = anime.get("classificacao")
        approved = anime.get("pastas_aprovadas") or []
        gender = anime.get("genero_personagem", "Revisar_genero")

        if classification == "Excluido":
            members["dados/excluidos"].add(mid)
        elif not approved:
            members["dados/fora_do_escopo"].add(mid)
        elif gender not in {"Homem", "Mulher"}:
            members["Revisar_genero"].add(mid)
            members["dados/revisar_genero"].add(mid)
        else:
            for folder in approved:
                if folder in subfolders:
                    members[f"{gender}/{folder}"].add(mid)

        if anime.get("idioma_original") == "unknown":
            members["Revisar_idioma"].add(mid)
            members["dados/revisar_idioma"].add(mid)

    return {key: sorted(ids) for key, ids in members.items()}


def valores_campo_regra(anime, campo):
    # Atalhos de classificação: o campo abrangente inclui todas as fontes.
    aliases = {
        "categoria": "categorias",        "todas_categorias": "categorias",
        "temas": "temas_mal",
        "tema": "temas_mal",
        "demografia": "demografia_mal",
        "demografias": "demografia_mal",
        "tags_anilist": "tags_anilist.nome",
        "tags": "tags_anilist.nome",
        "tags_anilist_nome": "tags_anilist.nome",
        "tags_anilist_categoria": "tags_anilist.categoria",
        "generos": "generos_mal",
        "generos_mal": "generos_mal",
        "generos_anilist": "generos_anilist",
    }
    normalized_field = campo.casefold().strip()
    campo = aliases.get(normalized_field, campo)
    if campo.casefold() == "categorias":
        return categorias_para_regras(anime)
    values = [anime]
    for part in campo.split("."):
        next_values = []
        for value in values:
            if isinstance(value, list):
                for item in value:
                    if isinstance(item, dict) and part in item:
                        next_values.append(item[part])
                    elif part in {"nome", "name"} and isinstance(item, str):
                        next_values.append(item)
            elif isinstance(value, dict) and part in value:
                next_values.append(value[part])
        values = next_values
    return [item for value in values for item in (value if isinstance(value, list) else [value]) if item is not None]


def regra_personalizada_corresponde(anime, regra):
    values = valores_campo_regra(anime, str(regra.get("campo") or ""))
    op, expected = regra.get("operador", "contem"), regra.get("valor", "")
    if op == "existe": return bool(values)
    if op == "nao_existe": return not values
    if op == "diferente":
        return bool(values) and all(normalizar(value) != normalizar(expected) for value in values)
    for value in values:
        actual = str(value)
        if op == "contem" and tem_termo([actual], [str(expected)]): return True
        if op == "igual" and normalizar(actual) == normalizar(expected): return True
        if op in {"maior", "menor"}:
            try:
                a, b = float(actual), float(expected)
                if (op == "maior" and a > b) or (op == "menor" and a < b): return True
            except (TypeError, ValueError): pass
        if op == "regex":
            try:
                if re.search(str(expected), actual, flags=re.IGNORECASE): return True
            except re.error as exc:
                raise ValueError(f"Regex inválida na regra {regra.get('id')}: {exc}") from exc
    return False


def carregar_regras_personalizadas():
    rules = load_json(CUSTOM_RULES_PATH, [])
    if not isinstance(rules, list): raise ValueError("config/regras_personalizadas.json deve conter uma lista.")
    return [r for r in rules if isinstance(r, dict) and r.get("ativa", True)]


def aplicar_regras_personalizadas(anime, regras, cfg):
    applied, excluded = [], list(anime.get("motivos_exclusao") or [])
    approved = list(anime.get("pastas_aprovadas") or [])
    allowed = set(cfg.get("pastas", {}).get("subpastas", [])) | {"Principal", "Romance"}
    for rule in regras:
        if not regra_personalizada_corresponde(anime, rule): continue
        rid, action, dest = str(rule.get("id", "?")), rule.get("acao"), str(rule.get("destino") or "")
        if action == "excluir":
            excluded.append(f"regra_personalizada:{rid}:{rule.get('nome', rid)}")
            applied.append(rid)
        elif action in {"aprovar", "adicionar_pasta"} and not excluded:
            if dest not in allowed: raise ValueError(f"Destino '{dest}' inválido na regra {rid}.")
            if action == "aprovar" and approved: continue
            if dest not in approved: approved.append(dest)
            applied.append(rid)
        elif action == "marcar_contextual":
            labels = anime.setdefault("anotacoes_regras_personalizadas", [])
            label = dest or str(rule.get("nome") or rid)
            if label not in labels: labels.append(label)
            desired = anime.setdefault("categorias_desejadas_encontradas", [])
            if label not in desired: desired.append(label)
            applied.append(rid)
    if excluded:
        anime["motivos_exclusao"] = sorted(set(excluded))
        anime["classificacao"], anime["pastas_aprovadas"] = "Excluido", []
    else:
        anime["pastas_aprovadas"] = approved
        if "Romance" in approved: anime["classificacao"] = "Romance"
        elif any(x not in {"Principal", "Romance"} for x in approved): anime["classificacao"] = "Raca_isolada"
        elif "Principal" in approved: anime["classificacao"] = "Principal"
    anime["regras_personalizadas_aplicadas"] = applied
    return anime


def gerenciar_regra(args):
    rules = load_json(CUSTOM_RULES_PATH, [])
    if not isinstance(rules, list): raise SystemExit("Arquivo de regras inválido.")
    if args.acao_regra == "listar":
        if not rules: print("Nenhuma regra personalizada cadastrada.")
        for r in rules:
            print(f"[{r.get('id')}] {r.get('nome')} | SE {r.get('campo')} {r.get('operador')} {r.get('valor', '')} | {r.get('acao')} {r.get('destino', '')}")
    elif args.acao_regra == "adicionar":
        if args.acao in {"aprovar", "adicionar_pasta"} and not args.destino:
            raise SystemExit("--destino é obrigatório para esta ação.")
        if args.operador not in {"existe", "nao_existe"} and args.valor is None:
            raise SystemExit("--valor é obrigatório para este operador.")
        rid = max([int(r.get("id", 0)) for r in rules if str(r.get("id", "")).isdigit()] or [0]) + 1
        rule = {"id": str(rid), "nome": args.nome, "campo": args.campo, "operador": args.operador,
                "valor": args.valor or "", "acao": args.acao, "ativa": True}
        if args.destino: rule["destino"] = args.destino
        rules.append(rule)
        save_json(CUSTOM_RULES_PATH, rules)
        print(f"Regra {rid} cadastrada. Aplique com: python scripts/meus_animes.py classificar --modo regras")
    elif args.acao_regra == "remover":
        updated = [r for r in rules if str(r.get("id")) != str(args.id_regra)]
        if len(updated) == len(rules): raise SystemExit(f"Regra {args.id_regra} não encontrada.")
        save_json(CUSTOM_RULES_PATH, updated)
        print(f"Regra {args.id_regra} removida. Reaplique com: python scripts/meus_animes.py classificar --modo regras")


MODOS_CLASSIFICACAO = ("completa", "exclusoes", "aprovacao", "genero", "idioma", "regras")


def deve_reclassificar_anime(
    anime: dict[str, Any],
    modo: str,
    termos: list[str] | None = None,
    mal_ids: set[int] | None = None,
) -> bool:
    """Seleciona registros de acordo com o tipo de alteração da taxonomia."""
    mal_id = int(anime.get("mal_id") or 0)
    explicit_id = bool(mal_ids and mal_id in mal_ids)
    classification = str(anime.get("classificacao") or "")
    gender = str(anime.get("genero_personagem") or "").strip().casefold().replace("_", " ")
    language = str(anime.get("idioma_original") or "").strip().casefold()

    if modo in {"completa", "regras"}:
        return True
    if modo == "exclusoes":
        # Uma nova exclusão nunca reconsidera títulos já excluídos.
        if classification == "Excluido":
            return False
        if explicit_id:
            return True
        if not termos:
            return False
        return bool(tem_termo(todas_categorias(anime), termos))
    if modo == "aprovacao":
        # Uma regra positiva só pode tirar do Fora_do_escopo obras cujo
        # gênero do personagem e idioma já estejam resolvidos.
        return (
            classification == "Fora_do_escopo"
            and gender in {"homem", "mulher"}
            and language not in {"", "unknown", "desconhecido"}
        )
    if modo == "genero":
        return explicit_id or gender in {"", "revisar genero"}
    if modo == "idioma":
        return explicit_id or language in {"", "unknown", "desconhecido"}
    raise ValueError(
        f"Modo inválido: {modo}. Opções: {', '.join(MODOS_CLASSIFICACAO)}"
    )


def formatar_duracao_classificacao(segundos: float) -> str:
    """Formata a duração final da classificação em um formato legível."""
    total = max(0, int(round(segundos)))
    horas, resto = divmod(total, 3600)
    minutos, segundos_restantes = divmod(resto, 60)
    if horas:
        return f"{horas} h {minutos:02d} min {segundos_restantes:02d} s"
    if minutos:
        return f"{minutos} min {segundos_restantes:02d} s"
    return f"{max(0.0, float(segundos)):.1f} s".replace(".", ",")


def classificar(
    cfg: dict[str, Any],
    modo: str = "completa",
    termos: list[str] | None = None,
    mal_ids: set[int] | None = None,
) -> None:
    if modo not in MODOS_CLASSIFICACAO:
        raise ValueError(f"Modo inválido: {modo}")
    if modo == "exclusoes" and not termos and not mal_ids:
        raise ValueError(
            "No modo exclusoes, informe --termo ou --mal-id para limitar a alteração."
        )
    if termos and modo != "exclusoes":
        raise ValueError("--termo só pode ser usado com --modo exclusoes.")

    inicio_classificacao = time.perf_counter()
    if not CATALOG_JSON.exists():
        raise SystemExit("Catálogo não encontrado. Execute primeiro o comando coletar.")
    animes = load_json(CATALOG_JSON, [])
    previous_state = load_json(CLASSIFICACAO_STATE, {})
    previous_members = previous_state.get("pastas", {}) if isinstance(previous_state, dict) else {}
    root = ROOT / "biblioteca"
    subfolders = cfg["pastas"].get("subpastas", ["Principal", "Romance", "Vampiro", "Lobisomem", "Demonio", "Youkai"])
    if not previous_members:
        # Captura a classificação anterior antes de avaliar e sobrescrever os campos.
        previous_members = reconstruir_historico_classificacao(animes, subfolders)
    overrides = load_json(OVERRIDES_PATH, {})
    external_map, gender_map = carregar_enriquecimentos()
    custom_rules = carregar_regras_personalizadas()
    evaluated = []
    reclassificados_ids: set[int] = set()
    # Reaproveita o cache completo do MAL; só consulta a API quando o detalhe
    # ainda não existe no SQLite ou quando a sinopse não está no catálogo.
    mal_con = abrir_db()
    mal_api = ApiClient(cfg, os.getenv("TENRAI_SERVER_KEY"))
    for anime in animes:
        mid = int(anime.get("mal_id") or 0)
        if not deve_reclassificar_anime(anime, modo, termos, mal_ids):
            evaluated.append(anime)
            continue

        if not anime.get("sinopse_mal_en") and mid:
            try:
                mal_detail = enriquecer_mal(mal_api, mal_con, mid)
                if mal_detail:
                    anime["sinopse_mal_en"] = str(mal_detail.get("synopsis") or "").strip()
            except Exception as exc:
                print(f"[AVISO] Sinopse MAL indisponível para {mid}: {exc}", file=sys.stderr)
        anime["override"] = {**(overrides.get(str(mid), {}) or {})}
        if mid in external_map:
            anime["categorias_externas"] = external_map[mid]
        anime.pop("titulo_portugues", None)
        anime.pop("titulos_alternativos", None)
        anime.pop("titulo_japones", None)
        aplicar_origem_por_etiquetas(anime, cfg)
        manual_gender = gender_map.get(mid) or gender_map.get("titulo:" + chave_titulo(anime.get("titulo_romanizado", "")))
        if manual_gender and manual_gender.get("genero_personagem"):
            anime["genero_personagem"] = manual_gender["genero_personagem"]
            anime["personagem_referencia"] = manual_gender.get("personagem", "")
        evaluated.append(aplicar_regras_personalizadas(avaliar_anime(anime, cfg), custom_rules, cfg))
        if mid:
            reclassificados_ids.add(mid)

    for gender in ["Homem", "Mulher"]:
        for sub in subfolders:
            (root / gender / sub).mkdir(parents=True, exist_ok=True)
    (root / "Revisar_genero").mkdir(parents=True, exist_ok=True)
    (root / "Revisar_idioma").mkdir(parents=True, exist_ok=True)

    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    excluded, out_scope, lang_review, gender_review = [], [], [], []
    for anime in evaluated:
        if anime.get("idioma_original") == "unknown":
            lang_review.append(anime)
        if anime.get("classificacao") == "Excluido":
            excluded.append(anime)
            continue

        approved = anime.get("pastas_aprovadas") or []
        if not approved:
            out_scope.append(anime)
            continue

        gender = anime.get("genero_personagem", "Revisar_genero")
        if gender not in {"Homem", "Mulher"}:
            gender_review.append(anime)
            continue

        for folder in approved:
            if folder in subfolders:
                groups[f"{gender}/{folder}"].append(anime)

    # Monta o conjunto de membros por pasta antes de exportar. A primeira
    # classificação estabelece a linha de base; depois, somente entradas novas
    # em cada pasta são destacadas.
    current_members: dict[str, set[int]] = {}
    folder_rows: dict[str, tuple[Path, list[dict[str, Any]]]] = {}
    for gender in ["Homem", "Mulher"]:
        for sub in subfolders:
            key = f"{gender}/{sub}"
            rows = groups.get(key, [])
            folder_rows[key] = (root / gender / sub / "animes.ods", rows)
            current_members[key] = {int(row["mal_id"]) for row in rows if row.get("mal_id")}

    extra_folders = {
        "Revisar_genero": (root / "Revisar_genero" / "animes.ods", gender_review),
        "Revisar_idioma": (root / "Revisar_idioma" / "animes.ods", lang_review),
        "dados/excluidos": (DATA_DIR / "excluidos.ods", excluded),
        "dados/fora_do_escopo": (DATA_DIR / "fora_do_escopo.ods", out_scope),
        "dados/revisar_genero": (DATA_DIR / "revisar_genero.ods", gender_review),
        "dados/revisar_idioma": (DATA_DIR / "revisar_idioma.ods", lang_review),
    }
    for key, (path, rows) in extra_folders.items():
        folder_rows[key] = (path, rows)
        current_members[key] = {int(row["mal_id"]) for row in rows if row.get("mal_id")}

    # Exclusões feitas pela interface web são específicas de cada página e
    # sobrevivem a futuras reclassificações. Os dados originais permanecem
    # preservados no catálogo JSON e nos caches.
    removed_pages = load_json(REMOVED_PAGES_PATH, {})
    for key, (path, rows) in list(folder_rows.items()):
        visible_rows = filtrar_removidos_pagina(rows, key, removed_pages)
        folder_rows[key] = (path, visible_rows)
        current_members[key] = {
            int(row["mal_id"]) for row in visible_rows if row.get("mal_id")
        }

    # Não marca tudo como novo na primeira execução: ela cria a linha de base.
    novos_por_pasta: dict[str, set[int]] = {}
    for key, current_ids in current_members.items():
        previous_ids = set(previous_members.get(key, []))
        novos_por_pasta[key] = ids_novos_na_pasta(current_ids, previous_ids) if key in previous_members else set()

    previous_sets = {
        key: {int(value) for value in values if str(value).isdigit()}
        for key, values in previous_members.items()
    }
    # Compara a composição de cada página com a classificação anterior.
    # Na primeira execução sem histórico, a classificação apenas estabelece
    # a linha de base e não contabiliza o catálogo inteiro como novidade.
    has_previous_history = bool(previous_members)
    adicionados_por_pagina = {
        key: (current_ids - previous_sets.get(key, set())) if has_previous_history else set()
        for key, current_ids in current_members.items()
    }
    removidos_por_pagina = {
        key: (previous_sets.get(key, set()) - current_ids) if has_previous_history else set()
        for key, current_ids in current_members.items()
    }
    changed_page_keys = {
        key for key, current_ids in current_members.items()
        if current_ids != previous_sets.get(key, set())
    }

    if modo == "completa":
        chaves_para_exportar = set(folder_rows)
        principal_changed = True
        exportar_ods(CATALOG_ODS, evaluated, ODS_FIELDS)
        gerar_relatorio_extras(evaluated, cfg)
    else:
        # Só regenera páginas cuja composição realmente mudou.
        chaves_para_exportar = changed_page_keys
        previous_principal = previous_sets.get("Homem/Principal", set()) | previous_sets.get("Mulher/Principal", set())
        current_principal = current_members.get("Homem/Principal", set()) | current_members.get("Mulher/Principal", set())
        principal_changed = previous_principal != current_principal

    if principal_changed:
        principal_rows = [
            anime for anime in evaluated
            if anime.get("classificacao") != "Excluido"
            and anime.get("genero_personagem") in {"Homem", "Mulher"}
            and "Principal" in (anime.get("pastas_aprovadas") or [])
            and int(anime.get("mal_id") or 0) not in {
                int(value) for value in (
                    removed_pages.get(f"{anime.get('genero_personagem')}/Principal", []) or []
                ) if str(value).isdigit()
            }
        ]
        exportar_ods(PRINCIPAL_ODS, principal_rows, ODS_FIELDS)

    for key, (path, rows) in folder_rows.items():
        if key in chaves_para_exportar:
            exportar_pasta_com_anos(path, rows, key, novos_por_pasta)

    formatar_planilhas_pendentes()
    mal_con.close()
    save_json(CATALOG_JSON, evaluated)

    # Atualiza o histórico somente depois de todas as planilhas terem sido
    # geradas e formatadas. Assim, uma falha não consome os destaques pendentes.
    save_json(CLASSIFICACAO_STATE, {
        "atualizado_em": datetime.now().isoformat(timespec="seconds"),
        "pastas": {key: sorted(ids) for key, ids in current_members.items()},
    })
    arquivar_saidas_csv_legadas()

    print(f"Modo de classificação: {modo}")
    if custom_rules:
        print("Aplicação das regras personalizadas:")
        for rule in custom_rules:
            rule_id = str(rule.get("id", "?"))
            matched_count = sum(
                1 for anime in evaluated
                if rule_id in [str(value) for value in (anime.get("regras_personalizadas_aplicadas") or [])]
            )
            print(f"  Regra [{rule_id}] {rule.get('nome', '')}: {matched_count} obra(s)")
    print(f"Registros reavaliados: {len(reclassificados_ids)} de {len(evaluated)}")
    print(f"Obras no catálogo: {len(evaluated)}")
    print(f"Excluídas: {len(excluded)} | Fora do escopo: {len(out_scope)}")
    print(f"Revisar gênero: {len(gender_review)} | Revisar idioma: {len(lang_review)}")
    print("Movimentação por página (comparada à classificação anterior):")
    for key in sorted(folder_rows):
        total_pagina = len(folder_rows[key][1])
        adicionados = len(adicionados_por_pagina.get(key, set()))
        removidos = len(removidos_por_pagina.get(key, set()))
        print(
            f"{key}: {total_pagina} "
            f"(+{adicionados} adicionados, -{removidos} excluídos)"
        )
    total_adicionados = sum(len(ids) for ids in adicionados_por_pagina.values())
    total_removidos = sum(len(ids) for ids in removidos_por_pagina.values())
    ids_adicionados = set().union(*adicionados_por_pagina.values()) if adicionados_por_pagina else set()
    ids_removidos = set().union(*removidos_por_pagina.values()) if removidos_por_pagina else set()
    print(
        f"Total de movimentações nas páginas: +{total_adicionados} entradas / "
        f"-{total_removidos} saídas "
        f"({len(ids_adicionados)} obras distintas adicionadas; "
        f"{len(ids_removidos)} distintas removidas)"
    )
    print("Catálogo aprovado Principal: catalogo_animes.ods")
    print("Catálogo completo: dados/catalogo_completo.ods")
    print("Relatório: dados/relatorio_categorias_extras.ods")
    print(
        "Duração da classificação: "
        + formatar_duracao_classificacao(time.perf_counter() - inicio_classificacao)
    )



def main() -> None:
    cfg = load_json(CONFIG_PATH, {})
    parser = argparse.ArgumentParser(description="Coletor e classificador pessoal de animes MAL")
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("coletar", "tudo"):
        p = sub.add_parser(command)
        p.add_argument("--ano-inicial", type=int, default=None)
        p.add_argument("--ano-final", type=int, default=None)
        p.add_argument("--temporadas", nargs="+", choices=SEASONS, default=None)
        p.add_argument("--sem-anilist", dest="anilist", action="store_false")
        p.add_argument("--sem-detalhes-mal", dest="detalhes_mal", action="store_false")
        p.set_defaults(anilist=True, detalhes_mal=True)
    p_classificar = sub.add_parser("classificar")
    p_classificar.add_argument(
        "--modo",
        choices=MODOS_CLASSIFICACAO,
        default="completa",
        help="completa, exclusoes, aprovacao, genero, idioma ou regras",
    )
    p_classificar.add_argument(
        "--termo",
        action="append",
        default=[],        help="Termo da nova exclusão; pode ser repetido e só funciona com exclusoes.",
    )
    p_classificar.add_argument(
        "--mal-id",
        action="append",
        type=int,
        default=[],
        help="Reavalia explicitamente este MAL ID; pode ser repetido.",
    )
    p_regra = sub.add_parser("regra", help="Gerencia regras personalizadas.")
    sub_regra = p_regra.add_subparsers(dest="acao_regra", required=True)
    sub_regra.add_parser("listar")
    p_add = sub_regra.add_parser("adicionar")
    p_add.add_argument("--nome", required=True)
    p_add.add_argument("--campo", required=True, help="Ex.: categorias (todas as fontes), temas_mal, tags_anilist.nome, tags_anilist.categoria, idioma_original")
    p_add.add_argument("--operador", choices=["contem", "igual", "diferente", "maior", "menor", "existe", "nao_existe", "regex"], default="contem")
    p_add.add_argument("--valor")
    p_add.add_argument("--acao", choices=["excluir", "aprovar", "adicionar_pasta", "marcar_contextual"], required=True)
    p_add.add_argument("--destino")
    p_remove = sub_regra.add_parser("remover")
    p_remove.add_argument("--id", dest="id_regra", required=True)
    args = parser.parse_args()
    if args.command == "regra":
        gerenciar_regra(args)
    if args.command in {"coletar", "tudo"}:
        coletar(args, cfg)
    if args.command == "classificar":
        classificar(cfg, modo=args.modo, termos=args.termo, mal_ids=set(args.mal_id))
    elif args.command == "tudo":
        classificar(cfg)


if __name__ == "__main__":
    main()