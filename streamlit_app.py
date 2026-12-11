"""Local Streamlit interface for visually testing CodeMatch recommendations."""

from __future__ import annotations

import os
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

# Set writable project-local Hugging Face caches before importing CodeMatch/Transformers.
RUNTIME_HF_CACHE = ROOT / ".runtime_cache" / "huggingface"
RUNTIME_HF_CACHE.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("HF_HOME", str(RUNTIME_HF_CACHE))
os.environ.setdefault("HF_MODULES_CACHE", str(RUNTIME_HF_CACHE / "modules"))

import streamlit as st

from codematch.behavioral_verification import (
    BehavioralVerificationError,
    RegisteredBehavioralVerifier,
)
from codematch.dataset import load_validated_dataset
from codematch.dataset_v2_builder import DEFAULT_V2_OUTPUT
from codematch.recommendation import (
    DEFAULT_DATASET_DIR,
    RecommendationEngine,
    RecommendationError,
)
from codematch.recommendation_v2 import (
    RegisteredBehavioralVerifierV2,
    load_v2_recommendation_engine,
)


EXAMPLE_SOURCE = """def my_sum(values):
    total = 0
    for value in values:
        total += value
    return total
"""


st.set_page_config(page_title="CodeMatch Demo", page_icon="🔎", layout="wide")


@st.cache_resource(show_spinner=False)
def load_engine(dataset_version: str) -> RecommendationEngine:
    if dataset_version == "expanded_v2":
        return load_v2_recommendation_engine()
    return RecommendationEngine.from_project_artifacts()


@st.cache_resource(show_spinner=False)
def load_behavioral_verifier(
    dataset_version: str,
) -> RegisteredBehavioralVerifier | RegisteredBehavioralVerifierV2:
    if dataset_version == "expanded_v2":
        return RegisteredBehavioralVerifierV2()
    return RegisteredBehavioralVerifier()


@st.cache_data(show_spinner=False)
def load_registered_functions(dataset_version: str) -> tuple[dict[str, str], ...]:
    dataset_dir = DEFAULT_V2_OUTPUT if dataset_version == "expanded_v2" else DEFAULT_DATASET_DIR
    functions, _, _ = load_validated_dataset(dataset_dir)
    return tuple(
        {
            "function_id": item.function_id,
            "name": item.name,
            "family_id": item.family_id,
            "domain": str(item.metadata.get("domain") or item.metadata.get("category") or "unknown"),
            "semantic_task": str(item.metadata.get("semantic_task") or item.family_id),
            "algorithm_strategy": str(item.metadata.get("algorithm_strategy") or ""),
            "split": item.split,
            "review_status": str(item.metadata.get("review_status") or "unreviewed"),
            "source_code": item.source_code,
        }
        for item in functions
    )


st.title("CodeMatch — Fonksiyon Öneri Laboratuvarı")

with st.sidebar:
    st.header("Ayarlar")
    dataset_choice = st.radio(
        "Veri kümesi",
        (
            "expanded_v2 (600 fonksiyon · 117 aile · 20 alan)",
            "expanded_v1 (120 fonksiyon · 24 aile)",
        ),
        help=(
            "expanded_v2 yeni 600 fonksiyonluk Experiment 06B kütüphanesini ve "
            "Behavioral Engine v1.5 worker'ını kullanır; expanded_v1 eski dondurulmuş seti korur."
        ),
    )
    dataset_version = "expanded_v2" if dataset_choice.startswith("expanded_v2") else "expanded_v1"

    input_mode = st.radio(
        "Test modu",
        ("Kayıtlı fonksiyon + behavioral", "Serbest fonksiyon (retrieval)"),
        help=(
            "Behavioral motor yalnız SHA-pinned registry içindeki değişmemiş "
            "fonksiyonları güvenli worker'da çalıştırır."
        ),
    )
    method_label = st.radio(
        "Sıralama yöntemi",
        ("Yalnız embedding (CodeT5+ 110M)", "Hibrit (Experiment 04, deneysel)"),
        help=(
            "Hibrit yöntem, embedding Top-20 adayını AST ve statik sinyallerle yeniden sıralar. "
            "Behavioral doğrulama ise bundan ayrı bir çalışma zamanı kanıt aşamasıdır."
        ),
    )
    top_k = st.slider("Gösterilecek öneri", min_value=1, max_value=10, value=5)
    registered_mode = input_mode.startswith("Kayıtlı")
    run_behavioral = st.checkbox(
        "Top-K adayları behavioral motorla doğrula",
        value=registered_mode,
        disabled=not registered_mode,
    )
    st.info(
        "Serbest girdi kodu çalıştırılmaz. Behavioral modda kullanıcı metni yerine yalnız "
        "hash-pinned registry fonksiyonu kısa ömürlü worker'da çalıştırılır."
    )
    st.warning(
        "Yüksek skor işlevsel eşdeğerlik kanıtı değildir. Bu ekran bir araştırma ve gözlem aracıdır."
    )

st.caption(
    f"Aktif havuz: **{dataset_choice}** · Sabitlenmiş gerçek CodeT5+ 110M modeli adayları getirir; "
    f"kayıtlı modda Behavioral Engine {'v1.5' if dataset_version == 'expanded_v2' else 'v1'} "
    "adayları gerçek test vakalarıyla karşılaştırır."
)

registered_all = load_registered_functions(dataset_version)
registered_by_id = {item["function_id"]: item for item in registered_all}

selected_record = None
if registered_mode:
    filtered_registered = registered_all
    if dataset_version == "expanded_v2":
        domains = sorted({item["domain"] for item in registered_all})
        selected_domain = st.selectbox(
            "Alan (Domain) filtresi",
            ["Tümü (600 fonksiyon)"] + domains,
            index=0,
        )
        if not selected_domain.startswith("Tümü"):
            filtered_registered = tuple(
                item for item in registered_all if item["domain"] == selected_domain
            )
    labels = [
        f"{item['name']}  ·  {item['family_id']}  [{item['domain']} · {item['split']}]"
        + ("  (KARANTİNA)" if item["review_status"] == "quarantined" else "")
        for item in filtered_registered
    ]
    default_index = next(
        (
            index
            for index, item in enumerate(filtered_registered)
            if item["name"] in {"tree_count_rec", "sum_values_builtin"}
        ),
        0,
    )
    selected_label = st.selectbox(
        f"Kayıtlı benchmark fonksiyonu ({len(filtered_registered)} adet)",
        labels,
        index=default_index,
    )
    selected_record = filtered_registered[labels.index(selected_label)]
    if selected_record["algorithm_strategy"]:
        st.caption(
            f"Alan: `{selected_record['domain']}` · Gerçek görev: `{selected_record['semantic_task']}` · "
            f"Strateji: `{selected_record['algorithm_strategy']}` · Split: `{selected_record['split']}`"
        )
    source_code = st.text_area(
        "Kayıtlı fonksiyon kaynak kodu",
        value=selected_record["source_code"],
        height=260,
        key=f"registered_source_{dataset_version}_{selected_record['function_id']}",
        help=(
            "Behavioral test için bu kod değişmemelidir. Dıştaki boş satırlar hariç bir "
            "değişiklik yapılırsa registry çalıştırmayı reddeder."
        ),
    )
else:
    source_code = st.text_area(
        "Bir adet üst-seviye Python fonksiyonu yaz",
        value=EXAMPLE_SOURCE,
        height=260,
        key=f"free_source_{dataset_version}",
        help="Tam olarak bir üst-seviye def/async def olmalıdır; bu kod çalıştırılmaz.",
    )

if st.button("CodeMatch önerilerini getir", type="primary", use_container_width=True):
    try:
        verifier = None
        matched_query = None
        if run_behavioral:
            verifier = load_behavioral_verifier(dataset_version)
            matched_query = verifier.match_registered_source(source_code)
        with st.spinner(
            f"Gerçek CodeT5+ modeli ve {dataset_version} corpus cache'i hazırlanıyor..."
        ):
            engine = load_engine(dataset_version)
        method = "embedding" if method_label.startswith("Yalnız") else "hybrid"
        with st.spinner("Fonksiyon embedding'i ve aday sıralaması hesaplanıyor..."):
            result = engine.recommend(
                source_code,
                top_k=top_k,
                method=method,
                exclude_function_ids=(matched_query.function_id,) if matched_query else (),
            )
        behavioral_result = None
        if run_behavioral and verifier is not None:
            with st.spinner(
                "Behavioral worker süreçleri kontrollü test vakalarını çalıştırıyor..."
            ):
                behavioral_result = verifier.verify_candidates(
                    source_code,
                    [item.function_id for item in result.items],
                )
    except (RecommendationError, BehavioralVerificationError) as exc:
        st.error(str(exc))
    except Exception as exc:  # Keep the local demo readable while preserving the real error.
        st.exception(exc)
    else:
        st.success(
            f"{result.query_name!r} için {result.corpus_size} aday tarandı ({dataset_version}); "
            f"Top-{len(result.items)} sonuç {result.duration_seconds:.3f} saniyede üretildi."
        )
        behavioral_by_id = (
            {
                item.candidate_id: item
                for item in behavioral_result.candidate_results
            }
            if behavioral_result
            else {}
        )
        if behavioral_result:
            status_counts: dict[str, int] = {}
            for item in behavioral_result.candidate_results:
                status_counts[item.classification] = status_counts.get(item.classification, 0) + 1
            engine_ver = "v1.5" if dataset_version == "expanded_v2" else "v1"
            st.write(
                f"**Behavioral Engine {engine_ver} sonucu:** "
                + " · ".join(f"{name}: {count}" for name, count in sorted(status_counts.items()))
            )
            compatible_names = [
                item.candidate_name
                for item in behavioral_result.candidate_results
                if item.classification == "compatible_on_tested_inputs"
            ]
            if compatible_names:
                st.success(
                    "Behavioral doğrulanmış öneri(ler): "
                    + ", ".join(compatible_names)
                    + ". Yalnız test edilen girdiler kapsamındadır."
                )
            else:
                st.warning(
                    "Top-K içinde test edilen girdilerde uyumlu olduğu doğrulanan bir aday yok."
                )
        if result.query_truncated:
            st.warning("Girdi 360 token sınırını aştığı için model girdisi kırpıldı.")

        status = engine.runtime_status
        cols = st.columns(4)
        cols[0].metric("Model", "CodeT5+ 110M")
        cols[1].metric("Vektör", f"{status.get('dimension', '?')} boyut")
        cols[2].metric("Corpus", f"{result.corpus_size} ({dataset_version})")
        cols[3].metric("Smoke test", "Geçti" if status.get("smoke_test_passed") else "Bilinmiyor")

        st.subheader("Retrieval adayları ve behavioral kararları")
        for item in result.items:
            primary_score = item.hybrid_score if result.method == "hybrid" else item.embedding_cosine
            score_name = "hibrit" if result.method == "hybrid" else "cosine"
            behavioral_item = behavioral_by_id.get(item.function_id)
            behavioral_suffix = (
                f"  ·  behavioral: {behavioral_item.classification}"
                if behavioral_item
                else ""
            )
            meta_row = registered_by_id.get(item.function_id, {})
            with st.expander(
                f"#{item.rank}  {item.name}  —  {score_name}: {primary_score:.4f}"
                + behavioral_suffix,
                expanded=item.rank == 1,
            ):
                if behavioral_item:
                    if behavioral_item.classification == "compatible_on_tested_inputs":
                        st.success(
                            "Test edilen girdilerde uyumlu. Bu sonuç yalnız çalıştırılan "
                            "vakaların kapsamı içinde geçerlidir."
                        )
                    elif behavioral_item.classification == "incompatible":
                        st.error("Behavioral motor en az bir karşı örnek buldu: uyumsuz.")
                    elif behavioral_item.classification == "insufficient_evidence":
                        st.warning(
                            "Yetersiz kanıt: " + behavioral_item.eligibility_reason
                        )
                    elif behavioral_item.classification == "execution_blocked":
                        st.warning(
                            "Default-deny engeli: " + behavioral_item.eligibility_reason
                        )
                    else:
                        st.warning("Behavioral durum: " + behavioral_item.classification)
                    behavior_metrics = st.columns(3)
                    behavior_metrics[0].metric(
                        "Test edilen vaka", str(behavioral_item.tested_case_count)
                    )
                    behavior_metrics[1].metric(
                        "Uyumlu vaka", str(behavioral_item.compatible_case_count)
                    )
                    behavior_metrics[2].metric(
                        "Başarısız vaka", str(behavioral_item.failed_case_count)
                    )
                    if behavioral_item.case_differences:
                        st.write("**Bulunan farklar:**")
                        st.json(list(behavioral_item.case_differences))
                    if behavioral_item.counterexamples:
                        st.write("**Karşı örnekler:**")
                        st.json(list(behavioral_item.counterexamples))
                metrics = st.columns(4)
                metrics[0].metric("Embedding cosine", f"{item.embedding_cosine:.4f}")
                metrics[1].metric("Raw AST", f"{item.raw_ast_score:.4f}")
                metrics[2].metric("Normalized AST", f"{item.normalized_ast_score:.4f}")
                metrics[3].metric("Hibrit", f"{item.hybrid_score:.4f}")
                st.code(item.source_code, language="python")
                caption_parts = [f"Function ID: {item.function_id}", f"Aile: {item.family_id}"]
                if meta_row.get("domain"):
                    caption_parts.append(f"Alan: {meta_row['domain']}")
                if meta_row.get("algorithm_strategy"):
                    caption_parts.append(f"Strateji: {meta_row['algorithm_strategy']}")
                if meta_row.get("split"):
                    caption_parts.append(f"Split: {meta_row['split']}")
                st.caption(" · ".join(caption_parts))
                if item.input_contract:
                    st.write(f"**Girdi sözleşmesi:** {item.input_contract}")
                if item.output_contract:
                    st.write(f"**Çıktı sözleşmesi:** {item.output_contract}")
                if item.assumptions:
                    st.write(f"**Dataset varsayımları:** {item.assumptions}")
                if item.unknown_static_components:
                    st.caption(
                        "Statik analizde bilinmeyen kalan alanlar: "
                        + ", ".join(item.unknown_static_components)
                    )

        with st.expander("Çalışma zamanı doğrulaması"):
            st.json(status)
            if behavioral_result:
                st.json(behavioral_result.security_policy)
