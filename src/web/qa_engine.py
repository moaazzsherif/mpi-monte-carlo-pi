"""Bilingual (EN/AR) intent router & grounded Q&A engine for the 6-node cluster."""
import re
from typing import Any

import job_runner as jr


def _extract_scaled_number(text: str, keywords: list[str], default: int | None = None) -> int | None:
    """Parse integers like '50M', '50 مليون', '100k', '20,000,000' near optional keywords."""
    lower = text.lower()
    if keywords:
        kw_pat = "|".join(rf"(?<!\w){re.escape(k)}(?!\w)" for k in keywords)
        m = re.search(
            rf"(?:{kw_pat})\s*[:=]?\s*(\d[\d,]*(?:\.\d+)?)\s*(m|million|مليون|k|ألف|الف)?",
            lower,
        )
        if not m:
            m = re.search(
                rf"(\d[\d,]*(?:\.\d+)?)\s*(m|million|مليون|k|ألف|الف)?\s*(?:{kw_pat})",
                lower,
            )
        if m:
            return _scale_unit(m.group(1), m.group(2))

    m_any = re.search(r"(\d+(?:\.\d+)?)\s*(m|million|مليون)(?!\w)", lower)
    if m_any:
        return _scale_unit(m_any.group(1), m_any.group(2))
    return default


def _scale_unit(num_str: str, unit: str | None) -> int:
    val = float(num_str.replace(",", ""))
    if unit in {"m", "million", "مليون"}:
        return int(val * 1_000_000)
    if unit in {"k", "ألف", "الف"}:
        return int(val * 1_000)
    return int(val)


def _extract_float_param(text: str, names: list[str], default: float) -> float:
    lower = text.lower()
    pat = "|".join(rf"(?<!\w){re.escape(n.lower())}(?!\w)" for n in names)
    m = re.search(rf"(?:{pat})\s*[:=]?\s*(\d+(?:\.\d+)?)\s*(%)?", lower)
    if not m:
        m = re.search(rf"(\d+(?:\.\d+)?)\s*(%)?\s*(?:{pat})", lower)
    if not m:
        return default
    val = float(m.group(1))
    if m.group(2) == "%":
        val /= 100.0
    return val


def _extract_workers(text: str, default: int = 6) -> int:
    lower = text.lower()
    patterns = [
        r"(?:-n|--workers|ranks?|workers?|procs?|processes?|nodes?|رانك|رانكات|نود|نودز|عقد)\s*[:=]?\s*(\d+)",
        r"(\d+)\s*(?:ranks?|workers?|procs?|processes?|nodes?|رانك|رانكات|نود|نودز)",
    ]
    for pat in patterns:
        m = re.search(pat, lower)
        if m:
            return max(1, min(12, int(m.group(1))))
    return default


def _has_any(text: str, terms: list[str]) -> bool:
    lower = text.lower()
    return any(t in lower for t in terms)


def _knowledge_answer(question: str, lang: str) -> dict[str, Any] | None:
    """Answer architecture/defense questions grounded strictly in observed project facts."""
    lower = question.lower()
    is_ar = lang == "ar" or bool(re.search(r"[\u0600-\u06FF]", question))

    # Avoid intercepting explicit run commands
    run_verbs = [
        "run", "execute", "calculate", "compute", "price ", "estimate", "compare", "test", "show me",
        "شغل", "شغّل", "نفذ", "نفّذ", "احسب", "سعر", "سعّر", "قارن", "وريني", "اختبر", "اعمل",
    ]
    wants_exec = _has_any(lower, run_verbs)

    if _has_any(lower, ["seedsequence", "seed=42", "duplicate", "bug", "باج", "مكرر", "سيد", "42"]) and not wants_exec:
        return {
            "kind": "knowledge",
            "topic": "failure_seed",
            "title": "Why seed=42 Broke & How SeedSequence Fixed It" if not is_ar else "ليه seed=42 باظ وإزاي SeedSequence حلّه",
            "answer": (
                "In the initial naive implementation (`pi_mpi_buggy.py`), every rank initialized `np.random.default_rng(42)`—so all 6 ranks generated the exact same random stream (`13,089,958` hits each, `6 × 13,089,958 = 78,539,748`), wasting 5/6 of the compute with zero variance reduction, while `points // size` dropped 4 remainder points (`99,999,996` vs `100,000,000`).\n\n"
                "**Fix:** Split work into fixed deterministic blocks (`mc_common.build_blocks`) seeded by `np.random.SeedSequence([seed, block_id])` and assigned round-robin (`blocks[rank::size]`). That guarantees bit-identical results across Serial, MPI, and Ray (`inside=78,540,442`, `diff=0`)."
                if not is_ar else
                "في الكود المبدئي (`pi_mpi_buggy.py`)، كل rank كان بيعمل `np.random.default_rng(42)`، فـ الـ 6 ranks ولدوا نفس الأرقام العشوائية بالظبط (`13,089,958` نقطة لكل rank) يعني ضيّعنا شغل 5 ranks من غير تقليل الخطأ، وكمان القسمة `points // size` وقّعت 4 نقط (`99,999,996` بدل `100,000,000`).\n\n"
                "**الحل:** قسّمنا الشغل لـ blocks ثابتة وكل block اتولد بـ `SeedSequence([seed, block_id])` واتوزع `blocks[rank::size]`، فـ النتيجة بقت متطابقة bit-for-bit بين Serial و MPI و Ray (`78,540,442`، `diff=0`)."
            ),
            "suggested_action": {"label": "Run Bug Lab Proof" if not is_ar else "شغّل إثبات الباج حيّ", "action": "bug_lab"},
        }

    if _has_any(lower, ["12 rank", "plateau", "bottleneck", "contention", "slow", "اختناق", "أبطأ", "قل", "12 رانك", "8 rank"]):
        return {
            "kind": "knowledge",
            "topic": "scaling_bottleneck",
            "title": "Why Speedup Peaks at 8 Ranks & Drops at 12" if not is_ar else "ليه الأداء بيوصل قمته عند 8 Ranks وبيقل عند 12",
            "answer": (
                "Measured on our 6-node cluster (`100M` Pi points, median of 3 trials): MPI reaches **`3.69x`** (`0.4804s`) at 6 ranks (1/node), peaks at **`3.96x`** (`0.4472s`) at 8 ranks, and dips slightly to **`3.88x`** (`0.4564s`) at 12 ranks. On Option Pricing (`50 options × 1M paths`), throughput rises from **`34.86 opts/s`** (1 rank) to **`97.70 opts/s`** (8 ranks), then drops to **`72.98 opts/s`** at 12 ranks.\n\n"
                "**Root Cause:** All 6 Docker containers share the same physical host CPU cores. Once active CPU-bound processes exceed physical cores, OS context-switching & CPU contention dominate—amplified in Option Pricing by 50 consecutive `MPI.Reduce` barriers."
                if not is_ar else
                "حسب قياسات الكلاستر (6 نودز، 100 مليون نقطة): MPI وصل لـ **`3.69x`** (`0.4804s`) عند 6 ranks، وأعلى سرعة كانت **`3.96x`** (`0.4472s`) عند 8 ranks، وبعدين قل شوية لـ **`3.88x`** (`0.4564s`) عند 12 rank. وفي تسعير الـ Options وصل لـ **`97.70 option/s`** عند 8 ranks ونزل لـ **`72.98 option/s`** عند 12.\n\n"
                "**السبب:** الـ 6 كونتينرز كلهم شغالين على نفس البروسيسور الفيزيائي في الجهاز، فلما عدد الـ processes يزيد عن الأنوية الحقيقية بيحصل تنافس (CPU contention) و context switching—وده بيبان أكتر في الـ Options عشان فيه 50 `MPI.Reduce` barrier ورا بعض."
            ),
            "suggested_action": {"label": "View Benchmark Table" if not is_ar else "اعرض جدول الأداء", "action": "status"},
        }

    if _has_any(lower, ["ray", "difference", "vs", "أسرع", "الفرق بين"]):
        if not wants_exec:
            return {
                "kind": "knowledge",
                "topic": "mpi_vs_ray",
                "title": "MPI vs. Ray in Our Cluster" if not is_ar else "الفرق بين MPI و Ray في مشروعنا",
                "answer": (
                    "At `100M` points across 6–8 workers, **MPI** (`0.4804s` / `3.69x` at 6, `0.4472s` / `3.96x` at 8) outperforms **Ray** (`0.5669s` / `3.12x` at 6, `0.5553s` / `3.19x` at 8). MPI uses pre-spawned processes communicating via direct C-level `MPI.Reduce`, whereas Ray pays Python `@ray.remote` task scheduling and Plasma object-store overhead. Both produce bit-identical `78,540,442` inside counts."
                    if not is_ar else
                    "على 100 مليون نقطة، **MPI** (`0.4804s` عند 6 و `0.4472s` عند 8) أسرع من **Ray** (`0.5669s` عند 6 و `0.5553s` عند 8) لأن MPI بيشتغل بـ processes جاهزة وتجميع C-level مباشر (`MPI.Reduce`)، بينما Ray فيه overhead في جدولة المهام (`@ray.remote`) والـ object store. والاتنين بيطلعوا نفس الرقم بالظبط `78,540,442`."
                ),
                "suggested_action": {"label": "Run Live MPI vs Ray" if not is_ar else "شغّل مقارنة حية", "action": "compare_pi"},
            }

    if _has_any(lower, ["team", "member", "contribution", "role", "تيم", "أعضاء", "فريق", "مين عمل"]):
        return {
            "kind": "knowledge",
            "topic": "team",
            "title": "Team Contributions (20% Equal Split)" if not is_ar else "توزيع أدوار الفريق (20% لكل عضو)",
            "answer": (
                "- **Moaaz Sherif** (`@moaazzsherif`): Architecture, Failure Analysis (`FAILURE_LOG.md`), Cloud Deployment & Web Console\n"
                "- **Abdelrahman Mahmoud** (`@Abdelrahman31-dot`): Monte Carlo Math, `SeedSequence` RNG, Serial Oracle & Option Model\n"
                "- **Moaaz Mohamed** (`@Moaazmohamed123`): MPI Parallelization (`pi_mpi.py`, `option_mpi.py`) & Correctness Tests\n"
                "- **Makram Mohamed** (`@MakramMohamed`): Docker 6-Node Cluster (`node0..node5`), SSH Networking & `hostfile`\n"
                "- **Mostafa Akram** (`@MostafaAkram20`): Scaling & Option Benchmarks + Speedup Charts"
                if not is_ar else
                "- **معاذ شريف (`@moaazzsherif`):** المعمارية، تحليل المشاكل (`FAILURE_LOG.md`)، النشر على الكلاود وواجهة الويب\n"
                "- **عبدالرحمن محمود (`@Abdelrahman31-dot`):** المعادلات الرياضية، `SeedSequence` RNG، والـ Serial Oracle والـ Option model\n"
                "- **معاذ محمد (`@Moaazmohamed123`):** برمجة التوازي بـ MPI (`pi_mpi.py`, `option_mpi.py`) واختبارات التطابق\n"
                "- **مكرم محمد (`@MakramMohamed`):** بناء كلاستر الـ 6 نودز بـ Docker وشبكة SSH وملف `hostfile`\n"
                "- **مصطفى أكرم (`@MostafaAkram20`):** قياس الأداء (Pi و Option benchmarks) ورسم الجرافات"
            ),
        }

    if _has_any(lower, ["black-scholes", "confidence", "average", "payoff", "متوسط", "بلاك شولز", "ثقة", "عشوائية"]) and not wants_exec:
        return {
            "kind": "knowledge",
            "topic": "option_math",
            "title": "Option Pricing Theory & Confidence Interval" if not is_ar else "نظرية تسعير الـ Option ومجال الثقة",
            "answer": (
                "Under risk-neutral Geometric Brownian Motion (GBM), future stock price `S_T = S0 * exp((r - 0.5*sigma^2)*T + sigma*sqrt(T)*Z)` is random because `Z ~ N(0,1)`. By the Law of Large Numbers, the discounted average payoff `exp(-rT) * E[max(S_T - K, 0)]` converges to the fair option price.\n\n"
                "We prove accuracy without tuning against Black–Scholes by computing the 95% CI `MC ± 1.96 * SE`: at `20M` paths (`S0=100, K=105, r=5%, sigma=20%, T=1`), **Black–Scholes (`8.021352`)** lies strictly inside **`[8.018625, 8.030193]`** (`MC = 8.024409`)."
                if not is_ar else
                "بمعادلة Geometric Brownian Motion، المتغير العشوائي هو `Z ~ N(0,1)` اللي بيحدد سعر السهم وقت الانتهاء `S_T`، وسعر الـ Option العادل هو القيمة المتوقعة (المتوسط) للربح `max(S_T - K, 0)` مخصوماً بسعر الفايدة `exp(-rT)`.\n\n"
                "وبنعرف إنه صح عن طريق الـ **95% Confidence Interval (`MC ± 1.96 * SE`)**: عند 20 مليون مسار طلع **`MC = 8.024409`** وده حاصر قيمة **Black–Scholes المضبوطة (`8.021352`)** جوه `[8.018625, 8.030193]`."
            ),
            "suggested_action": {"label": "Price Option Live on 6 Nodes" if not is_ar else "سعّر Option حيّ على 6 نودز", "action": "run_option"},
        }

    return None


def handle_ask(question: str, lang: str = "en") -> dict[str, Any]:
    """Route a natural-language question to either grounded project Q&A or live cluster execution."""
    q = (question or "").strip()
    if not q:
        return {"kind": "error", "message": "Please enter a question or pick a preset."}

    # 1. Check grounded knowledge Q&A first for pure conceptual/defense questions
    kb = _knowledge_answer(q, lang)
    if kb is not None:
        return kb

    lower = q.lower()
    workers = _extract_workers(q, default=6)

    # 2. Cluster health / status
    if _has_any(lower, ["status", "health", "ping", "alive", "online", "حالة", "النودز", "شغالين", "فحص الكلاستر"]):
        status = jr.get_cluster_status(probe=True)
        return {"kind": "status", **status}

    # 3. Correctness test
    if _has_any(lower, ["correctness", "test", "oracle", "اختبار", "تست", "تطابق"]):
        return jr.run_correctness_test(workers=workers)

    # 4. Buggy vs Fixed Lab
    if _has_any(lower, ["bug", "buggy", "seed=42", "duplicate", "باج", "مكرر", "سيد"]):
        pts = _extract_scaled_number(q, ["points", "نقطة", "نقط"], default=10_000_000) or 10_000_000
        return jr.run_bug_lab(points=pts, workers=workers, seed=42)

    # 5. European Call Option Pricing
    if _has_any(lower, ["option", "call", "black", "scholes", "sigma", "strike", "اوبشن", "تسعير", "سعّر", "سعر", "سهم"]):
        s0 = _extract_float_param(q, ["s0", "spot", "سهم", "سعر السهم"], 100.0)
        k = _extract_float_param(q, ["strike", "k"], 105.0)
        r = _extract_float_param(q, ["rate", "r", "فايدة"], 0.05)
        sigma = _extract_float_param(q, ["sigma", "vol", "volatility", "تقلب"], 0.20)
        t_mat = _extract_float_param(q, ["t", "maturity", "مدة"], 1.0)
        n_opts = _extract_scaled_number(q, ["options", "option", "اوبشنز"], default=1) or 1
        # Keep portfolio options<=100; if user asked e.g. 50 options without specifying paths, use 1M/opt
        default_paths = 1_000_000 if n_opts > 1 else 20_000_000
        paths = _extract_scaled_number(q, ["paths", "path", "مسار", "مسارات"], default=default_paths) or default_paths
        return jr.run_option(S0=s0, K=k, r=r, sigma=sigma, T=t_mat, paths=paths, options=n_opts, workers=workers)

    # 6. Pi Estimation (MPI, Ray, Serial, or Compare)
    pts = _extract_scaled_number(q, ["points", "point", "نقطة", "نقط"], default=20_000_000) or 20_000_000
    if _has_any(lower, ["compare", "vs", "all", "قارن", "مقارنة"]):
        mode = "compare"
    elif "ray" in lower or "راي" in lower:
        mode = "ray"
    elif "serial" in lower or "سيريال" in lower:
        mode = "serial"
    else:
        mode = "mpi"
    return jr.run_pi(mode=mode, points=pts, workers=workers)
