"""
Put-Call Parity Automation Tool - Indian Options Market
=======================================================
Yeh script tumhe help karega:
1. Mispricing detect karna (arbitrage opportunities)
2. Synthetic positions suggest karna
3. Expected move calculate karna
4. Position conversion suggestions dena

Formula: C - P = S - X * exp(-rT)  OR  C - P = F - X (futures ke saath)
"""

import math
from datetime import datetime, timedelta

# ============================================================
# CONFIGURATION - Yeh values tum daily update karoge
# ============================================================

# Current Market Data (Example: Nifty 27 May 2025 expiry)
SPOT_PRICE = 24800          # Nifty spot price
FUTURES_PRICE = 24850       # Nifty futures price (near month)
RISK_FREE_RATE = 0.065      # 6.5% (India mein current RBI repo rate approx)
EXPIRY_DATE = "2025-05-29"  # Thursday expiry
TODAY_DATE = "2025-05-26"   # Monday (trade day)

# Option Chain Data - (Strike, Call LTP, Put LTP, Call IV, Put IV)
# Yeh data tum Sensibull/Opstra se daily copy karoge
OPTION_CHAIN = [
    {"strike": 24400, "call_ltp": 480, "put_ltp": 35,  "call_iv": 14.2, "put_iv": 15.8},
    {"strike": 24500, "call_ltp": 400, "put_ltp": 55,  "call_iv": 13.8, "put_iv": 15.2},
    {"strike": 24600, "call_ltp": 320, "put_ltp": 78,  "call_iv": 13.5, "put_iv": 14.8},
    {"strike": 24700, "call_ltp": 250, "put_ltp": 110, "call_iv": 13.2, "put_iv": 14.5},
    {"strike": 24800, "call_ltp": 190, "put_ltp": 150, "call_iv": 13.0, "put_iv": 14.0},
    {"strike": 24900, "call_ltp": 140, "put_ltp": 200, "call_iv": 13.3, "put_iv": 13.8},
    {"strike": 25000, "call_ltp": 100, "put_ltp": 260, "call_iv": 13.5, "put_iv": 13.5},
    {"strike": 25100, "call_ltp": 70,  "put_ltp": 330, "call_iv": 13.8, "put_iv": 13.2},
    {"strike": 25200, "call_ltp": 45,  "put_ltp": 405, "call_iv": 14.0, "put_iv": 13.0},
]

# Lot size
NIFTY_LOT_SIZE = 25
BANKNIFTY_LOT_SIZE = 15

LOT_SIZE = NIFTY_LOT_SIZE  # Change based on what you're trading


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def days_to_expiry(today_str, expiry_str):
    """Calculate days to expiry"""
    today = datetime.strptime(today_str, "%Y-%m-%d")
    expiry = datetime.strptime(expiry_str, "%Y-%m-%d")
    delta = (expiry - today).days
    return max(delta, 1)  # minimum 1 day


def time_to_expiry_years(days):
    """Convert days to years fraction"""
    return days / 365.0


# ============================================================
# 1. PUT-CALL PARITY CHECK - MISPRICING DETECTION
# ============================================================

def check_put_call_parity():
    """
    Check karo ki options sahi price pe hain ya nahi
    Formula: C - P should equal F - X (using futures)
    Agar difference zyada hai → mispricing hai
    """
    print("=" * 70)
    print("1. PUT-CALL PARITY CHECK — MISPRICING DETECTION")
    print("=" * 70)
    print(f"\n   Spot: {SPOT_PRICE} | Futures: {FUTURES_PRICE} | Expiry: {EXPIRY_DATE}")
    print(f"   Days to Expiry: {days_to_expiry(TODAY_DATE, EXPIRY_DATE)}")
    print()
    print(f"   {'Strike':<10}{'C-P':<10}{'F-X':<10}{'Diff':<10}{'Diff(₹/lot)':<15}{'Status'}")
    print(f"   {'-'*65}")
    
    mispricings = []
    
    for option in OPTION_CHAIN:
        strike = option["strike"]
        call = option["call_ltp"]
        put = option["put_ltp"]
        
        # Actual difference from market
        actual_diff = call - put
        
        # Theoretical difference (using futures)
        theoretical_diff = FUTURES_PRICE - strike
        
        # Mispricing
        mispricing = actual_diff - theoretical_diff
        mispricing_per_lot = mispricing * LOT_SIZE
        
        # Status
        threshold = 5  # ₹5 se zyada diff = potential mispricing
        if abs(mispricing) > threshold:
            status = "⚠️  MISPRICED"
            mispricings.append({
                "strike": strike,
                "mispricing": mispricing,
                "mispricing_per_lot": mispricing_per_lot
            })
        else:
            status = "✅ Fair"
        
        print(f"   {strike:<10}{actual_diff:<10.1f}{theoretical_diff:<10.1f}{mispricing:<10.1f}₹{mispricing_per_lot:<12.0f}{status}")
    
    print()
    if mispricings:
        print("   🔔 MISPRICING OPPORTUNITIES FOUND:")
        print()
        for m in mispricings:
            if m["mispricing"] > 0:
                print(f"   Strike {m['strike']}: Call OVERPRICED by ₹{m['mispricing']:.1f}")
                print(f"   → Action: SELL Call + BUY Put + BUY Futures")
                print(f"   → Profit per lot: ₹{abs(m['mispricing_per_lot']):.0f} (before charges)")
            else:
                print(f"   Strike {m['strike']}: Put OVERPRICED by ₹{abs(m['mispricing']):.1f}")
                print(f"   → Action: BUY Call + SELL Put + SELL Futures")
                print(f"   → Profit per lot: ₹{abs(m['mispricing_per_lot']):.0f} (before charges)")
            print()
    else:
        print("   ✅ Sab strikes fairly priced hain. Koi major mispricing nahi.")
    
    print()
    return mispricings


# ============================================================
# 2. EXPECTED MOVE CALCULATOR
# ============================================================

def calculate_expected_move():
    """
    IV se expected move calculate karo
    Daily Move = Spot × IV / √252
    Weekly Move = Daily Move × √5
    """
    print("=" * 70)
    print("2. EXPECTED MOVE CALCULATOR (IV Based)")
    print("=" * 70)
    
    days = days_to_expiry(TODAY_DATE, EXPIRY_DATE)
    
    # ATM IV use karo (closest to spot)
    atm_option = min(OPTION_CHAIN, key=lambda x: abs(x["strike"] - SPOT_PRICE))
    atm_iv = (atm_option["call_iv"] + atm_option["put_iv"]) / 2  # Average of call & put IV
    
    # Calculate moves
    annual_vol = atm_iv / 100
    daily_move = SPOT_PRICE * annual_vol / math.sqrt(252)
    weekly_move = daily_move * math.sqrt(5)
    move_till_expiry = daily_move * math.sqrt(days)
    
    # 1 SD and 2 SD ranges
    range_1sd_low = SPOT_PRICE - move_till_expiry
    range_1sd_high = SPOT_PRICE + move_till_expiry
    range_2sd_low = SPOT_PRICE - (2 * move_till_expiry)
    range_2sd_high = SPOT_PRICE + (2 * move_till_expiry)
    
    print(f"\n   ATM Strike: {atm_option['strike']} | ATM IV: {atm_iv:.1f}%")
    print(f"   Days to Expiry: {days}")
    print()
    print(f"   📊 EXPECTED MOVES:")
    print(f"   {'─' * 50}")
    print(f"   Daily Expected Move:      ±{daily_move:.0f} points")
    print(f"   Weekly Expected Move:     ±{weekly_move:.0f} points")
    print(f"   Till Expiry Move:         ±{move_till_expiry:.0f} points")
    print()
    print(f"   📍 EXPECTED RANGES (till expiry):")
    print(f"   {'─' * 50}")
    print(f"   1 SD Range (68% prob):    {range_1sd_low:.0f} — {range_1sd_high:.0f}")
    print(f"   2 SD Range (95% prob):    {range_2sd_low:.0f} — {range_2sd_high:.0f}")
    print()
    print(f"   💡 TRADING DECISION:")
    print(f"   {'─' * 50}")
    print(f"   Market ki implied range: ±{move_till_expiry:.0f} points")
    print(f"   ")
    print(f"   → Agar TUMHARI regression range < ±{move_till_expiry:.0f} → Vol OVERPRICED → SELL options")
    print(f"   → Agar TUMHARI regression range > ±{move_till_expiry:.0f} → Vol UNDERPRICED → BUY options")
    print()
    
    return {
        "daily_move": daily_move,
        "weekly_move": weekly_move,
        "expiry_move": move_till_expiry,
        "atm_iv": atm_iv,
        "range_1sd": (range_1sd_low, range_1sd_high),
        "range_2sd": (range_2sd_low, range_2sd_high)
    }


# ============================================================
# 3. SYNTHETIC POSITION SUGGESTIONS
# ============================================================

def synthetic_positions():
    """
    Put-Call Parity se synthetic positions suggest karo
    Useful jab:
    - Kisi option mein liquidity kam ho
    - Position convert karna ho bina close kiye
    """
    print("=" * 70)
    print("3. SYNTHETIC POSITION SUGGESTIONS")
    print("=" * 70)
    print()
    print("   Put-Call Parity: C - P = F - X")
    print("   Isse hum koi bhi position synthetically bana sakte hain:")
    print()
    print(f"   {'─' * 60}")
    print(f"   {'Chahiye':<25}{'Kaise Banao (Synthetic)':<40}")
    print(f"   {'─' * 60}")
    print(f"   {'Long Call':<25}{'Long Put + Long Futures':<40}")
    print(f"   {'Short Call':<25}{'Short Put + Short Futures':<40}")
    print(f"   {'Long Put':<25}{'Long Call + Short Futures':<40}")
    print(f"   {'Short Put':<25}{'Short Call + Long Futures':<40}")
    print(f"   {'Long Futures':<25}{'Long Call + Short Put (same strike)':<40}")
    print(f"   {'Short Futures':<25}{'Short Call + Long Put (same strike)':<40}")
    print(f"   {'─' * 60}")
    print()
    
    # Real example with current data
    atm_option = min(OPTION_CHAIN, key=lambda x: abs(x["strike"] - SPOT_PRICE))
    strike = atm_option["strike"]
    call = atm_option["call_ltp"]
    put = atm_option["put_ltp"]
    
    print(f"   📌 REAL EXAMPLE (Strike {strike}):")
    print(f"   {'─' * 60}")
    print(f"   Call = ₹{call} | Put = ₹{put}")
    print()
    print(f"   Scenario 1: Tumhe Long Futures chahiye par margin nahi hai")
    print(f"   → Buy {strike} CE (₹{call}) + Sell {strike} PE (₹{put})")
    print(f"   → Net cost: ₹{call - put} × {LOT_SIZE} = ₹{(call - put) * LOT_SIZE}")
    print(f"   → Yeh exactly Futures jaisa behave karega!")
    print()
    print(f"   Scenario 2: Tumhare paas Long {strike} CE hai, bearish ho gaye")
    print(f"   → Add: Short Futures")
    print(f"   → Ab tumhari position = Long {strike} PE (synthetic)")
    print(f"   → Direction change ho gaya bina CE close kiye!")
    print()
    print(f"   Scenario 3: {strike} PE mein liquidity kam hai (wide spread)")
    print(f"   → Instead of buying PE directly:")
    print(f"   → Buy {strike} CE (₹{call}) + Short Futures")
    print(f"   → Same payoff milega better execution ke saath!")
    print()


# ============================================================
# 4. THETA vs GAMMA RISK ANALYSIS (from BSM PDE)
# ============================================================

def theta_gamma_analysis():
    """
    BSM PDE: (1/2)σ²S²Γ + θ = 0
    Check karo ki tumhara trade safe hai ya nahi
    """
    print("=" * 70)
    print("4. THETA vs GAMMA RISK ANALYSIS")
    print("=" * 70)
    print()
    print("   BSM PDE: (1/2)σ²S²Γ + θ = 0")
    print("   Matlab: Theta income = Gamma risk (zero-sum game)")
    print()
    
    days = days_to_expiry(TODAY_DATE, EXPIRY_DATE)
    atm_option = min(OPTION_CHAIN, key=lambda x: abs(x["strike"] - SPOT_PRICE))
    atm_iv = (atm_option["call_iv"] + atm_option["put_iv"]) / 200  # decimal
    
    # Approximate Gamma for ATM option
    T = time_to_expiry_years(days)
    sqrt_T = math.sqrt(T)
    
    # n(d1) for ATM ≈ 0.3989 (standard normal PDF at 0)
    n_d1 = 0.3989
    
    # Gamma ≈ n(d1) / (S * σ * √T)
    gamma = n_d1 / (SPOT_PRICE * atm_iv * sqrt_T)
    
    # Theta ≈ -(S * σ * n(d1)) / (2√T) [simplified, time decay part only]
    theta_daily = -(SPOT_PRICE * atm_iv * n_d1) / (2 * sqrt_T * 365)
    
    # Expected daily move
    daily_move = SPOT_PRICE * atm_iv / math.sqrt(252)
    
    # Gamma P&L for various moves
    print(f"   ATM IV: {atm_iv*100:.1f}% | Gamma: {gamma:.6f} | Theta: ₹{theta_daily:.1f}/day")
    print(f"   Expected Daily Move: ±{daily_move:.0f} points")
    print()
    print(f"   📊 SHORT OPTION POSITION (1 lot sold) - RISK TABLE:")
    print(f"   {'─' * 60}")
    print(f"   {'Nifty Move':<15}{'Gamma Loss':<18}{'Theta Gain':<18}{'Net P&L'}")
    print(f"   {'─' * 60}")
    
    moves = [50, 100, 150, 200, 300, 500]
    theta_gain = abs(theta_daily) * LOT_SIZE
    
    for move in moves:
        gamma_loss = 0.5 * gamma * (move ** 2) * LOT_SIZE
        net = theta_gain - gamma_loss
        status = "✅" if net > 0 else "❌"
        print(f"   {move:<15}₹{gamma_loss:<15.0f}₹{theta_gain:<15.0f}₹{net:.0f} {status}")
    
    print(f"   {'─' * 60}")
    print()
    
    # Breakeven move
    breakeven_move = math.sqrt(2 * abs(theta_daily) / gamma)
    print(f"   ⚖️  BREAKEVEN MOVE: ±{breakeven_move:.0f} points")
    print(f"   → Agar Nifty {breakeven_move:.0f} se KAM move kare → Theta win (seller profit)")
    print(f"   → Agar Nifty {breakeven_move:.0f} se ZYADA move kare → Gamma win (seller loss)")
    print()
    print(f"   💡 DECISION:")
    print(f"   → Tumhari regression expected move: _____ (tum bharo)")
    print(f"   → Agar tumhara expected move < {breakeven_move:.0f} → SELL safe hai")
    print(f"   → Agar tumhara expected move > {breakeven_move:.0f} → SELL risky hai, BUY consider karo")
    print()


# ============================================================
# 5. IV SKEW ANALYSIS
# ============================================================

def iv_skew_analysis():
    """
    Different strikes pe IV different kyun hai
    Yeh skew trading opportunities dikhata hai
    """
    print("=" * 70)
    print("5. IV SKEW ANALYSIS")
    print("=" * 70)
    print()
    print(f"   {'Strike':<10}{'Call IV':<10}{'Put IV':<10}{'Avg IV':<10}{'Skew (Put-Call)':<15}{'Signal'}")
    print(f"   {'─' * 65}")
    
    for option in OPTION_CHAIN:
        skew = option["put_iv"] - option["call_iv"]
        
        if skew > 2:
            signal = "🔴 Fear (puts expensive)"
        elif skew < -1:
            signal = "🟢 Greed (calls expensive)"
        else:
            signal = "⚪ Normal"
        
        print(f"   {option['strike']:<10}{option['call_iv']:<10.1f}{option['put_iv']:<10.1f}"
              f"{(option['call_iv']+option['put_iv'])/2:<10.1f}{skew:<15.1f}{signal}")
    
    print()
    print(f"   💡 SKEW INTERPRETATION:")
    print(f"   → Put IV > Call IV (positive skew): Market mein downside fear hai")
    print(f"   → Call IV > Put IV (negative skew): Market mein upside greed hai")
    print(f"   → Agar skew bahut zyada ho: opposite side sell karna profitable ho sakta hai")
    print()


# ============================================================
# 6. COMPLETE TRADE RECOMMENDATION
# ============================================================

def trade_recommendation(expected_move_data):
    """
    Sab analysis combine karke final trade suggestion
    """
    print("=" * 70)
    print("6. MONDAY TRADE RECOMMENDATION")
    print("=" * 70)
    print()
    
    days = days_to_expiry(TODAY_DATE, EXPIRY_DATE)
    move = expected_move_data["expiry_move"]
    
    # Find strikes at 1SD boundaries
    lower_strike = SPOT_PRICE - move
    upper_strike = SPOT_PRICE + move
    
    # Round to nearest 100
    lower_strike = round(lower_strike / 100) * 100
    upper_strike = round(upper_strike / 100) * 100
    
    print(f"   📋 MARKET SNAPSHOT:")
    print(f"   {'─' * 50}")
    print(f"   Spot: {SPOT_PRICE} | Futures: {FUTURES_PRICE}")
    print(f"   ATM IV: {expected_move_data['atm_iv']:.1f}%")
    print(f"   Days to Expiry: {days}")
    print(f"   Expected Move: ±{move:.0f} points")
    print()
    print(f"   📌 SUGGESTED TRADES (based on IV analysis):")
    print(f"   {'─' * 50}")
    print()
    print(f"   TRADE 1: Short Strangle (if your range < market range)")
    print(f"   → Sell {lower_strike} PE + Sell {upper_strike} CE")
    print(f"   → Profit zone: {lower_strike} to {upper_strike}")
    print(f"   → Max profit: Premium collected")
    print(f"   → Stop loss: 2× premium collected")
    print()
    print(f"   TRADE 2: Iron Condor (safer version)")
    print(f"   → Sell {lower_strike} PE + Buy {lower_strike-100} PE")
    print(f"   → Sell {upper_strike} CE + Buy {upper_strike+100} CE")
    print(f"   → Limited risk, limited reward")
    print()
    print(f"   TRADE 3: Long Straddle (if your range > market range)")
    print(f"   → Buy {SPOT_PRICE} CE + Buy {SPOT_PRICE} PE")
    print(f"   → Need move > ±{move:.0f} to profit")
    print()
    print(f"   ⚠️  RISK MANAGEMENT:")
    print(f"   {'─' * 50}")
    print(f"   → Max position: 2-3 lots max for Nifty")
    print(f"   → Exit if loss > ₹{int(move * LOT_SIZE * 0.5)} per lot")
    print(f"   → Thursday 2 PM tak exit karo (gamma spike)")
    print(f"   → Event check: RBI/Fed/Results is week?")
    print()


# ============================================================
# MAIN - RUN ALL ANALYSIS
# ============================================================

if __name__ == "__main__":
    print()
    print("╔══════════════════════════════════════════════════════════════════════╗")
    print("║     PUT-CALL PARITY & OPTIONS ANALYSIS TOOL — INDIAN MARKET        ║")
    print("║     For: Nifty/BankNifty Options Trading                           ║")
    print("╚══════════════════════════════════════════════════════════════════════╝")
    print()
    print(f"   Date: {TODAY_DATE} | Expiry: {EXPIRY_DATE}")
    print(f"   Spot: {SPOT_PRICE} | Futures: {FUTURES_PRICE}")
    print(f"   Lot Size: {LOT_SIZE}")
    print()
    
    # Run all analysis
    mispricings = check_put_call_parity()
    expected_move_data = calculate_expected_move()
    synthetic_positions()
    theta_gamma_analysis()
    iv_skew_analysis()
    trade_recommendation(expected_move_data)
    
    print("=" * 70)
    print("   ✅ ANALYSIS COMPLETE!")
    print("   → Daily subah 9:00 AM pe yeh script run karo with fresh data")
    print("   → Sensibull/Opstra se option chain data copy karo")
    print("   → Apni regression range compare karo with expected move")
    print("   → Trade lo!")
    print("=" * 70)
