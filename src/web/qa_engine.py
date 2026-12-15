"""Bilingual (EN/AR) Finora Advisor & Cluster Q&A Router with SaaS Plan Enforcement."""
import re
from typing import Any

import auth_store as auth
import job_runner as jr


def _extract_scaled_number(text: str, keywords: list[str], default: int | None = None) -> int | None:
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


def _extract_float_param(text: str, names: list[str], default: float | None) -> float | None:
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


def _extract_workers(text: str, default: int) -> int:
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


def _has_word(text: str, words: list[str]) -> bool:
    lower = text.lower()
    return any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", lower) for w in words)


def _knowledge_answer(question: str, lang: str) -> dict[str, Any] | None:
    lower = question.lower()
    is_ar = lang == "ar" or bool(re.search(r"[\u0600-\u06FF]", question))
    run_verbs = [
        "run", "execute", "calculate", "compute", "price", "estimate", "compare", "test", "show", "simulate",
        "شغل", "شغّل", "نفذ", "نفّذ", "احسب", "سعر", "سعّر", "قارن", "وريني", "اختبر", "اعمل", "حاكي",
    ]
    wants_exec = _has_word(lower, run_verbs) and not _has_word(lower, ["why", "how", "ليه", "إزاي", "ازاي"])

    if _has_any(lower, ["seedsequence", "seed=42", "duplicate", "bug", "باج", "مكرر", "سيد"]) and not wants_exec:
        return {
            "kind": "knowledge",
            "topic": "failure_seed",
            "title": "Why seed=42 Broke & How SeedSequence Fixed It" if not is_ar else "ليه seed=42 باظ وإزاي SeedSequence حلّه",
            "answer": (
                "In naive distributed Monte Carlo (`pi_mpi_buggy.py`), every rank initialized `np.random.default_rng(42)`, producing identical streams (`13,089,958` hits each) with zero variance reduction, while `points // size` dropped 4 points (`99,999,996` vs `100M`).\n\n"
                "**Fix:** Deterministic block seeding `SeedSequence([seed, block_id])` + round-robin `blocks[rank::size]` yields bit-identical results across Serial, MPI, and Ray (`diff = 0`)."
                if not is_ar else
                "في التوزيع المبدئي (`pi_mpi_buggy.py`) كل rank استخدم `default_rng(42)` فكلهم طلعوا نفس الأرقام (`13,089,958`) من غير ما الخطأ يقل، والقسمة `points // size` وقّعت 4 نقط.\n\n"
                "**الحل:** تقسيم الشغل لـ blocks بـ `SeedSequence([seed, block_id])` و `blocks[rank::size]` خلى النتيجة متطابقة تماماً (`diff = 0`)."
            ),
            "suggested_action": {"label": "Open Engine & Bug Lab" if not is_ar else "افتح معمل الباج", "action": "bug_lab"},
        }

    if _has_any(lower, ["12 rank", "plateau", "bottleneck", "contention", "اختناق", "أبطأ", "12 رانك"]):
        return {
            "kind": "knowledge",
            "topic": "scaling_bottleneck",
            "title": "Why Speedup Peaks at 6–8 Ranks & Drops at 12" if not is_ar else "ليه الأداء بيوصل قمته عند 6–8 Ranks ويقل عند 12",
            "answer": (
                "On our single Docker host (`node0..node5`), MPI scales from `1.7716s` (Serial) to `0.4804s` (`3.69x`) at 6 ranks and peaks at `0.4472s` (`3.96x`) at 8 ranks. Option throughput peaks at `97.70 opts/s` (`6–8` ranks) then drops to `72.98 opts/s` at 12 ranks due to physical CPU core contention and 50 consecutive `MPI.Reduce` barriers."
                if not is_ar else
                "على جهاز واحد بـ 6 نودز، MPI بيوصل لـ `3.69x` عند 6 ranks وأعلى سرعة `3.96x` عند 8 ranks، وفي الـ Options بيوصل `97.70 option/s` عند 6–8 وينزل لـ `72.98 option/s` عند 12 بسبب تنافس الـ processes على أنوية البروسيسور و50 `MPI.Reduce` barrier ورا بعض."
            ),
        }

    if _has_any(lower, ["team", "member", "contribution", "تيم", "أعضاء", "فريق", "مين عمل"]):
        return {
            "kind": "knowledge",
            "topic": "team",
            "title": "Finora / SCx61 Team (20% Equal Split)" if not is_ar else "توزيع أدوار الفريق (20% لكل عضو)",
            "answer": (
                "- **Moaaz Sherif** (`@moaazzsherif`): Architecture, Failure Analysis, Cloud & Finora SaaS Platform\n"
                "- **Abdelrahman Mahmoud** (`@Abdelrahman31-dot`): Monte Carlo Math, `SeedSequence`, Serial Oracle & Option Model\n"
                "- **Moaaz Mohamed** (`@Moaazmohamed123`): MPI Parallelization (`pi_mpi.py`, `option_mpi.py`) & Correctness Tests\n"
                "- **Makram Mohamed** (`@MakramMohamed`): Docker 6-Node Cluster (`node0..node5`), SSH & `hostfile`\n"
                "- **Mostafa Akram** (`@MostafaAkram20`): Scaling & Option Benchmarks + Charts"
                if not is_ar else
                "- **معاذ شريف (`@moaazzsherif`):** المعمارية، تحليل المشاكل، الكلاود ومنصة Finora SaaS\n"
                "- **عبدالرحمن محمود (`@Abdelrahman31-dot`):** المعادلات الرياضية، `SeedSequence`، والـ Serial Oracle والـ Option model\n"
                "- **معاذ محمد (`@Moaazmohamed123`):** برمجة التوازي بـ MPI واختبارات التطابق\n"
                "- **مكرم محمد (`@MakramMohamed`):** كلاستر الـ 6 نودز بـ Docker وشبكة SSH وملف `hostfile`\n"
                "- **مصطفى أكرم (`@MostafaAkram20`):** قياس الأداء ورسم الجرافات"
            ),
        }

    if _has_any(lower, ["black-scholes", "confidence", "average", "متوسط", "بلاك شولز", "ثقة"]) and not wants_exec:
        return {
            "kind": "knowledge",
            "topic": "option_math",
            "title": "Option Pricing Theory & 95% Confidence Interval" if not is_ar else "نظرية تسعير الـ Option ومجال الثقة",
            "answer": (
                "Under risk-neutral Geometric Brownian Motion (GBM), future stock price `S_T` is random (`Z ~ N(0,1)`), so the fair European Call price is the discounted average payoff `exp(-rT) * E[max(S_T - K, 0)]`.\n\n"
                "We verify accuracy via the 95% Confidence Interval `MC ± 1.96 * SE`: at `20M` paths (`S0=100, K=105, r=5%, sigma=20%, T=1`), exact **Black–Scholes (`8.021352`)** lies strictly inside **`[8.018625, 8.030193]`** (`MC = 8.024409`)."
                if not is_ar else
                "تحت نموذج Geometric Brownian Motion، المتغير العشوائي هو `Z ~ N(0,1)` وسعر الـ Option العادل هو المتوسط المخصوم للربح `exp(-rT) * E[max(S_T - K, 0)]`.\n\n"
                "وبنثبت الدقة عن طريق الـ **95% Confidence Interval (`MC ± 1.96 * SE`)**: عند 20 مليون مسار طلع **`MC = 8.024409`** وده حاصر قيمة **Black–Scholes المضبوطة (`8.021352`)** جوه `[8.018625, 8.030193]`."
            ),
        }

    return None


def handle_ask(
    question: str,
    lang: str = "en",
    user: dict[str, Any] | None = None,
    action: str | None = None,
) -> dict[str, Any]:
    """Route a natural-language Finora question (or explicit preset action) to Q&A or cluster execution."""
    q = (question or "").strip()
    if not q and not action:
        return {"kind": "error", "message": "Please enter a question or scenario."}

    plan_info = auth.PLANS.get(user["plan"], auth.PLANS["starter"]) if user else auth.PLANS["pro"]
    explicit_workers = _extract_workers(q, default=plan_info["max_workers"])
    default_paths = min(plan_info["max_paths"], 20_000_000)

    # Explicit preset actions bypass fragile keyword guessing
    if action == "test":
        if user:
            denied = auth.check_plan_limits(user, min(explicit_workers, 6), 10_000_000, engine="ray")
            if denied:
                return denied
        return jr.run_correctness_test(workers=min(explicit_workers, 6))

    if action == "bug_lab":
        pts = _extract_scaled_number(q, ["points", "نقطة"], default=10_000_000) or 10_000_000
        wrk = max(2, min(explicit_workers, 6)) if not user else explicit_workers
        if user:
            denied = auth.check_plan_limits(user, wrk, pts, total_consumed=pts * 3)
            if denied:
                return denied
        return jr.run_bug_lab(points=pts, workers=max(2, wrk), seed=42)

    if action == "pi_compare":
        pts = _extract_scaled_number(q, ["points", "point", "نقطة"], default=default_paths) or default_paths
        if user:
            denied = auth.check_plan_limits(user, explicit_workers, pts, engine="ray", total_consumed=pts * 3)
            if denied:
                return denied
        return jr.run_pi(mode="compare", points=pts, workers=explicit_workers)

    kb = _knowledge_answer(q, lang)
    if kb is not None:
        return kb

    lower = q.lower()

    # 1. Correctness test (check before generic 'nodes' health!)
    if _has_any(lower, ["correctness", "test", "oracle", "اختبار", "تطابق", "تست"]):
        wrk = min(explicit_workers, 6) if not user else explicit_workers
        if user:
            denied = auth.check_plan_limits(user, wrk, 10_000_000, engine="ray")
            if denied:
                return denied
        return jr.run_correctness_test(workers=min(wrk, 6))

    # 2. Bug Lab
    if _has_any(lower, ["bug", "buggy", "seed=42", "duplicate", "باج", "مكرر"]):
        pts = _extract_scaled_number(q, ["points", "نقطة"], default=10_000_000) or 10_000_000
        wrk = max(2, min(explicit_workers, 6)) if not user else explicit_workers
        if user:
            denied = auth.check_plan_limits(user, wrk, pts, total_consumed=pts * 3)
            if denied:
                return denied
        return jr.run_bug_lab(points=pts, workers=max(2, wrk), seed=42)

    # 3. Bank Portfolio Market Cut-Off stress test
    if _has_any(lower, ["cut-off", "cutoff", "portfolio", "bank", "محفظة", "بنك", "إغلاق", "ميعاد"]):
        n_opts = _extract_scaled_number(q, ["options", "option", "اوبشن", "عقود"], default=min(25, plan_info["max_options"])) or 25
        p_per_opt = _extract_scaled_number(q, ["paths", "مسار"], default=1_000_000) or 1_000_000
        if user:
            total_c = n_opts * p_per_opt * (2 if explicit_workers > 1 else 1)
            denied = auth.check_plan_limits(user, explicit_workers, p_per_opt, options=n_opts, total_consumed=total_c)
            if denied:
                return denied
        return jr.run_cutoff_sim(options=n_opts, paths_per_option=p_per_opt, cluster_workers=explicit_workers)

    # 4. Pi / Ray / Serial comparison (Engine mode)
    if _has_any(lower, ["pi", "باي", "ray", "راي", "serial", "سيريال"]):
        pts = _extract_scaled_number(q, ["points", "point", "نقطة"], default=default_paths) or default_paths
        mode = "compare" if _has_any(lower, ["compare", "vs", "all", "قارن"]) else ("ray" if ("ray" in lower or "راي" in lower) else "mpi")
        if user:
            total_c = pts * 3 if mode == "compare" else pts
            denied = auth.check_plan_limits(user, explicit_workers, pts, engine=("ray" if mode in {"ray", "compare"} else "mpi"), total_consumed=total_c)
            if denied:
                return denied
        return jr.run_pi(mode=mode, points=pts, workers=explicit_workers)

    # 5. Cluster status / health (specific health/status phrases so 'on 6 nodes' doesn't steal option/risk queries)
    if _has_any(lower, ["status", "health", "ping", "alive", "حالة", "شغالين", "node health", "check nodes", "cluster nodes"]):
        return {"kind": "status", **jr.get_cluster_status(probe=True)}

    # 6. Default Finora Advisor: Stock Risk + Option Valuation
    s0 = _extract_float_param(q, ["s0", "spot", "stock", "price", "سهم", "سعره", "سعر"], 100.0) or 100.0
    k = _extract_float_param(q, ["strike", "k"], s0 * 1.05 if s0 != 100.0 else 105.0) or 105.0
    target = _extract_float_param(q, ["target", "reach", "above", "exceed", "يعدي", "يوصل", "فوق", "هدف"], None)
    r = _extract_float_param(q, ["rate", "r", "فايدة"], 0.05) or 0.05
    sigma = _extract_float_param(q, ["sigma", "vol", "volatility", "تقلب", "تقلبه"], 0.20) or 0.20
    t_mat = _extract_float_param(q, ["t", "maturity", "year", "years", "سنة", "مدة"], 1.0) or 1.0
    paths = _extract_scaled_number(q, ["paths", "path", "مسار", "سيناريو"], default=default_paths) or default_paths

    if target is not None and not _has_any(lower, ["strike", "k="]):
        k = target

    if user:
        denied = auth.check_plan_limits(user, explicit_workers, paths)
        if denied:
            return denied

    return jr.run_risk_advisor(
        S0=s0, K=k, r=r, sigma=sigma, T=t_mat,
        target=target if target is not None else k,
        paths=paths, workers=explicit_workers,
    )
