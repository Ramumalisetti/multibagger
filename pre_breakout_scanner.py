#!/usr/bin/env python3
"""
TECHNO-FUNDA PRE-BREAKOUT SCANNER v3.0 (yfinance edition)
==========================================================
No Zerodha token needed. Uses Yahoo Finance for free daily OHLCV data.
Just run: python pre_breakout_scanner.py

Stage 1: TECHNICAL SCAN (Catch the spring BEFORE it uncoils)
  - Volatility Contraction Pattern (VCP) - Mark Minervini style
  - Price above 50 DMA & 200 DMA (uptrend)
  - Volume drying up during consolidation
  - Stock near 52-week high (within 25%)

Stage 2: Stage Analysis (EARLY / EARLY-MID / LATE / EXTENDED)
"""

import yfinance as yf
import pandas as pd
import numpy as np
import json
import time
import os
import sys
from datetime import datetime, timedelta

# ===========================================================================
# PRE-BREAKOUT TECHNICAL ANALYSIS ENGINE (unchanged logic)
# ===========================================================================

class TechnicalAnalyzer:
    """Detects pre-breakout accumulation setups (VCP, tight bases, etc.)"""

    @staticmethod
    def analyze(df, symbol=""):
        if df is None or len(df) < 200:
            return False, 0, {"reason": "Not enough data (need 200+ days)"}

        close  = df["Close"]
        high   = df["High"]
        low    = df["Low"]
        volume = df["Volume"]
        current_price = close.iloc[-1]

        details = {}
        score = 0

        # CHECK 1: TREND ALIGNMENT
        dma_50  = close.rolling(50).mean().iloc[-1]
        dma_200 = close.rolling(200).mean().iloc[-1]
        above_50  = current_price > dma_50
        above_200 = current_price > dma_200
        golden_cross = dma_50 > dma_200

        details["price"]        = round(current_price, 2)
        details["dma_50"]       = round(dma_50, 2)
        details["dma_200"]      = round(dma_200, 2)
        details["above_50dma"]  = above_50
        details["above_200dma"] = above_200
        details["golden_cross"] = golden_cross

        if not above_200:
            return False, 0, {**details, "reason": "Below 200 DMA - not in uptrend"}
        if not above_50:
            distance_to_50 = (dma_50 - current_price) / current_price
            if distance_to_50 > 0.03:
                return False, 0, {**details, "reason": "Below 50 DMA - short-term downtrend"}

        score += 15 if above_50 else 5
        score += 10 if golden_cross else 0

        # CHECK 2: NEAR 52-WEEK HIGH
        high_52w = high.iloc[-252:].max() if len(high) >= 252 else high.max()
        distance_from_high = (high_52w - current_price) / high_52w
        recent_3d_high = high.iloc[-3:].max()
        already_breaking_out = (recent_3d_high >= high_52w * 0.998)

        details["high_52w"]          = round(high_52w, 2)
        details["pct_from_52w_high"] = f"{distance_from_high:.1%}"
        details["breaking_out_now"]  = already_breaking_out

        if distance_from_high > 0.30:
            return False, score, {**details, "reason": f"Too far from 52W high ({distance_from_high:.0%} away)"}

        if already_breaking_out:
            score += 5
            details["proximity_note"] = "BREAKING OUT NOW (late entry)"
        elif distance_from_high <= 0.08:
            score += 25
            details["proximity_note"] = "IDEAL ZONE (within 8%)"
        elif distance_from_high <= 0.15:
            score += 18
            details["proximity_note"] = "GOOD ZONE (within 15%)"
        elif distance_from_high <= 0.25:
            score += 8
            details["proximity_note"] = "EXTENDED (15-25% away)"
        else:
            score += 2

        # CHECK 3: BASE QUALITY — Tight Consolidation
        recent_15d_high = high.iloc[-15:].max()
        recent_15d_low  = low.iloc[-15:].min()
        base_range_15d  = (recent_15d_high - recent_15d_low) / recent_15d_low

        prior_20d_high  = high.iloc[-40:-15].max()
        prior_20d_low   = low.iloc[-40:-15].min()
        prior_range_20d = (prior_20d_high - prior_20d_low) / prior_20d_low

        details["base_range_15d"]          = f"{base_range_15d:.1%}"
        details["prior_range_20d"]         = f"{prior_range_20d:.1%}"
        details["volatility_contracting"]  = base_range_15d < prior_range_20d

        if base_range_15d > 0.15:
            return False, score, {**details, "reason": f"Loose base ({base_range_15d:.0%} range in 15d)"}

        if base_range_15d < 0.06:
            score += 22
            details["vcp_quality"] = "STRONG"
        elif base_range_15d < 0.10:
            score += 14
            details["vcp_quality"] = "MODERATE"
        elif base_range_15d < prior_range_20d:
            score += 6
            details["vcp_quality"] = "MILD"
        else:
            details["vcp_quality"] = "NONE"

        # Trading Levels (Entry = 15d high, SL = 15d low, Target = 1:2 R:R)
        entry_price = recent_15d_high
        stoploss    = recent_15d_low
        target      = entry_price + ((entry_price - stoploss) * 2)
        details["entry"]    = round(entry_price, 2)
        details["stoploss"] = round(stoploss, 2)
        details["target"]   = round(target, 2)

        # CHECK 4: VOLUME DRY-UP
        recent_vol  = volume.iloc[-10:].mean()
        avg_vol_50d = volume.iloc[-50:].mean()
        vol_ratio   = recent_vol / avg_vol_50d if avg_vol_50d > 0 else 1

        details["recent_avg_vol"]       = int(recent_vol)
        details["50d_avg_vol"]          = int(avg_vol_50d)
        details["vol_contraction_ratio"] = f"{vol_ratio:.2f}"

        if vol_ratio < 0.5:
            score += 22
            details["volume_signal"] = "STRONG DRY-UP"
        elif vol_ratio < 0.7:
            score += 14
            details["volume_signal"] = "MODERATE DRY-UP"
        elif vol_ratio < 0.9:
            score += 6
            details["volume_signal"] = "MILD DRY-UP"
        else:
            details["volume_signal"] = "NO DRY-UP"

        # CHECK 5: STAGE ANALYSIS
        return_3m  = None
        return_6m  = None
        stage      = "UNKNOWN"
        stage_note = ""

        if len(close) >= 63:
            return_3m = (current_price - close.iloc[-63]) / close.iloc[-63]
            details["return_3m"] = f"{return_3m:.1%}"

        if len(close) >= 126:
            return_6m = (current_price - close.iloc[-126]) / close.iloc[-126]
            details["return_6m"] = f"{return_6m:.1%}"

        if return_3m is not None and return_6m is not None:
            if return_3m > 0.55:
                stage = "EXTENDED"
                stage_note = f"Already up {return_3m:.0%} in 3M — late stage, risk of reversal"
                score -= 20
            elif return_3m > 0.40:
                stage = "LATE STAGE"
                stage_note = f"Up {return_3m:.0%} in 3M — extended, enter with caution"
                score -= 10
            elif return_3m > 0.10:
                stage = "EARLY/MID"
                stage_note = f"Up {return_3m:.0%} in 3M — momentum with room to run"
                score += 15
            elif return_3m > 0.0:
                stage = "EARLY"
                stage_note = f"Up only {return_3m:.0%} in 3M — building, patience needed"
                score += 8
            else:
                stage = "WEAK"
                stage_note = f"Down {return_3m:.0%} in 3M — weak momentum"
        elif return_3m is not None:
            stage = "EARLY" if return_3m > 0 else "WEAK"
            stage_note = f"{return_3m:.0%} in 3M"
            score += 8 if return_3m > 0.10 else 3

        details["stage"]      = stage
        details["stage_note"] = stage_note

        passed = score >= 55 and stage not in ["EXTENDED", "WEAK"]
        details["total_score"] = max(0, score)
        details["verdict"]     = "PRE-BREAKOUT SETUP" if passed else "NOT READY"

        return passed, max(0, score), details


# ===========================================================================
# YFINANCE DATA FETCHER
# ===========================================================================

def fetch_yfinance(symbol_nse, period="2y"):
    """Download daily OHLCV data from Yahoo Finance for an NSE symbol."""
    ticker = f"{symbol_nse}.NS"
    try:
        df = yf.download(ticker, period=period, interval="1d",
                         auto_adjust=True, progress=False, timeout=20)
        if df is None or len(df) < 200:
            return None
        # Drop any rows where Close is NaN
        df = df.dropna(subset=["Close"])
        return df
    except Exception:
        return None


# ===========================================================================
# MAIN SCANNER
# ===========================================================================

class PreBreakoutScanner:
    def __init__(self):
        self.analyzer = TechnicalAnalyzer()
        self.results  = []

    def get_index_symbols(self):
        """Load Nifty 500 + Midcap 250 + Smallcap 250 symbols from local file."""
        try:
            from index_symbols import ALL_INDEX_SYMBOLS
            print(f"  [OK] Loaded {len(ALL_INDEX_SYMBOLS)} index symbols from local list")
            return list(ALL_INDEX_SYMBOLS)
        except ImportError:
            pass

        # Fallback: try NSE website
        import requests
        from io import StringIO
        index_urls = {
            "Nifty 500":          "https://www.niftyindices.com/IndexConstituents/ind_nifty500list.csv",
            "Nifty Midcap 250":   "https://www.niftyindices.com/IndexConstituents/ind_niftymidcap250list.csv",
            "Nifty Smallcap 250": "https://www.niftyindices.com/IndexConstituents/ind_niftysmallcap250list.csv",
        }
        all_symbols = set()
        headers = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.niftyindices.com/"}
        for name, url in index_urls.items():
            try:
                resp = requests.get(url, headers=headers, timeout=15)
                resp.raise_for_status()
                df = pd.read_csv(StringIO(resp.text), skiprows=1)
                sym_col = next((c for c in df.columns if "symbol" in c.lower()), None)
                if sym_col:
                    syms = set(df[sym_col].dropna().str.strip().str.upper())
                    all_symbols.update(syms)
                    print(f"  [OK] {name}: {len(syms)} symbols")
            except Exception as e:
                print(f"  [!] {name}: {e}")
        return list(all_symbols)

    def scan_all(self):
        print("\n" + "=" * 80)
        print("  TECHNO-FUNDA PRE-BREAKOUT SCANNER v3.0  (yfinance — no token needed!)")
        print("  Universe: Nifty 500 + Nifty Midcap 250 + Nifty Smallcap 250")
        print("  Strategy: VCP + Volume Dry-Up + Stage Analysis")
        print("  " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        print("=" * 80)

        print("\nStep 1: Loading index symbols...")
        symbols = self.get_index_symbols()
        if not symbols:
            print("ERROR: Could not load symbols.")
            return []

        # Remove known bad yfinance symbols (ETFs, derivatives, odd tickers)
        skip = {"NIFTY", "BANKNIFTY"}
        symbols = [s for s in symbols if s not in skip]

        total = len(symbols)
        passed_count = 0
        error_count  = 0
        candidates   = []

        eta_mins = total * 0.6 / 60
        print(f"\nStep 2: Scanning {total} stocks via Yahoo Finance (~{eta_mins:.0f} minutes)...\n")

        for idx, symbol in enumerate(symbols, 1):
            progress = int(idx / total * 30)
            bar = "#" * progress + "-" * (30 - progress)
            pct = int((idx / total) * 100)

            # Write progress JSON for the dashboard
            try:
                progress_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "progress.json")
                with open(progress_path, "w") as pf:
                    json.dump({"percent": pct, "scanned": idx, "total": total,
                               "passed": passed_count, "current_symbol": symbol}, pf)
            except Exception:
                pass

            sys.stdout.write(f"\r  [{bar}] {pct}% | {idx}/{total} | Passed: {passed_count} | {symbol:<20}")
            sys.stdout.flush()

            df = fetch_yfinance(symbol)
            if df is None:
                error_count += 1
                continue

            passed, score, details = self.analyzer.analyze(df, symbol)

            if passed:
                passed_count += 1
                candidates.append({
                    "symbol": symbol,
                    "name":   symbol,   # yfinance doesn't return full name easily
                    "score":  score,
                    **details,
                })

            # Be gentle — Yahoo has soft rate limits
            time.sleep(0.25)

        # Done
        print(f"\n\n{'=' * 80}")
        print(f"  SCAN COMPLETE — {total} scanned | {passed_count} passed | {error_count} errors")
        print(f"{'=' * 80}\n")

        candidates.sort(key=lambda x: x["score"], reverse=True)
        self.results = candidates
        self._display_results(candidates)
        self._save_results(candidates)
        return candidates

    def _display_results(self, candidates):
        if not candidates:
            print("No pre-breakout setups found today.\n")
            return
        print(f"\n  TOP PICKS (Score >= 70) — HIGHEST CONVICTION\n")
        for c in [c for c in candidates if c["score"] >= 70]:
            print(f"  >> {c['symbol']}")
            print(f"     Score: {c['score']}/100 | Price: {c.get('price','N/A')} | "
                  f"VCP: {c.get('vcp_quality','N/A')} | Volume: {c.get('volume_signal','N/A')}")
            print(f"     52W High: {c.get('high_52w','N/A')} | "
                  f"From High: {c.get('pct_from_52w_high','N/A')} | "
                  f"3M Return: {c.get('return_3m','N/A')}")
            print()

    def _save_results(self, candidates):
        if not candidates:
            return
        timestamp = datetime.now().strftime("%Y%m%d_%H%M")
        filename  = f"pre_breakout_scan_{timestamp}.csv"
        filepath  = os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)
        df = pd.DataFrame(candidates)
        df.to_csv(filepath, index=False)
        print(f"\nResults saved to: {filepath}")
        latest_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pre_breakout_latest.csv")
        df.to_csv(latest_path, index=False)
        print(f"Latest copy at:   {latest_path}\n")


# ===========================================================================
# ENTRY POINT
# ===========================================================================

if __name__ == "__main__":
    scanner = PreBreakoutScanner()
    results = scanner.scan_all()

    if results:
        print("\n" + "=" * 80)
        print("  NEXT STEPS:")
        print("  1. Research the top-scored stocks fundamentally (ROCE, debt, management)")
        print("  2. Set price alerts on your Kite terminal for breakout confirmation")
        print("  3. Run this scanner DAILY — no token needed, just double-click run.bat!")
        print("=" * 80 + "\n")
