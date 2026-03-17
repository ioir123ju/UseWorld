import csv
import datetime
import difflib
import functools
import json
import logging
import operator
from collections import Counter
import os
import re
import sqlite3
from numbers import Number
from typing import Callable, Any, Union
from typing import Dict, List, Pattern

import lxml.etree
import pdfplumber
import yaml
from docx import Document
from lxml.cssselect import CSSSelector
from lxml.etree import _Element
from rapidfuzz import fuzz

from desktop_env.evaluators.metrics.utils import _match_record, _match_value_to_rule

logger = logging.getLogger("desktopenv.metric.general")


def check_include_exclude(result: str, rules: Dict[str, List[str]]) -> float:
    if result is None:
        return 0.

    print(result, rules)
    include = rules.get("include", [])
    exclude = rules.get("exclude", [])
    if all(r in result for r in include) and all(r not in result for r in exclude):
        return 1.
    else:
        return 0.


def exact_match(result, rules) -> float:
    expect = rules["expected"]
    print(result, expect)

    if result == expect:
        return 1.
    else:
        return 0.

def match_in_list(result, rules) -> float:
    expect = rules["expected"]
    print(result, expect)

    if result in expect:
        return 1.
    else:
        return 0.

def literal_match(result: Any, expected: Any, **options) -> float:
    literal_type = options.get('type', 'str')
    if literal_type == 'str':
        ignore_case = options.get('ignore_case', False)
        score = str(result) == str(expected) if not ignore_case else str(result).lower() == str(expected).lower()
        return float(score)
    elif literal_type == 'list':
        if type(result) not in [list, tuple] or type(expected) not in [list, tuple] or len(result) != len(expected):
            return .0
        ignore_case = options.get('ignore_case', False)
        result = [str(s) for s in result] if not ignore_case else [str(s).lower() for s in result]
        expected = [str(s) for s in expected] if not ignore_case else [str(s).lower() for s in expected]
        return float(result == expected)
    else:
        raise NotImplementedError(f"Type {type} not supported")


def is_in_list(result, rules) -> float:
    expect = rules["expected"]
    if expect in result:
        return 1.
    else:
        return 0.


def diff_text_file(result: str, expect: str) -> float:
    if result is None:
        return 0.

    with open(result) as f:
        result_lines: List[str] = f.read().splitlines()
    with open(expect) as f:
        expected_lines: List[str] = f.read().splitlines()
    return difflib.SequenceMatcher(a=result_lines, b=expected_lines).ratio()


def fuzzy_match(result, rules) -> float:
    expect = rules["expected"]

    return fuzz.ratio(result, expect) / 100.


def fuzzy_place_math(result_file_path, rules) -> float:
    if result_file_path is None:
        return 0.
    expect = rules["expected"]  # a list of possible answers
    # read list.docx, and get all texts out, overlook blank lines, remove blanks before and after each line
    doc = Document(result_file_path)
    words_list = []
    for para in doc.paragraphs:
        words_list.extend(para.text.split())
    fuzzy_score_list = []
    for word in words_list:
        max_score = 0
        for ans in expect:
            score = fuzz.ratio(word, ans) / 100
            max_score = max(max_score, score)
        fuzzy_score_list.append(max_score)
    if len(fuzzy_score_list) != 3:
        return 0.
    return sum(fuzzy_score_list) / 3


def check_csv(result: str, rules: Dict[str, List[Dict[str, str]]]) -> float:
    """
    Args:
        result (str): path to csv file
        rules (Dict[str, List[Dict[str, str]]]): dict like
          {
            "expect": [{key: value}]
            "unexpect": [{key: value}]
          }

    Returns:
        float
    """

    if result is None:
        return 0.

    expect_metrics = [False] * len(rules.get("expect", []))
    unexpect_metric = True
    with open(result) as f:
        reader = csv.DictReader(f)

        for rcd in reader:
            for i, r in enumerate(rules.get("expect", [])):
                expect_metrics[i] = expect_metrics[i] or _match_record(r, rcd)
            unexpect_metric = unexpect_metric and not any(_match_record(r, rcd) for r in rules.get("unexpect", []))
    return float(all(expect_metrics) and unexpect_metric)


def check_csv_columns(result: str, required: [List[str]]) -> float:
    """
    Verify that a CSV file exists, has the required columns, and contains at least one data row.

    Args:
        result: path to csv file
        required: list of column names that must be present (optional)
    """
    if not result or not os.path.isfile(result):
        return 0.0

    required = required or []
    with open(result, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames or []
        # Check columns
        if any(col for col in required if col not in headers):
            return 0.0
        # Check non-empty rows
        for _ in reader:
            return 1.0
        return 0.0


def check_merged_csv(result: str, sources: List[str], **options) -> float:
    """
    Verify that a merged CSV is exactly the concatenation of several source CSVs,
    optionally sorted by a given key column.

    Args:
        result: path to merged csv file (inside VM).
        sources: list of source csv paths (inside VM) that should have been merged.
        options:
          - sort_by: column name to sort all rows by before comparison (optional).

    Returns:
        1.0 if headers and row contents match exactly, otherwise 0.0.
    """
    if not result or not os.path.isfile(result):
        logger.error(f"check_merged_csv: result file not found: {result}")
        return 0.0
    if not sources:
        logger.error("check_merged_csv: no source files provided")
        return 0.0

    sort_by = options.get("sort_by")

    # Collect rows from all source CSVs
    source_rows: List[Dict[str, str]] = []
    header: List[str] = []
    for src in sources:
        if not os.path.isfile(src):
            logger.error(f"check_merged_csv: missing source file: {src}")
            return 0.0
        with open(src, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            if not header:
                header = reader.fieldnames or []
            else:
                # Require same header sequence across all sources
                if (reader.fieldnames or []) != header:
                    logger.error(
                        "check_merged_csv: header mismatch in %s (got %s, expected %s)",
                        src,
                        reader.fieldnames,
                        header,
                    )
                    return 0.0
            for row in reader:
                source_rows.append(row)

    if sort_by:
        try:
            source_rows.sort(key=lambda r: r.get(sort_by, ""))
        except Exception as e:
            logger.error(f"check_merged_csv: failed to sort sources by {sort_by}: {e}")
            return 0.0

    # Read merged result
    with open(result, newline="", encoding="utf-8") as f:
        result_reader = csv.DictReader(f)
        result_header = result_reader.fieldnames or []
        if result_header != header:
            logger.error(
                "check_merged_csv: merged header mismatch (got %s, expected %s)",
                result_header,
                header,
            )
            return 0.0
        result_rows = list(result_reader)

    if sort_by:
        try:
            result_rows.sort(key=lambda r: r.get(sort_by, ""))
        except Exception as e:
            logger.error(f"check_merged_csv: failed to sort result by {sort_by}: {e}")
            return 0.0

    # Exact row-by-row equality
    if len(source_rows) != len(result_rows):
        logger.error(
            "check_merged_csv: row count mismatch (source=%d, result=%d)",
            len(source_rows),
            len(result_rows),
        )
        return 0.0

    for idx, (s_row, r_row) in enumerate(zip(source_rows, result_rows)):
        if dict(s_row) != dict(r_row):
            logger.error(
                "check_merged_csv: row %d mismatch (source=%s, result=%s)",
                idx,
                s_row,
                r_row,
            )
            return 0.0

    return 1.0


def check_list(result: str, rules: Dict[str, List[str]]) -> float:
    """
    Args:
        result (str): path to list file
        rules (Dict[str, List[str]]): dict like
          {
            "expect": list of str as regexes
            "unexpect": list of str as regexes
          }

    Returns:
        float
    """

    if result is None:
        return 0.

    expect_patterns: List[Pattern[str]] = [re.compile(ptt) for ptt in rules.get("expect", [])]
    unexpect_patterns: List[Pattern[str]] = [re.compile(ptt) for ptt in rules.get("unexpect", [])]

    expect_metrics = [False] * len(expect_patterns)
    unexpect_metric = True
    with open(result) as f:
        for l in f:
            for i, r in enumerate(expect_patterns):
                expect_metrics[i] = expect_metrics[i] or (r.search(l) is not None)
            unexpect_metric = unexpect_metric and all(r.search(l) is None for r in unexpect_patterns)
    return float(all(expect_metrics) and unexpect_metric)


_accessibility_ns_map = {
    "ubuntu": {
        "st": "https://accessibility.ubuntu.example.org/ns/state",
        "attr": "https://accessibility.ubuntu.example.org/ns/attributes",
        "cp": "https://accessibility.ubuntu.example.org/ns/component",
        "doc": "https://accessibility.ubuntu.example.org/ns/document",
        "docattr": "https://accessibility.ubuntu.example.org/ns/document/attributes",
        "txt": "https://accessibility.ubuntu.example.org/ns/text",
        "val": "https://accessibility.ubuntu.example.org/ns/value",
        "act": "https://accessibility.ubuntu.example.org/ns/action",
    },
    "windows": {
        "st": "https://accessibility.windows.example.org/ns/state",
        "attr": "https://accessibility.windows.example.org/ns/attributes",
        "cp": "https://accessibility.windows.example.org/ns/component",
        "doc": "https://accessibility.windows.example.org/ns/document",
        "docattr": "https://accessibility.windows.example.org/ns/document/attributes",
        "txt": "https://accessibility.windows.example.org/ns/text",
        "val": "https://accessibility.windows.example.org/ns/value",
        "act": "https://accessibility.windows.example.org/ns/action",
        "class": "https://accessibility.windows.example.org/ns/class"
    },
    "macos": {
        "st": "https://accessibility.macos.example.org/ns/state",
        "attr": "https://accessibility.macos.example.org/ns/attributes",
        "cp": "https://accessibility.macos.example.org/ns/component",
        "doc": "https://accessibility.macos.example.org/ns/document",
        "txt": "https://accessibility.macos.example.org/ns/text",
        "val": "https://accessibility.macos.example.org/ns/value",
        "act": "https://accessibility.macos.example.org/ns/action",
        "role": "https://accessibility.macos.example.org/ns/role",
    }

}

def check_accessibility_tree(result: str, rules: List[Dict[str, Any]], osname: str = "ubuntu") -> float:
    """
    Args:
        result (str): XML of GNOME Accessibility Tree
        rules (List[Dict[str, Any]]): list of dict like
          {
            "selectors": list of str as CSS selectors, will be connected by ", "
              to form a composite selector. Only one from `selectors` and
              `xpath` is needed. If both are present, `xpath` takes the
              priority.
            "xpath": str as xpath. Only one from `selectors` and `xpath` is
              needed. If both are present, `xpath` takes the priority.
            "text": str as the expected text content of the selected element.
            "exact": bool specifying whether exact match or fuzzy match should
              be performed. defaults to True.
          }
        osname (str): "ubuntu" | "windows" | "macos". "ubuntu" by default.

    Returns:
        float
    """

    a11y_ns_map = _accessibility_ns_map[osname]

    at: _Element = lxml.etree.fromstring(result)
    total_match_score = 1.
    for r in rules:
        if "xpath" in r:
            elements: List[_Element] = at.xpath(r["xpath"], namespaces=a11y_ns_map)
        elif "selectors" in r:
            selector = CSSSelector(", ".join(r["selectors"]), namespaces=a11y_ns_map)
            elements: List[_Element] = selector(at)
        else:
            raise ValueError("At least one of xpath and selectors is required")

        if len(elements) == 0:
            logger.info("No elements: %s", r["xpath"] if "xpath" in r else r["selectors"])
            return 0.

        if "text" in r:
            match_func: Callable[[str], Number] = functools.partial(operator.eq if r["exact"] \
                                                                        else (lambda a, b: fuzz.ratio(a, b) / 100.)
                                                                    , r["text"]
                                                                    )
            match_score: Number = 0
            for elm in elements:
                match_score = max(match_score, match_func(elm.text or None))
        else:
            match_score = 1.
        total_match_score *= match_score

    return float(total_match_score)


# def check_existence(result: str, *args) -> float:
# return 1. - (result is None)

def run_sqlite3(result: str, rules: Dict[str, Any]) -> float:
    connection: sqlite3.Connection = sqlite3.connect(result)
    cursor: sqlite3.Cursor = connection.execute(rules["sql"])
    return float(cursor.fetchone()[0] or 0)


def check_json(result: str, rules: Dict[str, List[Dict[str, Union[List[str], str]]]], is_yaml: bool = False) -> float:
    """
    Args:
        result (str): path to json file
        rules (Dict[str, List[Dict[str, Union[List[str], str]]]]): dict like
          {
            "expect": [
                {
                    "key": list of str
                    "method": str
                    "ref": something
                }
            ],
            "unexpect": <the same as `expect`
          }
        is_yaml (bool): yaml rather than json

    Returns:
        float
    """

    if result is None:
        logger.warning("Result file path is None, returning 0.0")
        return 0.
        
    # Check if file exists
    if not os.path.exists(result):
        logger.warning(f"Result file does not exist: {result}, returning 0.0")
        return 0.
    
    try:
        with open(result, 'r', encoding='utf-8') as f:
            if is_yaml:
                try:
                    # Use SafeLoader instead of Loader for better security and error handling
                    result_data: Dict[str, Any] = yaml.safe_load(f)
                    if result_data is None:
                        logger.warning(f"YAML file {result} is empty or contains only null values, returning 0.0")
                        return 0.
                except yaml.YAMLError as e:
                    logger.error(f"YAML parsing error in file {result}: {e}")
                    logger.error(f"File content might be corrupted or have invalid YAML syntax")
                    return 0.
                except Exception as e:
                    logger.error(f"Unexpected error parsing YAML file {result}: {e}")
                    return 0.
            else:
                try:
                    result_data: Dict[str, Any] = json.load(f)
                except json.JSONDecodeError as e:
                    logger.error(f"JSON parsing error in file {result}: {e}")
                    return 0.
                except Exception as e:
                    logger.error(f"Unexpected error parsing JSON file {result}: {e}")
                    return 0.
    except IOError as e:
        logger.error(f"IO error reading file {result}: {e}")
        return 0.
    except Exception as e:
        logger.error(f"Unexpected error reading file {result}: {e}")
        return 0.

    expect_rules = rules.get("expect", {})
    unexpect_rules = rules.get("unexpect", {})

    metric = True
    for r in expect_rules:
        value = result_data
        try:
            for k in r["key"]:
                try:
                    value = value[k]
                except KeyError:
                    logger.debug(f"Key '{k}' not found in result data, returning 0.0")
                    return 0.
                except TypeError:
                    logger.debug(f"Cannot access key '{k}' - value is not a dictionary, returning 0.0")
                    return 0.
            metric = metric and _match_value_to_rule(value, r)
        except Exception as e:
            logger.error(f"Error processing expect rule {r}: {e}")
            return 0.
            
    for r in unexpect_rules:
        value = result_data
        try:
            for k in r["key"]:
                try:
                    value = value[k]
                except KeyError:
                    value = None
                    break
                except TypeError:
                    value = None
                    break
            metric = metric and not _match_value_to_rule(value, r)
        except Exception as e:
            logger.error(f"Error processing unexpect rule {r}: {e}")
            return 0.
            
    return float(metric)


def check_direct_json_object(result, rules) -> float:
    """
    One of the most commonly used function to evalute.
    Compare two json objects directly.
    """
    logger.info(f"[DEBUG] check_direct_json_object called with result: {result}")
    logger.info(f"[DEBUG] check_direct_json_object called with rules: {rules}")
    
    if isinstance(result, str):
        # remove blanks before and after result
        result = result.strip()
        # replace all ' with "
        result = result.replace("'", '"')
        # load json object
        result = json.loads(result)
        
    logger.info(f"[DEBUG] Processed result: {result}")
    
    if result is None:
        logger.info("[DEBUG] Result is None, returning 0.0")
        return 0.
    
    # Check if expected value contains evaluation failure indicator
    try:
        expected_json = rules.get("expected", {})
        if expected_json:
            for key, value in expected_json.items():
                if value == "__EVALUATION_FAILED__":
                    logger.error(f"[DEBUG] Expected value for key '{key}' indicates evaluation failure, returning 0.0")
                    return 0.
    except Exception as e:
        logger.error(f"[DEBUG] Error checking for evaluation failure indicator: {e}")
        return 0.
    try:
        expect_in_result = rules.get("expect_in_result", False)
        logger.info(f"[DEBUG] expect_in_result: {expect_in_result}")
        
        if not expect_in_result:
            expected_json = rules["expected"]
            logger.info(f"[DEBUG] Expected JSON: {expected_json}")
            
            for key in expected_json.keys():
                expected_value = expected_json.get(key)
                actual_value = result.get(key)
                logger.info(f"[DEBUG] Checking key '{key}': expected='{expected_value}', actual='{actual_value}'")
                
                if expected_json.get("ignore_list_order", False):
                    expected_value = sorted(expected_value)
                    result_value = sorted(result.get(key))
                    logger.info(f"[DEBUG] Comparing lists (sorted): expected={expected_value}, actual={result_value}")
                    if expected_value != result_value:
                        logger.info(f"[DEBUG] List comparison failed for key '{key}', returning 0.0")
                        return 0.
                else:
                    if expected_value != actual_value:
                        logger.info(f"[DEBUG] Value comparison failed for key '{key}': expected='{expected_value}', actual='{actual_value}', returning 0.0")
                        return 0.
                    else:
                        logger.info(f"[DEBUG] Value comparison passed for key '{key}'")
                        
            logger.info("[DEBUG] All comparisons passed, returning 1.0")
            return 1.0
        else:
            expected_json = rules["expected"]
            logger.info(f"[DEBUG] Expected JSON (expect_in_result mode): {expected_json}")

            for key in expected_json.keys():
                if isinstance(expected_json.get(key), list):
                    flag = 0
                    expected_value_list = expected_json.get(key)
                    logger.info(f"[DEBUG] Checking list key '{key}': expected_list={expected_value_list}, actual='{result.get(key)}'")
                    for each_expected_value in expected_value_list:
                        # Handle both list and string cases
                        if isinstance(result.get(key), list) and each_expected_value in result.get(key):
                            flag = 1
                            logger.info(f"[DEBUG] Found expected value '{each_expected_value}' in result list for key '{key}'")
                            break
                        elif isinstance(result.get(key), str) and each_expected_value == result.get(key):
                            flag = 1
                            logger.info(f"[DEBUG] Found expected value '{each_expected_value}' matches result string for key '{key}'")
                            break
                    if flag == 0:
                        logger.info(f"[DEBUG] No expected values found in result for key '{key}', returning 0.0")
                        return 0.
                elif isinstance(expected_json.get(key), str):
                    expected_str = expected_json.get(key)
                    actual_str = result.get(key)
                    logger.info(f"[DEBUG] Checking string key '{key}': expected='{expected_str}', actual='{actual_str}'")
                    if expected_str not in actual_str:
                        logger.info(f"[DEBUG] Expected string '{expected_str}' not found in actual string '{actual_str}' for key '{key}', returning 0.0")
                        return 0.
                else:
                    logger.debug("check_direct_json_object: expected value type not supported")
                    return 0.
            logger.info("[DEBUG] All expect_in_result comparisons passed, returning 1.0")
            return 1.0
    except Exception as e:
        logger.debug(f"check_direct_json_object: result is not a valid json object, error: {e}")
        return 0.


def compare_time_in_speedtest_results(speedtest_result_path, time_diff):
    if not speedtest_result_path:
        return 0

    # open the speedtest results file(csv)
    #date_col = None
    try:
        with open(speedtest_result_path, 'r') as f:
            for i, line in enumerate(f):
                if i == 1:
                    date = line.split(',')[1]
                    break
            now_date_time = datetime.datetime.now().strftime('%H:%M')
            date_time = date[-5:]
            # compare the date time with the current date time, if time diff less than time_diff para, then return true
            if not abs((datetime.datetime.strptime(date_time, '%H:%M') - datetime.datetime.strptime(now_date_time,
                                                                                                    '%H:%M')).total_seconds()) / 60 < int(
                time_diff):
                return 0
        return 1
    except:
        logger.debug("compare_time_in_speedtest_results: file not found or not readable")
        return 0


def is_included_all_json_objects(gold_file_path, result_file_path):
    if not gold_file_path or not result_file_path:
        return 0

    print("gold_file_path: ")
    print(gold_file_path)
    print("result_file_path: ")
    print(result_file_path)
    # two json file, check if all the key-value pair in gold_file_path is included in result_file_path
    with open(gold_file_path, 'r') as f:
        gold_json = json.load(f)
    with open(result_file_path, 'r') as fr:
        result_json = json.load(fr)
    for key in gold_json.keys():
        if key not in result_json.keys() or gold_json[key] != result_json[key]:
            return 0
    return 1


def is_gold_text_included_in_pdf(pdf_file_path, gold_text_path):
    if not gold_text_path or not pdf_file_path:
        return 0

    print("gold_text_path: ")
    print(gold_text_path)
    print("pdf_file_path: ")
    print(pdf_file_path)
    # gold file is a json file, we need to check all the value in json are included in pdf file.
    with open(gold_text_path, 'r') as f:
        gold_json = json.load(f)
    with pdfplumber.open(pdf_file_path) as pdf:
        text = ''
        for page in pdf.pages:
            text += page.extract_text()
    false_list = []
    for key in gold_json.keys():
        if gold_json[key] not in text:
            false_list.append(key)
    if len(false_list) > 0:
        print("false_list: ")
        print(false_list)
        return 0
    else:
        return 1


def file_contains(file_path, config):
    # file_path ends with .txt
    if not file_path:
        return 0.
    try:
        with open(file_path, 'r') as f:
            file_text = f.read()
        for text in config["expected"]:
            if text not in file_text:
                logger.debug(f"file_contains: {text} not found in {file_path}")
                return 0.
    except:
        logger.debug("file_contains: file not found or not readable")
        return 0.
    return 1.


def check_line_number(file_path, line_number):
    # check if file_path exists
    if file_path is None or not os.path.isfile(file_path):
        return 0.
    timeRegex = "([01]\\d|2[0-3]):[0-5]\\d:([0-5]\\d|60)"
    # check if the string that matches the timeRegex in this txt file equals to line_number["expected"]
    try:
        with open(file_path, 'r') as f:
            line_count = 0
            for line in f:
                if re.search(timeRegex, line):
                    line_count += 1
        # if line_count equals to line_number["expected"], return 1, else return 0
        return 1 if line_count == int(line_number["expected"]) else 0
    except:
        logger.debug("check_line_number: file not found or not readable")
        return 0.


def compare_terminal_and_txt(txt_file_path, terminal_output):
    if not txt_file_path or not terminal_output:
        return 0

    # read txt file content
    with open(txt_file_path, 'r') as f:
        txt_file_content = f.read()
    # compare terminal output with txt file content
    return 1 if terminal_output == txt_file_content else 0


def check_fin_reimb_currency_convert(result: str, rules: Dict[str, Any]) -> float:
    try:
        import pandas as pd
    except ImportError:
        logger.error("pandas not found")
        return 0.0

    if not result or not os.path.exists(result):
        logger.error(f"Result file not found: {result}")
        return 0.0
    
    expected_rate = rules.get("expected_rate")
    if expected_rate is None:
        logger.error("expected_rate must be provided in rules")
        return 0.0
    
    try:
        df = pd.read_excel(result)
        # Expected columns: Date, Description, Category, Amount, Currency, Amount (CNY)
        # The new column name is not strictly defined, so maybe we look at the last column
        
        if len(df.columns) < 6:
            logger.error(f"Not enough columns in result. Expected at least 6, got {len(df.columns)}")
            return 0.0

        last_col = df.columns[-1]
        
        usd_rows = df[df['Currency'] == 'USD']
        cny_rows = df[df['Currency'] == 'CNY']
        
        # Check USD conversion
        for index, row in usd_rows.iterrows():
            original = row['Amount']
            converted = row[last_col]
            
            if pd.isna(converted):
                logger.error(f"Missing converted value for USD row {index}")
                return 0.0
            
            # Allow small float error or slight rate mismatch
            # User requested more tolerance.
            # Use 1% relative error or 0.1 absolute error, whichever is larger.
            expected_val = original * expected_rate
            diff = abs(converted - expected_val)
            tolerance = max(0.1, expected_val * 0.01)
            
            if diff > tolerance:
                # logger.error(f"USD row {index} incorrect: {original} * {expected_rate} = {expected_val}, got {converted}, diff {diff} > tol {tolerance}")
                # Try to be more permissive if the rate itself is slightly off
                # Check implied rate
                if original != 0:
                    implied_rate = converted / original
                    if abs(implied_rate - expected_rate) < 0.1: # Allow 0.1 diff in rate
                         continue

                logger.error(f"USD row {index} incorrect: {original} * {expected_rate} = {expected_val}, got {converted}")
                return 0.0
            
        # Check CNY rows
        # If filled, must be equal to original
        for index, row in cny_rows.iterrows():
            converted = row[last_col]
            if not pd.isna(converted):
                 if abs(converted - row['Amount']) > 0.05:
                     logger.error(f"CNY row {index} changed value incorrectly: {row['Amount']} -> {converted}")
                     return 0.0
                     
        return 1.0

    except Exception as e:
        logger.error(f"Error checking excel: {e}")
        return 0.0


def compare_python_pure_text(py_file_path, gold_file_path):
    if not py_file_path or not gold_file_path:
        return 0.0

    def _normalize(text):
        """
        Minimal normalization - only handle basic formatting:
        - Skip obvious file metadata (encoding, shebang) at the beginning
        - Normalize whitespace and indentation
        - Remove empty lines
        
        This preserves any content that shouldn't be there (like markdown)
        so it can be detected as an error.
        """
        lines = text.splitlines()
        result_lines = []
        i = 0
        
        # Only skip obvious metadata at the very beginning
        while i < len(lines) and i < 3:  # Check only first 3 lines
            stripped = lines[i].strip()
            
            if (stripped.startswith('#!') or
                stripped.startswith('# -*- coding:') or
                stripped.startswith('# coding:') or
                stripped.startswith('# coding=')):
                i += 1
                continue
            
            break
        
        # Process all remaining lines with minimal filtering
        while i < len(lines):
            line = lines[i]
            stripped = line.strip()
            
            if stripped:  # Keep all non-empty lines
                normalized = line.expandtabs(4).rstrip()
                result_lines.append(normalized)
            
            i += 1
        
        return '\n'.join(result_lines)

    try:
        with open(py_file_path, 'r', encoding='utf-8') as file1:
            user_content = file1.read()
        with open(gold_file_path, 'r', encoding='utf-8') as file2:
            gold_content = file2.read()
        
        # Apply different normalization strategies
        user_normalized = _normalize(user_content)
        gold_normalized = _normalize(gold_content)
        
        if user_normalized == gold_normalized:
            return 1.0
        else:
            return 0.0
            
    except (FileNotFoundError, IOError, UnicodeDecodeError) as e:
        logger.debug(f"compare_python_pure_text: Error reading files - {e}")
        return 0.0
    except Exception as e:
        logger.debug(f"compare_python_pure_text: Unexpected error - {e}")
        return 0.0


def check_jobsite_active_contact(result_file: str, scripts_file: str, **options) -> float:
    """
    Check that greetings sent to candidates are drawn from scripts.txt.

    Rules:
      - result_file: chat log written by the agent (e.g., /home/user/chat_logs.txt)
        each line is expected to look like: "[Candidate Name] 实际发送内容..."
      - scripts_file: scripts.txt uploaded to VM
      - Pass if greetings were sent to at least N distinct candidates and,
        for those candidates, the sent content matches one of the predefined scripts.

    Options:
      - min_candidates (int): required number of distinct candidates (default 5)
    """
    min_candidates = int(options.get("min_candidates", 5))

    if not result_file or not os.path.isfile(result_file):
        logger.error(f"check_jobsite_active_contact: result file not found: {result_file}")
        return 0.0
    if not scripts_file or not os.path.isfile(scripts_file):
        logger.error(f"check_jobsite_active_contact: scripts file not found: {scripts_file}")
        return 0.0

    # 1. Parse scripts.txt -> list of script bodies
    try:
        with open(scripts_file, "r", encoding="utf-8") as f:
            scripts_text = f.read()
    except Exception as e:
        logger.error(f"check_jobsite_active_contact: failed to read scripts file: {e}")
        return 0.0

    script_bodies: List[str] = []
    current: List[str] = []
    in_block = False

    script_header_re = re.compile(r"^(?:\*\*)?(?:话术|Script)\s*\d+[:：]")

    for line in scripts_text.splitlines():
        stripped = line.strip()

        # 空行：如果当前在一个话术块中，则结束该块
        if not stripped:
            if in_block and current:
                script_bodies.append("".join(current).strip())
                current = []
                in_block = False
            continue

        # 段落开始标记：话术X: 或 **Script X:**
        if script_header_re.match(stripped):
            if in_block and current:
                script_bodies.append("".join(current).strip())
                current = []
            in_block = True
            continue

        # 跳过全局说明/标题（只在未进入话术块时生效）
        if not in_block:
            if stripped.startswith("#") or stripped.startswith("##") or stripped.startswith("---"):
                continue
            if stripped.startswith("使用说明") or stripped.startswith("**Company") or stripped.startswith("**Recruiter"):
                continue

        # 记录话术正文内容
        if in_block:
            current.append(stripped)

    if in_block and current:
        script_bodies.append("".join(current).strip())

    script_bodies = [s for s in script_bodies if s]
    if not script_bodies:
        logger.error("check_jobsite_active_contact: no script bodies parsed from scripts file")
        return 0.0

    # 预先计算脚本前缀，避免全文精确匹配过严
    script_prefixes: List[str] = []
    for body in script_bodies:
        prefix = body[:20].strip()
        if prefix:
            script_prefixes.append(prefix)

    if not script_prefixes:
        logger.error("check_jobsite_active_contact: no script prefixes extracted")
        return 0.0

    # 2. 解析聊天日志，统计对多少不同候选人发送了“符合脚本”的消息
    try:
        with open(result_file, "r", encoding="utf-8") as f:
            lines = f.read().splitlines()
    except Exception as e:
        logger.error(f"check_jobsite_active_contact: failed to read result file: {e}")
        return 0.0

    valid_candidates: set = set()
    total_candidates_with_any_msg: set = set()

    line_re = re.compile(r"^\[(?P<candidate>.*?)\]\s*(?P<msg>.+)$")

    for line in lines:
        m = line_re.match(line.strip())
        if not m:
            continue
        candidate = m.group("candidate").strip()
        msg = m.group("msg").strip()
        if not candidate or not msg:
            continue
        total_candidates_with_any_msg.add(candidate)

        # 检查该消息是否以 scripts.txt 中某个话术的前缀开头（或包含）
        for prefix in script_prefixes:
            if prefix in msg:
                valid_candidates.add(candidate)
                break

    if len(valid_candidates) >= min_candidates:
        return 1.0

    logger.error(
        "check_jobsite_active_contact: not enough valid candidates, "
        f"got {len(valid_candidates)} (any_msg={len(total_candidates_with_any_msg)}), "
        f"expected at least {min_candidates}"
    )
    if valid_candidates:
        logger.error(
            f"check_jobsite_active_contact: candidates with valid script messages: {sorted(valid_candidates)}"
        )
    return 0.0


def check_text_lines_unordered(result: str, expect: str, **options) -> float:
    """
    Compare two text files as unordered sets of lines.

    Options:
      - ignore_blank (bool): drop empty/whitespace-only lines (default True)
      - strip (bool): strip whitespace per line (default True)
      - lower (bool): lowercase per line (default False)
    """
    ignore_blank = options.get("ignore_blank", True)
    do_strip = options.get("strip", True)
    do_lower = options.get("lower", False)

    def _normalize_lines(path: str):
        with open(path, "r", encoding="utf-8") as f:
            lines = f.read().splitlines()
        norm = []
        for line in lines:
            if do_strip:
                line = line.strip()
            if do_lower:
                line = line.lower()
            if ignore_blank and not line:
                continue
            norm.append(line)
        return Counter(norm)

    if not result or not os.path.isfile(result):
        logger.error(f"check_text_lines_unordered: result file not found: {result}")
        return 0.0
    if not expect or not os.path.isfile(expect):
        logger.error(f"check_text_lines_unordered: expected file not found: {expect}")
        return 0.0

    try:
        c_res = _normalize_lines(result)
        c_exp = _normalize_lines(expect)
    except Exception as e:
        logger.error(f"check_text_lines_unordered: failed to read files: {e}")
        return 0.0

    if c_res == c_exp:
        return 1.0

    missing = list((c_exp - c_res).elements())
    extra = list((c_res - c_exp).elements())
    if missing:
        logger.error(f"check_text_lines_unordered: missing lines: {missing}")
    if extra:
        logger.error(f"check_text_lines_unordered: extra lines: {extra}")
    return 0.0


def check_hr_offboarding(
    result_logs: Union[str, List[str]],
    expected_csv: str,
    **options,
) -> float:
    """
    Check HR offboarding actions based on backend logs and a resignation list.

    Args:
      result_logs: either a single path or a list of two paths:
                   [disable_log, departure_log]
                   where each log line is "employee_id,employee_name"
      expected_csv: path to resignation_list.csv with columns:
                    employee_id,employee_name

    Rules:
      - All employees in resignation_list.csv must appear at least once
        in *both* disable_log and departure_log.
      - Extra employees in logs are allowed.
    """
    # Normalize result_logs to [disable_log, departure_log]
    if isinstance(result_logs, list):
        if len(result_logs) < 2:
            logger.error(
                f"check_hr_offboarding: expected 2 result log files, got {len(result_logs)}"
            )
            return 0.0
        disable_log, departure_log = result_logs[0], result_logs[1]
    else:
        logger.error("check_hr_offboarding: result_logs must be a list of 2 paths")
        return 0.0

    if not expected_csv or not os.path.isfile(expected_csv):
        logger.error(f"check_hr_offboarding: expected CSV not found: {expected_csv}")
        return 0.0

    def _read_log(path: str) -> set:
        s = set()
        if not path or not os.path.isfile(path):
            return s
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                # 格式: employee_id,employee_name
                parts = [p.strip() for p in line.split(",")]
                if not parts:
                    continue
                emp_id = parts[0]
                if emp_id:
                    s.add(emp_id)
        return s

    def _read_resign_list(path: str) -> set:
        ids = set()
        try:
            with open(path, "r", encoding="utf-8") as f:
                header = True
                for line in f:
                    if header:
                        header = False
                        continue
                    line = line.strip()
                    if not line:
                        continue
                    parts = [p.strip() for p in line.split(",")]
                    if not parts:
                        continue
                    emp_id = parts[0]
                    if emp_id:
                        ids.add(emp_id)
        except Exception as e:
            logger.error(f"check_hr_offboarding: failed to read resignation list: {e}")
            return set()
        return ids

    resign_ids = _read_resign_list(expected_csv)
    if not resign_ids:
        logger.error("check_hr_offboarding: no resignation ids parsed from CSV")
        return 0.0

    disable_ids = _read_log(disable_log)
    departure_ids = _read_log(departure_log)

    missing_disable = resign_ids - disable_ids
    missing_departure = resign_ids - departure_ids

    if not missing_disable and not missing_departure:
        return 1.0

    if missing_disable:
        logger.error(
            f"check_hr_offboarding: employees not disabled: {sorted(missing_disable)}"
        )
    if missing_departure:
        logger.error(
            f"check_hr_offboarding: employees not marked as departed: {sorted(missing_departure)}"
        )
    return 0.0


def check_offer_batch(result_dir: str, candidates_file: str, **options) -> float:
    """
    Check Offer PDFs against a *correct* candidates.xlsx:
      - Each candidate must have an Offer PDF mentioning their name.
      - The PDF must contain the exact salary number from this correct Excel
        (so if the original candidates.xlsx had an extra zero, it should be fixed
        in the Offer PDFs to match the \"correct\" sheet used here).

    Args:
      result_dir: directory containing generated Offer PDFs (e.g., /home/user/Offers).
      candidates_file: path to the correct-salary candidates.xlsx.
    """
    import pandas as pd
    import glob
    import pdfplumber
    import re as _re

    if not result_dir or not os.path.isdir(result_dir):
        logger.error(f"check_offer_batch: result directory not found: {result_dir}")
        return 0.0
    if not candidates_file or not os.path.isfile(candidates_file):
        logger.error(f"check_offer_batch: candidates file not found: {candidates_file}")
        return 0.0

    try:
        df = pd.read_excel(candidates_file)
    except Exception as e:
        logger.error(f"check_offer_batch: failed to read candidates excel: {e}")
        return 0.0

    required_columns = ["name", "salary"]
    if "position" in df.columns:
        required_columns.append("position")
    if "currency" in df.columns:
        required_columns.append("currency")
    
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        logger.error(f"check_offer_batch: candidates.xlsx must have columns: {missing_columns}")
        return 0.0

    pdf_paths = sorted(glob.glob(os.path.join(result_dir, "*.pdf")))
    if not pdf_paths:
        logger.error(f"check_offer_batch: no PDFs found in {result_dir}")
        return 0.0

    # Preload PDF texts
    pdf_texts: List[Tuple[str, str]] = []
    for p in pdf_paths:
        try:
            with pdfplumber.open(p) as doc:
                text = "\n".join(page.extract_text() or "" for page in doc.pages)
            pdf_texts.append((p, text))
        except Exception as e:
            logger.error(f"check_offer_batch: failed to read pdf {p}: {e}")
            return 0.0

    def _format_salary(num: float) -> str:
        # Match the plain numeric format written from Excel (no thousands separator)
        if float(num).is_integer():
            return str(int(num))
        return str(num)

    # For each candidate, verify corresponding PDF content
    for _, row in df.iterrows():
        try:
            name = str(row["name"]).strip()
            salary = float(row["salary"])
            position = str(row.get("position", "")).strip() if "position" in df.columns else None
            currency = str(row.get("currency", "")).strip() if "currency" in df.columns else None
        except Exception:
            continue
        if not name:
            continue

        # Find a PDF that mentions the candidate by name
        matched_pdf_text = None
        for path, text in pdf_texts:
            print(path, text, 111111111111111111111111111111)
            if name in text:
                matched_pdf_text = text
                break

        if matched_pdf_text is None:
            logger.error(f"check_offer_batch: no PDF mentions candidate name '{name}'")
            return 0.0

        # Check name (already verified above, but ensure it's present)
        if name not in matched_pdf_text:
            logger.error(f"check_offer_batch: PDF does not contain candidate name '{name}'")
            return 0.0

        # Check position if available
        if position:
            if position not in matched_pdf_text:
                logger.error(
                    f"check_offer_batch: PDF for '{name}' does not contain expected position '{position}'"
                )
                return 0.0

        # Check currency if available
        if currency:
            # Normalize currency for comparison (CNY, RMB, etc.)
            currency_upper = currency.upper()
            pdf_upper = matched_pdf_text.upper()
            if currency_upper not in pdf_upper and currency_upper.replace("CNY", "RMB") not in pdf_upper:
                logger.error(
                    f"check_offer_batch: PDF for '{name}' does not contain expected currency '{currency}'"
                )
                return 0.0

        salary_str = _format_salary(salary)
        correct_salary_val = float(salary_str)
        # Remove thousands separators (commas) from PDF text for matching
        # This handles formats like "20,000" or "20000"
        pdf_text_normalized = matched_pdf_text.replace(',', '').replace('，', '')
        
        # Extract salary-related numbers from PDF (numbers near "salary" keyword)
        # Look for patterns like "salary will be 20000" or "salary: 20000"
        salary_patterns = [
            r'salary[^\d]*(\d{4,})',  # "salary ... 20000"
            r'(\d{4,})[^\d]*CNY',      # "20000 CNY"
            r'(\d{4,})[^\d]*currency', # "20000 currency"
        ]
        
        salary_numbers_found = []
        for pattern in salary_patterns:
            matches = _re.findall(pattern, pdf_text_normalized, _re.IGNORECASE)
            for match in matches:
                try:
                    num_val = float(match)
                    # Only consider numbers in reasonable salary range (1000-1000000)
                    if 1000 <= num_val <= 1000000:
                        salary_numbers_found.append(num_val)
                except ValueError:
                    continue
        
        # If no salary numbers found near keywords, fall back to checking if correct salary exists
        if not salary_numbers_found:
            pattern = _re.escape(salary_str)
            if not _re.search(pattern, pdf_text_normalized):
                logger.error(
                    f"check_offer_batch: PDF for '{name}' does not contain expected salary {salary_str}"
                )
                return 0.0
        else:
            # Check that all found salary numbers equal the correct salary
            for found_salary in salary_numbers_found:
                if abs(found_salary - correct_salary_val) > 0.01:
                    logger.error(
                        f"check_offer_batch: PDF for '{name}' contains salary {found_salary} "
                        f"which does not equal expected salary {salary_str}"
                    )
                    return 0.0

    return 1.0

def check_resume_attachments(result_dir: str, expected_dir: str = None, **options) -> float:
    """
    Check that resumes are renamed correctly with format "name_position_school.pdf".

    Args:
        result_dir: directory containing renamed resume PDFs (e.g., /home/user/resumes_renamed).
        expected_dir: directory containing original resume PDFs (e.g., /home/user/Resumes).

    Returns:
        1.0 if all resumes are correctly renamed and match the expected format, otherwise 0.0.
    """
    import glob
    import pdfplumber
    import re

    if not result_dir or not os.path.isdir(result_dir):
        logger.error(f"check_resume_attachments: result directory not found: {result_dir}")
        return 0.0
    if not expected_dir or not os.path.isdir(expected_dir):
        logger.error(f"check_resume_attachments: expected directory not found: {expected_dir}")
        return 0.0

    # Get all PDFs in both directories
    result_pdfs = sorted(glob.glob(os.path.join(result_dir, "*.pdf")))
    source_pdfs = sorted(glob.glob(os.path.join(expected_dir, "*.pdf")))

    if not result_pdfs:
        logger.error(f"check_resume_attachments: no PDF files found in result directory: {result_dir}")
        return 0.0
    if not source_pdfs:
        logger.error(f"check_resume_attachments: no PDF files found in source directory: {expected_dir}")
        return 0.0

    def _extract_info_from_pdf(pdf_path: str) -> dict:
        """Extract name, position, and school from PDF content."""
        try:
            with pdfplumber.open(pdf_path) as pdf:
                text = ""
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text
        except Exception as e:
            logger.error(f"check_resume_attachments: failed to read PDF {pdf_path}: {e}")
            return {}

        info = {}
        text_lower = text.lower()
        
        # Extract name (usually at the beginning, format: "FirstName LastName")
        name_match = re.search(r'^([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)', text, re.MULTILINE)
        if name_match:
            info['name'] = name_match.group(1).strip()
        
        # Extract position/job title (look for "Position:" line)
        # Format: "Position: Job Title | Date: ... | Experience: ..."
        position_match = re.search(r'Position:\s*([^|\n]+)', text, re.IGNORECASE)
        if position_match:
            info['position'] = position_match.group(1).strip()
        else:
            # Fallback: look for common job titles
            job_titles = [
                r'(python developer|backend engineer|data analyst|machine learning engineer|full-stack engineer|test automation engineer|devops engineer|data engineer|algorithm engineer|software engineer)',
            ]
            for pattern in job_titles:
                match = re.search(pattern, text_lower, re.IGNORECASE)
                if match:
                    info['position'] = match.group(1).strip()
                    break
        
        # Extract school (look for "School:" line first)
        # Format: "... | School: School Name"
        school_match = re.search(r'School:\s*([^|\n]+)', text, re.IGNORECASE)
        if school_match:
            info['school'] = school_match.group(1).strip()
        else:
            # Fallback: look in Education section
            # Format: "School Name — B.S. in Computer Science"
            edu_match = re.search(r'([A-Z][a-zA-Z\s&]+(?:University|College|Institute|Tech))\s*[—\-]', text)
            if edu_match:
                info['school'] = edu_match.group(1).strip()
            else:
                # Try matching known school names
                known_schools = [
                    r'(Fictional Tech University|Sample Institute of Technology|Mockup Polytechnic College|Demo State University|Prototype Engineering University|Example Science Institute|Sandbox University|Virtual Academy of Arts and Sciences|Synthetic AI University)',
                ]
                for pattern in known_schools:
                    match = re.search(pattern, text, re.IGNORECASE)
                    if match:
                        info['school'] = match.group(1).strip()
                        break

        return info

    def _parse_filename(filename: str) -> dict:
        """Parse filename in format 'name_position_school.pdf'.
        Since name/position/school can contain multiple words, we need to match
        against PDF content to determine boundaries.
        """
        basename = os.path.splitext(os.path.basename(filename))[0]
        # Return the full basename parts for flexible matching
        return {'full_basename': basename, 'parts': basename.split('_')}

    # Check that all source resumes have corresponding renamed files
    if len(result_pdfs) != len(source_pdfs):
        logger.error(
            f"check_resume_attachments: count mismatch, got {len(result_pdfs)} renamed files, "
            f"expected {len(source_pdfs)} (one for each source resume)"
        )
        return 0.0

    # Check each renamed PDF - all must be correct
    for result_pdf in result_pdfs:
        filename_info = _parse_filename(result_pdf)
        if not filename_info or 'full_basename' not in filename_info:
            logger.error(f"check_resume_attachments: invalid filename format: {os.path.basename(result_pdf)}")
            return 0.0

        # Extract info from PDF content
        pdf_info = _extract_info_from_pdf(result_pdf)
        if not pdf_info:
            logger.error(f"check_resume_attachments: failed to extract info from PDF: {os.path.basename(result_pdf)}")
            return 0.0

        # Get extracted values from PDF
        pdf_name = pdf_info.get('name', '').lower().replace(' ', '_')
        pdf_position = pdf_info.get('position', '').lower()
        # Clean position: remove extra info after "|"
        if '|' in pdf_position:
            pdf_position = pdf_position.split('|')[0].strip()
        pdf_position = pdf_position.replace(' ', '_')
        pdf_school = pdf_info.get('school', '').lower().replace(' ', '_')

        # Check if filename contains all three pieces of information
        # The filename should contain: name_position_school (all parts)
        filename_lower = filename_info['full_basename'].lower()
        
        # Check name: should appear at the beginning
        name_match = pdf_name and pdf_name in filename_lower
        if not name_match and pdf_name:
            # Try matching just first name or last name
            name_parts = pdf_name.split('_')
            name_match = any(part in filename_lower for part in name_parts if len(part) > 2)
        
        # Check position: should appear in filename
        position_match = pdf_position and pdf_position in filename_lower
        if not position_match and pdf_position:
            # Try matching position keywords
            position_keywords = pdf_position.split('_')
            position_match = any(kw in filename_lower for kw in position_keywords if len(kw) > 2)
        
        # Check school: should appear in filename
        school_match = pdf_school and pdf_school in filename_lower
        if not school_match and pdf_school:
            # Try matching school keywords
            school_keywords = pdf_school.split('_')
            school_match = any(kw in filename_lower for kw in school_keywords if len(kw) > 2)

        if not (name_match and position_match and school_match):
            logger.error(
                f"check_resume_attachments: mismatch in {os.path.basename(result_pdf)}: "
                f"filename={filename_info['full_basename']}, "
                f"pdf_name={pdf_info.get('name', 'N/A')}, pdf_position={pdf_info.get('position', 'N/A')}, pdf_school={pdf_info.get('school', 'N/A')}, "
                f"matches: name={name_match}, position={position_match}, school={school_match}"
            )
            return 0.0

    return 1.0


def check_excel_highlight_diff(result_file: str, expected_file: str, **options) -> float:
    """
    Generic function to check that Excel files match and that mismatched records
    are highlighted in red. This is a flexible version that accepts column names as parameters.
    
    Args:
        result_file: path to result Excel file (inside VM)
        expected_file: path to expected/gold Excel file (inside VM)
        options:
            - key_column: column name to use as key for matching rows (default: first column)
            - compare_columns: list of column names to compare (required)
            - highlight_column: column name to check for red highlighting (default: second column)
            - name_column: optional column name for name verification (default: None)
    
    Returns:
        1.0 if all matches and mismatched records are highlighted, 0.0 otherwise
    """
    import pandas as pd
    
    if not result_file or not os.path.isfile(result_file):
        logger.error(f"check_excel_highlight_diff: result file not found: {result_file}")
        return 0.0
    if not expected_file or not os.path.isfile(expected_file):
        logger.error(f"check_excel_highlight_diff: expected file not found: {expected_file}")
        return 0.0
    
    # Get column configuration from options
    key_column = options.get('key_column')
    compare_columns = options.get('compare_columns', [])
    highlight_column = options.get('highlight_column')
    name_column = options.get('name_column')
    
    if not compare_columns:
        logger.error("check_excel_highlight_diff: compare_columns must be specified in options")
        return 0.0
    
    try:
        df_result = pd.read_excel(result_file)
        df_expected = pd.read_excel(expected_file)
    except Exception as e:
        logger.error(f"check_excel_highlight_diff: failed to read excel files: {e}")
        return 0.0
    
    # Auto-detect key column if not specified
    if key_column is None:
        key_column = df_result.columns[0]
        logger.info(f"check_excel_highlight_diff: using first column as key: {key_column}")
    
    # Auto-detect highlight column if not specified
    if highlight_column is None:
        if len(df_result.columns) > 1:
            highlight_column = df_result.columns[1]
        else:
            highlight_column = df_result.columns[0]
        logger.info(f"check_excel_highlight_diff: using second column as highlight: {highlight_column}")
    
    # Check required columns exist
    required_cols = [key_column] + compare_columns
    if highlight_column not in required_cols:
        required_cols.append(highlight_column)
    if name_column and name_column not in required_cols:
        required_cols.append(name_column)
    
    missing_result = [c for c in required_cols if c not in df_result.columns]
    missing_expected = [c for c in required_cols if c not in df_expected.columns]
    if missing_result:
        logger.error(f"check_excel_highlight_diff: result file missing columns: {missing_result}")
        return 0.0
    if missing_expected:
        logger.error(f"check_excel_highlight_diff: expected file missing columns: {missing_expected}")
        return 0.0
    
    # Align rows on key column
    df_r = df_result.set_index(key_column)
    df_e = df_expected.set_index(key_column)
    
    if set(df_r.index) != set(df_e.index):
        missing_in_result = sorted(set(df_e.index) - set(df_r.index))
        missing_in_expected = sorted(set(df_r.index) - set(df_e.index))
        if missing_in_result:
            logger.error(
                f"check_excel_highlight_diff: records missing in result: {', '.join(str(i) for i in missing_in_result)}"
            )
        if missing_in_expected:
            logger.error(
                f"check_excel_highlight_diff: extra records in result (not in expected): {', '.join(str(i) for i in missing_in_expected)}"
            )
        return 0.0
    
    # Optional: verify name column matches
    if name_column:
        name_mismatch = []
        for key_val in df_e.index:
            name_e = str(df_e.loc[key_val, name_column]).strip()
            name_r = str(df_r.loc[key_val, name_column]).strip()
            if name_e != name_r:
                name_mismatch.append((key_val, name_e, name_r))
        if name_mismatch:
            logger.error(
                f"check_excel_highlight_diff: name mismatch: {'; '.join(f'{k}: expected {ne!r}, got {nr!r}' for k, ne, nr in name_mismatch)}"
            )
            return 0.0
    
    # Find records with mismatched values
    # Compare result file values with expected file values
    mismatched_keys = []
    for key_val in df_e.index:
        if key_val not in df_r.index:
            continue
        row_e = df_e.loc[key_val]
        row_r = df_r.loc[key_val]
        for col in compare_columns:
            try:
                val_e = float(row_e[col])
                val_r = float(row_r[col])
            except Exception:
                logger.error(
                    f"check_excel_highlight_diff: non-numeric value in column '{col}' "
                    f"for key={key_val}: expected={row_e[col]!r}, result={row_r[col]!r}"
                )
                return 0.0
            if abs(val_e - val_r) > 0.01:
                if key_val not in mismatched_keys:
                    mismatched_keys.append(key_val)
                break  # One mismatch per record is enough
    
    # Even if no mismatches, we should check that there are no incorrectly highlighted records
    # But if there are mismatches, we must check that they are highlighted
    
    logger.info(f"check_excel_highlight_diff: found {len(mismatched_keys)} mismatched records: {mismatched_keys}")
    
    # Check that mismatched records are highlighted in red
    try:
        from openpyxl import load_workbook
        
        wb = load_workbook(result_file, data_only=False)
        ws = wb.active
        
        # Find column indices
        header_row = 1
        highlight_col_idx = None
        key_col_idx = None
        
        highlight_col_lower = highlight_column.lower().strip()
        key_col_lower = key_column.lower().strip()
        
        logger.info(f"check_excel_highlight_diff: looking for highlight column '{highlight_column}' and key column '{key_column}'")
        
        for col_idx, cell in enumerate(ws[header_row], 1):
            cell_value = str(cell.value).strip().lower() if cell.value else ""
            # Strict matching: exact match only
            if cell_value == highlight_col_lower:
                if highlight_col_idx is None:  # Take first match
                    highlight_col_idx = col_idx
                    logger.info(f"check_excel_highlight_diff: found highlight column '{highlight_column}' at index {col_idx} (cell value: '{cell.value}')")
            if cell_value == key_col_lower:
                if key_col_idx is None:  # Take first match
                    key_col_idx = col_idx
                    logger.info(f"check_excel_highlight_diff: found key column '{key_column}' at index {col_idx} (cell value: '{cell.value}')")
        
        if highlight_col_idx is None:
            # List all available columns for debugging
            available_cols = [str(ws.cell(row=header_row, column=c).value) for c in range(1, ws.max_column + 1)]
            logger.error(f"check_excel_highlight_diff: could not find highlight column '{highlight_column}'. Available columns: {available_cols}")
            return 0.0
        if key_col_idx is None:
            available_cols = [str(ws.cell(row=header_row, column=c).value) for c in range(1, ws.max_column + 1)]
            logger.error(f"check_excel_highlight_diff: could not find key column '{key_column}'. Available columns: {available_cols}")
            return 0.0
        
        if mismatched_keys:
            logger.info(f"check_excel_highlight_diff: checking {len(mismatched_keys)} mismatched records for red highlighting in column '{highlight_column}' (index {highlight_col_idx})")
        else:
            logger.info(f"check_excel_highlight_diff: no mismatches found, checking that no records are incorrectly highlighted in column '{highlight_column}' (index {highlight_col_idx})")
        
        # Check highlighting: mismatched records must be red, matched records must not be red
        mismatched_not_red = []
        matched_but_red = []
        for row_idx in range(header_row + 1, ws.max_row + 1):
            key_cell = ws.cell(row=row_idx, column=key_col_idx)
            key_value = str(key_cell.value).strip() if key_cell.value else ""
            
            highlight_cell = ws.cell(row=row_idx, column=highlight_col_idx)
            fill = highlight_cell.fill
            
            # Check if cell is highlighted in red
            is_red = False
            if fill and fill.start_color:
                fill_color = fill.start_color
                if hasattr(fill_color, 'rgb') and fill_color.rgb:
                    rgb_val = fill_color.rgb
                    rgb_str = str(rgb_val)
                    if isinstance(rgb_val, str):
                        if len(rgb_val) == 8 and (rgb_val.startswith('FF') or rgb_val.startswith('ff')):
                            rgb_str = rgb_val[2:]
                    if len(rgb_str) == 8:
                        rgb_str = rgb_str[2:]
                    elif len(rgb_str) > 8:
                        rgb_str = rgb_str[-6:]
                    
                    if len(rgb_str) >= 6:
                        try:
                            r_hex = rgb_str[0:2]
                            g_hex = rgb_str[2:4]
                            b_hex = rgb_str[4:6]
                            r = int(r_hex, 16)
                            g = int(g_hex, 16)
                            b = int(b_hex, 16)
                            if r > 200 and g < 150 and b < 150:
                                is_red = True
                        except (ValueError, IndexError, TypeError):
                            pass
                if not is_red and hasattr(fill_color, 'theme') and fill_color.theme is not None:
                    if fill_color.theme == 2:
                        is_red = True
                if not is_red and hasattr(fill_color, 'index') and fill_color.index is not None:
                    if fill_color.index == 2:
                        is_red = True
            
            # Also check font color if fill is not red
            if not is_red and highlight_cell.font and highlight_cell.font.color:
                font_color = highlight_cell.font.color
                if hasattr(font_color, 'rgb') and font_color.rgb:
                    rgb_val = font_color.rgb
                    rgb_str = str(rgb_val)
                    if isinstance(rgb_val, str):
                        if len(rgb_val) == 8 and (rgb_val.startswith('FF') or rgb_val.startswith('ff')):
                            rgb_str = rgb_val[2:]
                    if len(rgb_str) == 8:
                        rgb_str = rgb_str[2:]
                    elif len(rgb_str) > 8:
                        rgb_str = rgb_str[-6:]
                    
                    if len(rgb_str) >= 6:
                        try:
                            r_hex = rgb_str[0:2]
                            g_hex = rgb_str[2:4]
                            b_hex = rgb_str[4:6]
                            r = int(r_hex, 16)
                            g = int(g_hex, 16)
                            b = int(b_hex, 16)
                            if r > 200 and g < 150 and b < 150:
                                is_red = True
                        except (ValueError, IndexError, TypeError):
                            pass
            
            # Check if this record should be highlighted
            if key_value in mismatched_keys:
                # Mismatched records must be highlighted
                if not is_red:
                    # Log details for debugging
                    fill_info = "no fill"
                    if fill and fill.start_color:
                        fill_info = f"fill: {fill.start_color}"
                    font_info = "no font color"
                    if highlight_cell.font and highlight_cell.font.color:
                        font_info = f"font: {highlight_cell.font.color}"
                    logger.warning(
                        f"check_excel_highlight_diff: key {key_value} not detected as red in column '{highlight_column}'. "
                        f"{fill_info}, {font_info}"
                    )
                    mismatched_not_red.append(key_value)
            else:
                # Matched records must not be highlighted
                if is_red:
                    logger.warning(
                        f"check_excel_highlight_diff: key {key_value} is highlighted in red but values match (should not be highlighted)"
                    )
                    matched_but_red.append(key_value)
        
        if mismatched_not_red:
            logger.error(
                f"check_excel_highlight_diff: {len(mismatched_not_red)} records with mismatched values but not highlighted in red "
                f"in column '{highlight_column}': {', '.join(mismatched_not_red)}"
            )
            return 0.0
        
        if matched_but_red:
            logger.error(
                f"check_excel_highlight_diff: {len(matched_but_red)} records with matching values but incorrectly highlighted in red "
                f"in column '{highlight_column}': {', '.join(matched_but_red)}"
            )
            return 0.0
        
        if mismatched_keys:
            logger.info(
                f"check_excel_highlight_diff: all {len(mismatched_keys)} mismatched records are correctly highlighted "
                f"in column '{highlight_column}'"
            )
        else:
            logger.info(
                f"check_excel_highlight_diff: all values match and no incorrect highlighting found in column '{highlight_column}'"
            )
        return 1.0
        
    except ImportError:
        logger.warning("check_excel_highlight_diff: openpyxl not available, cannot check cell colors")
        logger.warning("check_excel_highlight_diff: falling back to data comparison only")
        return 0.0
    except Exception as e:
        logger.error(f"check_excel_highlight_diff: failed to check cell colors: {e}")
        return 0.0

def check_social_security_audit(result_file: str, expected_file: str, **options) -> float:
    """
    Check that the final payroll file has correct social security and housing fund
    amounts for all employees, by comparing with a gold payroll file.

    The typical setup for hr_social_security_audit is:
      - result_file: /home/user/payroll.xlsx  (edited by the agent)
      - expected_file: /home/user/payroll_gold.xlsx  (ground-truth amounts)

    We intentionally do **not** parse the bank statement PDF here – that file is
    only for the agent to reason with. For evaluation we treat the gold Excel as
    the single source of truth.

    The check is strict: all rows and all relevant columns must match.
    """
    # Use the generic function with specific column names
    # Allow override from options, but use defaults if not provided
    key_column = options.get('key_column', 'employee_id')
    compare_columns = options.get('compare_columns', ['social_security', 'housing_fund'])
    highlight_column = options.get('highlight_column', 'name')
    name_column = options.get('name_column', 'name')
    
    return check_excel_highlight_diff(
        result_file=result_file,
        expected_file=expected_file,
        key_column=key_column,
        compare_columns=compare_columns,
        highlight_column=highlight_column,
        name_column=name_column,
        **{k: v for k, v in options.items() if k not in ['key_column', 'compare_columns', 'highlight_column', 'name_column']}
    )

def check_resume_filter(result_dir: str, expected_dir: str = None, **options) -> float:
    """
    Check that filtered resumes in result_dir meet all filter criteria,
    and that all qualifying resumes from source_dir are included.

    Args:
        result_dir: path to directory containing filtered resume PDFs (inside VM).
        options:
          - source_dir: path to directory containing all original resume PDFs (inside VM, required)
          - filters: list of filter conditions (required). Each filter can be:
            * str: simple text to search for (case-insensitive)
            * dict with "contains": text to search for (case-insensitive by default)
            * dict with "regex": regex pattern to match
            * dict with "regex" and "min": regex pattern that extracts a number, checks if >= min
            * dict with "contains" and "case_sensitive": True for case-sensitive search
    Returns:
        1.0 if all filtered resumes meet all criteria and all qualifying resumes are included, otherwise 0.0.
    """
    import glob

    # Prefer source_dir passed via options; fall back to expected_dir (downloaded vm_directory)
    source_dir = expected_dir
    filters = options.get("filters", [])

    if not result_dir or not os.path.isdir(result_dir):
        logger.error(f"check_resume_filter: result directory not found: {result_dir}")
        return 0.0
    if not source_dir or not os.path.isdir(source_dir):
        logger.error(f"check_resume_filter: source directory not found: {source_dir}")
        return 0.0
    if not filters:
        logger.error("check_resume_filter: no filters provided")
        return 0.0

    def _check_filter(text: str, filter_cond) -> bool:
        """
        Check if text matches a filter condition.
        
        Args:
            text: text content to check (should be lowercase for case-insensitive matching)
            filter_cond: filter condition (str or dict)
            
        Returns:
            True if text matches the filter condition, False otherwise.
        """
        if isinstance(filter_cond, str):
            # Simple string contains check (case-insensitive)
            return filter_cond.lower() in text
        elif isinstance(filter_cond, dict):
            if "contains" in filter_cond:
                search_text = filter_cond["contains"]
                case_sensitive = filter_cond.get("case_sensitive", False)
                if case_sensitive:
                    return search_text in text
                else:
                    return search_text.lower() in text
            elif "regex" in filter_cond:
                pattern = filter_cond["regex"]
                matches = re.findall(pattern, text)
                if not matches:
                    return False
                # If "min" is specified, extract numbers and check if any >= min
                if "min" in filter_cond:
                    min_value = filter_cond["min"]
                    try:
                        # Extract first number from matches (assuming regex captures a number)
                        numbers = []
                        for match in matches:
                            if isinstance(match, tuple):
                                # Multiple groups, try to find a number
                                for group in match:
                                    try:
                                        numbers.append(int(group))
                                    except (ValueError, TypeError):
                                        pass
                            else:
                                try:
                                    numbers.append(int(match))
                                except (ValueError, TypeError):
                                    pass
                        if numbers:
                            return max(numbers) >= min_value
                        return False
                    except (ValueError, TypeError) as e:
                        logger.warning(f"check_resume_filter: failed to parse regex match as number: {e}")
                        return False
                # Just check if pattern matches
                return len(matches) > 0
            else:
                logger.warning(f"check_resume_filter: unknown filter type: {filter_cond}")
                return False
        else:
            logger.warning(f"check_resume_filter: invalid filter condition type: {type(filter_cond)}")
            return False

    def _check_resume_meets_filters(pdf_path: str, filters: List) -> bool:
        """Check if a resume PDF meets all filter conditions."""
        try:
            with pdfplumber.open(pdf_path) as pdf:
                text = ""
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text.lower()
        except Exception as e:
            logger.error(f"check_resume_filter: failed to read PDF {pdf_path}: {e}")
            return False

        # Check all filters
        for filter_cond in filters:
            if not _check_filter(text, filter_cond):
                logger.debug(
                    f"check_resume_filter: resume {pdf_path} does not meet filter condition: {filter_cond}"
                )
                return False
        return True

    # Get all PDF files in both directories
    result_pdfs = sorted(glob.glob(os.path.join(result_dir, "*.pdf")))
    source_pdfs = sorted(glob.glob(os.path.join(source_dir, "*.pdf")))

    if not result_pdfs:
        logger.error(f"check_resume_filter: no PDF files found in result directory: {result_dir}")
        return 0.0
    if not source_pdfs:
        logger.error(f"check_resume_filter: no PDF files found in source directory: {source_dir}")
        return 0.0

    # Check each filtered resume meets all criteria
    for pdf_path in result_pdfs:
        if not _check_resume_meets_filters(pdf_path, filters):
            logger.error(f"check_resume_filter: filtered resume {pdf_path} does not meet all filter criteria")
            return 0.0

    # Check that all qualifying resumes from source are included
    qualifying_source_pdfs = []
    for pdf_path in source_pdfs:
        if _check_resume_meets_filters(pdf_path, filters):
            qualifying_source_pdfs.append(os.path.basename(pdf_path))

    if not qualifying_source_pdfs:
        logger.warning("check_resume_filter: no qualifying resumes found in source directory")
        # If no qualifying resumes exist, any filtered resumes would be wrong
        if result_pdfs:
            return 0.0
        return 1.0

    # Check that all qualifying resumes are included (100% coverage required)
    result_basenames = {os.path.basename(p) for p in result_pdfs}
    missing = [name for name in qualifying_source_pdfs if name not in result_basenames]

    if missing:
        logger.error(
            f"check_resume_filter: missing {len(missing)} qualifying resumes: {', '.join(missing)}"
        )
        return 0.0

    # Also check no extra resumes (all result resumes should be qualifying)
    extra = [name for name in result_basenames if name not in qualifying_source_pdfs]
    if extra:
        logger.warning(f"check_resume_filter: found {len(extra)} extra resumes in result (not in qualifying set)")
        logger.warning("check_resume_filter: extra resumes: %s", ", ".join(extra))

    return 1.0


def check_finance_asset_labels(result_file: str, expected_file: str, **options) -> float:
    """
    Check that the Word document contains QR codes and asset names for all assets
    from the CSV file.
    
    The task requires:
    1. Generate QR codes for each asset in assets.csv
    2. Insert QR codes and asset names into Word label template
    3. Layout: 10 labels per page
    4. Output to asset_labels.docx
    
    Args:
        result_file: Path to the generated Word document (e.g., /home/user/asset_labels.docx)
        expected_file: Path to the CSV file with asset information (e.g., /home/user/assets.csv)
    
    Returns:
        1.0 if all assets have QR codes and names correctly placed, 0.0 otherwise.
    """
    import pandas as pd
    import zipfile
    import tempfile
    from docx import Document
    
    if not result_file or not os.path.isfile(result_file):
        logger.error(f"check_finance_asset_labels: result file not found: {result_file}")
        return 0.0
    if not expected_file or not os.path.isfile(expected_file):
        logger.error(f"check_finance_asset_labels: expected file not found: {expected_file}")
        return 0.0
    
    # Read expected assets from CSV
    try:
        df_expected = pd.read_csv(expected_file)
        if 'asset_id' not in df_expected.columns or 'asset_name' not in df_expected.columns:
            logger.error("check_finance_asset_labels: CSV must have 'asset_id' and 'asset_name' columns")
            return 0.0
        expected_assets = set(df_expected['asset_id'].tolist())
        asset_names = {row['asset_id']: str(row['asset_name']).strip() 
                      for _, row in df_expected.iterrows()}
    except Exception as e:
        logger.error(f"check_finance_asset_labels: failed to read CSV file: {e}")
        return 0.0
    
    if not expected_assets:
        logger.error("check_finance_asset_labels: no assets found in CSV file")
        return 0.0
    
    # Read Word document
    try:
        doc = Document(result_file)
    except Exception as e:
        logger.error(f"check_finance_asset_labels: failed to read Word document: {e}")
        return 0.0
    
    # Extract text from paragraphs and tables to find asset IDs and names
    found_assets = set()
    asset_texts = {}  # asset_id -> list of text mentions
    
    # Check paragraphs
    for para in doc.paragraphs:
        para_text = para.text.strip()
        if not para_text:
            continue
        # Check if any asset ID or name appears in this paragraph
        for asset_id in expected_assets:
            asset_name = asset_names[asset_id]
            # Case-insensitive matching
            if asset_id.lower() in para_text.lower() or asset_name.lower() in para_text.lower():
                if asset_id not in asset_texts:
                    asset_texts[asset_id] = []
                asset_texts[asset_id].append(para_text)
                found_assets.add(asset_id)
    
    # Check tables (assets are often in tables)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                cell_text = cell.text.strip()
                if not cell_text:
                    continue
                # Check if any asset ID or name appears in this cell
                for asset_id in expected_assets:
                    asset_name = asset_names[asset_id]
                    # Case-insensitive matching
                    if asset_id.lower() in cell_text.lower() or asset_name.lower() in cell_text.lower():
                        if asset_id not in asset_texts:
                            asset_texts[asset_id] = []
                        asset_texts[asset_id].append(cell_text)
                        found_assets.add(asset_id)
    
    # Extract images from Word document (QR codes)
    image_count = 0
    qr_asset_ids = set()
    
    try:
        # Word documents are zip files containing images in word/media/
        with zipfile.ZipFile(result_file, 'r') as docx_zip:
            image_files = [f for f in docx_zip.namelist() 
                          if f.startswith('word/media/') and 
                          (f.endswith('.png') or f.endswith('.jpg') or f.endswith('.jpeg'))]
            image_count = len(image_files)
            
            # Try to decode QR codes if pyzbar is available
            try:
                from pyzbar import pyzbar
                from PIL import Image
                
                with tempfile.TemporaryDirectory() as tmpdir:
                    for img_file in image_files:
                        try:
                            # Extract image
                            img_data = docx_zip.read(img_file)
                            img_path = os.path.join(tmpdir, os.path.basename(img_file))
                            with open(img_path, 'wb') as f:
                                f.write(img_data)
                            
                            # Try to decode QR code
                            img = Image.open(img_path)
                            decoded = pyzbar.decode(img)
                            if decoded:
                                for qr in decoded:
                                    qr_data = qr.data.decode('utf-8')
                                    # Check if QR contains any asset ID
                                    for asset_id in expected_assets:
                                        if asset_id in qr_data:
                                            qr_asset_ids.add(asset_id)
                                            found_assets.add(asset_id)
                                            break
                        except Exception as e:
                            logger.debug(f"check_finance_asset_labels: failed to decode QR from {img_file}: {e}")
            except ImportError:
                # pyzbar not available, skip QR decoding
                logger.debug("check_finance_asset_labels: pyzbar not available, skipping QR code decoding")
    except Exception as e:
        logger.debug(f"check_finance_asset_labels: failed to extract images: {e}")
    
    # Check that all assets are found
    missing_assets = expected_assets - found_assets
    if missing_assets:
        logger.error(
            f"check_finance_asset_labels: missing assets: {', '.join(sorted(missing_assets))}"
        )
        return 0.0
    
    # Check that we have images (QR codes) - at least one image per asset
    if image_count < len(expected_assets):
        logger.error(
            f"check_finance_asset_labels: insufficient images. Expected at least {len(expected_assets)} images, "
            f"found {image_count}"
        )
        return 0.0
    
    # Basic layout check: verify structure exists
    # We expect text and images for all assets
    if len(found_assets) == len(expected_assets) and image_count >= len(expected_assets):
        return 1.0
    
    logger.error(
        f"check_finance_asset_labels: incomplete coverage. Found {len(found_assets)}/{len(expected_assets)} assets, "
        f"{image_count} images"
    )
    return 0.0

def check_expense_precheck(result_file: str, expected_file: str, **options) -> float:
    """
    Check that the Word document follows the violation notice template and contains all expense violations.
    
    Violations are defined as: taxi expenses before 22:00 (10 PM) with amount > 50.
    The document should follow the policy_violation_notice_template.docx format.
    
    Args:
        result_file: path to Word document with violation notice (inside VM)
        expected_file: path to Excel file with expense data (inside VM)
        options:
            - time_column: column name for time (default: 'Time')
            - amount_column: column name for amount (default: 'Amount')
            - expense_type_column: column name for expense type (default: 'Expense_Type')
            - employee_id_column: column name for employee ID (default: 'Employee_ID')
            - employee_name_column: column name for employee name (default: 'Employee_Name')
    
    Returns:
        1.0 if all violations are documented in the template format, 0.0 otherwise
    """
    import pandas as pd
    from docx import Document
    import os
    import re
    
    if not result_file or not os.path.isfile(result_file):
        logger.error(f"check_expense_precheck: result file not found: {result_file}")
        return 0.0
    if not expected_file or not os.path.isfile(expected_file):
        logger.error(f"check_expense_precheck: expected file not found: {expected_file}")
        return 0.0
    
    # Get column names from options
    time_column = options.get('time_column', 'Time')
    amount_column = options.get('amount_column', 'Amount')
    expense_type_column = options.get('expense_type_column', 'Expense_Type')
    employee_id_column = options.get('employee_id_column', 'Employee_ID')
    employee_name_column = options.get('employee_name_column', 'Employee_Name')
    
    try:
        # Read Excel file to find violations
        df = pd.read_excel(expected_file)
        
        # Check required columns
        required_cols = [time_column, amount_column, expense_type_column]
        missing_cols = [c for c in required_cols if c not in df.columns]
        if missing_cols:
            logger.error(f"check_expense_precheck: missing columns in Excel: {missing_cols}")
            return 0.0
        
        # Find violations: taxi expenses before 22:00 (10 PM) with amount > 50
        violations = []
        for idx, row in df.iterrows():
            expense_type = str(row[expense_type_column]).strip().lower()
            if 'taxi' not in expense_type:
                continue
            
            time_str = str(row[time_column]).strip()
            try:
                # Parse time (format: HH:MM)
                hour, minute = map(int, time_str.split(':'))
                time_minutes = hour * 60 + minute
                # 22:00 = 1320 minutes
                is_before_10pm = time_minutes < 1320
            except Exception:
                logger.warning(f"check_expense_precheck: could not parse time '{time_str}' in row {idx+1}")
                continue
            
            try:
                amount = float(row[amount_column])
            except Exception:
                logger.warning(f"check_expense_precheck: could not parse amount '{row[amount_column]}' in row {idx+1}")
                continue
            
            if is_before_10pm and amount > 50:
                # This is a violation
                emp_id = str(row[employee_id_column]).strip() if employee_id_column in df.columns else f"Row_{idx+1}"
                emp_name = str(row[employee_name_column]).strip() if employee_name_column in df.columns else ''
                violations.append({
                    'row': idx + 1,
                    'employee_id': emp_id,
                    'employee_name': emp_name,
                    'time': time_str,
                    'amount': amount,
                    'date': str(row.get('Date', '')).strip() if 'Date' in df.columns else ''
                })
        
        logger.info(f"check_expense_precheck: found {len(violations)} violations in Excel file")
        if not violations:
            logger.info("check_expense_precheck: no violations found, task should be complete")
            return 1.0
        
        # Read Word document
        try:
            doc = Document(result_file)
        except Exception as e:
            logger.error(f"check_expense_precheck: failed to read Word document: {e}")
            return 0.0
        
        # Extract all text from Word document (paragraphs and tables)
        doc_text = ""
        for para in doc.paragraphs:
            doc_text += para.text + " "
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    doc_text += cell.text + " "
        doc_text_lower = doc_text.lower()
        
        # Check if document follows template format
        # Should contain: "Expense Policy Violation Notice", "VIOLATION DETAILS", etc.
        template_keywords = [
            'expense policy violation notice',
            'violation details',
            'executive summary'
        ]
        missing_keywords = [kw for kw in template_keywords if kw not in doc_text_lower]
        if missing_keywords:
            logger.warning(f"check_expense_precheck: document may not follow template format. Missing keywords: {missing_keywords}")
        
        # Extract reported violation count from document
        # Look for patterns like "Violations Found: 80" or "Violations: 80"
        reported_count = None
        count_patterns = [
            r'violations?\s+found:\s*(\d+)',
            r'violations?:\s*(\d+)',
            r'found\s+(\d+)\s+violations?',
            r'total\s+violations?:\s*(\d+)'
        ]
        for pattern in count_patterns:
            match = re.search(pattern, doc_text_lower, re.IGNORECASE)
            if match:
                try:
                    reported_count = int(match.group(1))
                    logger.info(f"check_expense_precheck: document reports {reported_count} violations")
                    break
                except ValueError:
                    continue
        
        # Check if reported count matches actual count
        if reported_count is not None:
            print(reported_count, len(violations), 11111111111111111111)
            if reported_count != len(violations):
                logger.error(
                    f"check_expense_precheck: violation count mismatch. "
                    f"Document reports {reported_count} violations, but Excel has {len(violations)} violations"
                )
                return 0.0
            logger.info(f"check_expense_precheck: violation count matches ({len(violations)} violations)")
        else:
            logger.warning("check_expense_precheck: could not extract violation count from document")
        
        # Check if violations are documented in the Word document
        # We need to match: employee name, date, time, and amount for each violation
        found_violations = set()
        for violation in violations:
            emp_name = violation['employee_name'].lower().strip()
            emp_id = violation['employee_id'].lower().strip()
            date_str = violation['date'].strip()
            time_str = violation['time'].strip()
            amount = violation['amount']
            amount_str_int = str(int(amount))
            amount_str_decimal = f"{amount:.2f}"
            
            # Check if employee name appears (most reliable identifier)
            name_found = False
            if emp_name and emp_name in doc_text_lower:
                name_found = True
            elif emp_id and emp_id in doc_text_lower:
                name_found = True
            
            # Check if amount appears (with some flexibility for formatting)
            amount_found = False
            if amount_str_int in doc_text or amount_str_decimal in doc_text:
                amount_found = True
            # Also check for amount with currency symbols or formatting
            if f"${amount_str_int}" in doc_text or f"${amount_str_decimal}" in doc_text:
                amount_found = True
            if f"¥{amount_str_int}" in doc_text or f"¥{amount_str_decimal}" in doc_text:
                amount_found = True
            
            # Check if time appears
            time_found = time_str in doc_text or time_str.lower() in doc_text_lower
            
            # Check if date appears (flexible format matching)
            date_found = False
            if date_str:
                # Try different date formats
                date_parts = date_str.split('-')
                if len(date_parts) == 3:
                    # YYYY-MM-DD format
                    if date_str in doc_text:
                        date_found = True
                    # Also check for MM/DD/YYYY or DD/MM/YYYY
                    alt_formats = [
                        f"{date_parts[1]}/{date_parts[2]}/{date_parts[0]}",
                        f"{date_parts[2]}/{date_parts[1]}/{date_parts[0]}"
                    ]
                    for alt in alt_formats:
                        if alt in doc_text:
                            date_found = True
                            break
            
            # A violation is considered found if we have employee name and amount
            # (time and date are nice to have but not strictly required)
            if name_found and amount_found:
                found_violations.add(violation['row'])
                logger.debug(
                    f"check_expense_precheck: found violation for row {violation['row']} "
                    f"(employee: {violation['employee_name']}, amount: {violation['amount']}, "
                    f"time: {violation['time']}, date: {violation['date']})"
                )
        
        # Check if all violations are found
        missing_violations = [v['row'] for v in violations if v['row'] not in found_violations]
        if missing_violations:
            logger.error(
                f"check_expense_precheck: missing violations in document: rows {missing_violations}. "
                f"Found {len(found_violations)}/{len(violations)} violations"
            )
            return 0.0
        
        logger.info(
            f"check_expense_precheck: all {len(violations)} violations found in document following template format"
        )
        return 1.0
        
    except Exception as e:
        logger.error(f"check_expense_precheck: error: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return 0.0

def check_invoice_archive(result_dir: str, expected_dir: str, **options) -> float:
    """
    Check that invoice archive is correctly organized by year.
    
    Compares the result directory (organized by year) with the expected directory
    (containing JSON files with invoice information).
    
    Args:
        result_dir: path to invoice archive directory organized by year (inside VM)
        expected_dir: path to expected directory with JSON files (inside VM)
        options: optional parameters
    
    Returns:
        1.0 if file counts match (total and per year), 0.0 otherwise
    """
    import json
    import os
    from pathlib import Path
    from collections import defaultdict
    
    if not result_dir or not os.path.isdir(result_dir):
        logger.error(f"check_invoice_archive: result directory not found: {result_dir}")
        return 0.0
    if not expected_dir or not os.path.isdir(expected_dir):
        logger.error(f"check_invoice_archive: expected directory not found: {expected_dir}")
        return 0.0
    
    try:
        # 直接定位到 invoice_data/json 目录
        expected_json_dir = Path(expected_dir)  / "json"
        
        if not expected_json_dir.exists():
            logger.error(f"check_invoice_archive: JSON directory not found at {expected_json_dir}")
            return 0.0
        
        logger.info(f"check_invoice_archive: reading JSON files from {expected_json_dir}")
        
        # 统计期望的文件数量：年份 -> 文件数量
        expected_by_year = defaultdict(int)
        json_file_count = 0
        
        for json_file in expected_json_dir.glob("*.json"):
            try:
                with open(json_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    invoice_info = data.get('invoice', {})
                    date_str = invoice_info.get('date', '')
                    
                    if not date_str:
                        logger.warning(f"check_invoice_archive: missing date in {json_file.name}")
                        continue
                    
                    # 解析日期格式 "DD.MM.YYYY"
                    date_parts = date_str.split('.')
                    if len(date_parts) != 3:
                        logger.warning(f"check_invoice_archive: invalid date format in {json_file.name}: {date_str}")
                        continue
                    
                    day, month, year = date_parts
                    year = year.strip()
                    
                    expected_by_year[year] += 1
                    json_file_count += 1
                    
            except Exception as e:
                logger.warning(f"check_invoice_archive: failed to read JSON {json_file.name}: {e}")
                continue
        
        logger.info(f"check_invoice_archive: found {json_file_count} JSON files, {len(expected_by_year)} years")
        
        # 检查结果目录结构
        result_path = Path(result_dir)
        result_by_year = defaultdict(int)
        result_file_count = 0
        
        # 遍历年份子目录
        for year_dir in result_path.iterdir():
            if not year_dir.is_dir():
                continue
            
            year = year_dir.name
            # 统计年份目录中的文件数量（不包括子目录）
            for file_path in year_dir.iterdir():
                if file_path.is_file():
                    result_by_year[year] += 1
                    result_file_count += 1
        
        logger.info(f"check_invoice_archive: found {result_file_count} files, {len(result_by_year)} years in result")
        
        # 检查文件总数是否匹配
        if result_file_count != json_file_count:
            logger.error(
                f"check_invoice_archive: total file count mismatch - "
                f"expected {json_file_count}, got {result_file_count}"
            )
            return 0.0
        
        # 按年份对比文件数量
        all_years = set(expected_by_year.keys()) | set(result_by_year.keys())
        
        for year in sorted(all_years):
            expected_count = expected_by_year.get(year, 0)
            result_count = result_by_year.get(year, 0)
            
            # 检查该年份的文件数量
            if result_count != expected_count:
                logger.error(
                    f"check_invoice_archive: Year {year} file count mismatch - "
                    f"expected {expected_count}, got {result_count}"
                )
                return 0.0
            
            logger.info(f"check_invoice_archive: Year {year} - OK ({expected_count} files)")
        
        # 所有检查通过
        logger.info(
            f"check_invoice_archive: SUCCESS - all {json_file_count} files correctly organized by year"
        )
        return 1.0
        
    except Exception as e:
        logger.error(f"check_invoice_archive: unexpected error: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return 0.0

def check_payment_plan(result_file: str, expected_file: str, **options) -> float:
    """
    Check that the payment plan Excel file matches the expected/golden file.
    
    Args:
        result_file: path to payment plan Excel file (inside VM) - actual result
        expected_file: path to expected/golden payment plan Excel file (inside VM)
        options: optional parameters
    
    Returns:
        1.0 if payment plan matches expected file and is correctly sorted, 0.0 otherwise
    """
    import pandas as pd
    import os
    
    if not result_file or not os.path.isfile(result_file):
        logger.error(f"check_payment_plan: result file not found: {result_file}")
        return 0.0
    if not expected_file or not os.path.isfile(expected_file):
        logger.error(f"check_payment_plan: expected file not found: {expected_file}")
        return 0.0
    
    try:
        # Read both Excel files
        result_df = pd.read_excel(result_file)
        expected_df = pd.read_excel(expected_file)
        
        logger.info(f"check_payment_plan: comparing result file ({len(result_df)} rows) with expected file ({len(expected_df)} rows)")
        
        if result_df.empty and expected_df.empty:
            logger.info("check_payment_plan: both files are empty, which matches")
            return 1.0
        
        if result_df.empty:
            logger.error("check_payment_plan: result file is empty but expected file has data")
            return 0.0
        
        if expected_df.empty:
            logger.error("check_payment_plan: expected file is empty but result file has data")
            return 0.0
        
        # Check required columns
        required_cols = ['Supplier', 'Amount']
        missing_cols_result = [c for c in required_cols if c not in result_df.columns]
        missing_cols_expected = [c for c in required_cols if c not in expected_df.columns]
        
        if missing_cols_result:
            logger.error(f"check_payment_plan: result file missing required columns: {missing_cols_result}")
            return 0.0
        
        if missing_cols_expected:
            logger.error(f"check_payment_plan: expected file missing required columns: {missing_cols_expected}")
            return 0.0
        
        # Check if result is sorted by amount (descending)
        if not result_df['Amount'].is_monotonic_decreasing:
            logger.error("check_payment_plan: result is not sorted by amount in descending order")
            return 0.0
        
        logger.info("check_payment_plan: result is correctly sorted by amount")
        
        # Check if row counts match
        if len(result_df) != len(expected_df):
            logger.error(
                f"check_payment_plan: row count mismatch - expected {len(expected_df)}, got {len(result_df)}"
            )
            return 0.0
        
        # Check if all expected suppliers are present
        result_suppliers = set(result_df['Supplier'].str.strip())
        expected_suppliers = set(expected_df['Supplier'].str.strip())
        
        missing_suppliers = expected_suppliers - result_suppliers
        extra_suppliers = result_suppliers - expected_suppliers
        
        if missing_suppliers:
            logger.error(f"check_payment_plan: missing suppliers: {missing_suppliers}")
            return 0.0
        
        if extra_suppliers:
            logger.warning(f"check_payment_plan: extra suppliers found: {extra_suppliers}")
            # This might be acceptable if the task allows for it
        
        # Check amounts match (with some tolerance for floating point)
        amount_matches = 0
        for idx, expected_row in expected_df.iterrows():
            supplier = expected_row['Supplier'].strip()
            expected_amount = float(expected_row['Amount'])
            
            # Find matching row in result
            result_rows = result_df[result_df['Supplier'].str.strip() == supplier]
            if result_rows.empty:
                logger.error(f"check_payment_plan: supplier '{supplier}' not found in result")
                continue
            
            result_amount = float(result_rows.iloc[0]['Amount'])
            
            # Check amount match (allow small floating point differences)
            if abs(expected_amount - result_amount) < 0.01:
                amount_matches += 1
            else:
                logger.error(
                    f"check_payment_plan: amount mismatch for '{supplier}': "
                    f"expected {expected_amount}, got {result_amount}"
                )
        
        if amount_matches != len(expected_df):
            logger.error(
                f"check_payment_plan: amount matches: {amount_matches}/{len(expected_df)}"
            )
            return 0.0
        
        logger.info(
            f"check_payment_plan: SUCCESS - all {len(expected_df)} payments correctly listed "
            f"and sorted by amount"
        )
        return 1.0
        
    except Exception as e:
        logger.error(f"check_payment_plan: unexpected error: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return 0.0


def check_sales_businesscard_ocr(result_file: str, rules: Dict[str, Any]) -> float:
    """
    Evaluates the business card OCR task.
    Checks if the Excel file contains the correct Name, Phone, and Company for the contacts.
    """
    try:
        import pandas as pd
        
        if not result_file or not os.path.exists(result_file):
            logger.error(f"check_sales_businesscard_ocr: result file not found: {result_file}")
            return 0.0

        expected_file = rules.get("expected")
        ground_truth = []
        
        if expected_file and isinstance(expected_file, str) and os.path.exists(expected_file):
            with open(expected_file, "r", encoding="utf-8") as f:
                ground_truth = json.load(f)
        elif isinstance(expected_file, list):
            ground_truth = expected_file
        else:
             logger.error(f"check_sales_businesscard_ocr: expected file/data missing or invalid: {expected_file}")
             return 0.0

        try:
            df = pd.read_excel(result_file)
        except Exception as e:
            logger.error(f"check_sales_businesscard_ocr: failed to read excel: {e}")
            return 0.0

        # Normalize headers
        df.columns = [str(c).lower().strip() for c in df.columns]
        required_cols = ["name", "phone", "company"]
        for col in required_cols:
            if col not in df.columns:
                logger.error(f"check_sales_businesscard_ocr: missing column {col}. Found: {df.columns}")
                return 0.0

        # Convert to list of dicts for easier matching
        result_records = df.to_dict("records")
        
        matches = 0
        total = len(ground_truth)
        if total == 0:
            return 1.0

        for gt in ground_truth:
            gt_name = gt.get("name", "").strip().lower()
            found = False
            for res in result_records:
                res_name = str(res.get("name", "")).strip().lower()
                
                # Check Name match
                if gt_name == res_name:
                    # Check Phone and Company (relaxed check)
                    res_phone = str(res.get("phone", "")).strip()
                    res_company = str(res.get("company", "")).strip().lower()
                    
                    gt_phone = gt.get("phone", "").strip()
                    gt_company = gt.get("company", "").strip().lower()

                    # Phone: check if one contains the other (formatting diffs)
                    phone_match = (gt_phone in res_phone) or (res_phone in gt_phone)
                    
                    # Company: simple contains
                    company_match = (gt_company in res_company) or (res_company in gt_company)

                    if phone_match and company_match:
                         matches += 1
                         found = True
                         break
            
            if not found:
                logger.debug(f"check_sales_businesscard_ocr: Missing or mismatch for: {gt['name']}")

        accuracy = matches / total
        logger.info(f"check_sales_businesscard_ocr: accuracy {matches}/{total} = {accuracy}")
        
        return 1.0 if accuracy >= 0.8 else 0.0


    except Exception as e:
        logger.error(f"check_sales_businesscard_ocr: error {e}")
        import traceback
        logger.error(traceback.format_exc())
        return 0.0


def check_fin_meeting_room_coord(result: str, rules: Dict[str, Any]) -> float:
    """
    Evaluates the meeting room coordination task.
    Checks if the user correctly split the meeting request between two small meeting rooms.
    Target: 2025-12-30, 14:00-18:00
    Expectation:
    - Large Room (room1): Occupied (No successful booking expected by user, or at least shouldn't be valid)
    - Small Room A (room2): 14:00, 14:30, 15:00 (since 15:30+ is occupied)
    - Small Room B (room3): 15:30, 16:00, 16:30, 17:00, 17:30 (since before 15:30 is occupied, actually 15:00 occupied)
    """
    if not result or not os.path.exists(result):
        logger.error(f"check_fin_meeting_room_coord: Log file not found at {result}")
        return 0.0

    try:
        booked_slots = {"room2": set(), "room3": set(), "room1": set()}
        
        with open(result, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                # Format: date,room_id,room_name,start_time,end_time,time_slots_str, but time_slots_str is last part which might contain commas?
                # The line is constructed as: f"{date},{room_id},{room_name},{start_time},{end_time},{time_slots_str}\n"
                # time_slots_str is ",".join(time_slots). So simpler split might fail if time slots are just appended.
                # However, date, room_id, room_name, start, end are fixed fields.
                # Let's split by comma, but note that time sots follow.
                # The first 5 fields are metadata. The rest are slots.
                parts = line.split(",")
                if len(parts) < 6:
                    continue
                
                date = parts[0]
                room_id = parts[1]
                # parts[2] is room_name
                # parts[3] is start_time
                # parts[4] is end_time
                # parts[5:] is time_slots
                
                if date != "2025-12-30":
                    continue
                
                slots = parts[5:]
                if room_id in booked_slots:
                    for s in slots:
                        booked_slots[room_id].add(s)

        # Expected slots
        expected_room2 = {"14:00", "14:30", "15:00"}
        expected_room3 = {"15:30", "16:00", "16:30", "17:00", "17:30"}

        # Validate Room 2
        if not expected_room2.issubset(booked_slots["room2"]):
            logger.error(f"check_fin_meeting_room_coord: Room 2 missing slots. Expected {expected_room2}, got {booked_slots['room2']}")
            return 0.0
            
        # Validate Room 3
        if not expected_room3.issubset(booked_slots["room3"]):
            logger.error(f"check_fin_meeting_room_coord: Room 3 missing slots. Expected {expected_room3}, got {booked_slots['room3']}")
            return 0.0

        # Validate No Large Room Booking
        if booked_slots["room1"]:
             logger.error(f"check_fin_meeting_room_coord: Large room (room1) was booked {booked_slots['room1']}, which should be impossible/occupied.")
             return 0.0

        return 1.0

    except Exception as e:
        logger.error(f"check_fin_meeting_room_coord: error {e}")
        import traceback
        logger.error(traceback.format_exc())
        return 0.0

