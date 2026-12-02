"""Unit tests for AI KO log analyzer (mocked LLM response + network error fallback)."""

from types import SimpleNamespace
from unittest.mock import MagicMock

from app.config import Settings
from app.core.ai_analyzer import analyze_failed_tests, analyze_ko_test
from app.models.schemas import BenchConfig, KOCategory, TestCaseResult


def _sample_ko_test() -> TestCaseResult:
    return TestCaseResult(
        name="test_req_hil_003_uds_diag_latency",
        classname="hil.powertrain.diagnostics",
        time_s=3.11,
        status="FAILED",
        requirement_id="REQ-HIL-003",
        equipment_id="ECU-VCU-TARGET",
        failure_message="TimeoutError: UDS 0x22 exceeded 50ms SLA (actual=187.4ms)",
        stacktrace="Socket timeout waiting for DoIP/UDS response on 192.168.10.20:13400",
    )


def test_analyze_ko_with_mocked_llm_structured_json(sample_bench: BenchConfig) -> None:
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=(
                        '{"category": "Timeout réseau", '
                        '"root_cause": "Congestion DoIP sur le port 13400 du VCU-Gen4.", '
                        '"corrective_action": "Isoler le VLAN HIL et vérifier le switch.", '
                        '"confidence": 0.94}'
                    )
                )
            )
        ]
    )
    settings = Settings(openai_api_key="test-key", openai_model="gpt-4o-mini")

    result = analyze_ko_test(_sample_ko_test(), bench=sample_bench, settings=settings, client=mock_client)
    assert result.source == "llm"
    assert result.category == KOCategory.NETWORK_TIMEOUT
    assert "DoIP" in result.root_cause
    assert result.confidence == 0.94
    mock_client.chat.completions.create.assert_called_once()


def test_analyze_ko_network_error_falls_back_to_heuristic(sample_bench: BenchConfig) -> None:
    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = ConnectionError("Ollama daemon unreachable")
    settings = Settings(openai_api_key="test-key", openai_model="llama3.1")

    result = analyze_ko_test(_sample_ko_test(), bench=sample_bench, settings=settings, client=mock_client)
    assert result.source == "heuristic"
    assert result.category == KOCategory.NETWORK_TIMEOUT
    assert result.equipment_id == "ECU-VCU-TARGET"


def test_analyze_failed_tests_filters_only_ko(sample_bench: BenchConfig) -> None:
    tests = [
        TestCaseResult(name="t_ok", classname="c", status="PASSED"),
        _sample_ko_test(),
    ]
    results = analyze_failed_tests(tests, bench=sample_bench, settings=Settings(openai_api_key=""))
    assert len(results) == 1
    assert results[0].test_name == "test_req_hil_003_uds_diag_latency"
