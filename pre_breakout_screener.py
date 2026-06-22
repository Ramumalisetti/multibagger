import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging

# Import the fundamental data and screener logic from the existing file
try:
    from multibagger_screener_v3_governance import NSE_FUNDAMENTALS_V3, EnhancedMultibaggerScreener
except ImportError:
    print("Error: Could not import NSE_FUNDAMENTALS_V3 from multibagger_screener_v3_governance.py")
    exit(1)

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)

class PreBreakoutScreener:
    def __init__(self, fundamental_db):
        self.fundamental_db = fundamental_db
        self.techno_funda_candidates = []
        
    def check_technical_setup(self, symbol):
        """
        Checks if a stock is in a pre-breakout accumulation phase:
        1. Price > 50 DMA and 200 DMA (Uptrend)
        2. Tight consolidation (Low volatility over last 15 days)
        3. Volume contraction (Recent volume < average volume, or very low)
        """
        yf_symbol = f"{symbol}.NS"
        try:
            # Fetch last 1 year of data to calculate 200 DMA, but we only strictly need about 250 days
            data = yf.download(yf_symbol, period="1y", progress=False)
            if len(data) < 200:
                return False, "Not enough data"
                
            # Flatten multi-index columns if present (yfinance sometimes returns multi-index)
            if isinstance(data.columns, pd.MultiIndex):
                data.columns = [col[0] for col in data.columns]
                
            close = data['Close']
            volume = data['Volume']
            
            current_price = close.iloc[-1]
            dma_50 = close.rolling(window=50).mean().iloc[-1]
            dma_200 = close.rolling(window=200).mean().iloc[-1]
            
            # Condition 1: Uptrend
            if not (current_price > dma_50 and current_price > dma_200):
                return False, "Not in long-term uptrend (Price < 50/200 DMA)"
                
            # Condition 2: Tight Consolidation (Last 15 days volatility)
            recent_15_days = close.iloc[-15:]
            high_15 = recent_15_days.max()
            low_15 = recent_15_days.min()
            consolidation_range = (high_15 - low_15) / low_15
            
            # We want the 15-day range to be relatively tight (e.g., less than 12%)
            if consolidation_range > 0.12:
                return False, f"Too volatile (Range: {consolidation_range:.1%})"
                
            # Condition 3: Volume Contraction
            recent_vol_avg = volume.iloc[-15:].mean()
            past_vol_avg = volume.iloc[-50:-15].mean()
            
            # We want recent volume to be drying up compared to the prior trend
            if recent_vol_avg > past_vol_avg * 1.5: # Allow some leniency, but shouldn't be massive distribution
                # Unless today is a huge volume spike (early accumulation)
                today_vol = volume.iloc[-1]
                if today_vol < past_vol_avg * 2:
                    return False, "High volume without breakout (Possible distribution)"
                    
            return True, f"VCP Setup: Range {consolidation_range:.1%}, Price > DMA50"
            
        except Exception as e:
            return False, f"Error fetching data: {str(e)}"
            
    def run_screener(self):
        print("\n" + "="*80)
        print("STAGE 1: SCANNING FOR PRE-BREAKOUT TECHNICAL SETUPS")
        print("="*80)
        
        technical_passes = []
        
        for symbol in self.fundamental_db.keys():
            print(f"Scanning {symbol}...")
            passed, reason = self.check_technical_setup(symbol)
            if passed:
                print(f"  [+] TECHNICAL PASS: {symbol} - {reason}")
                technical_passes.append(symbol)
            else:
                print(f"  [-] TECHNICAL FAIL: {symbol} - {reason}")
                
        print("\n" + "="*80)
        print(f"STAGE 2: FUNDAMENTAL & GOVERNANCE GATE ({len(technical_passes)} Candidates)")
        print("="*80)
        
        if not technical_passes:
            print("No stocks passed the technical pre-breakout screen today.")
            return
            
        # Temporarily filter the DB to only those that passed technicals
        filtered_db = {k: v for k, v in self.fundamental_db.items() if k in technical_passes}
        
        # Run the fundamental screener on the filtered list
        funda_screener = EnhancedMultibaggerScreener(filtered_db)
        candidates, excluded = funda_screener.apply_filters()
        
        print("\n" + "="*80)
        print("FINAL TECHNO-FUNDA MULTIBAGGERS (PRE-BREAKOUT + QUALITY)")
        print("="*80)
        
        if not candidates:
            print("None of the technically strong stocks passed the fundamental/governance gates.")
        else:
            print(f"Found {len(candidates)} Techno-Funda Multibagger candidates!")
            df = pd.DataFrame(candidates)
            display_cols = ['Ticker', 'Company', 'Sector', 'Governance Score', 'Filters Passed']
            print("\n" + df[display_cols].to_string(index=False) + "\n")
            
            # Save results
            output_file = 'techno_funda_pre_breakout.csv'
            df.to_csv(output_file, index=False)
            print(f"Results saved to: {output_file}")
            
if __name__ == "__main__":
    screener = PreBreakoutScreener(NSE_FUNDAMENTALS_V3)
    screener.run_screener()
