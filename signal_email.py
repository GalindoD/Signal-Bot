import smtplib
import os
from email.message import EmailMessage
from dotenv import load_dotenv, find_dotenv
import subprocess
import sys
import numpy as np
from datetime import datetime, timedelta
import pandas as pd
import logging


# This finds the .env file and loads the variables
load_dotenv(find_dotenv())


def install_package(package):
    subprocess.check_call([sys.executable, "-m", "pip", "install", package])

install_package("yfinance")   
install_package("TA-Lib")



import yfinance as yf
import talib



# Setup logging
logging.basicConfig(level=logging.INFO)


#DATA GATHERING

start_date = (datetime.now() - timedelta(days=2*365)).strftime('%Y-%m-%d')
def gatherdata(ticker, periodicity):
  data = yf.download(
      tickers = ticker,
      start=start_date,
      interval=periodicity,
      ignore_tz=True,
      auto_adjust=True)
  data_df = data.copy()
  data_df.columns = ["close", "high", "low", "open", "volume"]
  return data_df


# Calculate the bear, bull and neutral signal

def calculate_buy_line(df, fast_len=30, slow_len=60, atr_len=60, atr_mult=0.18):
    # 1. Calculate Moving Averages
    # Pine: emaFast = ema(close, emaFastLen)
    df['ema_fast'] = talib.EMA(df['close'], timeperiod=fast_len)

    # Pine: emaSlow = ema(close, emaSlowLen)
    df['ema_slow'] = talib.EMA(df['close'], timeperiod=slow_len)

    # Pine: emaDiff = emaFast - emaSlow
    df['ema_diff'] = df['ema_fast'] - df['ema_slow']

    # 2. Calculate ATR (Average True Range)
    # Pine: atr(emaMarginATRLen)
    # Note: talib.ATR requires High, Low, and Close
    df['atr'] = talib.ATR(df['high'], df['low'], df['close'], timeperiod=atr_len)

    # 3. Case Differentiation (Logic)
    # Define the margin threshold
    threshold = atr_mult * df['atr']

    # Pine: emaBull = emaDiff > emaMarginATRMult * atr
    condition_bull = df['ema_diff'] > threshold

    # Pine: emaBear = emaDiff < -emaMarginATRMult * atr
    condition_bear = df['ema_diff'] < -threshold

    # Create a 'trend' column to represent the state
    # 1 = Bull, -1 = Bear, 0 = Neutral
    #df['buy_trend'] = 0
    #df.loc[condition_bull, 'buy_trend'] = 1
    #df.loc[condition_bear, 'buy_trend'] = -1
    df['buy_trend'] = np.where(condition_bull, 1, np.where(condition_bear, -1, 0))

    # Define Position:
    # We map the trend, -1 to 0, so that it only entres on the upside and flat at downside
    df['position'] = df['buy_trend'].replace(-1, 0)

    return df


# Create Signal DF

def create_signal_df(df, ticker):
  df_transposed = df[["buy_trend"]].tail(7).T
  df_transposed = df_transposed.rename(index={'buy_trend': ticker})
  return df_transposed


#MAIN

rule1_tickers = ["AAPL", "AEM", "AGI", "ANET", "ASML", "AU", "AVGO", "AMZN",
                 "BRK-B",
                 "CRWD",
                 "DXCM", "EME", "FIX", "FN", "FNV", "FTNT", "GCT", 
                 "GFI", "GMED", 
                 "GOOG", "GRMN", "INTU", 
                 "ISRG", "MEDP", "META", "MPWR", "MSFT", "MU",
                 "NFLX", "NVDA", "OR", "PAYC", "RMD", "ROL", "SCCO", "TSM", "TW", 
                 "UI", "V", "VEEV", "WPM"
                 ]

index_tickers = ["QQQ", "VOO"]

crypto_alts = ["BTC-USD", 
               "SOL-USD", "SUI20947-USD", "HYPE32196-USD", "SLV", "PAXG-USD", 
               "URA", "COPX", "PPLT", "PALL", 
               "LIT"]

other_tickers = [
    "005930.KS", 
    "AAPL", "ABBV", "ADBE", "ADSK",  "AMAT", "AMD", "AMZN", "APH", "ARM",  "AXP", 
    "B", "BAP", "BAM", "BKNG", "BRK-B", "BSY", "BWXT", 
    "CAAP", "CART",  "COST", "CW", "CGNX",
    "EBAY", 
    "FICO","FISV", "FVRR", 
    "GLW", 
    "HD", "HEI", "HWM", 
    "IBKR", "INCY", "INTC",  
    "JNJ", 
    "KO", 
    "LITE", "LLY", "LRCX", "LULU", 
    "MA", "MCD", "MCK", "MDLZ", "MELI",   "MSCI",
    "NBIX",  "NOW",
    "OLLI", "ONON",  
    "PEP", "PG", "PLTR",  "PYPL", 
    "QBTS", "QCOM", 
    "RGTI",   "ROK",
    "SAP",  "SNDK",
    "TCEHY", "TGT", "TMUS", "TSLA",  
    "UBER",   
    "VIK",  "VZ", 
    "WMT", "WWD",  
    "ZTS"       
]

periodicity = "1d"

'''
def create_df(tickers):
  big_df = pd.DataFrame()
  for ticker in tickers:
    ticker_df = gatherdata(ticker, periodicity)
    df_result = calculate_buy_line(ticker_df)
    signal_df = create_signal_df(df_result, ticker)
    big_df = pd.concat([signal_df, big_df], axis=0)
    #big_df = big_df.iloc[:, 2:]
    unique_counts = big_df.apply(lambda x: x.dropna().nunique(), axis=1)
    big_df = big_df.loc[unique_counts.sort_values(ascending=False).index]
    emoji_map = {-1.0: '🔴', 0.0: '⚪', 1.0: '🟢'}
    big_df_emojified = big_df.replace(emoji_map).fillna('-')
    
  return big_df_emojified
'''


def create_df(tickers):
    signals = []
    
    for ticker in tickers:
        try:
            ticker_df = gatherdata(ticker, periodicity)
            df_result = calculate_buy_line(ticker_df)
            signal_df = create_signal_df(df_result, ticker)
            signals.append(signal_df)
        except Exception as e:
            print(f"Error fetching {ticker}: {e}")

    if not signals:
        return pd.DataFrame()

    # Combine all signal dataframes into one
    big_df = pd.concat(signals, axis=0)

    # Sort rows by number of unique signals
    unique_counts = big_df.apply(lambda x: x.dropna().nunique(), axis=1)
    big_df = big_df.loc[unique_counts.sort_values(ascending=False).index]

    # Slice columns ONCE after concatenation (if desired)
    if big_df.shape[1] > 2:
        big_df = big_df.iloc[:, 2:]

    # Map values to emojis
    emoji_map = {-1.0: '🔴', 0.0: '⚪', 1.0: '🟢'}
    big_df_emojified = big_df.replace(emoji_map).fillna('-')

    return big_df_emojified





index_df = create_df(index_tickers)
rule1_df = create_df(rule1_tickers)
crypto_df = create_df(crypto_alts)
  
def get_data(ticker_symbol):
    ticker = yf.Ticker(ticker_symbol)
    return ticker

def calculate_EPS(ticker):
    info = ticker.info
    EPS = info.get('trailingEps')
    return EPS

def calculate_GrowthRate(ticker):
    AnalystGrowth = ticker.growth_estimates["stockTrend"]["+1y"]
    income_stmt = ticker.financials
    net_income = income_stmt.loc[income_stmt.index.str.startswith("Net Income")].iloc[0]
    # TODO: simplify (might be doubling the next two sentences)
    each_year_metrics = income_stmt.loc[['Diluted EPS']] if 'Diluted EPS' in income_stmt.index else net_income
    eps_series = each_year_metrics.loc['Diluted EPS'].dropna().sort_index() if 'Diluted EPS' in each_year_metrics.index else net_income.dropna().sort_index()


    if len(eps_series) > 1:
        beginning_val = eps_series.iloc[0]
        ending_val = eps_series.iloc[-1]
        num_years = len(eps_series) - 1
        if beginning_val > 0:
            cagr = (ending_val / beginning_val) ** (1 / num_years) - 1
        else:
            cagr = (ending_val - beginning_val + abs(beginning_val) / abs(beginning_val) ) ** (1 / num_years) - 1


    GR = cagr
    if GR > 0.2:
        GR = 0.2

    GR = min(GR, AnalystGrowth)
    
    return GR

def calculate_PE(ticker, GR):
    info = ticker.info
    TPE = info.get('trailingPE')
    full_financials = ticker.financials
    
    eps_names = ["Diluted EPS", "Diluted EPS Available To Common", "Basic EPS",
             "Diluted EPS Available To Common Stockholders"]

    full_financials = full_financials.reset_index()

    # TODO: the try handles EPS,m if it is Diluted or Basic and if it doent appear, it skips it and uses the min between TPE and GR*2. The next task is to calculate the PE from the NetIncome and shares outsatanding.  

    if full_financials.index.isin(eps_names).any():
        try:
            annual_eps = ticker.financials.loc['Diluted EPS'].dropna()
        except:
            annual_eps = ticker.financials.loc['Basic EPS'].dropna()
    else:
        #annual_eps = ticker.earnings_history["epsActual"]
        annual_eps = float('nan')
    
    
    if np.isnan(annual_eps):
        avg_pe = float('nan')
        PE = min(TPE, GR*2*100)
    else:
        historical_pe_list = []
        for date, eps in annual_eps.items():
            price_history = ticker.history(start=date - pd.Timedelta(days=5), end=date + pd.Timedelta(days=5))
            if not price_history.empty:
                price = price_history['Close'].iloc[-1]
                pe = price / eps
                historical_pe_list.append({'Date': date.year, 'Close': price, 'EPS': eps, 'PE': pe})
    
        pe_df = pd.DataFrame(historical_pe_list)
        if not pe_df.empty:
            avg_pe = pe_df['PE'].mean()
        PE = min(TPE, avg_pe, GR*2*100)

    return PE

valuation_df = pd.DataFrame()

valuation_data = []

def calculate_valuations(rule1_tickers):    
    for ticker_symbol in rule1_tickers:
        ticker = get_data(ticker_symbol)
        EPS = calculate_EPS(ticker)
        GR = calculate_GrowthRate(ticker)
        PE = calculate_PE(ticker, GR)
        FutureValue = EPS * (1 + GR) ** 5  * (1 + (GR*0.8)) ** 3 * (1 + (GR*0.5)) ** 2   * PE
        CurrentValue = FutureValue / (1.15) ** 10
        #logging.info("Current Value correctly calculated for: ", ticker_symbol)
        #print(CurrentValue)
        current_price = ticker.info.get('regularMarketPrice') or ticker.info.get('currentPrice')
        buy_sell_signal = "BUY" if current_price < CurrentValue else ""

        valuation_data.append({
            'Ticker': ticker_symbol,
            'Current': current_price,
            'Value': CurrentValue,
            'Buy/Sell': buy_sell_signal
        })

try:
    logging.info("Fisrt Try, to Calcultate Valuations")
    calculate_valuations(rule1_tickers)
    valuation_df = pd.DataFrame(valuation_data).set_index('Ticker')
    rule1_df = pd.merge(rule1_df, valuation_df, left_index=True, right_index=True)
    rule1_df.columns = [
        col.strftime('%Y-%m-%d') if isinstance(col, (pd.Timestamp, datetime)) else str(col).split(' ')[0] 
        for col in rule1_df.columns
    ]
except:
    print("Failed to load valuation DF")




def send_email():
    # Fetch credentials from environment variables  
    EMAIL_ADDRESS = os.environ.get('EMAIL_USER')    
    EMAIL_PASSWORD = os.environ.get('EMAIL_PASS')
    RECIPIENT = os.environ.get('EMAIL_RECEIVER')

    msg = EmailMessage()
    msg['Subject'] = 'Daily Signals setting positions'
    msg['From'] = EMAIL_ADDRESS
    msg['To'] = RECIPIENT
    
    try:
        msg.set_content(f"Index:\n{index_df.to_string(index_names=False)}\n\nRule 1:\n{rule1_df.to_string(index_names=False)}\n\nCrypto:\n{crypto_df.to_string(index_names=False)}")
    except Exception as e:
        logging.error(f"Failed to load Dataframes: {e}")
        msg.set_content("Failed to load Dataframes")

    with smtplib.SMTP_SSL('smtp.gmail.com', 465) as smtp:
        smtp.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
        smtp.send_message(msg)
    logging.info("Email sent successfully.")

if __name__ == "__main__":
    send_email()
