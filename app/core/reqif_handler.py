"""Siemens Polarion OMG ReqIF parser, coverage calculator, and enriched ReqIF exporter."""

from datetime import datetime, timezone
from lxml import etree

from app.models.schemas import (
    AIKOAnalysis,
    CoverageReport,
    JUnitSummary,
    ReqIFDocAsCode,
    ReqIFHeaderMeta,
    ReqIFRequirement,
)

REQIF_NS = "http://www.omg.org/spec/ReqIF/20110401/reqif.xsd"


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def parse_reqif(xml_content: str) -> list[ReqIFRequirement]:
    """Parse an OMG ReqIF XML document and extract SPEC-OBJECT requirements."""
    if not xml_content or not xml_content.strip():
        raise ValueError("Le fichier ReqIF est vide.")

    try:
        root = etree.fromstring(xml_content.encode("utf-8"))
    except etree.XMLSyntaxError as exc:
        raise ValueError(f"Fichier ReqIF XML invalide : {exc}") from exc

    attr_defs: dict[str, str] = {}
    for el in root.iter():
        local = _strip_ns(el.tag)
        if local.startswith("ATTRIBUTE-DEFINITION-"):
            attr_id = el.get("IDENTIFIER")
            long_name = el.get("LONG-NAME", "")
            if attr_id:
                attr_defs[attr_id] = long_name

    requirements: list[ReqIFRequirement] = []
    for spec_obj in root.iter():
        if _strip_ns(spec_obj.tag) != "SPEC-OBJECT":
            continue
        spec_obj_id = spec_obj.get("IDENTIFIER", "")
        values_map: dict[str, str] = {}

        for val_el in spec_obj.iter():
            local = _strip_ns(val_el.tag)
            if local == "ATTRIBUTE-VALUE-STRING":
                the_val = val_el.get("THE-VALUE", "")
                ref_el = None
                for child in val_el.iter():
                    if _strip_ns(child.tag).endswith("-REF") and child.text:
                        ref_el = child.text.strip()
                        break
                if ref_el:
                    attr_name = attr_defs.get(ref_el, ref_el)
                    values_map[attr_name] = the_val

        req_id = values_map.get("ReqIF.ForeignID") or values_map.get("ID") or spec_obj_id
        title = values_map.get("ReqIF.Name") or values_map.get("Title") or req_id
        description = values_map.get("ReqIF.Text") or values_map.get("Description") or ""
        raw_status = values_map.get("Polarion.VerificationStatus", "Not Run")
        status = raw_status if raw_status in ("Not Run", "Passed", "Failed") else "Not Run"
        comment = values_map.get("Polarion.VerificationComment", "")

        requirements.append(
            ReqIFRequirement(
                spec_object_id=spec_obj_id,
                req_id=req_id,
                title=title,
                description=description,
                verification_status=status,  # type: ignore[arg-type]
                verification_comment=comment,
            )
        )

    if not requirements:
        raise ValueError("Aucune exigence (SPEC-OBJECT) trouvée dans le fichier ReqIF.")

    return requirements


def compute_coverage(
    requirements: list[ReqIFRequirement],
    junit_summary: JUnitSummary,
    ai_analyses: list[AIKOAnalysis] | None = None,
) -> CoverageReport:
    """Map JUnit test results and AI KO analyses to ReqIF requirements and compute coverage metrics."""
    analyses_by_test = {a.test_name: a for a in (ai_analyses or [])}
    tests_by_req: dict[str, list] = {}

    for test in junit_summary.tests:
        req_key = test.requirement_id
        if not req_key:
            for req in requirements:
                normalized_req = req.req_id.lower().replace("-", "_")
                if normalized_req in test.name.lower():
                    req_key = req.req_id
                    break
        if req_key:
            tests_by_req.setdefault(req_key, []).append(test)

    updated_reqs: list[ReqIFRequirement] = []
    covered = 0
    passed = 0
    failed = 0
    not_run = 0

    for req in requirements:
        linked = tests_by_req.get(req.req_id, [])
        linked_names = [t.name for t in linked]

        if not linked:
            status = "Not Run"
            comment = req.verification_comment or "Aucun test exécuté pour cette exigence."
            not_run += 1
        else:
            covered += 1
            ko_tests = [t for t in linked if t.status in ("FAILED", "ERROR")]
            if ko_tests:
                status = "Failed"
                failed += 1
                comments = []
                for kt in ko_tests:
                    analysis = analyses_by_test.get(kt.name)
                    if analysis:
                        comments.append(
                            f"[{analysis.category.value}] {analysis.root_cause} -> Action: {analysis.corrective_action}"
                        )
                    else:
                        comments.append(kt.failure_message or f"Test {kt.name} en échec")
                comment = " | ".join(comments)
            else:
                status = "Passed"
                passed += 1
                comment = f"Vérifié avec succès par : {', '.join(linked_names)}"

        updated_reqs.append(
            ReqIFRequirement(
                spec_object_id=req.spec_object_id,
                req_id=req.req_id,
                title=req.title,
                description=req.description,
                verification_status=status,  # type: ignore[arg-type]
                verification_comment=comment,
                linked_tests=linked_names,
            )
        )

    total = len(updated_reqs)
    cov_rate = round((covered / total) * 100.0, 2) if total else 0.0
    pass_rate = round((passed / covered) * 100.0, 2) if covered else 0.0

    return CoverageReport(
        total_requirements=total,
        covered_requirements=covered,
        passed_requirements=passed,
        failed_requirements=failed,
        not_run_requirements=not_run,
        coverage_rate_pct=cov_rate,
        pass_rate_pct=pass_rate,
        requirements=updated_reqs,
    )


def export_enriched_reqif(original_xml: str, coverage: CoverageReport) -> str:
    """Update the original ReqIF XML with verification statuses and AI KO comments."""
    root = etree.fromstring(original_xml.encode("utf-8"))
    ns_prefix = f"{{{REQIF_NS}}}" if root.tag.startswith("{") else ""
    req_map = {r.spec_object_id: r for r in coverage.requirements}

    attr_defs: dict[str, str] = {}
    for el in root.iter():
        if _strip_ns(el.tag).startswith("ATTRIBUTE-DEFINITION-"):
            attr_id = el.get("IDENTIFIER")
            long_name = el.get("LONG-NAME", "")
            if attr_id:
                attr_defs[long_name] = attr_id

    status_attr_id = attr_defs.get("Polarion.VerificationStatus", "ATTR-STATUS")
    comment_attr_id = attr_defs.get("Polarion.VerificationComment", "ATTR-COMMENT")
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    for spec_obj in root.iter():
        if _strip_ns(spec_obj.tag) != "SPEC-OBJECT":
            continue
        obj_id = spec_obj.get("IDENTIFIER", "")
        if obj_id not in req_map:
            continue

        req = req_map[obj_id]
        spec_obj.set("LAST-CHANGE", now_iso)
        values_el = None
        for child in spec_obj:
            if _strip_ns(child.tag) == "VALUES":
                values_el = child
                break
        if values_el is None:
            values_el = etree.SubElement(spec_obj, f"{ns_prefix}VALUES")

        _upsert_string_attr(values_el, ns_prefix, status_attr_id, req.verification_status)
        _upsert_string_attr(values_el, ns_prefix, comment_attr_id, req.verification_comment)

    return etree.tostring(root, pretty_print=True, xml_declaration=True, encoding="UTF-8").decode("utf-8")


def _upsert_string_attr(values_el: etree._Element, ns_prefix: str, attr_def_id: str, value: str) -> None:
    for val_el in values_el:
        if _strip_ns(val_el.tag) != "ATTRIBUTE-VALUE-STRING":
            continue
        for child in val_el.iter():
            if _strip_ns(child.tag).endswith("-REF") and child.text and child.text.strip() == attr_def_id:
                val_el.set("THE-VALUE", value)
                return

    new_val = etree.SubElement(values_el, f"{ns_prefix}ATTRIBUTE-VALUE-STRING", {"THE-VALUE": value})
    def_el = etree.SubElement(new_val, f"{ns_prefix}DEFINITION")
    ref_el = etree.SubElement(def_el, f"{ns_prefix}ATTRIBUTE-DEFINITION-STRING-REF")
    ref_el.text = attr_def_id


def parse_reqif_header(xml_content: str) -> ReqIFHeaderMeta:
    """Extract document metadata from THE-HEADER / REQ-IF-HEADER."""
    root = etree.fromstring(xml_content.encode("utf-8"))
    meta: dict[str, str] = {}
    for el in root.iter():
        if _strip_ns(el.tag) == "REQ-IF-HEADER":
            meta["identifier"] = el.get("IDENTIFIER", "")
            for child in el:
                tag = _strip_ns(child.tag)
                text = (child.text or "").strip()
                if tag == "TITLE":
                    meta["title"] = text
                elif tag == "COMMENT":
                    meta["comment"] = text
                elif tag == "CREATION-TIME":
                    meta["creation_time"] = text
                elif tag == "REPOSITORY-ID":
                    meta["repository_id"] = text
                elif tag == "SOURCE-TOOL-ID":
                    meta["source_tool_id"] = text
                elif tag == "REQ-IF-TOOL-ID":
                    meta["reqif_tool_id"] = text
            break
    return ReqIFHeaderMeta(**meta)


def reqif_to_doc_as_code(
    xml_content: str,
    coverage: CoverageReport | None = None,
) -> ReqIFDocAsCode:
    """Parse a ReqIF XML document into a structured Doc-as-Code JSON model."""
    requirements = coverage.requirements if coverage else parse_reqif(xml_content)
    header = parse_reqif_header(xml_content)

    total = len(requirements)
    passed = sum(1 for r in requirements if r.verification_status == "Passed")
    failed = sum(1 for r in requirements if r.verification_status == "Failed")
    not_run = sum(1 for r in requirements if r.verification_status == "Not Run")
    covered = passed + failed

    summary: dict[str, float | int] = {
        "total_requirements": total,
        "covered_requirements": covered,
        "passed_requirements": passed,
        "failed_requirements": failed,
        "not_run_requirements": not_run,
        "coverage_rate_pct": coverage.coverage_rate_pct if coverage else (round((covered / total) * 100.0, 2) if total else 0.0),
        "pass_rate_pct": coverage.pass_rate_pct if coverage else (round((passed / covered) * 100.0, 2) if covered else 0.0),
    }

    return ReqIFDocAsCode(
        document=header,
        summary=summary,
        requirements=requirements,
    )


def parse_doc_as_code_json(json_content: str) -> ReqIFDocAsCode:
    """Parse and validate a Doc-as-Code JSON string into a ReqIFDocAsCode model."""
    if not json_content or not json_content.strip():
        raise ValueError("Le fichier JSON Doc-as-Code est vide.")
    try:
        return ReqIFDocAsCode.model_validate_json(json_content)
    except Exception as exc:
        raise ValueError(f"JSON Doc-as-Code invalide : {exc}") from exc


def export_doc_as_code_json(xml_content: str, coverage: CoverageReport | None = None) -> str:
    """Serialize ReqIF document and traceability into formatted JSON."""
    doc = reqif_to_doc_as_code(xml_content, coverage=coverage)
    return doc.model_dump_json(indent=2)


def export_doc_as_code_markdown(xml_content: str, coverage: CoverageReport | None = None) -> str:
    """Render a clean Doc-as-Code Markdown specification & traceability table from ReqIF."""
    doc = reqif_to_doc_as_code(xml_content, coverage=coverage)
    lines = [
        f"# {doc.document.title or 'Spécification ReqIF (Doc-as-Code)'}",
        "",
        f"- **Repository ID:** `{doc.document.repository_id or 'N/A'}`",
        f"- **Source Tool:** `{doc.document.source_tool_id or 'Polarion'}`",
        f"- **Couverture:** `{doc.summary['coverage_rate_pct']}%` ({doc.summary['covered_requirements']}/{doc.summary['total_requirements']})",
        f"- **Réussite:** `{doc.summary['pass_rate_pct']}%`",
        "",
        "| ID | Exigence | Statut | Tests liés | Commentaire |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ]
    for r in doc.requirements:
        tests = ", ".join(r.linked_tests) if r.linked_tests else "-"
        comment = r.verification_comment.replace("|", "\\|") if r.verification_comment else "-"
        lines.append(f"| `{r.req_id}` | {r.title} | **{r.verification_status}** | `{tests}` | {comment} |")
    return "\n".join(lines) + "\n"
