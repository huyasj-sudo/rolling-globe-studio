#!/usr/bin/env python3
"""매도 규칙을 '전략'으로 검증: 신호에 절반/전량 매도, 추세 회복 시 재매수.
매수후보유 대비 연수익률(CAGR)과 최대낙폭(MDD), 거래 횟수를 비교. 거래비용 0.25% 왕복."""
import sys, numpy as np
from backtest_sell import load, sma

def run(c, sell, rebuy, frac):
    w, eq, pos, trades = 1.0, [1.0], 1.0, 0
    for i in range(1, len(c)):
        w *= 1 + pos * (c[i] / c[i-1] - 1)
        if pos == 1.0 and sell[i]: pos = 1 - frac; w *= 1 - 0.0025 * frac; trades += 1
        elif pos < 1.0 and rebuy[i]: pos = 1.0; w *= 1 - 0.0025 * frac; trades += 1
        eq.append(w)
    eq = np.array(eq); yrs = len(c) / 245
    mdd = (eq / np.maximum.accumulate(eq) - 1).min()
    return eq[-1] ** (1 / yrs) - 1, mdd, trades

def main(path, start):
    t, c, h, l, v = load(path)
    m20, m60, m120 = sma(c, 20), sma(c, 60), sma(c, 120)
    k = next(i for i, d in enumerate(t) if d.year >= start and i > 130)
    c, m20, m60, m120 = c[k:], m20[k:], m60[k:], m120[k:]
    rebuy = (c > m60) & (m20 > m60)
    rules = {
        "데드크로스(20<60)": m20 < m60,
        "종가<120일선": c < m120,
        "종가<60일선 & 20<60": (c < m60) & (m20 < m60),
    }
    cg, md, _ = run(c, np.zeros_like(c, bool), rebuy, 1)
    print(f"{t[k]}~  매수후보유: 연 {cg*100:.1f}%, 최대낙폭 {md*100:.0f}%")
    for name, s in rules.items():
        for frac in (0.5, 1.0):
            cg, md, n = run(c, s, rebuy, frac)
            print(f"  {name:<22} {int(frac*100)}% 매도: 연 {cg*100:5.1f}%, 최대낙폭 {md*100:4.0f}%, 거래 {n}회")

if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]))
