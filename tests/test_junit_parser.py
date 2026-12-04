"""Unit tests for JUnit XML parser (suites, errors, skipped, invalid inputs)."""

import pytest

from app.core.junit_parser import parse_junit_xml


def test_parse_testsuites_with_error_and_skipped() -> None:
    xml = """<?xml version="1.0" encoding="UTF-8"?>
    <testsuites name="MasterHIL">
      <testsuite name="SuiteA" tests="4" failures="1" errors="1" skipped="1" time="5.5">
        <testcase name="t_pass" classname="hil.a" time="1.0"/>
        <testcase name="t_fail" classname="hil.a" time="2.0">
          <failure message="Voltage drop">AssertionError: 18V &lt; 24V</failure>
        </testcase>
        <testcase name="t_err" classname="hil.a" time="1.5">
          <error message="SCPI crash">RuntimeError: broken pipe</error>
        </testcase>
        <testcase name="t_skip" classname="hil.a" time="1.0">
          <skipped message="Hardware absent"/>
        </testcase>
      </testsuite>
    </testsuites>
    """
    summary = parse_junit_xml(xml)
    assert summary.suite_name == "MasterHIL"
    assert summary.total == 4
    assert summary.passed == 1
    assert summary.failed == 1
    assert summary.errors == 1
    assert summary.skipped == 1
    assert summary.tests[2].status == "ERROR"
    assert summary.tests[3].status == "SKIPPED"


def test_parse_junit_invalid_inputs() -> None:
    with pytest.raises(ValueError, match="vide"):
        parse_junit_xml("   ")

    with pytest.raises(ValueError, match="invalide"):
        parse_junit_xml("<testsuite><broken></testsuite>")

    with pytest.raises(ValueError, match="inattendu"):
        parse_junit_xml("<otherroot/>")
