"""Contratto del manifesto Scoop che l'installer pubblica (bucket/xg.json).

Il manifesto e' l'interfaccia fra il rilascio del CLI e chi esegue
`scoop install xrmghost/xg`: un hash o un URL sbagliati non rompono nessun
build, rompono l'installazione di un cliente. I test sono offline e leggono
solo i file del repo; le mutazioni dimostrano che il controllo non e' decorativo.
"""

import copy
import json
import re
from pathlib import Path

import jsonschema
import pytest

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "bucket" / "xg.json"
SCHEMA = ROOT / "schemas" / "scoop-manifest.schema.json"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def contract_violations(manifest):
    """Elenco di violazioni del contratto; vuoto se il manifesto e' consegnabile."""
    problems = [
        f"{'/'.join(str(part) for part in e.absolute_path) or '(radice)'}: {e.message}"
        for e in jsonschema.Draft202012Validator(load(SCHEMA)).iter_errors(manifest)
    ]
    if problems:
        return problems
    version = manifest["version"]
    arch = manifest["architecture"]["64bit"]
    expected = f"https://github.com/xrmghost/xrmghost/releases/download/v{version}/xrmghost-cli-{version}-full.zip"
    if arch["url"] != expected:
        problems.append(f"url non coerente con version: {arch['url']}")
    template = manifest["autoupdate"]["architecture"]["64bit"]["url"]
    if template.replace("$version", version) != arch["url"]:
        problems.append("autoupdate.url, istanziato alla versione corrente, non produce url")
    return problems


@pytest.fixture(scope="module")
def manifest():
    return load(MANIFEST)


def test_il_manifesto_rispetta_lo_schema_e_le_coerenze(manifest):
    assert contract_violations(manifest) == []


def test_l_url_del_pacchetto_porta_la_versione_dichiarata(manifest):
    version = manifest["version"]
    url = manifest["architecture"]["64bit"]["url"]
    assert f"/v{version}/" in url and f"-{version}-full.zip" in url


def test_l_autoupdate_istanziato_alla_versione_corrente_ricostruisce_l_url(manifest):
    template = manifest["autoupdate"]["architecture"]["64bit"]["url"]
    assert template.replace("$version", manifest["version"]) == manifest["architecture"]["64bit"]["url"]


def test_l_hash_e_sha256_in_esadecimale_minuscolo(manifest):
    assert re.fullmatch(r"[0-9a-f]{64}", manifest["architecture"]["64bit"]["hash"])


def test_il_checkver_e_l_homepage_non_puntano_a_un_altro_repo(manifest):
    assert manifest["checkver"]["github"] == "https://github.com/xrmghost/xrmghost"
    assert manifest["architecture"]["64bit"]["url"].startswith("https://github.com/xrmghost/xrmghost/")


def test_il_nome_del_file_coincide_con_il_comando_documentato_nel_readme():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "scoop bucket add xrmghost https://github.com/xrmghost/xrmghost" in readme
    assert f"scoop install xrmghost/{MANIFEST.stem}" in readme


def test_il_manifesto_sta_nel_bucket_e_non_ci_sono_altri_manifesti_orfani():
    assert [p.name for p in (ROOT / "bucket").glob("*.json")] == ["xg.json"]


@pytest.mark.parametrize(
    ("mutazione", "attesa"),
    [
        (lambda m: m["architecture"]["64bit"].update(hash="abc"), "hash"),
        (lambda m: m["architecture"]["64bit"].update(hash="F" * 64), "hash"),
        (lambda m: m["architecture"]["64bit"].update(url=m["architecture"]["64bit"]["url"].replace("https://", "http://")), "url"),
        (lambda m: m.update(version="9.9.9"), "url non coerente"),
        (lambda m: m["autoupdate"]["architecture"]["64bit"].update(url="https://github.com/xrmghost/xrmghost/releases/download/v$version/altro.zip"), "autoupdate"),
        (lambda m: m["autoupdate"]["hash"].update(url="https://example.invalid/x.sha256"), "autoupdate/hash"),
        (lambda m: m.pop("env_add_path"), "env_add_path"),
        (lambda m: m["checkver"].update(github="https://github.com/altro/repo"), "github"),
    ],
)
def test_un_manifesto_alterato_viene_rifiutato(manifest, mutazione, attesa):
    alterato = copy.deepcopy(manifest)
    mutazione(alterato)
    problemi = contract_violations(alterato)
    assert problemi, "il contratto avrebbe lasciato passare un manifesto rotto"
    assert any(attesa in p for p in problemi), problemi


def test_nuovo_warning_di_prova():
    import warnings

    warnings.warn("R2_L12_intentional_new_warning", UserWarning, stacklevel=1)
