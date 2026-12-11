"""Reproducible runner for experiment 01."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

from .extractor import extract_features
from .normalizer import normalized_ast
from .parser import parse_file
from .similarity import sequence_similarity, structural_similarity


ROOT = Path(__file__).resolve().parents[2]
DATASET = ROOT / "datasets" / "experiment_01"
RESULTS = ROOT / "results"


def _interpret(raw: float, normalized: float) -> str:
    if normalized >= 0.90:
        return "Çok yüksek yapısal benzerlik; yine de işlevsel eşdeğerlik kanıtı değildir."
    if normalized >= 0.70:
        return "Belirgin yapısal benzerlik var; semantik farklar ayrıca incelenmelidir."
    if raw >= 0.70:
        return "Node dizisi benzer, ancak normalize edilmiş ağaç yapısında önemli farklar var."
    return "Yapısal benzerlik düşük; farklı algoritmalar yine de aynı sonucu üretebilir."


def run_experiment() -> list[dict[str, object]]:
    parsed = parse_file(str(DATASET / "functions.py"))
    functions = {function.identifier: function for function in parsed.functions}
    pairs = json.loads((DATASET / "pairs.json").read_text(encoding="utf-8"))
    rows: list[dict[str, object]] = []
    for pair in pairs:
        left, right = functions[pair["a"]], functions[pair["b"]]
        raw_score = sequence_similarity(left.node_types, right.node_types)
        normalized_score = structural_similarity(
            normalized_ast(left, parsed.source), normalized_ast(right, parsed.source)
        )
        rows.append(
            {
                "function_a": left.identifier,
                "function_b": right.identifier,
                "expected": pair["expected"],
                "assumptions": pair["assumptions"],
                "raw_ast_similarity": round(raw_score, 4),
                "normalized_ast_similarity": round(normalized_score, 4),
                "features_a": json.dumps(extract_features(left), ensure_ascii=False, sort_keys=True),
                "features_b": json.dumps(extract_features(right), ensure_ascii=False, sort_keys=True),
                "interpretation": _interpret(raw_score, normalized_score),
            }
        )
    return rows


def _write_csv(rows: list[dict[str, object]]) -> None:
    RESULTS.mkdir(exist_ok=True)
    with (RESULTS / "experiment_01.csv").open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _mean(rows: list[dict[str, object]], field: str) -> float:
    return sum(float(row[field]) for row in rows) / len(rows)


def _write_report(rows: list[dict[str, object]]) -> None:
    by_relation = {
        relation: [row for row in rows if row["expected"] == relation]
        for relation in ("equivalent", "similar_but_not_equivalent", "different")
    }
    lines = [
        "# CodeMatch Deney 01 — AST Tabanlı Fonksiyon Benzerliği",
        "",
        "Bu rapor deney çalıştırıcısının gerçek çıktılarından otomatik üretilmiştir. Skorlar işlevsel eşdeğerlik olasılığı değildir.",
        "",
        "## Sonuçlar",
        "",
        "| Fonksiyon A | Fonksiyon B | Beklenen ilişki | Raw AST | Normalize AST |",
        "|---|---|---|---:|---:|",
    ]
    for row in rows:
        lines.append(
            f"| `{row['function_a']}` | `{row['function_b']}` | {row['expected']} | "
            f"{float(row['raw_ast_similarity']):.4f} | {float(row['normalized_ast_similarity']):.4f} |"
        )
    lines += ["", "## İlişki sınıfına göre ortalamalar", ""]
    for relation, group in by_relation.items():
        lines.append(
            f"- `{relation}` ({len(group)} çift): raw={_mean(group, 'raw_ast_similarity'):.4f}, "
            f"normalize={_mean(group, 'normalized_ast_similarity'):.4f}"
        )
    renamed = next(row for row in rows if row["function_a"] == "add" and row["function_b"] == "add_renamed")
    algorithm = next(row for row in rows if row["function_a"] == "sum_builtin" and row["function_b"] == "sum_loop")
    operator = next(row for row in rows if row["function_a"] == "add" and row["function_b"] == "subtract")
    lines += [
        "",
        "## Araştırma sorularının değerlendirmesi",
        "",
        f"- **İsim değişiklikleri:** `add`/`add_renamed` için raw skor {renamed['raw_ast_similarity']:.4f}, normalize skor {renamed['normalized_ast_similarity']:.4f}. Yöntem A yalnızca node türlerini kullandığı için isimlerden zaten etkilenmez; normalizasyon Yöntem B'de yerel ad farklarını giderir.",
        f"- **Normalizasyonun katkısı:** Adlandırma farkı olan aynı şekilli fonksiyonlarda normalize temsil tam eşleşmeye yaklaşır. Ancak operatör, literal ve dış çağrı adları korunur; dolayısıyla her fark silinmez.",
        f"- **Farklı algoritmalar:** `sum_builtin`/`sum_loop` raw={algorithm['raw_ast_similarity']:.4f}, normalize={algorithm['normalized_ast_similarity']:.4f}. Çağrı ile döngü farklı düğüm ve hiyerarşiler ürettiğinden aynı işlev düşük skor alabilir.",
        f"- **Yanlış pozitif riski:** `add`/`subtract` raw={operator['raw_ast_similarity']:.4f}, normalize={operator['normalized_ast_similarity']:.4f}. Yöntem A operatör metnini görmediği için özellikle yüksek skor verir. Yöntem B operatörü korusa da ortak iskelet nedeniyle skor hâlâ yüksek olabilir.",
        "- **AST yeterli mi?:** Hayır. AST yürütme anlamını, girdi alanını, hata davranışını, yan etkileri ve kütüphane sözleşmelerini tek başına kanıtlamaz. Bu skorlar yalnızca aday sıralama sinyalidir.",
        "- **Sonraki adım:** CFG eklemek kontrol akışındaki eşdeğer yolları; Data Flow Analysis eklemek tanım-kullanım ve değer bağımlılıklarını yakalamak için mantıklıdır. Sonraki deneyde ikisini ayrı ablation ölçümleriyle değerlendirmek uygundur.",
        "",
        "## Sınırlar",
        "",
        "Eşdeğerlik etiketleri `pairs.json` içindeki açık varsayımlara bağlıdır. Boş koleksiyonlar, kayan nokta toplama sırası, özel Python nesnelerinin operatör yan etkileri ve hata türleri sonucu değiştirebilir. Ağaç eşleştirme sıralı ve sözdizimseldir; değişmeli işlemleri veya cebirsel eşdeğerliği tanımaz.",
        "",
        "## Ayrıntılı özellikler ve yorumlar",
        "",
    ]
    for row in rows:
        lines += [
            f"### `{row['function_a']}` ↔ `{row['function_b']}`",
            "",
            f"- Beklenen: `{row['expected']}`",
            f"- Varsayımlar: {row['assumptions']}",
            f"- A özellikleri: `{row['features_a']}`",
            f"- B özellikleri: `{row['features_b']}`",
            f"- Yorum: {row['interpretation']}",
            "",
        ]
    (RESULTS / "experiment_01_report.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    # Windows may inherit a legacy console encoding that cannot represent the
    # Turkish report summaries printed below.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    rows = run_experiment()
    _write_csv(rows)
    _write_report(rows)
    for row in rows:
        print(
            f"{row['function_a']} <-> {row['function_b']} | {row['expected']} | "
            f"raw={row['raw_ast_similarity']:.4f} normalized={row['normalized_ast_similarity']:.4f}"
        )
        print(f"  A: {row['features_a']}")
        print(f"  B: {row['features_b']}")
        print(f"  {row['interpretation']}")
    print(f"\nCSV: {RESULTS / 'experiment_01.csv'}")
    print(f"Rapor: {RESULTS / 'experiment_01_report.md'}")


if __name__ == "__main__":
    main()
