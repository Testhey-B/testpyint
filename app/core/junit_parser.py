"""JUnit XML parser converting test reports into structured Pydantic summaries."""

from lxml import etree

from app.models.schemas import JUnitSummary, TestCaseResult


def parse_junit_xml(xml_content: str) -> JUnitSummary:
    """Parse JUnit XML string into a JUnitSummary with requirement and equipment metadata."""
    if not xml_content or not xml_content.strip():
        raise ValueError("Le rapport JUnit XML est vide.")

    try:
        root = etree.fromstring(xml_content.encode("utf-8"))
    except etree.XMLSyntaxError as exc:
        raise ValueError(f"JUnit XML invalide : {exc}") from exc

    if root.tag == "testsuites":
        suites = root.findall("testsuite")
        suite_name = root.get("name") or (suites[0].get("name") if suites else "HIL Suite")
    elif root.tag == "testsuite":
        suites = [root]
        suite_name = root.get("name") or "HIL Suite"
    else:
        raise ValueError(f"Élément racine JUnit inattendu : <{root.tag}>")

    tests: list[TestCaseResult] = []
    passed = 0
    failed = 0
    errors = 0
    skipped = 0
    total_time = 0.0

    for suite in suites:
        for case in suite.findall("testcase"):
            name = case.get("name", "unnamed_test")
            classname = case.get("classname", "hil.campaign")
            time_s = float(case.get("time", "0.0") or 0.0)
            total_time += time_s

            req_id = None
            eq_id = None
            props = case.find("properties")
            if props is not None:
                for prop in props.findall("property"):
                    pname = prop.get("name", "")
                    pval = prop.get("value", "")
                    if pname == "requirement_id":
                        req_id = pval
                    elif pname == "equipment_id":
                        eq_id = pval

            failure_el = case.find("failure")
            error_el = case.find("error")
            skipped_el = case.find("skipped")

            if failure_el is not None:
                status = "FAILED"
                failed += 1
                msg = failure_el.get("message", "Assertion failed")
                trace = (failure_el.text or "").strip()
            elif error_el is not None:
                status = "ERROR"
                errors += 1
                msg = error_el.get("message", "Runtime error")
                trace = (error_el.text or "").strip()
            elif skipped_el is not None:
                status = "SKIPPED"
                skipped += 1
                msg = skipped_el.get("message", "Skipped")
                trace = None
            else:
                status = "PASSED"
                passed += 1
                msg = None
                trace = None

            tests.append(
                TestCaseResult(
                    name=name,
                    classname=classname,
                    time_s=round(time_s, 3),
                    status=status,
                    requirement_id=req_id,
                    equipment_id=eq_id,
                    failure_message=msg,
                    stacktrace=trace,
                )
            )

    return JUnitSummary(
        suite_name=suite_name,
        total=len(tests),
        passed=passed,
        failed=failed,
        errors=errors,
        skipped=skipped,
        duration_s=round(total_time, 3),
        tests=tests,
    )
