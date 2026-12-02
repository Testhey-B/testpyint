"""AI-powered KO log analyzer using OpenAI-compatible SDK with structured Pydantic output and offline fallback."""

import json
import logging
from openai import OpenAI

from app.config import Settings, get_settings
from app.models.schemas import AIKOAnalysis, BenchConfig, Equipment, KOCategory, TestCaseResult

logger = logging.getLogger(__name__)


def _find_equipment(bench: BenchConfig | None, equipment_id: str | None) -> Equipment | None:
    if not bench or not equipment_id:
        return None
    for eq in bench.equipments:
        if eq.id == equipment_id:
            return eq
    return None


def _heuristic_analyze(test: TestCaseResult, equipment: Equipment | None) -> AIKOAnalysis:
    """Deterministic fallback when no LLM API key is configured or when LLM call fails."""
    text = f"{test.failure_message or ''} {test.stacktrace or ''}".lower()

    if "timeout" in text or "socket" in text or "retransmission" in text:
        category = KOCategory.NETWORK_TIMEOUT
        root_cause = (
            f"Dépassement de latence réseau / socket sur {equipment.id if equipment else 'la cible'} "
            f"({equipment.ip_address if equipment else 'IP inconnue'}) lors de l'échange diagnostic."
        )
        action = (
            "Vérifier le câblage Ethernet, la charge CPU du calculateur et les règles pare-feu/VLAN "
            "sur le port diagnostic (ex: 13400) avant de relancer la campagne."
        )
    elif "degraded" in text or "bit_stuffing" in text or "frame" in text or "terminaison" in text:
        category = KOCategory.HARDWARE_FAILURE
        root_cause = (
            f"Perte de trames matérielle sur {equipment.id if equipment else 'la sonde'} "
            f"(état actuel : {equipment.status.value if equipment else 'degraded'}) probablement liée à "
            "une désadaptation d'impédance ou un firmware sonde obsolète."
        )
        action = (
            "Contrôler la résistance de terminaison 120 Ohm sur le bus CAN-FD, vérifier les connecteurs "
            "physiques de la sonde et mettre à jour le firmware de l'interface."
        )
    elif "config" in text or "port" in text or "yaml" in text:
        category = KOCategory.CONFIG_ISSUE
        root_cause = "Paramètre de configuration banc incohérent (port, débit ou variable d'environnement)."
        action = "Comparer les paramètres YAML de la paillasse avec la configuration attendue par la campagne."
    else:
        category = KOCategory.SOFTWARE_BUG
        root_cause = f"Assertion logicielle échouée dans {test.name} : {test.failure_message or 'erreur interne'}."
        action = "Inspecter la stacktrace applicative et corriger la logique de traitement côté firmware/script."

    return AIKOAnalysis(
        test_name=test.name,
        equipment_id=test.equipment_id,
        category=category,
        root_cause=root_cause,
        corrective_action=action,
        confidence=0.82,
        source="heuristic",
    )


def analyze_ko_test(
    test: TestCaseResult,
    bench: BenchConfig | None = None,
    settings: Settings | None = None,
    client: OpenAI | None = None,
) -> AIKOAnalysis:
    """Analyze a single failed test case using an OpenAI-compatible LLM or heuristic fallback."""
    cfg = settings or get_settings()
    equipment = _find_equipment(bench, test.equipment_id)

    if client is None and not cfg.has_llm:
        return _heuristic_analyze(test, equipment)

    llm_client = client or OpenAI(api_key=cfg.openai_api_key, base_url=cfg.openai_base_url)

    eq_context = (
        json.dumps(equipment.model_dump(mode="json"), ensure_ascii=False)
        if equipment
        else "Équipement non spécifié"
    )

    system_prompt = (
        "Tu es un ingénieur expert HIL & DevOps industriel. Analyse l'erreur de test fournie et réponds "
        "UNIQUEMENT en JSON valide respectant strictement les clés : "
        '{"category": "<Bug logiciel | Défaillance matérielle / banc | Problème de configuration | Timeout réseau>", '
        '"root_cause": "<phrase concise>", "corrective_action": "<action concrète>", "confidence": 0.9}.'
    )
    user_prompt = (
        f"Test KO : {test.name}\n"
        f"Exigence liée : {test.requirement_id or 'N/A'}\n"
        f"Message d'erreur : {test.failure_message or ''}\n"
        f"Stacktrace :\n{test.stacktrace or ''}\n"
        f"Spécifications équipement YAML :\n{eq_context}"
    )

    try:
        response = llm_client.chat.completions.create(
            model=cfg.openai_model,
            temperature=0.1,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        raw_content = (response.choices[0].message.content or "").strip()
        if raw_content.startswith("```"):
            raw_content = raw_content.strip("`").removeprefix("json").strip()

        parsed = json.loads(raw_content)
        return AIKOAnalysis(
            test_name=test.name,
            equipment_id=test.equipment_id,
            category=KOCategory(parsed["category"]),
            root_cause=parsed["root_cause"],
            corrective_action=parsed["corrective_action"],
            confidence=float(parsed.get("confidence", 0.9)),
            source="llm",
        )
    except Exception as exc:
        logger.warning("LLM analysis failed for %s, falling back to heuristic: %s", test.name, exc)
        return _heuristic_analyze(test, equipment)


def analyze_failed_tests(
    tests: list[TestCaseResult],
    bench: BenchConfig | None = None,
    settings: Settings | None = None,
    client: OpenAI | None = None,
) -> list[AIKOAnalysis]:
    """Analyze all FAILED/ERROR tests in a campaign."""
    return [
        analyze_ko_test(t, bench=bench, settings=settings, client=client)
        for t in tests
        if t.status in ("FAILED", "ERROR")
    ]
