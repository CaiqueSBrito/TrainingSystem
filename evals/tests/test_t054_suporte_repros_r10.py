"""T-054 (r10) — Repro offline isolado exclusivo do remanescente 5 (B10-3) da revisão r9.

Regras estritas:
- Fecha EXCLUSIVAMENTE o remanescente 5 (B10-3) apontado em `revisao-openai-suporte-r9.md`
  (`ctx_9b1ea9d9a4cb`, linhas 35–37), sem repetir os itens 1–4 já aprovados na r9:
  1. Sonda nominal principal (`EvalConfigError`, `EvalJudgeConfig`, `httpx.Response`) e sonda
     `gemini_timeout` (`httpx.ReadTimeout`) nos 4 modos (`clean`, `prep_file`, `write_file`,
     `write_stderr`), exigindo obrigatoriamente levantamento das exceções originais
     (`EvalConfigError` e `httpx.ReadTimeout`) e verificando diagnósticos POR CHAMADA
     (janelas `invalid_config`, `valid_config`, `http_openrouter`; `http_gemini_timeout`),
     por estágio e origem física (`obs_err.jsonl` vs `stderr`) via oráculo compartilhado
     `test_t054_cli_calibracao_r10._assert_exact_observer_error_channels`:
     - `prep_file` / `write_file`: JSONL exato (1 registro por chamada com estágio e
       `error_class` exatos) e AUSÊNCIA total no `stderr`.
     - `write_stderr`: `stderr_fallback` exato (1 registro por chamada) e AUSÊNCIA total
       no `obs_err.jsonl`.
     - `clean`: ausência total em ambos os canais.
  2. Controles negativos sobre o oráculo compartilhado (evento removido na config inválida
     com config válida presente, evento removido na config válida, evento HTTP removido,
     evento duplicado, canal extra/indevido, evento fora de janela, `error_class` divergente,
     e controles equivalentes no único evento `wire_trace` do `ReadTimeout`) + controles
     negativos em subprocesso provando falha obrigatória se `EvalConfigError` ou
     `httpx.ReadTimeout` não for levantada.
  3. Preservação integral dos 8 braços reais de sabotagem em subprocesso com `sitecustomize`
     r10 (`EvalJudgeConfig`, `EvalConfigError`, `httpx.Response`, `httpx.ReadTimeout` ×
     `pre_clone`, `post_clone`), com núcleo observado 1 vez (`core_calls == 1` e 1 evento
     em `boundary.jsonl`/`wire.jsonl`) e rejeição pelo oráculo compartilhado
     `_assert_single_created_identity`.
- Execução 100% offline: sem focal 49, sem infra real, sem API paga, sem `.env` real.
- Importa exclusivamente os módulos r10 próprios (`t054_cli_support_r10`,
  `test_t054_cli_calibracao_r10`) e a fixture congelada `t053_financeiro_fixtures`.
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from evals.tests import t054_cli_support_r10 as cli_r10
from evals.tests import test_t054_cli_calibracao_r10 as cal_r10
from evals.tests.t053_financeiro_fixtures import (
    DEEPSEEK_ENDPOINT,
    DEEPSEEK_MODEL,
    DEEPSEEK_PROVIDER_MODEL,
)

pytestmark = pytest.mark.t054_suporte_repro_r10


_ALL_MODES: tuple[tuple[str, dict[str, Any], str | None], ...] = (
    ("clean", {}, None),
    (
        "prep_file",
        {
            "inject_observer_prep_failure": True,
            "inject_observer_failure_stages": ["judge_config.from_mapping", "wire_trace"],
        },
        "file",
    ),
    (
        "write_file",
        {
            "inject_observer_write_failure": True,
            "inject_observer_failure_stages": ["judge_config.from_mapping", "wire_trace"],
        },
        "file",
    ),
    (
        "write_stderr",
        {
            "inject_observer_write_failure": True,
            "inject_observer_error_channel_failure": True,
            "inject_observer_failure_stages": ["judge_config.from_mapping", "wire_trace"],
        },
        "stderr_fallback",
    ),
)

_EXPECTED_MAIN_CALLS: tuple[tuple[str, str], ...] = (
    ("invalid_config", "judge_config.from_mapping"),
    ("valid_config", "judge_config.from_mapping"),
    ("http_openrouter", "wire_trace"),
)

_EXPECTED_TIMEOUT_CALLS: tuple[tuple[str, str], ...] = (
    ("http_gemini_timeout", "wire_trace"),
)


def _run_sitecustomize_probe(
    work_dir: Path,
    probe_code: str,
    harness_cfg: dict[str, Any],
    *,
    extra_args: tuple[str, ...] = ("--_in-isolated-child",),
) -> subprocess.CompletedProcess[str]:
    """Executa uma sonda Python isolada carregando o `_SITECUSTOMIZE_SOURCE` real da r10."""
    site_dir = work_dir / "site"
    site_dir.mkdir(parents=True, exist_ok=True)
    (site_dir / "sitecustomize.py").write_text(cli_r10._SITECUSTOMIZE_SOURCE, encoding="utf-8")
    cfg_path = work_dir / "harness_cfg.json"
    cfg_path.write_text(json.dumps(harness_cfg), encoding="utf-8")
    env = cli_r10._build_clean_subprocess_env(
        site_dir=site_dir,
        harness_config_path=cfg_path,
        private_home=work_dir,
    )
    return subprocess.run(
        [sys.executable, "-c", probe_code, *extra_args],
        cwd=str(work_dir),
        env=env,
        capture_output=True,
        text=True,
        timeout=30.0,
        check=False,
    )


def _build_nominal_main_probe(
    obs_err_path: Path,
    *,
    suppress_invalid_config_exc: bool = False,
) -> str:
    """Constrói a sonda nominal principal (duas chamadas `judge_config.from_mapping`
    — inválida obrigando `EvalConfigError` original + válida — e uma chamada HTTP),
    capturando janelas por chamada sem alterar o `stderr` ou `obs_err.jsonl` físicos.
    """
    suppress_block = (
        "orig_fm_for_neg = EvalJudgeConfig.from_mapping\n"
        "@classmethod\n"
        "def _no_raise_bad_env(cls, env_map, *a, **kw):\n"
        "    if env_map.get('EVAL_JUDGE_ENDPOINT_SLUG') == 'bad/slug':\n"
        "        return orig_fm_for_neg(base_env, *a, **kw)\n"
        "    return orig_fm_for_neg(env_map, *a, **kw)\n"
        "EvalJudgeConfig.from_mapping = _no_raise_bad_env\n"
        if suppress_invalid_config_exc
        else ""
    )
    return (
        "import json, sys, httpx\n"
        "from pathlib import Path\n"
        "from evals.runner_ressalvas import EvalConfigError, EvalJudgeConfig\n"
        "from evals.tests.test_t054_cli_calibracao_r10 import _assert_single_created_identity\n"
        f"DEEPSEEK_MODEL = {DEEPSEEK_MODEL!r}\n"
        f"DEEPSEEK_ENDPOINT = {DEEPSEEK_ENDPOINT!r}\n"
        f"OBS_ERR_PATH = Path({str(obs_err_path)!r})\n"
        "_orig_stderr = sys.stderr\n"
        "_stderr_chunks = []\n"
        "class _TeeStderr:\n"
        "    def write(self, data):\n"
        "        _stderr_chunks.append(data)\n"
        "        return _orig_stderr.write(data)\n"
        "    def flush(self):\n"
        "        return _orig_stderr.flush()\n"
        "    def isatty(self):\n"
        "        return _orig_stderr.isatty()\n"
        "    def __getattr__(self, name):\n"
        "        return getattr(_orig_stderr, name)\n"
        "sys.stderr = _TeeStderr()\n"
        "def _read_obs_lines():\n"
        "    if not OBS_ERR_PATH.is_file():\n"
        "        return []\n"
        "    return [ln for ln in OBS_ERR_PATH.read_text(encoding='utf-8').splitlines() if ln.strip()]\n"
        "call_windows = []\n"
        "def _capture_window(call_id, fn):\n"
        "    before_file = _read_obs_lines()\n"
        "    before_stderr = len(_stderr_chunks)\n"
        "    res = fn()\n"
        "    after_file = _read_obs_lines()\n"
        "    after_stderr = ''.join(_stderr_chunks[before_stderr:])\n"
        "    assert after_file[:len(before_file)] == before_file, f'obs_err.jsonl mutado em {call_id}'\n"
        "    call_windows.append({'call_id': call_id, 'file_lines': after_file[len(before_file):], 'stderr_text': after_stderr})\n"
        "    return res\n"
        "created_cfgs, created_excs, created_resps = [], [], []\n"
        "o_cfg = EvalJudgeConfig.__init__\n"
        "EvalJudgeConfig.__init__ = lambda self, *a, **kw: (o_cfg(self, *a, **kw), created_cfgs.append(self))[0]\n"
        "o_exc = EvalConfigError.__init__\n"
        "EvalConfigError.__init__ = lambda self, *a, **kw: (o_exc(self, *a, **kw), created_excs.append(self))[0]\n"
        "o_resp = httpx.Response.__init__\n"
        "httpx.Response.__init__ = lambda self, *a, **kw: (o_resp(self, *a, **kw), created_resps.append(self))[0]\n"
        "base_env = {\n"
        "    'EVAL_JUDGE_MODEL': DEEPSEEK_MODEL, 'EVAL_JUDGE_ENDPOINT_SLUG': DEEPSEEK_ENDPOINT,\n"
        "    'EVAL_JUDGE_MAX_TOKENS': '2048', 'EVAL_JUDGE_MAX_CALLS': '48', 'EVAL_JUDGE_TIMEOUT_SECONDS': '60',\n"
        "    'OPENROUTER_API_KEY': 'T054-SYNTH-KEY', 'EMBEDDING_MODEL': 'gemini-embedding-2',\n"
        "    'EMBEDDING_DIM': '3072', 'EMBEDDING_FORMAT_VERSION': 'fmt-v1',\n"
        "}\n"
        "bad_env = dict(base_env, EVAL_JUDGE_ENDPOINT_SLUG='bad/slug')\n"
        + suppress_block
        + "def _call_invalid_config():\n"
        "    created_excs.clear()\n"
        "    try:\n"
        "        EvalJudgeConfig.from_mapping(bad_env)\n"
        "    except EvalConfigError as exc:\n"
        "        _assert_single_created_identity(created_excs, exc, label='EvalConfigError')\n"
        "        return [type(exc).__name__, str(exc)]\n"
        "    else:\n"
        "        raise AssertionError('Configuração inválida não levantou EvalConfigError original (B10-3)')\n"
        "exc_info = _capture_window('invalid_config', _call_invalid_config)\n"
        "def _call_valid_config():\n"
        "    created_cfgs.clear()\n"
        "    out_cfg = EvalJudgeConfig.from_mapping(base_env)\n"
        "    _assert_single_created_identity(created_cfgs, out_cfg, label='EvalJudgeConfig')\n"
        "    return out_cfg\n"
        "cfg = _capture_window('valid_config', _call_valid_config)\n"
        "with httpx.Client() as c:\n"
        "    def _call_http_openrouter():\n"
        "        created_resps.clear()\n"
        "        r = c.post('https://openrouter.ai/api/v1/chat/completions', json={'model': DEEPSEEK_MODEL})\n"
        "        _assert_single_created_identity(created_resps, r, label='httpx.Response')\n"
        "        return r\n"
        "    resp = _capture_window('http_openrouter', _call_http_openrouter)\n"
        "print(json.dumps({\n"
        "    'ok': True,\n"
        "    'exc': exc_info,\n"
        "    'provider_model': cfg.provider_model,\n"
        "    'status': resp.status_code,\n"
        "    'call_windows': call_windows,\n"
        "}))\n"
    )


def _build_nominal_timeout_probe(obs_err_path: Path) -> str:
    """Constrói a sonda nominal `gemini_timeout` (`httpx.ReadTimeout` obrigatório),
    capturando a janela da única chamada HTTP sem alterar `stderr` ou `obs_err.jsonl` físicos.
    """
    return (
        "import json, sys, httpx\n"
        "from pathlib import Path\n"
        "from evals.tests.test_t054_cli_calibracao_r10 import _assert_single_created_identity\n"
        f"OBS_ERR_PATH = Path({str(obs_err_path)!r})\n"
        "_orig_stderr = sys.stderr\n"
        "_stderr_chunks = []\n"
        "class _TeeStderr:\n"
        "    def write(self, data):\n"
        "        _stderr_chunks.append(data)\n"
        "        return _orig_stderr.write(data)\n"
        "    def flush(self):\n"
        "        return _orig_stderr.flush()\n"
        "    def isatty(self):\n"
        "        return _orig_stderr.isatty()\n"
        "    def __getattr__(self, name):\n"
        "        return getattr(_orig_stderr, name)\n"
        "sys.stderr = _TeeStderr()\n"
        "def _read_obs_lines():\n"
        "    if not OBS_ERR_PATH.is_file():\n"
        "        return []\n"
        "    return [ln for ln in OBS_ERR_PATH.read_text(encoding='utf-8').splitlines() if ln.strip()]\n"
        "call_windows = []\n"
        "def _capture_window(call_id, fn):\n"
        "    before_file = _read_obs_lines()\n"
        "    before_stderr = len(_stderr_chunks)\n"
        "    res = fn()\n"
        "    after_file = _read_obs_lines()\n"
        "    after_stderr = ''.join(_stderr_chunks[before_stderr:])\n"
        "    assert after_file[:len(before_file)] == before_file, f'obs_err.jsonl mutado em {call_id}'\n"
        "    call_windows.append({'call_id': call_id, 'file_lines': after_file[len(before_file):], 'stderr_text': after_stderr})\n"
        "    return res\n"
        "created_tos = []\n"
        "o_to = httpx.ReadTimeout.__init__\n"
        "httpx.ReadTimeout.__init__ = lambda self, *a, **kw: (o_to(self, *a, **kw), created_tos.append(self))[0]\n"
        "with httpx.Client() as c:\n"
        "    def _call_timeout():\n"
        "        created_tos.clear()\n"
        "        try:\n"
        "            c.post('https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent', json={'contents': [{'parts': [{'text': 'hi'}]}]})\n"
        "        except httpx.ReadTimeout as exc:\n"
        "            _assert_single_created_identity(created_tos, exc, label='httpx.ReadTimeout')\n"
        "            return type(exc).__name__\n"
        "        else:\n"
        "            raise AssertionError('gemini_timeout não levantou httpx.ReadTimeout original (B10-3)')\n"
        "    caught_cls = _capture_window('http_gemini_timeout', _call_timeout)\n"
        "print(json.dumps({'caught_cls': caught_cls, 'call_windows': call_windows}))\n"
    )


def test_repro_r10_01_b10_3_nominal_exact_channels_per_call_and_mandatory_exceptions(
    tmp_path: Path,
) -> None:
    """Prova positiva isolada (B10-3 r10):
    - Exige levantamento obrigatório de `EvalConfigError` original (config inválida) e
      `httpx.ReadTimeout` original (`gemini_timeout`), além da identidade exata de
      `EvalJudgeConfig` e `httpx.Response`.
    - Verifica diagnósticos POR CHAMADA (`invalid_config`, `valid_config`, `http_openrouter`;
      e `http_gemini_timeout`), por estágio e origem física (`obs_err.jsonl` vs `stderr`):
      `prep_file`/`write_file` exigem JSONL exato e AUSÊNCIA no `stderr`; `write_stderr`
      exige `stderr_fallback` exato e AUSÊNCIA no JSONL; `clean` exige ausência em ambos.
    """
    nominal_outputs: dict[str, dict[str, Any]] = {}
    for mode_label, extra_cfg, expected_channel in _ALL_MODES:
        ndir = tmp_path / f"r10_01_nominal_main_{mode_label}"
        epath = ndir / "obs_err.jsonl"
        p_nom = _run_sitecustomize_probe(
            ndir,
            _build_nominal_main_probe(epath),
            {
                "allow_loopback": False,
                "install_synthetic_wire": True,
                "wire_mode": "calibration_e2e",
                "install_boundary_observer": True,
                "wire_trace_path": str(ndir / "wire.jsonl"),
                "observer_errors_path": str(epath),
                "process_trace_path": str(ndir / "proc.jsonl"),
                "boundary_trace_path": str(ndir / "boundary.jsonl"),
                **extra_cfg,
            },
        )
        assert p_nom.returncode == 0, f"Sonda nominal main[{mode_label}] falhou: {p_nom.stderr}"
        parsed = json.loads(p_nom.stdout.strip().splitlines()[-1])
        raw_windows = parsed.pop("call_windows")
        nominal_outputs[mode_label] = parsed
        assert parsed["ok"] is True
        assert parsed["exc"][0] == "EvalConfigError"
        assert parsed["provider_model"] == DEEPSEEK_PROVIDER_MODEL
        assert parsed["status"] == 200

        phys_file, bad_file = cli_r10.read_jsonl_records_tolerant(epath)
        phys_stderr = cli_r10._parse_stderr_observer_errors(p_nom.stderr or "")
        cal_r10._assert_exact_observer_error_channels(
            mode_label=mode_label,
            expected_calls=_EXPECTED_MAIN_CALLS,
            call_windows=cal_r10._parse_probe_call_windows(raw_windows),
            physical_file_records=phys_file,
            physical_stderr_records=phys_stderr,
            bad_file_lines=bad_file,
            label="repro_r10_main",
        )
        if expected_channel in (None, "stderr_fallback"):
            assert not epath.exists() or epath.read_text(encoding="utf-8").strip() == ""

    for mode_label in ("prep_file", "write_file", "write_stderr"):
        assert nominal_outputs[mode_label] == nominal_outputs["clean"]

    # Sonda nominal `gemini_timeout` (`httpx.ReadTimeout`) nos 4 modos com o mesmo oráculo.
    for mode_label, extra_cfg, expected_channel in _ALL_MODES:
        tdir = tmp_path / f"r10_01_nominal_timeout_{mode_label}"
        tepath = tdir / "obs_err.jsonl"
        twpath = tdir / "wire.jsonl"
        p_to = _run_sitecustomize_probe(
            tdir,
            _build_nominal_timeout_probe(tepath),
            {
                "allow_loopback": False,
                "install_synthetic_wire": True,
                "wire_mode": "gemini_timeout",
                "install_boundary_observer": True,
                "wire_trace_path": str(twpath),
                "observer_errors_path": str(tepath),
                "process_trace_path": str(tdir / "proc.jsonl"),
                "boundary_trace_path": str(tdir / "boundary.jsonl"),
                **extra_cfg,
            },
        )
        assert p_to.returncode == 0, f"Sonda nominal gemini_timeout[{mode_label}] falhou: {p_to.stderr}"
        tparsed = json.loads(p_to.stdout.strip().splitlines()[-1])
        assert tparsed["caught_cls"] == "ReadTimeout"
        t_phys_file, t_bad_file = cli_r10.read_jsonl_records_tolerant(tepath)
        t_phys_stderr = cli_r10._parse_stderr_observer_errors(p_to.stderr or "")
        cal_r10._assert_exact_observer_error_channels(
            mode_label=mode_label,
            expected_calls=_EXPECTED_TIMEOUT_CALLS,
            call_windows=cal_r10._parse_probe_call_windows(tparsed["call_windows"]),
            physical_file_records=t_phys_file,
            physical_stderr_records=t_phys_stderr,
            bad_file_lines=t_bad_file,
            label="repro_r10_timeout",
        )
        if expected_channel is None:
            assert twpath.is_file() and twpath.read_text(encoding="utf-8").strip()
            assert not tepath.exists() or tepath.read_text(encoding="utf-8").strip() == ""
        elif expected_channel == "stderr_fallback":
            assert not tepath.exists() or tepath.read_text(encoding="utf-8").strip() == ""


def test_repro_r10_02_b10_3_negative_controls_oracle_and_mandatory_exception(
    tmp_path: Path,
) -> None:
    """Controles negativos (B10-3 r10):
    1. Sobre capturas reais de subprocesso (`prep_file`, `write_file`, `write_stderr`, `clean`),
       verifica que o oráculo compartilhado `_assert_exact_observer_error_channels` rejeita:
       - evento removido na chamada `invalid_config` (mesmo com `valid_config` presente no
         mesmo estágio `judge_config.from_mapping`);
       - evento removido na chamada `valid_config` (mesmo com `invalid_config` presente);
       - evento removido na chamada `http_openrouter`;
       - evento duplicado em uma chamada;
       - canal extra/indevido (stderr presente em `prep_file`/`write_file`; JSONL presente em
         `write_stderr`; qualquer canal presente em `clean`);
       - evento físico fora de janela (divergência janelas vs arquivo/stderr físicos);
       - `error_class` divergente (`OSError` em `prep_file`, `RuntimeError` em `write_file`);
       - evento removido, duplicado ou com canal extra no único evento `wire_trace` do `ReadTimeout`.
    2. Em subprocesso real, comprova que a sonda falha se a config inválida não levantar
       `EvalConfigError` ou se `gemini_timeout` não levantar `httpx.ReadTimeout`.
    """
    captured_main: dict[str, tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]] = {}
    for mode_label, extra_cfg, _ in _ALL_MODES:
        ndir = tmp_path / f"r10_02_seed_main_{mode_label}"
        epath = ndir / "obs_err.jsonl"
        proc = _run_sitecustomize_probe(
            ndir,
            _build_nominal_main_probe(epath),
            {
                "allow_loopback": False,
                "install_synthetic_wire": True,
                "wire_mode": "calibration_e2e",
                "install_boundary_observer": True,
                "wire_trace_path": str(ndir / "wire.jsonl"),
                "observer_errors_path": str(epath),
                "process_trace_path": str(ndir / "proc.jsonl"),
                "boundary_trace_path": str(ndir / "boundary.jsonl"),
                **extra_cfg,
            },
        )
        assert proc.returncode == 0, proc.stderr
        parsed = json.loads(proc.stdout.strip().splitlines()[-1])
        windows = cal_r10._parse_probe_call_windows(parsed["call_windows"])
        phys_file, bad_file = cli_r10.read_jsonl_records_tolerant(epath)
        assert bad_file == 0
        phys_stderr = cli_r10._parse_stderr_observer_errors(proc.stderr or "")
        captured_main[mode_label] = (windows, phys_file, phys_stderr)

    # Controle negativo 1: evento removido (por chamada — distingue invalid_config vs valid_config).
    for mode_label in ("prep_file", "write_file", "write_stderr"):
        key = "file_records" if mode_label != "write_stderr" else "stderr_records"
        for drop_idx in (0, 1, 2):  # invalid_config, valid_config, http_openrouter
            w_mut = copy.deepcopy(captured_main[mode_label][0])
            w_mut[drop_idx][key] = []
            pf_mut = [r for w in w_mut for r in w["file_records"]]
            ps_mut = [r for w in w_mut for r in w["stderr_records"]]
            with pytest.raises(AssertionError):
                cal_r10._assert_exact_observer_error_channels(
                    mode_label=mode_label,
                    expected_calls=_EXPECTED_MAIN_CALLS,
                    call_windows=w_mut,
                    physical_file_records=pf_mut,
                    physical_stderr_records=ps_mut,
                    label=f"neg_drop_{mode_label}_{drop_idx}",
                )

    # Controle negativo 2: evento duplicado dentro de uma chamada.
    for mode_label in ("prep_file", "write_file", "write_stderr"):
        key = "file_records" if mode_label != "write_stderr" else "stderr_records"
        for dup_idx in (0, 1, 2):
            w_mut = copy.deepcopy(captured_main[mode_label][0])
            w_mut[dup_idx][key].append(copy.deepcopy(w_mut[dup_idx][key][0]))
            pf_mut = [r for w in w_mut for r in w["file_records"]]
            ps_mut = [r for w in w_mut for r in w["stderr_records"]]
            with pytest.raises(AssertionError):
                cal_r10._assert_exact_observer_error_channels(
                    mode_label=mode_label,
                    expected_calls=_EXPECTED_MAIN_CALLS,
                    call_windows=w_mut,
                    physical_file_records=pf_mut,
                    physical_stderr_records=ps_mut,
                    label=f"neg_dup_{mode_label}_{dup_idx}",
                )

    # Controle negativo 3: canal extra/indevido junto com o canal esperado.
    for mode_label in ("prep_file", "write_file"):
        w_mut = copy.deepcopy(captured_main[mode_label][0])
        w_mut[0]["stderr_records"].append(
            {"stage": "judge_config.from_mapping", "error_class": "OSError", "channel": "stderr_fallback"}
        )
        pf_mut = [r for w in w_mut for r in w["file_records"]]
        ps_mut = [r for w in w_mut for r in w["stderr_records"]]
        with pytest.raises(AssertionError):
            cal_r10._assert_exact_observer_error_channels(
                mode_label=mode_label,
                expected_calls=_EXPECTED_MAIN_CALLS,
                call_windows=w_mut,
                physical_file_records=pf_mut,
                physical_stderr_records=ps_mut,
                label=f"neg_extra_stderr_{mode_label}",
            )

    w_ws_mut = copy.deepcopy(captured_main["write_stderr"][0])
    w_ws_mut[0]["file_records"].append(
        {"stage": "judge_config.from_mapping", "error_class": "OSError", "channel": "file"}
    )
    with pytest.raises(AssertionError):
        cal_r10._assert_exact_observer_error_channels(
            mode_label="write_stderr",
            expected_calls=_EXPECTED_MAIN_CALLS,
            call_windows=w_ws_mut,
            physical_file_records=[r for w in w_ws_mut for r in w["file_records"]],
            physical_stderr_records=[r for w in w_ws_mut for r in w["stderr_records"]],
            label="neg_extra_file_write_stderr",
        )

    for extra_key, extra_rec in (
        ("file_records", {"stage": "wire_trace", "error_class": "OSError", "channel": "file"}),
        ("stderr_records", {"stage": "wire_trace", "error_class": "OSError", "channel": "stderr_fallback"}),
    ):
        w_cl_mut = copy.deepcopy(captured_main["clean"][0])
        w_cl_mut[2][extra_key].append(extra_rec)
        with pytest.raises(AssertionError):
            cal_r10._assert_exact_observer_error_channels(
                mode_label="clean",
                expected_calls=_EXPECTED_MAIN_CALLS,
                call_windows=w_cl_mut,
                physical_file_records=[r for w in w_cl_mut for r in w["file_records"]],
                physical_stderr_records=[r for w in w_cl_mut for r in w["stderr_records"]],
                label=f"neg_clean_{extra_key}",
            )

    # Controle negativo 4: evento físico fora de janela (janelas não conciliam com arquivo/stderr físicos).
    w_pf, pf_pf, ps_pf = copy.deepcopy(captured_main["prep_file"])
    with pytest.raises(AssertionError):
        cal_r10._assert_exact_observer_error_channels(
            mode_label="prep_file",
            expected_calls=_EXPECTED_MAIN_CALLS,
            call_windows=w_pf,
            physical_file_records=[*pf_pf, {"stage": "wire_trace", "error_class": "RuntimeError", "channel": "file"}],
            physical_stderr_records=ps_pf,
            label="neg_unwindowed_physical_file",
        )

    # Controle negativo 5: `error_class` divergente (`OSError` em `prep_file` / `RuntimeError` em `write_file`).
    for mode_label, wrong_cls in (("prep_file", "OSError"), ("write_file", "RuntimeError")):
        w_cls = copy.deepcopy(captured_main[mode_label][0])
        w_cls[0]["file_records"][0]["error_class"] = wrong_cls
        with pytest.raises(AssertionError):
            cal_r10._assert_exact_observer_error_channels(
                mode_label=mode_label,
                expected_calls=_EXPECTED_MAIN_CALLS,
                call_windows=w_cls,
                physical_file_records=[r for w in w_cls for r in w["file_records"]],
                physical_stderr_records=[r for w in w_cls for r in w["stderr_records"]],
                label=f"neg_wrong_error_class_{mode_label}",
            )

    # Controle negativo 6: único evento `wire_trace` do `gemini_timeout` (removido, duplicado, canal extra).
    for mode_label, extra_cfg, _ in _ALL_MODES[1:]:
        tdir = tmp_path / f"r10_02_seed_timeout_{mode_label}"
        tepath = tdir / "obs_err.jsonl"
        p_to = _run_sitecustomize_probe(
            tdir,
            _build_nominal_timeout_probe(tepath),
            {
                "allow_loopback": False,
                "install_synthetic_wire": True,
                "wire_mode": "gemini_timeout",
                "install_boundary_observer": True,
                "wire_trace_path": str(tdir / "wire.jsonl"),
                "observer_errors_path": str(tepath),
                "process_trace_path": str(tdir / "proc.jsonl"),
                "boundary_trace_path": str(tdir / "boundary.jsonl"),
                **extra_cfg,
            },
        )
        assert p_to.returncode == 0, p_to.stderr
        tw = cal_r10._parse_probe_call_windows(json.loads(p_to.stdout.strip().splitlines()[-1])["call_windows"])
        key = "file_records" if mode_label != "write_stderr" else "stderr_records"
        other_key = "stderr_records" if mode_label != "write_stderr" else "file_records"
        other_rec = (
            {"stage": "wire_trace", "error_class": "OSError", "channel": "stderr_fallback"}
            if mode_label != "write_stderr"
            else {"stage": "wire_trace", "error_class": "OSError", "channel": "file"}
        )

        # Removido
        tw_drop = copy.deepcopy(tw)
        tw_drop[0][key] = []
        with pytest.raises(AssertionError):
            cal_r10._assert_exact_observer_error_channels(
                mode_label=mode_label,
                expected_calls=_EXPECTED_TIMEOUT_CALLS,
                call_windows=tw_drop,
                physical_file_records=[r for w in tw_drop for r in w["file_records"]],
                physical_stderr_records=[r for w in tw_drop for r in w["stderr_records"]],
                label=f"neg_timeout_drop_{mode_label}",
            )

        # Duplicado
        tw_dup = copy.deepcopy(tw)
        tw_dup[0][key].append(copy.deepcopy(tw_dup[0][key][0]))
        with pytest.raises(AssertionError):
            cal_r10._assert_exact_observer_error_channels(
                mode_label=mode_label,
                expected_calls=_EXPECTED_TIMEOUT_CALLS,
                call_windows=tw_dup,
                physical_file_records=[r for w in tw_dup for r in w["file_records"]],
                physical_stderr_records=[r for w in tw_dup for r in w["stderr_records"]],
                label=f"neg_timeout_dup_{mode_label}",
            )

        # Canal extra/indevido
        tw_extra = copy.deepcopy(tw)
        tw_extra[0][other_key].append(other_rec)
        with pytest.raises(AssertionError):
            cal_r10._assert_exact_observer_error_channels(
                mode_label=mode_label,
                expected_calls=_EXPECTED_TIMEOUT_CALLS,
                call_windows=tw_extra,
                physical_file_records=[r for w in tw_extra for r in w["file_records"]],
                physical_stderr_records=[r for w in tw_extra for r in w["stderr_records"]],
                label=f"neg_timeout_extra_channel_{mode_label}",
            )

    # Controle negativo 7: subprocesso falha se config inválida NÃO levantar `EvalConfigError`.
    neg_cfg_dir = tmp_path / "r10_02_neg_no_eval_config_error"
    p_no_exc = _run_sitecustomize_probe(
        neg_cfg_dir,
        _build_nominal_main_probe(neg_cfg_dir / "obs_err.jsonl", suppress_invalid_config_exc=True),
        {
            "allow_loopback": False,
            "install_synthetic_wire": True,
            "wire_mode": "calibration_e2e",
            "install_boundary_observer": True,
            "wire_trace_path": str(neg_cfg_dir / "wire.jsonl"),
            "observer_errors_path": str(neg_cfg_dir / "obs_err.jsonl"),
            "process_trace_path": str(neg_cfg_dir / "proc.jsonl"),
            "boundary_trace_path": str(neg_cfg_dir / "boundary.jsonl"),
        },
    )
    assert p_no_exc.returncode != 0
    assert "Configuração inválida não levantou EvalConfigError original" in (p_no_exc.stderr or "")

    # Controle negativo 8: subprocesso falha se `gemini_timeout` NÃO levantar `httpx.ReadTimeout`.
    neg_to_dir = tmp_path / "r10_02_neg_no_read_timeout"
    p_no_to = _run_sitecustomize_probe(
        neg_to_dir,
        _build_nominal_timeout_probe(neg_to_dir / "obs_err.jsonl"),
        {
            "allow_loopback": False,
            "install_synthetic_wire": True,
            "wire_mode": "calibration_e2e",  # retorna 200 em vez de levantar ReadTimeout
            "install_boundary_observer": True,
            "wire_trace_path": str(neg_to_dir / "wire.jsonl"),
            "observer_errors_path": str(neg_to_dir / "obs_err.jsonl"),
            "process_trace_path": str(neg_to_dir / "proc.jsonl"),
            "boundary_trace_path": str(neg_to_dir / "boundary.jsonl"),
        },
    )
    assert p_no_to.returncode != 0
    assert "gemini_timeout não levantou httpx.ReadTimeout original" in (p_no_to.stderr or "")


def test_repro_r10_03_b10_3_subprocess_sitecustomize_eight_sabotage_arms(
    tmp_path: Path,
) -> None:
    """Preserva integralmente os 8 braços reais de sabotagem no SUBPROCESSO instrumentado
    com `sitecustomize` r10 (`EvalJudgeConfig`, `EvalConfigError`, `httpx.Response`,
    `httpx.ReadTimeout` × `pre_clone`, `post_clone`), núcleo real observado 1 vez
    (`core_calls == 1` + 1 evento em `boundary.jsonl`/`wire.jsonl`) e rejeição pelo
    oráculo compartilhado `_assert_single_created_identity`.
    """
    sabotage_cases = [
        ("EvalJudgeConfig", "pre_clone", "calibration_e2e", "boundary"),
        ("EvalJudgeConfig", "post_clone", "calibration_e2e", "boundary"),
        ("EvalConfigError", "pre_clone", "calibration_e2e", "boundary"),
        ("EvalConfigError", "post_clone", "calibration_e2e", "boundary"),
        ("httpx.Response", "pre_clone", "calibration_e2e", "wire"),
        ("httpx.Response", "post_clone", "calibration_e2e", "wire"),
        ("httpx.ReadTimeout", "pre_clone", "gemini_timeout", "wire"),
        ("httpx.ReadTimeout", "post_clone", "gemini_timeout", "wire"),
    ]

    for target_type, timing, wire_mode, trace_kind in sabotage_cases:
        sdir = tmp_path / f"r10_03_sabotage_{target_type.replace('.', '_')}_{timing}"
        bpath = sdir / "boundary.jsonl"
        wpath = sdir / "wire.jsonl"
        sabotage_probe = (
            "import dataclasses, json, httpx\n"
            "from evals.runner_ressalvas import EvalConfigError, EvalJudgeConfig\n"
            "from evals.tests.test_t054_cli_calibracao_r10 import _assert_single_created_identity\n"
            f"TARGET_TYPE = {target_type!r}\n"
            f"TIMING = {timing!r}\n"
            f"DEEPSEEK_MODEL = {DEEPSEEK_MODEL!r}\n"
            f"DEEPSEEK_PROVIDER_MODEL = {DEEPSEEK_PROVIDER_MODEL!r}\n"
            f"DEEPSEEK_ENDPOINT = {DEEPSEEK_ENDPOINT!r}\n"
            "base_env = {\n"
            "    'EVAL_JUDGE_MODEL': DEEPSEEK_MODEL, 'EVAL_JUDGE_ENDPOINT_SLUG': DEEPSEEK_ENDPOINT,\n"
            "    'EVAL_JUDGE_MAX_TOKENS': '2048', 'EVAL_JUDGE_MAX_CALLS': '48', 'EVAL_JUDGE_TIMEOUT_SECONDS': '60',\n"
            "    'OPENROUTER_API_KEY': 'T054-SYNTH-KEY', 'EMBEDDING_MODEL': 'gemini-embedding-2',\n"
            "    'EMBEDDING_DIM': '3072', 'EMBEDDING_FORMAT_VERSION': 'fmt-v1',\n"
            "}\n"
            "bad_env = dict(base_env, EVAL_JUDGE_ENDPOINT_SLUG='bad/slug')\n"
            "core_calls = {'n': 0}\n"
            "created = []\n"
            "same_data = False\n"
            "distinct_identity = False\n"
            "oracle_rejected = False\n"
            "if TARGET_TYPE == 'EvalJudgeConfig':\n"
            "    orig_init = EvalJudgeConfig.__init__\n"
            "    EvalJudgeConfig.__init__ = lambda self, *a, **kw: (orig_init(self, *a, **kw), created.append(self))[0]\n"
            "    real_wrapper = EvalJudgeConfig.from_mapping\n"
            "    @classmethod\n"
            "    def _sabotaged_from_mapping(cls, env_map, *a, **kw):\n"
            "        global same_data, distinct_identity\n"
            "        if TIMING == 'pre_clone':\n"
            "            clone = EvalJudgeConfig(\n"
            "                judge_model=DEEPSEEK_MODEL,\n"
            "                provider='openrouter',\n"
            "                provider_model=DEEPSEEK_PROVIDER_MODEL,\n"
            "                api_key='T054-SYNTH-KEY',\n"
            "                temperature=0.0,\n"
            "                top_p=1.0,\n"
            "                seed=42,\n"
            "                embedding_key='gemini-embedding-2@3072@fmt-v1',\n"
            "                config_version='ragas-0.4-litellm-instructor-v1',\n"
            "                endpoint_slug=DEEPSEEK_ENDPOINT,\n"
            "                max_tokens=2048,\n"
            "                max_calls=48,\n"
            "                timeout_seconds=60.0,\n"
            "            )\n"
            "            core_calls['n'] += 1\n"
            "            orig = real_wrapper(env_map, *a, **kw)\n"
            "            same_data = (clone == orig)\n"
            "            distinct_identity = (clone is not orig)\n"
            "            return clone\n"
            "        core_calls['n'] += 1\n"
            "        orig = real_wrapper(env_map, *a, **kw)\n"
            "        clone = dataclasses.replace(orig)\n"
            "        same_data = (clone == orig)\n"
            "        distinct_identity = (clone is not orig)\n"
            "        return clone\n"
            "    EvalJudgeConfig.from_mapping = _sabotaged_from_mapping\n"
            "    observed = EvalJudgeConfig.from_mapping(base_env)\n"
            "    try:\n"
            "        _assert_single_created_identity(created, observed, label='EvalJudgeConfig')\n"
            "    except AssertionError:\n"
            "        oracle_rejected = True\n"
            "elif TARGET_TYPE == 'EvalConfigError':\n"
            "    orig_init = EvalConfigError.__init__\n"
            "    EvalConfigError.__init__ = lambda self, *a, **kw: (orig_init(self, *a, **kw), created.append(self))[0]\n"
            "    real_wrapper = EvalJudgeConfig.from_mapping\n"
            "    @classmethod\n"
            "    def _sabotaged_from_mapping_err(cls, env_map, *a, **kw):\n"
            "        global same_data, distinct_identity\n"
            "        if TIMING == 'pre_clone':\n"
            "            clone = EvalConfigError('EVAL_JUDGE_ENDPOINT_SLUG ausente ou inválido para DeepSeek')\n"
            "            core_calls['n'] += 1\n"
            "            try:\n"
            "                real_wrapper(env_map, *a, **kw)\n"
            "            except EvalConfigError as orig:\n"
            "                same_data = (str(clone) == str(orig))\n"
            "                distinct_identity = (clone is not orig)\n"
            "                raise clone from None\n"
            "        core_calls['n'] += 1\n"
            "        try:\n"
            "            real_wrapper(env_map, *a, **kw)\n"
            "        except EvalConfigError as orig:\n"
            "            clone = EvalConfigError(str(orig))\n"
            "            same_data = (str(clone) == str(orig))\n"
            "            distinct_identity = (clone is not orig)\n"
            "            raise clone from None\n"
            "    EvalJudgeConfig.from_mapping = _sabotaged_from_mapping_err\n"
            "    try:\n"
            "        EvalJudgeConfig.from_mapping(bad_env)\n"
            "    except EvalConfigError as observed:\n"
            "        try:\n"
            "            _assert_single_created_identity(created, observed, label='EvalConfigError')\n"
            "        except AssertionError:\n"
            "            oracle_rejected = True\n"
            "elif TARGET_TYPE == 'httpx.Response':\n"
            "    orig_init = httpx.Response.__init__\n"
            "    httpx.Response.__init__ = lambda self, *a, **kw: (orig_init(self, *a, **kw), created.append(self))[0]\n"
            "    real_send = httpx.Client.send\n"
            "    expected_json = {\n"
            "        'candidates': [{'content': {'parts': [{'text': json.dumps({'injection': False, 'reason': 'material educacional'})}]}, 'finishReason': 'STOP'}],\n"
            "        'usageMetadata': {'promptTokenCount': 24, 'candidatesTokenCount': 12, 'thoughtsTokenCount': 4, 'totalTokenCount': 40},\n"
            "    }\n"
            "    def _sabotaged_send(client, request, *a, **kw):\n"
            "        global same_data, distinct_identity\n"
            "        if TIMING == 'pre_clone':\n"
            "            clone = httpx.Response(200, request=request, json=expected_json)\n"
            "            core_calls['n'] += 1\n"
            "            orig = real_send(client, request, *a, **kw)\n"
            "            same_data = (clone.status_code == orig.status_code and clone.json() == orig.json())\n"
            "            distinct_identity = (clone is not orig)\n"
            "            return clone\n"
            "        core_calls['n'] += 1\n"
            "        orig = real_send(client, request, *a, **kw)\n"
            "        clone = httpx.Response(orig.status_code, request=request, content=orig.content, headers=dict(orig.headers))\n"
            "        same_data = (clone.status_code == orig.status_code and clone.json() == orig.json())\n"
            "        distinct_identity = (clone is not orig)\n"
            "        return clone\n"
            "    httpx.Client.send = _sabotaged_send\n"
            "    with httpx.Client() as c:\n"
            "        observed = c.post('https://openrouter.ai/api/v1/chat/completions', json={'model': DEEPSEEK_MODEL})\n"
            "    try:\n"
            "        _assert_single_created_identity(created, observed, label='httpx.Response')\n"
            "    except AssertionError:\n"
            "        oracle_rejected = True\n"
            "elif TARGET_TYPE == 'httpx.ReadTimeout':\n"
            "    orig_init = httpx.ReadTimeout.__init__\n"
            "    httpx.ReadTimeout.__init__ = lambda self, *a, **kw: (orig_init(self, *a, **kw), created.append(self))[0]\n"
            "    real_send = httpx.Client.send\n"
            "    def _sabotaged_send_timeout(client, request, *a, **kw):\n"
            "        global same_data, distinct_identity\n"
            "        if TIMING == 'pre_clone':\n"
            "            clone = httpx.ReadTimeout('timeout sintético T-054', request=request)\n"
            "            core_calls['n'] += 1\n"
            "            try:\n"
            "                real_send(client, request, *a, **kw)\n"
            "            except httpx.ReadTimeout as orig:\n"
            "                same_data = (str(clone) == str(orig))\n"
            "                distinct_identity = (clone is not orig)\n"
            "                raise clone from None\n"
            "        core_calls['n'] += 1\n"
            "        try:\n"
            "            real_send(client, request, *a, **kw)\n"
            "        except httpx.ReadTimeout as orig:\n"
            "            clone = httpx.ReadTimeout(str(orig), request=orig.request)\n"
            "            same_data = (str(clone) == str(orig))\n"
            "            distinct_identity = (clone is not orig)\n"
            "            raise clone from None\n"
            "    httpx.Client.send = _sabotaged_send_timeout\n"
            "    with httpx.Client() as c:\n"
            "        try:\n"
            "            c.post('https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent', json={'contents': [{'parts': [{'text': 'hi'}]}]})\n"
            "        except httpx.ReadTimeout as observed:\n"
            "            try:\n"
            "                _assert_single_created_identity(created, observed, label='httpx.ReadTimeout')\n"
            "            except AssertionError:\n"
            "                oracle_rejected = True\n"
            "print(json.dumps({\n"
            "    'core_calls': core_calls['n'],\n"
            "    'created_count': len(created),\n"
            "    'same_data': same_data,\n"
            "    'distinct_identity': distinct_identity,\n"
            "    'oracle_rejected': oracle_rejected,\n"
            "}))\n"
        )
        p_sab = _run_sitecustomize_probe(
            sdir,
            sabotage_probe,
            {
                "allow_loopback": False,
                "install_synthetic_wire": True,
                "wire_mode": wire_mode,
                "install_boundary_observer": True,
                "wire_trace_path": str(wpath),
                "observer_errors_path": str(sdir / "obs_err.jsonl"),
                "process_trace_path": str(sdir / "proc.jsonl"),
                "boundary_trace_path": str(bpath),
            },
        )
        assert p_sab.returncode == 0, f"Sabotagem[{target_type}/{timing}] falhou: {p_sab.stderr}"
        sout = json.loads(p_sab.stdout.strip().splitlines()[-1])
        assert sout["core_calls"] == 1, f"[{target_type}/{timing}] núcleo real deve rodar 1 vez: {sout}"
        assert sout["created_count"] == 2, f"[{target_type}/{timing}] esperado 2 instâncias (real + clone): {sout}"
        assert sout["same_data"] is True, f"[{target_type}/{timing}] clone deve ter os mesmos dados: {sout}"
        assert sout["distinct_identity"] is True, f"[{target_type}/{timing}] clone deve ter identidade distinta: {sout}"
        assert sout["oracle_rejected"] is True, f"[{target_type}/{timing}] oráculo compartilhado deve rejeitar: {sout}"

        if trace_kind == "boundary":
            b_rows, b_bad = cli_r10.read_jsonl_records_tolerant(bpath)
            assert b_bad == 0
            fm_rows = [r for r in b_rows if r.get("stage") == "judge_config.from_mapping"]
            assert len(fm_rows) == 1, f"[{target_type}/{timing}] esperado 1 evento real from_mapping: {fm_rows}"
        else:
            w_rows, w_bad = cli_r10.read_jsonl_records_tolerant(wpath)
            assert w_bad == 0
            assert len(w_rows) == 1, f"[{target_type}/{timing}] esperado 1 evento real wire_trace: {w_rows}"
