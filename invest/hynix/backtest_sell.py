#!/usr/bin/env python3
"""SK하이닉스 매도 신호 검증 (1개월 = 21거래일 시각).

각 매도 신호가 처음 켜진 날 이후 21거래일 수익률·최대 낙폭을
전체 기간 평균(기준선)과 비교한다. 신호가 좋다면 신호 뒤 한 달은
평균보다 수익률이 낮고 하락 확률이 높아야 한다.

사용법: python3 backtest_sell.py <yahoo chart json> [시작연도]
"""
import json
import sys
import datetime as dt
import numpy as np

H = 21  # 1개월


def load(path):
    r = json.load(open(path))["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    adj = r["indicators"]["adjclose"][0]["adjclose"]
    t = np.array([dt.date.fromtimestamp(x) for x in r["timestamp"]])
    f = lambda a: np.array([np.nan if v is None else v for v in a], float)
    c, h, l, close = f(adj), f(q["high"]), f(q["low"]), f(q["close"])
    ratio = c / close  # 수정주가 비율로 고가·저가도 보정
    ok = ~np.isnan(c) & ~np.isnan(ratio)
    return t[ok], c[ok], (h * ratio)[ok], (l * ratio)[ok], f(q["volume"])[ok]


def sma(x, n):
    out = np.full_like(x, np.nan)
    cs = np.cumsum(np.insert(x, 0, 0))
    out[n - 1:] = (cs[n:] - cs[:-n]) / n
    return out


def rsi(c, n=14):
    d = np.diff(c, prepend=c[0])
    up, dn = np.clip(d, 0, None), np.clip(-d, 0, None)
    a = np.full_like(c, np.nan); b = np.full_like(c, np.nan)
    a[n] = up[1:n + 1].mean(); b[n] = dn[1:n + 1].mean()
    for i in range(n + 1, len(c)):
        a[i] = (a[i - 1] * (n - 1) + up[i]) / n
        b[i] = (b[i - 1] * (n - 1) + dn[i]) / n
    return 100 - 100 / (1 + a / np.where(b == 0, 1e-9, b))


def signals(c, h, l):
    m20, m60, m120 = sma(c, 20), sma(c, 60), sma(c, 120)
    tr = np.maximum(h - l, np.maximum(abs(h - np.roll(c, 1)), abs(l - np.roll(c, 1))))
    atr = sma(tr, 20)
    hi20 = np.array([c[max(0, i - 19):i + 1].max() for i in range(len(c))])
    hi60 = np.array([c[max(0, i - 59):i + 1].max() for i in range(len(c))])
    r = rsi(c)
    above60 = c > m60
    return {
        "종가 60일선 하향 이탈": (c < m60) & np.roll(above60, 1),
        "20일선이 60일선 아래로 (데드크로스)": (m20 < m60) & (np.roll(m20, 1) >= np.roll(m60, 1)),
        "종가 120일선 하향 이탈": (c < m120) & (np.roll(c, 1) >= np.roll(m120, 1)),
        "60일 고점 대비 -15%": c <= hi60 * 0.85,
        "60일 고점 대비 -20%": c <= hi60 * 0.80,
        "ATR 추적손절 (20일 고점-3ATR)": c < hi20 - 3 * atr,
        "RSI 75 이상 (과열)": r >= 75,
        "60일선 대비 +30% 이상 (과열)": c >= m60 * 1.30,
    }


def first_triggers(mask, gap=H):
    """신호가 켜진 첫날만, 이후 gap일 동안은 중복 제외."""
    idx, last = [], -10**9
    for i in np.flatnonzero(mask):
        if i - last >= gap and (i == 0 or not mask[i - 1] or i - last >= gap):
            idx.append(i); last = i
    return np.array(idx, int)


def fwd_stats(c, idx):
    idx = idx[idx + H < len(c)]
    ret = c[idx + H] / c[idx] - 1
    mdd = np.array([c[i + 1:i + H + 1].min() / c[i] - 1 for i in idx])
    return len(idx), ret, mdd


def main():
    path = sys.argv[1]
    start = int(sys.argv[2]) if len(sys.argv) > 2 else 2010
    t, c, h, l, v = load(path)
    sig = signals(c, h, l)
    s = np.array([d.year >= start for d in t])
    s[:130] = False  # 지표 워밍업
    base = np.flatnonzero(s)
    n, ret, mdd = fwd_stats(c, base)
    print(f"기간 {t[base[0]]} ~ {t[-1]}  (신호 뒤 {H}거래일 성과)\n")
    hdr = f"{'신호':<30}{'횟수':>5}{'평균':>8}{'중앙값':>8}{'하락확률':>8}{'평균최대낙폭':>11}{'-10%↓확률':>10}"
    print(hdr)
    row = lambda name, n, r, m: print(f"{name:<30}{n:>5}{r.mean()*100:>7.1f}%{np.median(r)*100:>7.1f}%"
                                      f"{(r<0).mean()*100:>7.0f}%{m.mean()*100:>10.1f}%{(m<=-0.10).mean()*100:>9.0f}%")
    row("[기준선] 아무 날", n, ret, mdd)
    out = {}
    for name, m in sig.items():
        idx = first_triggers(m & s)
        n2, r2, m2 = fwd_stats(c, idx)
        if n2:
            row(name, n2, r2, m2)
            out[name] = dict(n=n2, mean=r2.mean(), down=(r2 < 0).mean())
    return out


if __name__ == "__main__":
    main()
