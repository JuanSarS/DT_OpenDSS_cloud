"""Local DOCX structural audit. Never uploads manuscript contents."""

import argparse
import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("manuscript", type=Path)
    parser.add_argument(
        "--output", type=Path, default=Path("docs/research/source_parameters.json")
    )
    args = parser.parse_args()
    with ZipFile(args.manuscript) as z:
        root = ET.fromstring(z.read("word/document.xml"))
        ns = {
            "m": "http://schemas.openxmlformats.org/officeDocument/2006/math",
            "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
        }

        def ast(n):
            tag = n.tag.split("}")[-1]
            if tag.endswith("Pr") or tag in {"rPr", "ctrlPr"}:
                return None
            return {
                "type": tag,
                "text": n.text if tag == "t" else None,
                "children": [v for c in n if (v := ast(c)) is not None],
            }

        tables = []
        for table in root.findall(".//w:tbl", ns):
            tables.append(
                [
                    ["".join(c.itertext()) for c in row.findall("w:tc", ns)]
                    for row in table.findall("w:tr", ns)
                ]
            )
        equations = [ast(e) for e in root.findall(".//m:oMath", ns)]
    data = {
        "manuscript_sha256": hashlib.sha256(args.manuscript.read_bytes()).hexdigest(),
        "title": "Integrating DERMS Operational Data into Distribution System Reliability Assessment",
        "publication_status": "USER_PROVIDED_PUBLICATION_NOT_CONFIRMED",
        "pages_verified_by_word_pdf": 5,
        "tables": tables,
        "equations_omml": equations,
        "locators": {
            "table_I": 2,
            "equation_1": 2,
            "equation_2": 2,
            "equation_3": 3,
            "equation_4": 3,
            "figure_1": 2,
            "figure_2": 3,
            "figure_3": 3,
            "figure_4": 3,
            "figure_5": 3,
            "figure_6": 4,
            "table_II": 4,
            "references": 5,
        },
        "parameters": [
            {"name": name, "value": value, "unit": unit, "page": page, "source": source}
            for name, value, unit, page, source in [
                ("customers", 1396, "customers", 3, "III Analysis application"),
                ("peak", 9.9, "MW", 3, "III and Fig.3"),
                ("fuses", 60, "devices", 3, "III"),
                ("reclosers", 1, "devices", 3, "III"),
                ("overloaded_lines", 24, "assets", 3, "III Fig.4"),
                ("max_loading", 158.98, "% rating", 3, "III"),
                ("overhead_rate", 0.1, "failures/mile/year", 3, "III"),
                ("underground_rate", 0.1 / 3, "failures/mile/year", 3, "III"),
                ("transformer_rate", 0.001, "failures/equipment/year", 3, "III"),
                ("residential_count", 608, "devices", 4, "III.A"),
                ("residential_capacity", 13, "kWh/device", 4, "III.A"),
                ("reserve", 20, "%", 4, "III.A"),
                ("discharge_threshold", 6.6, "MW", 4, "III.A"),
                ("charge_threshold", 6.2, "MW", 4, "III.A"),
                ("central_power", 6, "MW", 4, "III.A"),
                ("central_energy", 18, "MWh", 4, "III.A"),
                ("central_distance", 1.56, "km", 4, "III.A"),
            ]
        ],
        "dimensional_status": "TABLE_I_PER_HOUR_VS_EQ4_H_OVER_8760_REQUIRES_AUTHOR_CLARIFICATION",
        "interpretation": "Code preserves eq4 under explicit annual-rate sensitivity assumption; not calibrated",
        "missing_originals": [
            "TYN_201 exact revision and license",
            "8760 raw profiles",
            "per-asset repair and ratings",
            "608 BESS bus/inverter mapping",
            "central BESS bus",
            "thermal parameters and temperatures",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(data, indent=2), encoding="utf8")
    print(args.output)


if __name__ == "__main__":
    main()
