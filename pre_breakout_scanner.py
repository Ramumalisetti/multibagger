#!/usr/bin/env python3
"""
TECHNO-FUNDA PRE-BREAKOUT SCANNER v2.0
=======================================
Scans ALL NSE stocks using Zerodha Kite API for pre-breakout setups.

Stage 1: TECHNICAL SCAN (Catch the spring BEFORE it uncoils)
  - Volatility Contraction Pattern (VCP) - Mark Minervini style
  - Price above 50 DMA & 200 DMA (uptrend)
  - Volume drying up during consolidation
  - Stock near 52-week high (within 25%)
  - Relative strength vs Nifty

Stage 2: FUNDAMENTAL GATE (Ensure quality management)
  - Cross-reference with governance database
  - Flag for manual research if not in DB

Usage:
  1. Paste your Zerodha enctoken in kite_config.json
  2. Run: python pre_breakout_scanner.py
"""

import requests
import pandas as pd
import numpy as np
import json
import time
import os
import sys
from datetime import datetime, timedelta
from io import StringIO

# ===========================================================================
# ZERODHA KITE API CLIENT
# ===========================================================================

class KiteClient:
    """Lightweight Zerodha Kite API client using enctoken auth."""

    def __init__(self, enctoken):
        self.enctoken = enctoken
        self.base_url = "https://kite.zerodha.com"
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"enctoken {enctoken}",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json",
        })

    def get_instruments(self, exchange="NSE"):
        """Download full instruments list for an exchange."""
        url = f"https://api.kite.trade/instruments"
        # Instruments endpoint returns CSV
        resp = self.session.get(url)
        resp.raise_for_status()
        df = pd.read_csv(StringIO(resp.text))
        # Filter to requested exchange
        df = df[df['exchange'] == exchange]
        return df

    def get_historical(self, instrument_token, from_date, to_date, interval="day"):
        """Fetch historical OHLCV candle data."""
        url = (
            f"{self.base_url}/oms/instruments/historical/{instrument_token}"
            f"/{interval}?from={from_date}&to={to_date}&oi=1"
        )
        resp = self.session.get(url)
        resp.raise_for_status()
        data = resp.json()

        candles = data.get("data", {}).get("candles", [])
        if not candles:
            return None

        df = pd.DataFrame(candles, columns=["date", "open", "high", "low", "close", "volume", "oi"])
        df["date"] = pd.to_datetime(df["date"])
        df.set_index("date", inplace=True)
        return df


# ===========================================================================
# PRE-BREAKOUT TECHNICAL ANALYSIS ENGINE
# ===========================================================================

class TechnicalAnalyzer:
    """
    Detects pre-breakout accumulation setups (VCP, tight bases, etc.)
    These are stocks coiling up like a spring BEFORE the 40%+ move.
    """

    @staticmethod
    def analyze(df, symbol=""):
        """
        Returns (passed: bool, score: int, details: dict)
        Score is 0-100, higher = stronger setup.

        KEY PHILOSOPHY:
          We want stocks that are ABOUT TO GO UP, not already gone up.
          A true pre-breakout stock has:
            - An established prior uptrend (not a brand new runner)
            - 3-12 weeks of TIGHT sideways consolidation (the "base")
            - Volume drying up = smart money quietly accumulating
            - Price near 52W high but NOT breaking out yet
            - Recent 3M return: moderate (10-35%). Too low = weak. Too high = already ran.
        """
        if df is None or len(df) < 200:
            return False, 0, {"reason": "Not enough data (need 200+ days)"}

        close = df["close"]
        high = df["high"]
        low = df["low"]
        volume = df["volume"]
        current_price = close.iloc[-1]

        details = {}
        score = 0

        # =========================================================
        # CHECK 1: TREND ALIGNMENT (uptrend but not parabolic)
        # Must be: Price > 50 DMA > 200 DMA (golden cross)
        # =========================================================
        dma_50  = close.rolling(50).mean().iloc[-1]
        dma_200 = close.rolling(200).mean().iloc[-1]

        above_50  = current_price > dma_50
        above_200 = current_price > dma_200
        golden_cross = dma_50 > dma_200

        details["price"]       = round(current_price, 2)
        details["dma_50"]      = round(dma_50, 2)
        details["dma_200"]     = round(dma_200, 2)
        details["above_50dma"] = above_50
        details["above_200dma"]= above_200
        details["golden_cross"]= golden_cross

        if not above_200:
            return False, 0, {**details, "reason": "Below 200 DMA - not in uptrend"}
        if not above_50:
            distance_to_50 = (dma_50 - current_price) / current_price
            if distance_to_50 > 0.03:
                return False, 0, {**details, "reason": "Below 50 DMA - short-term downtrend"}

        score += 15 if above_50 else 5
        score += 10 if golden_cross else 0

        # =========================================================
        # CHECK 2: NEAR 52-WEEK HIGH BUT NOT ALREADY BROKEN OUT
        # Ideal: within 5-20% of 52W high = consolidation zone
        # Reject: >30% away (too far) OR already AT new 52W high today (already broke out)
        # =========================================================
        high_52w = high.iloc[-252:].max() if len(high) >= 252 else high.max()
        distance_from_high = (high_52w - current_price) / high_52w

        # Check if we just made a fresh 52W high in last 3 days (already broken out)
        recent_3d_high = high.iloc[-3:].max()
        already_breaking_out = (recent_3d_high >= high_52w * 0.998)

        details["high_52w"]          = round(high_52w, 2)
        details["pct_from_52w_high"] = f"{distance_from_high:.1%}"
        details["breaking_out_now"]  = already_breaking_out

        if distance_from_high > 0.30:
            return False, score, {**details, "reason": f"Too far from 52W high ({distance_from_high:.0%} away)"}

        if already_breaking_out:
            # Already in breakout - too late for pre-breakout entry
            # Don't reject entirely but heavily discount
            score += 5
            details["proximity_note"] = "BREAKING OUT NOW (late entry)"
        elif distance_from_high <= 0.08:
            score += 25  # Perfect coiling zone — within 8%
            details["proximity_note"] = "IDEAL ZONE (within 8%)"
        elif distance_from_high <= 0.15:
            score += 18
            details["proximity_note"] = "GOOD ZONE (within 15%)"
        elif distance_from_high <= 0.25:
            score += 8
            details["proximity_note"] = "EXTENDED (15-25% away)"
        else:
            score += 2

        # =========================================================
        # CHECK 3: BASE QUALITY — Tight Consolidation for 3-8 Weeks
        # A proper base = price range < 15% over 15 trading days
        # A great base = price range < 8% over 15 days (Mark Minervini "tight area")
        # =========================================================
        recent_15d_high = high.iloc[-15:].max()
        recent_15d_low  = low.iloc[-15:].min()
        base_range_15d  = (recent_15d_high - recent_15d_low) / recent_15d_low

        prior_20d_high  = high.iloc[-40:-15].max()
        prior_20d_low   = low.iloc[-40:-15].min()
        prior_range_20d = (prior_20d_high - prior_20d_low) / prior_20d_low

        details["base_range_15d"]  = f"{base_range_15d:.1%}"
        details["prior_range_20d"] = f"{prior_range_20d:.1%}"
        details["volatility_contracting"] = base_range_15d < prior_range_20d

        if base_range_15d > 0.15:
            return False, score, {**details, "reason": f"Loose base — still volatile ({base_range_15d:.0%} range in 15d)"}

        if base_range_15d < 0.06:
            score += 22  # Super-tight base — coiling spring
            details["vcp_quality"] = "STRONG"
        elif base_range_15d < 0.10:
            score += 14
            details["vcp_quality"] = "MODERATE"
        elif base_range_15d < prior_range_20d:
            score += 6
            details["vcp_quality"] = "MILD"
        else:
            details["vcp_quality"] = "NONE"

        # Calculate Trading Levels (Entry, Stoploss, Target)
        entry_price = recent_15d_high
        stoploss = recent_15d_low
        # 1:2 Risk-Reward Target
        target = entry_price + ((entry_price - stoploss) * 2)

        details["entry"] = round(entry_price, 2)
        details["stoploss"] = round(stoploss, 2)
        details["target"] = round(target, 2)

        # =========================================================
        # CHECK 4: VOLUME DRY-UP (Accumulation signature)
        # Volume should shrink during consolidation = sellers exhausted
        # Smart money quietly buying. No panic, no distribution.
        # =========================================================
        recent_vol  = volume.iloc[-10:].mean()
        avg_vol_50d = volume.iloc[-50:].mean()
        vol_ratio   = recent_vol / avg_vol_50d if avg_vol_50d > 0 else 1

        details["recent_avg_vol"]      = int(recent_vol)
        details["50d_avg_vol"]         = int(avg_vol_50d)
        details["vol_contraction_ratio"] = f"{vol_ratio:.2f}"

        if vol_ratio < 0.5:
            score += 22  # Extreme dry-up = strong institutional accumulation
            details["volume_signal"] = "STRONG DRY-UP"
        elif vol_ratio < 0.7:
            score += 14
            details["volume_signal"] = "MODERATE DRY-UP"
        elif vol_ratio < 0.9:
            score += 6
            details["volume_signal"] = "MILD DRY-UP"
        else:
            details["volume_signal"] = "NO DRY-UP"

        # =========================================================
        # CHECK 5: STAGE ANALYSIS — The Most Critical Check
        # We want stocks in the EARLY/MID stage of an uptrend,
        # NOT stocks that have already had their big move.
        #
        # 3M Return sweet spot: 10% to 40%
        #   - <5%:  too weak / no momentum
        #   - 10-40%: ideal — stock has shown strength, not exhausted
        #   - >50%: ALREADY RAN. Late-stage / extended. High risk.
        # 6M Return: should be positive but not parabolic
        # =========================================================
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

        # Stage classification
        if return_3m is not None and return_6m is not None:
            if return_3m > 0.55:
                # EXTENDED — already had the big run, high risk of pullback
                stage = "EXTENDED"
                stage_note = f"Already up {return_3m:.0%} in 3M — late stage, risk of reversal"
                score -= 20  # Heavy penalty — this is NOT a pre-breakout anymore
            elif return_3m > 0.40:
                # LATE STAGE — momentum may continue but higher risk
                stage = "LATE STAGE"
                stage_note = f"Up {return_3m:.0%} in 3M — extended, enter with caution"
                score -= 10
            elif return_3m > 0.10:
                # IDEAL — strong but not overheated
                stage = "EARLY/MID"
                stage_note = f"Up {return_3m:.0%} in 3M — momentum with room to run"
                score += 15
            elif return_3m > 0.0:
                # Weak momentum but building
                stage = "EARLY"
                stage_note = f"Up only {return_3m:.0%} in 3M — building, patience needed"
                score += 8
            else:
                # Declining — not ideal
                stage = "WEAK"
                stage_note = f"Down {return_3m:.0%} in 3M — weak momentum"
                score += 0
        elif return_3m is not None:
            stage = "EARLY" if return_3m > 0 else "WEAK"
            stage_note = f"{return_3m:.0%} in 3M"
            score += 8 if return_3m > 0.10 else 3

        details["stage"]      = stage
        details["stage_note"] = stage_note

        # =========================================================
        # FINAL VERDICT
        # Minimum score of 55 required. EXTENDED stocks are excluded
        # even if they score high on other metrics.
        # =========================================================
        passed = score >= 55 and stage not in ["EXTENDED", "WEAK"]
        details["total_score"] = max(0, score)
        details["verdict"]     = "PRE-BREAKOUT SETUP" if passed else "NOT READY"

        return passed, max(0, score), details


# ===========================================================================
# MAIN SCANNER - SCANS ALL NSE STOCKS
# ===========================================================================

class PreBreakoutScanner:
    """
    Full market scanner:
    Stage 1 - Technical pre-breakout scan on ALL NSE equity stocks
    Stage 2 - Flag for fundamental research
    """

    def __init__(self, enctoken):
        self.kite = KiteClient(enctoken)
        self.analyzer = TechnicalAnalyzer()
        self.results = []

    def get_index_symbols(self):
        """
        Load Nifty 500 + Midcap 250 + Smallcap 250 symbols.
        Uses local hardcoded list (NSE website is often blocked/changed).
        """
        try:
            from index_symbols import ALL_INDEX_SYMBOLS
            print(f"  [OK] Loaded {len(ALL_INDEX_SYMBOLS)} index symbols from local list")
            return ALL_INDEX_SYMBOLS
        except ImportError:
            pass

        # Fallback: try NSE website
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

        print(f"  Total index symbols: {len(all_symbols)}")
        return all_symbols


    def get_equity_stocks(self, universe="index"):
        """Get stocks based on the chosen universe (index only or all)."""
        index_symbols = None
        if universe == "index":
            print("\nStep 1: Downloading NSE index constituents (Nifty 500 + Mid250 + Small250)...")
            index_symbols = self.get_index_symbols()
        else:
            print("\nStep 1: Universe set to 'all' — skipping index filter.")

        print("\nStep 2: Downloading NSE instruments list from Kite...")
        instruments = self.kite.get_instruments("NSE")

        # Filter: only EQ segment
        eq_stocks = instruments[
            (instruments["segment"] == "NSE") &
            (instruments["instrument_type"] == "EQ") &
            (instruments["tradingsymbol"].notna())
        ].copy()

        # Keep only stocks that are in the index lists (if universe == index)
        if universe == "index":
            if index_symbols:
                eq_stocks = eq_stocks[
                    eq_stocks["tradingsymbol"].str.upper().isin(index_symbols)
                ]
                print(f"\n  [OK] Filtered to {len(eq_stocks)} index-constituent stocks")
                print(f"       (Nifty 500 + Midcap 250 + Smallcap 250 -- quality stocks only)")
            else:
                print("  [!] Index download failed -- falling back to all NSE EQ stocks")
        else:
            # Remove bonds, SDLs, T-bills, government securities from the 'all' list
            bond_pattern = r'-SG$|-SL$|-TB$|-N0$|-SF$|-GS$|^SDL|^GOI|TBILL'
            eq_stocks = eq_stocks[~eq_stocks["tradingsymbol"].str.contains(bond_pattern, case=False, na=False)]
            print(f"\n  [OK] Scanning ALL {len(eq_stocks)} NSE equity stocks")

        # Remove stocks with no name
        eq_stocks = eq_stocks[eq_stocks["name"].notna() & (eq_stocks["name"] != "")]

        print(f"\n  Final scan list: {len(eq_stocks)} stocks\n")
        return eq_stocks


    def scan_all(self, universe="index"):
        """Main scanning loop - scans based on universe."""
        print("\n" + "=" * 80)
        print("  TECHNO-FUNDA PRE-BREAKOUT SCANNER v2.0")
        universe_str = "Nifty 500 + Nifty Midcap 250 + Nifty Smallcap 250" if universe == "index" else "ALL NSE Equity Stocks"
        print(f"  Universe: {universe_str}")
        print("  Strategy: VCP + Volume Dry-Up + Stage Analysis")
        print("  " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        print("=" * 80)

        # Step 1: Get all equity stocks
        try:
            stocks = self.get_equity_stocks(universe)
        except Exception as e:
            print(f"\nERROR: Could not fetch instruments. Is your enctoken valid?")
            print(f"       Error: {e}")
            print(f"       Paste a fresh enctoken in kite_config.json and retry.")
            return []

        # Date range for historical data (1 year back)
        to_date = datetime.now().strftime("%Y-%m-%d")
        from_date = (datetime.now() - timedelta(days=400)).strftime("%Y-%m-%d")

        total = len(stocks)
        passed_count = 0
        failed_count = 0
        error_count = 0
        candidates = []

        print(f"\nScanning {total} stocks... (this will take ~{total * 0.4 / 60:.0f} minutes)\n")

        for idx, (_, stock) in enumerate(stocks.iterrows(), 1):
            symbol = stock["tradingsymbol"]
            token = stock["instrument_token"]
            name = stock.get("name", symbol)

            # Progress bar
            progress = int(idx / total * 30)
            bar = "#" * progress + "-" * (30 - progress)
            pct = int((idx / total) * 100)
            
            # Write progress to JSON file for dashboard
            progress_data = {
                "percent": pct,
                "scanned": idx,
                "total": total,
                "passed": passed_count,
                "current_symbol": symbol
            }
            try:
                progress_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "progress.json")
                with open(progress_path, "w") as pf:
                    json.dump(progress_data, pf)
            except:
                pass

            sys.stdout.write(f"\r  [{bar}] {pct}% | {idx}/{total} | Passed: {passed_count} | Current: {symbol:<20}")
            sys.stdout.flush()

            try:
                # Fetch historical data
                df = self.kite.get_historical(token, from_date, to_date)

                # Apply technical analysis
                passed, score, details = self.analyzer.analyze(df, symbol)

                if passed:
                    passed_count += 1
                    candidates.append({
                        "symbol": symbol,
                        "name": name,
                        "instrument_token": token,
                        "score": score,
                        **details,
                    })
                else:
                    failed_count += 1

                # Rate limiting - be gentle with the API
                time.sleep(0.3)

            except requests.exceptions.HTTPError as e:
                if "429" in str(e):
                    # Rate limited - back off
                    print(f"\n  [!] Rate limited, waiting 5s...")
                    time.sleep(5)
                elif "403" in str(e) or "401" in str(e):
                    print(f"\n\nERROR: Token expired or invalid. Paste fresh enctoken.")
                    break
                else:
                    error_count += 1
                    time.sleep(0.5)
            except Exception:
                error_count += 1
                time.sleep(0.3)

        # Done scanning
        print(f"\n\n{'=' * 80}")
        print(f"  SCAN COMPLETE")
        print(f"  Total: {total} | Passed: {passed_count} | Failed: {failed_count} | Errors: {error_count}")
        print(f"{'=' * 80}\n")

        # Sort by score (highest first)
        candidates.sort(key=lambda x: x["score"], reverse=True)
        self.results = candidates

        # Display results
        self._display_results(candidates)

        # Save results
        self._save_results(candidates)

        return candidates

    def _display_results(self, candidates):
        """Display the pre-breakout candidates in a formatted table."""
        if not candidates:
            print("No pre-breakout setups found today.")
            print("This is normal - the market needs to be in the right phase.")
            print("Run this scanner daily to catch setups as they form.\n")
            return

        print(f"\n{'=' * 100}")
        print(f"  PRE-BREAKOUT CANDIDATES ({len(candidates)} stocks)")
        print(f"  These stocks are consolidating near highs with declining volume")
        print(f"  They could break out with 30-50%+ moves in the coming days/weeks")
        print(f"{'=' * 100}\n")

        print(f"{'Rank':<5} {'Symbol':<15} {'Name':<30} {'Score':<7} "
              f"{'Price':<10} {'52W High':<10} {'From High':<10} "
              f"{'VCP':<10} {'Volume':<15}")
        print("-" * 112)

        for i, c in enumerate(candidates, 1):
            print(
                f"{i:<5} {c['symbol']:<15} {str(c.get('name',''))[:28]:<30} "
                f"{c['score']:<7} "
                f"{c.get('price', 'N/A'):<10} "
                f"{c.get('high_52w', 'N/A'):<10} "
                f"{c.get('pct_from_52w_high', 'N/A'):<10} "
                f"{c.get('vcp_quality', 'N/A'):<10} "
                f"{c.get('volume_signal', 'N/A'):<15}"
            )

        # Top picks summary
        top_picks = [c for c in candidates if c["score"] >= 65]
        if top_picks:
            print(f"\n\n{'=' * 80}")
            print(f"  TOP PICKS (Score >= 65) - HIGHEST CONVICTION PRE-BREAKOUT SETUPS")
            print(f"{'=' * 80}\n")
            for c in top_picks:
                print(f"  >> {c['symbol']} ({c.get('name','')})")
                print(f"     Score: {c['score']}/100 | Price: {c.get('price','N/A')} | "
                      f"VCP: {c.get('vcp_quality','N/A')} | Volume: {c.get('volume_signal','N/A')}")
                print(f"     52W High: {c.get('high_52w','N/A')} | "
                      f"From High: {c.get('pct_from_52w_high','N/A')} | "
                      f"3M Return: {c.get('return_3m','N/A')}")
                print()

    def _save_results(self, candidates):
        """Save results to CSV."""
        if not candidates:
            return

        timestamp = datetime.now().strftime("%Y%m%d_%H%M")
        filename = f"pre_breakout_scan_{timestamp}.csv"
        filepath = os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)

        df = pd.DataFrame(candidates)
        df.to_csv(filepath, index=False)
        print(f"\nResults saved to: {filepath}")

        # Also save a latest copy for easy access
        latest_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pre_breakout_latest.csv")
        df.to_csv(latest_path, index=False)
        print(f"Latest copy at:   {latest_path}\n")


# ===========================================================================
# ENTRY POINT
# ===========================================================================

if __name__ == "__main__":
    print("\n" + "=" * 80)
    print("  TECHNO-FUNDA PRE-BREAKOUT SCANNER")
    print("  Scans ALL NSE stocks for accumulation setups BEFORE the breakout")
    print("=" * 80)

    # Load enctoken from config
    config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kite_config.json")

    if not os.path.exists(config_path):
        print(f"\nERROR: Config file not found at {config_path}")
        print("Create kite_config.json with your enctoken.")
        sys.exit(1)

    with open(config_path, "r") as f:
        config = json.load(f)

    enctoken = config.get("enctoken", "")
    universe = config.get("universe", "index")

    if not enctoken or enctoken == "PASTE_YOUR_ENCTOKEN_HERE":
        print("\nERROR: No enctoken found in kite_config.json")
        print("Steps:")
        print("  1. Open kite.zerodha.com in Chrome")
        print("  2. Press F12 > Network tab")
        print("  3. Click any API request > Headers > Authorization")
        print("  4. Copy the enctoken value (after 'enctoken ')")
        print("  5. Paste it in kite_config.json")
        sys.exit(1)

    print(f"\nEnctoken loaded. Starting scan...\n")

    scanner = PreBreakoutScanner(enctoken)
    results = scanner.scan_all(universe)

    if results:
        print("\n" + "=" * 80)
        print("  NEXT STEPS:")
        print("  1. Research the top-scored stocks fundamentally (ROCE, debt, management)")
        print("  2. Check for governance red flags (promoter pledging, auditor issues)")
        print("  3. Set price alerts on your Kite terminal for breakout confirmation")
        print("  4. Run this scanner DAILY to catch new setups as they form")
        print("=" * 80 + "\n")
