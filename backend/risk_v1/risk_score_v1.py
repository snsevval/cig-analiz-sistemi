from __future__ import annotations
from dataclasses import dataclass
from typing import Optional, Dict

# 0534 "hand hardness" için basit sıralama (yumuşaktan serte)
# ŞU AN KULLANILMIYOR - hardness verileri güvenilir değil
HARDNESS_ORDER = {"F": 1, "4F": 2, "1F": 3, "P": 4, "K": 5}

def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))

def cl_label_from_raw(raw: int) -> str:
    """
    Snowpack 0530 'stability class' (NiViz ile uyumlu):
      1-2 : poor
      3-4 : fair
      5   : good

    Senin loglarda 1/3/5 geliyor, NiViz poor/fair/good ile birebir.
    """
    if raw <= 2:
        return "poor"
    if raw <= 4:
        return "fair"
    if raw == 5:
        return "good"
    return "unknown"

def base_risk_from_cl(cl: str) -> float:
    """
    Stability class'tan temel risk skoru.
    very_good kaldırıldı - NiViz'de yok.
    """
    return {
        "poor": 0.70,
        "fair": 0.45,
        "good": 0.20,
    }.get(cl, 0.35)  # unknown -> orta

def badness_from_index(x: Optional[float], bad_at: float, ok_at: float) -> float:
    """
    x küçükse kötü (1.0), büyüdükçe iyiye gider (0.0)
    bad_at: bunun altı çok kötü
    ok_at : bunun üstü iyi
    """
    if x is None:
        return 0.0
    if x <= bad_at:
        return 1.0
    if x >= ok_at:
        return 0.0
    # linear
    return (ok_at - x) / (ok_at - bad_at)

def hardness_penalty(slab_hardness: Optional[str]) -> float:
    """
    Slab sertse (1F/P/K) tehlike artar. F-4F düşük katkı.
    ŞU AN KULLANILMIYOR - 0534 verileri güvenilir değil
    """
    if not slab_hardness or slab_hardness not in HARDNESS_ORDER:
        return 0.0
    h = HARDNESS_ORDER[slab_hardness]
    # F(1)->0.00, 4F(2)->0.05, 1F(3)->0.12, P(4)->0.20, K(5)->0.25
    return {1: 0.00, 2: 0.05, 3: 0.12, 4: 0.20, 5: 0.25}[h]

def depth_modifier(z_weak_cm: Optional[float]) -> float:
    """
    Zayıf tabaka derinliği:
    - 20–120 cm arası en tetiklenebilir: +0.10
    - Çok sığ (<20): bazen kolay tetik ama küçük slab: +0.05
    - Çok derin (>180): tetik zorlaşır: -0.05
    """
    if z_weak_cm is None:
        return 0.0
    if z_weak_cm < 20:
        return 0.05
    if 20 <= z_weak_cm <= 120:
        return 0.10
    if 120 < z_weak_cm <= 180:
        return 0.05
    return -0.05

def risk_level(score: float) -> str:
    # v1 eşikleri (sonra kalibre ederiz)
    if score >= 0.75:
        return "high"
    if score >= 0.45:
        return "moderate"
    return "low"

def calculate_risk_score_v1(
    stability_class_raw: Optional[int],
    Sk38: Optional[float],
    Sn38: Optional[float],
    Sdef: Optional[float],
    z_Sk38_cm: Optional[float],
    slab_hardness: Optional[str] = None,
) -> Dict:
    """
    Output:
      {
        "score": 0..1,
        "level": low|moderate|high,
        "components": {...}
      }
    """
    cl = cl_label_from_raw(int(stability_class_raw)) if stability_class_raw is not None else "unknown"
    base = base_risk_from_cl(cl)

    # indeks kötü olma miktarları (0 iyi -> 1 kötü)
    b_sk = badness_from_index(Sk38, bad_at=0.30, ok_at=1.00)
    b_sn = badness_from_index(Sn38, bad_at=0.50, ok_at=1.20)
    b_sd = badness_from_index(Sdef, bad_at=0.20, ok_at=0.80)

    # ağırlıklar (v1)
    w_sk, w_sn, w_sd = 0.25, 0.10, 0.05
    idx_term = (w_sk * b_sk) + (w_sn * b_sn) + (w_sd * b_sd)

    # hardness şu an kapalı - veri güvenilir değil
    hard_term = 0.0  # hardness_penalty(slab_hardness)
    depth_term = depth_modifier(z_Sk38_cm)

    score = clamp(base + idx_term + hard_term + depth_term, 0.0, 1.0)

    return {
        "score": score,
        "level": risk_level(score),
        "cl": cl,
        "components": {
            "base_from_cl": base,
            "badness": {"Sk38": b_sk, "Sn38": b_sn, "Sdef": b_sd},
            "idx_term": idx_term,
            "hardness_term": hard_term,
            "depth_term": depth_term,
        },
    }

if __name__ == "__main__":
    tests = [
        ("nivi_good", 5, 0.75),  # senin log: class_raw=5, Sk38=0.75
        ("nivi_fair", 3, 0.12),  # class_raw=3, Sk38=0.12
        ("nivi_poor", 1, 0.44),  # class_raw=1, Sk38=0.44
    ]

    for name, cl_raw, sk in tests:
        out = calculate_risk_score_v1(
            stability_class_raw=cl_raw,
            Sk38=sk,
            Sn38=0.6,      # loglarda ~0.4-0.6 görünüyor
            Sdef=0.1,      # loglarda 0.1
            z_Sk38_cm=None,
            slab_hardness=None
        )
        print(
            f"{name}: score={out['score']:.2f}, "
            f"level={out['level']}, cl={out['cl']}"
        )