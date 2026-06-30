"""
Macro/Geopolitics News + India-Linked Stock Signal Tracker
v4 - Enhanced Daily Trading Dashboard with Metals, Geopolitics, and USD/INR

Features:
- Real-time metals tracking (Gold, Silver, Copper, Aluminum, Zinc)
- Geopolitical event scoring
- USD/INR impact analysis
- Multi-timeframe analysis
- Enhanced sentiment analysis
- Telegram alerts with priority
- Performance tracking
- Daily trading recommendations

Run with: streamlit run enhanced_trading_dashboard.py
"""

import streamlit as st
import feedparser
import yfinance as yf
import pandas as pd
import numpy as np
import requests
from datetime import datetime, time as dtime
from urllib.parse import quote
import time
import json
from threading import Thread
from collections import defaultdict
import warnings
warnings.filterwarnings('ignore')

# Page configuration
st.set_page_config(
    page_title="Macro & Geopolitics Tracker v4",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better UI
st.markdown("""
    <style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        margin-bottom: 1rem;
    }
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 0.5rem 0;
    }
    .alert-high {
        background-color: #ffcccc;
        padding: 0.5rem;
        border-radius: 0.3rem;
        border-left: 4px solid #ff0000;
    }
    .alert-medium {
        background-color: #fff3cd;
        padding: 0.5rem;
        border-radius: 0.3rem;
        border-left: 4px solid #ffc107;
    }
    .alert-low {
        background-color: #d4edda;
        padding: 0.5rem;
        border-radius: 0.3rem;
        border-left: 4px solid #28a745;
    }
    .signal-buy {
        color: #28a745;
        font-weight: bold;
    }
    .signal-sell {
        color: #dc3545;
        font-weight: bold;
    }
    .signal-neutral {
        color: #6c757d;
        font-weight: bold;
    }
    </style>
""", unsafe_allow_html=True)

st.markdown('<div class="main-header">🌐 Macro / Geopolitics Tracker v4</div>', unsafe_allow_html=True)
st.caption(f"Page loaded: {datetime.now().strftime('%d-%b-%Y %H:%M:%S')} (see 'As Of' tags for actual data timestamps)")

# ---------------------------
# GLOBAL CONFIGURATION
# ---------------------------
BENCHMARK_MOVE_THRESHOLD_PCT = 1.5
STOCK_MOVE_THRESHOLD_PCT = 1.0
VOLUME_SPIKE_MULTIPLIER = 1.5

TELEGRAM_BOT_TOKEN = ""  # Add your bot token
TELEGRAM_CHAT_ID = ""    # Add your chat ID

# Email configuration for alerts
EMAIL_ENABLED = False
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
EMAIL_SENDER = ""  # Your email
EMAIL_PASSWORD = ""  # Your app password
EMAIL_RECIPIENT = ""  # Recipient email

# ---------------------------
# METALS CONFIGURATION (Enhanced)
# ---------------------------
METALS_CONFIG = {
    "Gold": {
        "ticker": "GC=F",
        "correlated_stocks": ["HDFCBANK.NS", "SBIN.NS", "TITAN.NS"],
        "inverse_correlated": ["ITC.NS"],
        "news_keywords": ["safe haven", "inflation", "fed", "dollar", "geopolitical"],
        "support_levels": [1800, 1850, 1900],
        "resistance_levels": [1950, 2000, 2050],
        "weight": 1.5
    },
    "Silver": {
        "ticker": "SI=F",
        "correlated_stocks": ["HINDALCO.NS", "VEDL.NS", "TATASTEEL.NS"],
        "inverse_correlated": [],
        "news_keywords": ["industrial demand", "solar", "EV", "manufacturing"],
        "support_levels": [22, 23, 24],
        "resistance_levels": [25, 26, 27],
        "weight": 1.2
    },
    "Copper": {
        "ticker": "HG=F",
        "correlated_stocks": ["TATASTEEL.NS", "JSWSTEEL.NS", "HINDALCO.NS", "VEDL.NS"],
        "inverse_correlated": [],
        "news_keywords": ["china demand", "infrastructure", "EV", "supply disruption", "dr copper"],
        "support_levels": [3.80, 4.00, 4.20],
        "resistance_levels": [4.40, 4.60, 4.80],
        "weight": 1.0
    },
    "Aluminum": {
        "ticker": "ALI=F",
        "correlated_stocks": ["HINDALCO.NS", "NMDC.NS", "VEDL.NS"],
        "inverse_correlated": [],
        "news_keywords": ["production cuts", "china", "automotive", "tariffs", "smelting"],
        "support_levels": [2200, 2300, 2400],
        "resistance_levels": [2500, 2600, 2700],
        "weight": 0.8
    },
    "Zinc": {
        "ticker": "ZI=F",
        "correlated_stocks": ["VEDL.NS", "HINDZINC.NS"],
        "inverse_correlated": [],
        "news_keywords": ["galvanizing", "construction", "supply", "mine", "steel"],
        "support_levels": [2400, 2500, 2600],
        "resistance_levels": [2700, 2800, 2900],
        "weight": 0.7
    }
}

# ---------------------------
# GEOPOLITICAL CONFIGURATION
# ---------------------------
GEOPOLITICAL_EVENTS = {
    "US_IRAN": {
        "weight": 1.5,
        "keywords": ["iran", "hormuz", "khamenei", "tehran", "us iran", "sanction iran"],
        "effect": {"gold": "+", "crude": "+", "rupee": "-", "equity": "-"}
    },
    "US_CHINA": {
        "weight": 1.0,
        "keywords": ["us china", "trade war", "tariff", "china sanctions", "taiwan", "xinjiang"],
        "effect": {"copper": "-", "aluminum": "-", "rupee": "-"}
    },
    "RUSSIA_UKRAINE": {
        "weight": 1.2,
        "keywords": ["russia", "ukraine", "putin", "zelensky", "moscow", "kyiv", "black sea"],
        "effect": {"gold": "+", "wheat": "+", "crude": "+"}
    },
    "INDIA_US_TRADE": {
        "weight": 1.0,
        "keywords": ["india us", "trade deal", "tariff negotiation", "bilateral", "strategic partnership"],
        "effect": {"rupee": "+", "it_stocks": "+", "pharma_stocks": "+"}
    },
    "MIDDLE_EAST": {
        "weight": 1.8,
        "keywords": ["israel", "gaza", "hezbollah", "hamas", "lebanon", "syria", "yemen", "houthi"],
        "effect": {"crude": "+", "gold": "+", "equity": "-"}
    },
    "EUROPE_ECONOMY": {
        "weight": 0.8,
        "keywords": ["ecb", "eurozone", "german recession", "french unrest", "brexit"],
        "effect": {"gold": "+", "usd": "+"}
    },
    "CHINA_ECONOMY": {
        "weight": 1.0,
        "keywords": ["china economy", "china stimulus", "chinese demand", "pmi china", "property crisis"],
        "effect": {"copper": "+", "aluminum": "+", "iron_ore": "+"}
    }
}

# ---------------------------
# STOCK SECTOR MAPPING
# ---------------------------
SECTOR_STOCKS = {
    "IT_Exports": ["TCS.NS", "INFY.NS", "WIPRO.NS", "HCLTECH.NS", "TECHM.NS"],
    "Pharma_Exports": ["SUNPHARMA.NS", "DRREDDY.NS", "CIPLA.NS", "AUROPHARMA.NS", "LUPIN.NS"],
    "Import_Dependent": ["HINDALCO.NS", "TATASTEEL.NS", "IOC.NS", "BPCL.NS", "HPCL.NS"],
    "Gold_Related": ["TITAN.NS", "PNB.NS", "SBIN.NS", "HDFCBANK.NS"],
    "Auto_Ancillary": ["BHARATFORG.NS", "BOSCHLTD.NS", "MOTHERSON.NS", "APOLLOTYRE.NS"],
    "Textile_Exports": ["KPRMILL.NS", "PAGEIND.NS", "TRIDENT.NS", "WELSPUN.NS"]
}

# ---------------------------
# AUTO-REFRESH DURING MARKET HOURS
# ---------------------------
try:
    from streamlit_autorefresh import st_autorefresh
    now_t = datetime.now().time()
    if dtime(9, 15) <= now_t <= dtime(15, 30):
        st_autorefresh(interval=60_000, key="auto_refresh")
        st.sidebar.success("🟢 Market hours - auto-refreshing every 60s")
    else:
        st.sidebar.info("🔴 Market closed - showing last available data")
except ImportError:
    st.sidebar.warning("Install `streamlit-autorefresh` for live auto-refresh: pip install streamlit-autorefresh")

# ---------------------------
# PERFORMANCE TRACKER CLASS
# ---------------------------
class PerformanceTracker:
    def __init__(self):
        self.trades = []
        self.signals_log = []
    
    def log_signal(self, signal, metadata=None):
        """Log generated signals"""
        self.signals_log.append({
            'timestamp': datetime.now().isoformat(),
            'signal': signal,
            'metadata': metadata or {}
        })
    
    def log_trade(self, trade_data):
        """Log actual trades"""
        self.trades.append({
            'timestamp': datetime.now().isoformat(),
            **trade_data
        })
    
    def get_performance_metrics(self):
        """Calculate performance metrics"""
        if not self.trades:
            return {'win_rate': 0, 'avg_pnl': 0, 'total_trades': 0}
        
        df = pd.DataFrame(self.trades)
        total = len(df)
        wins = len(df[df['pnl'] > 0])
        losses = len(df[df['pnl'] < 0])
        
        return {
            'win_rate': round(wins / total * 100, 2) if total > 0 else 0,
            'avg_pnl': round(df['pnl'].mean(), 2) if total > 0 else 0,
            'total_trades': total,
            'wins': wins,
            'losses': losses
        }

# ---------------------------
# INITIALIZE SESSION STATE
# ---------------------------
# FIX: Properly initialize session state before use
if 'perf_tracker' not in st.session_state:
    st.session_state.perf_tracker = PerformanceTracker()

if 'signal_history' not in st.session_state:
    st.session_state.signal_history = []

# ---------------------------
# HELPER FUNCTIONS
# ---------------------------
def send_telegram_alert(message, priority="HIGH"):
    """Send alerts to Telegram with priority tags"""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return
    
    priority_emoji = "🔴" if priority == "HIGH" else "🟡" if priority == "MEDIUM" else "🟢"
    full_message = f"{priority_emoji} [{priority}] {message}"
    
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        requests.post(url, data={"chat_id": TELEGRAM_CHAT_ID, "text": full_message}, timeout=5)
    except Exception as e:
        print(f"Telegram error: {e}")

def send_email_alert(subject, message):
    """Send email alerts for high priority signals"""
    if not EMAIL_ENABLED:
        return
    
    try:
        import smtplib
        from email.mime.text import MIMEText
        
        msg = MIMEText(message)
        msg['Subject'] = subject
        msg['From'] = EMAIL_SENDER
        msg['To'] = EMAIL_RECIPIENT
        
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(EMAIL_SENDER, EMAIL_PASSWORD)
            server.send_message(msg)
    except Exception as e:
        print(f"Email error: {e}")

def data_as_of(index_timestamp):
    try:
        ts = pd.Timestamp(index_timestamp)
        if ts.tzinfo is not None:
            ts = ts.tz_convert("Asia/Kolkata")
        return ts.strftime("%d-%b-%Y %H:%M:%S")
    except Exception:
        return "N/A"

def color_change(val):
    if isinstance(val, (int, float)):
        return f"color: {'green' if val >= 0 else 'red'}"
    return ""

def calculate_rsi(data, window=14):
    """Calculate RSI for a series"""
    delta = data.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=window).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=window).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    return rsi

def calculate_ema(data, span):
    """Calculate EMA"""
    return data.ewm(span=span, adjust=False).mean()

# ---------------------------
# METAL ANALYSIS FUNCTIONS
# ---------------------------
@st.cache_data(ttl=120)
def fetch_metal_prices(metal_config):
    """Fetch all metal prices with multi-timeframe data"""
    results = {}
    
    for metal, config in metal_config.items():
        try:
            ticker = config['ticker']
            stock = yf.Ticker(ticker)
            
            # Get daily data
            daily = stock.history(period="5d", interval="1d")
            if len(daily) >= 2:
                prev_close = daily["Close"].iloc[-2]
                last_close = daily["Close"].iloc[-1]
                change_pct = ((last_close - prev_close) / prev_close) * 100
                
                # Get intraday for current session
                intraday = stock.history(period="1d", interval="5m")
                if not intraday.empty:
                    current_price = intraday["Close"].iloc[-1]
                    open_price = intraday["Open"].iloc[0]
                    intraday_change = ((current_price - open_price) / open_price) * 100
                else:
                    current_price = last_close
                    intraday_change = change_pct
                
                # Calculate support/resistance
                support = min(config['support_levels'], key=lambda x: abs(x - current_price))
                resistance = min(config['resistance_levels'], key=lambda x: abs(x - current_price))
                
                results[metal] = {
                    'price': round(current_price, 2),
                    'change': round(change_pct, 2),
                    'intraday_change': round(intraday_change, 2),
                    'support': support,
                    'resistance': resistance,
                    'as_of': data_as_of(daily.index[-1]),
                    'volume': daily["Volume"].iloc[-1],
                    'trend': 'UP' if change_pct > 0 else 'DOWN'
                }
            else:
                results[metal] = {'price': 'N/A', 'change': 'N/A', 'trend': 'N/A'}
        except Exception as e:
            results[metal] = {'price': 'N/A', 'change': 'N/A', 'trend': 'N/A', 'error': str(e)}
    
    return results

def multi_timeframe_metal_analysis(ticker):
    """Analyze metal across multiple timeframes"""
    timeframes = ['5m', '15m', '1h', '4h', '1d']
    signals = {}
    
    for tf in timeframes:
        try:
            data = yf.download(ticker, period='1mo', interval=tf, progress=False)
            if len(data) < 20:
                continue
                
            # Calculate indicators
            ema9 = calculate_ema(data['Close'], 9)
            ema21 = calculate_ema(data['Close'], 21)
            rsi = calculate_rsi(data['Close'])
            
            signals[tf] = {
                'trend': 'UP' if ema9.iloc[-1] > ema21.iloc[-1] else 'DOWN',
                'rsi': round(rsi.iloc[-1], 2) if not pd.isna(rsi.iloc[-1]) else None,
                'volume_spike': data['Volume'].iloc[-1] > data['Volume'].mean() * 1.5,
                'price': round(data['Close'].iloc[-1], 2)
            }
        except Exception:
            continue
    
    return signals

# ---------------------------
# GEOPOLITICAL SCORING
# ---------------------------
class GeopoliticalScorer:
    def __init__(self):
        self.event_scores = GEOPOLITICAL_EVENTS
        self.total_score = 0
        self.active_events = []
        self.asset_impacts = defaultdict(float)
    
    def analyze_headlines(self, headlines):
        """Analyze headlines for geopolitical events"""
        self.total_score = 0
        self.active_events = []
        self.asset_impacts = defaultdict(float)
        
        for event, config in self.event_scores.items():
            matches = 0
            total_words = 0
            
            for headline in headlines:
                text = headline['title'].lower()
                # Check for keywords
                for keyword in config['keywords']:
                    if keyword in text:
                        matches += 1
                        break
                total_words += len(text.split())
            
            if matches > 0:
                # Calculate event intensity
                intensity = min(matches / 3, 1.0)  # Cap at 1.0
                score = config['weight'] * intensity
                self.total_score += score
                self.active_events.append({
                    'event': event,
                    'score': round(score, 2),
                    'intensity': round(intensity * 100, 0),
                    'effect': config['effect']
                })
                
                # Accumulate asset impacts
                for asset, direction in config['effect'].items():
                    self.asset_impacts[asset] += score * (1 if direction == '+' else -1)
        
        return {
            'total_score': round(self.total_score, 2),
            'active_events': self.active_events,
            'asset_impacts': dict(self.asset_impacts),
            'risk_level': 'HIGH' if self.total_score > 3 else 'MEDIUM' if self.total_score > 1.5 else 'LOW'
        }

# ---------------------------
# USD/INR ANALYSIS
# ---------------------------
@st.cache_data(ttl=60)
def fetch_usdinr_analysis():
    """Fetch USD/INR with analysis"""
    try:
        # Get USD/INR data
        usdinr = yf.Ticker("INR=X")
        hist = usdinr.history(period="7d", interval="1d")
        
        if len(hist) >= 2:
            prev_close = hist["Close"].iloc[-2]
            current = hist["Close"].iloc[-1]
            change = ((current - prev_close) / prev_close) * 100
            
            # Calculate support/resistance
            support = hist["Close"].rolling(20).min().iloc[-1] if len(hist) >= 20 else current * 0.99
            resistance = hist["Close"].rolling(20).max().iloc[-1] if len(hist) >= 20 else current * 1.01
            
            # RSI
            rsi = calculate_rsi(hist["Close"])
            
            return {
                'price': round(current, 4),
                'change': round(change, 2),
                'support': round(support, 4),
                'resistance': round(resistance, 4),
                'rsi': round(rsi.iloc[-1], 2) if not pd.isna(rsi.iloc[-1]) else None,
                'trend': 'WEAK' if change > 0.5 else 'STRONG' if change < -0.5 else 'NEUTRAL',
                'as_of': data_as_of(hist.index[-1])
            }
    except Exception as e:
        return {'error': str(e)}
    return {'error': 'No data'}

# ---------------------------
# SENTIMENT ANALYSIS
# ---------------------------
def advanced_sentiment_analysis(headlines, metal_keywords):
    """Enhanced sentiment analysis with entity extraction"""
    try:
        from textblob import TextBlob
    except ImportError:
        return []
    
    sentiment_scores = []
    for headline in headlines:
        blob = TextBlob(headline['title'])
        
        # Extract entities
        entities = {'countries': [], 'commodities': [], 'companies': [], 'themes': []}
        
        text_lower = headline['title'].lower()
        
        # Simple entity detection
        countries = ['US', 'Iran', 'China', 'India', 'Russia', 'Ukraine', 'Israel', 'Saudi', 'UAE']
        commodities = ['Gold', 'Silver', 'Copper', 'Aluminum', 'Zinc', 'Oil', 'Crude', 'Gas']
        companies = ['Fed', 'ECB', 'BOJ', 'OPEC', 'NATO', 'WHO']
        
        for country in countries:
            if country.lower() in text_lower:
                entities['countries'].append(country)
        
        for commodity in commodities:
            if commodity.lower() in text_lower:
                entities['commodities'].append(commodity)
        
        # Check for metal relevance
        metal_relevance = sum(1 for kw in metal_keywords if kw in text_lower)
        
        sentiment = {
            'headline': headline['title'],
            'polarity': round(blob.sentiment.polarity, 2),
            'subjectivity': round(blob.sentiment.subjectivity, 2),
            'entities': entities,
            'metal_relevance': metal_relevance,
            'impact_score': len(entities['commodities']) * 2 + len(entities['countries']) * 1.5 + metal_relevance
        }
        sentiment_scores.append(sentiment)
    
    return sentiment_scores

# ---------------------------
# TRADING SIGNAL GENERATION
# ---------------------------
def generate_trading_signals(metal_prices, geopolitical_analysis, usdinr_data):
    """Generate actionable trading signals"""
    signals = []
    
    # Metals signals
    for metal, data in metal_prices.items():
        if data.get('price') == 'N/A':
            continue
            
        price = data['price']
        change = data['change']
        support = data.get('support', price * 0.98)
        resistance = data.get('resistance', price * 1.02)
        
        # Support/Resistance signals
        if price <= support * 1.005:  # Near support
            signals.append({
                'asset': metal,
                'action': 'BUY',
                'confidence': 'MEDIUM',
                'stoploss': support * 0.99,
                'target': resistance,
                'reason': f'Price near support level {support}',
                'priority': 'MEDIUM'
            })
        elif price >= resistance * 0.995:  # Near resistance
            signals.append({
                'asset': metal,
                'action': 'SELL',
                'confidence': 'MEDIUM',
                'stoploss': resistance * 1.01,
                'target': support,
                'reason': f'Price near resistance level {resistance}',
                'priority': 'MEDIUM'
            })
        
        # Breakout signals
        if change > 2.0:
            signals.append({
                'asset': metal,
                'action': 'BUY',
                'confidence': 'HIGH',
                'stoploss': price * 0.98,
                'target': price * 1.03,
                'reason': f'Strong upside momentum ({change}%)',
                'priority': 'HIGH'
            })
        elif change < -2.0:
            signals.append({
                'asset': metal,
                'action': 'SELL',
                'confidence': 'HIGH',
                'stoploss': price * 1.02,
                'target': price * 0.97,
                'reason': f'Strong downside momentum ({change}%)',
                'priority': 'HIGH'
            })
    
    # Geopolitical signals
    if geopolitical_analysis['total_score'] > 3:
        asset_impacts = geopolitical_analysis['asset_impacts']
        if 'gold' in asset_impacts and asset_impacts['gold'] > 0:
            signals.append({
                'asset': 'Gold',
                'action': 'BUY',
                'confidence': 'HIGH',
                'reason': f'Geopolitical risk (Score: {geopolitical_analysis["total_score"]})',
                'priority': 'HIGH'
            })
        if 'crude' in asset_impacts and asset_impacts['crude'] > 0:
            signals.append({
                'asset': 'Crude',
                'action': 'BUY',
                'confidence': 'HIGH',
                'reason': f'Geopolitical risk affecting crude (Score: {geopolitical_analysis["total_score"]})',
                'priority': 'HIGH'
            })
    
    # USD/INR signals
    if usdinr_data and 'price' in usdinr_data:
        price = usdinr_data['price']
        support = usdinr_data.get('support', price * 0.99)
        resistance = usdinr_data.get('resistance', price * 1.01)
        
        if usdinr_data.get('rsi') and usdinr_data['rsi'] > 70:
            signals.append({
                'asset': 'USD/INR',
                'action': 'SELL',
                'confidence': 'HIGH',
                'reason': f'Overbought (RSI: {usdinr_data["rsi"]})',
                'priority': 'HIGH'
            })
        elif usdinr_data.get('rsi') and usdinr_data['rsi'] < 30:
            signals.append({
                'asset': 'USD/INR',
                'action': 'BUY',
                'confidence': 'HIGH',
                'reason': f'Oversold (RSI: {usdinr_data["rsi"]})',
                'priority': 'HIGH'
            })
    
    # Stock sector signals based on metals
    for metal, data in metal_prices.items():
        if data.get('price') == 'N/A' or abs(data.get('change', 0)) < 1.5:
            continue
            
        # Get correlated stocks for this metal
        config = METALS_CONFIG.get(metal, {})
        correlated_stocks = config.get('correlated_stocks', [])
        
        if correlated_stocks and data['change'] > 2.0:
            for stock in correlated_stocks[:2]:  # Top 2 stocks
                signals.append({
                    'asset': stock,
                    'action': 'BUY',
                    'confidence': 'MEDIUM',
                    'reason': f'Correlated with {metal} strength ({data["change"]}%)',
                    'priority': 'MEDIUM'
                })
    
    return signals

# ---------------------------
# NEWS FETCHING (Enhanced)
# ---------------------------
def fetch_news(query, limit=10):
    """Fetch news with better filtering"""
    url = f"https://news.google.com/rss/search?q={quote(query)}&hl=en-IN&gl=IN&ceid=IN:en"
    try:
        feed = feedparser.parse(url)
        items = []
        for entry in feed.entries[:limit]:
            # Skip entries with common junk
            if any(term in entry.title.lower() for term in ['advertisement', 'sponsored', 'promoted']):
                continue
            items.append({
                "title": entry.title,
                "link": entry.link,
                "published": entry.get("published", "N/A"),
                "source": entry.get("source", {}).get("title", "Unknown") if hasattr(entry, "source") else "Unknown",
            })
        return items
    except Exception as e:
        st.error(f"Error fetching news: {e}")
        return []

def classify_headline(title, bullish_words, bearish_words, bull_label, bear_label):
    """Classify headline sentiment"""
    t = title.lower()
    bull_hits = sum(1 for w in bullish_words if w in t)
    bear_hits = sum(1 for w in bearish_words if w in t)
    if bull_hits > bear_hits:
        return f"🟢 {bull_label}"
    elif bear_hits > bull_hits:
        return f"🔴 {bear_label}"
    return "⚪ Neutral"

# ---------------------------
# STOCK SIGNALS (Enhanced)
# ---------------------------
@st.cache_data(ttl=180)
def fetch_stock_signals_with_indicators(tickers):
    """Fetch stock signals with technical indicators"""
    rows = []
    for ticker, label in tickers.items():
        try:
            stock = yf.Ticker(ticker)
            intraday = stock.history(period="1d", interval="5m")
            daily = stock.history(period="3mo", interval="1d")
            
            if intraday.empty or len(daily) < 15:
                raise ValueError("insufficient data")
            
            last_close = intraday["Close"].iloc[-1]
            day_open = intraday["Open"].iloc[0]
            change_pct = ((last_close - day_open) / day_open) * 100
            
            cur_vol = intraday["Volume"].sum()
            avg_vol = daily["Volume"].tail(10).mean()
            vol_ratio = cur_vol / avg_vol if avg_vol else np.nan
            
            # Technical indicators
            ema9 = calculate_ema(daily["Close"], 9)
            ema21 = calculate_ema(daily["Close"], 21)
            rsi = calculate_rsi(daily["Close"])
            
            # ATR for stop loss
            high_low = daily["High"] - daily["Low"]
            high_close = (daily["High"] - daily["Close"].shift()).abs()
            low_close = (daily["Low"] - daily["Close"].shift()).abs()
            tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
            atr14 = tr.rolling(14).mean().iloc[-1]
            atr_pct = (atr14 / last_close) * 100 if last_close else np.nan
            suggested_stop_pct = round(atr_pct * 1.5, 2) if not np.isnan(atr_pct) else None
            
            rows.append({
                "Stock": label,
                "Ticker": ticker,
                "Last Price": round(last_close, 2),
                "Change % (today)": round(change_pct, 2),
                "Vol vs 10D Avg": round(vol_ratio, 2) if not np.isnan(vol_ratio) else "N/A",
                "EMA 9/21 Trend": "UP" if ema9.iloc[-1] > ema21.iloc[-1] else "DOWN",
                "RSI": round(rsi.iloc[-1], 2) if not pd.isna(rsi.iloc[-1]) else "N/A",
                "Suggested Stop %": suggested_stop_pct,
                "As Of": data_as_of(intraday.index[-1]),
                "_daily_close": daily["Close"],
            })
        except Exception as e:
            rows.append({
                "Stock": label,
                "Ticker": ticker,
                "Last Price": "N/A",
                "Change % (today)": "N/A",
                "Vol vs 10D Avg": "N/A",
                "EMA 9/21 Trend": "N/A",
                "RSI": "N/A",
                "Suggested Stop %": "N/A",
                "As Of": "N/A",
                "_daily_close": None,
                "error": str(e)
            })
    return rows

# ---------------------------
# UI RENDER FUNCTIONS
# ---------------------------
def render_metal_dashboard(metal_prices):
    """Render the metals dashboard"""
    st.subheader("🥇 Metals Dashboard")
    
    # Create metric cards for each metal
    cols = st.columns(len(metal_prices))
    for idx, (metal, data) in enumerate(metal_prices.items()):
        with cols[idx]:
            if data.get('price') != 'N/A':
                price = data['price']
                change = data['change']
                st.metric(
                    metal,
                    f"${price}",
                    f"{change}%",
                    delta_color="normal"
                )
                st.caption(f"As of: {data.get('as_of', 'N/A')}")
                
                # Show technical levels
                if 'support' in data and 'resistance' in data:
                    st.caption(f"Support: ${data['support']} | Resistance: ${data['resistance']}")
                
                # Show trend
                if 'trend' in data:
                    trend_emoji = "🟢" if data['trend'] == 'UP' else "🔴"
                    st.caption(f"{trend_emoji} Trend: {data['trend']}")
            else:
                st.metric(metal, "N/A", "Data unavailable")

def render_geopolitical_dashboard(geopolitical_data):
    """Render geopolitical dashboard"""
    st.subheader("⚔️ Geopolitical Risk Dashboard")
    
    # Overall risk score
    total_score = geopolitical_data['total_score']
    risk_level = geopolitical_data['risk_level']
    
    # Risk gauge
    risk_color = "🔴" if risk_level == "HIGH" else "🟡" if risk_level == "MEDIUM" else "🟢"
    st.markdown(f"### {risk_color} Risk Level: {risk_level} (Score: {total_score}/10)")
    
    # Active events
    if geopolitical_data['active_events']:
        st.subheader("Active Geopolitical Events")
        for event in geopolitical_data['active_events']:
            with st.expander(f"{event['event']} - Score: {event['score']} ({event['intensity']}%)"):
                st.json(event['effect'])
    else:
        st.info("No active geopolitical events detected")
    
    # Asset impacts
    if geopolitical_data['asset_impacts']:
        st.subheader("Asset Impact Scores")
        impact_df = pd.DataFrame([
            {'Asset': k, 'Impact': round(v, 2)}
            for k, v in geopolitical_data['asset_impacts'].items()
        ])
        st.dataframe(impact_df, use_container_width=True, hide_index=True)

def render_usdinr_dashboard(usdinr_data):
    """Render USD/INR dashboard"""
    st.subheader("💱 USD/INR Dashboard")
    
    if usdinr_data and 'price' in usdinr_data:
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("USD/INR", usdinr_data['price'], f"{usdinr_data['change']}%")
        with col2:
            st.metric("Support", usdinr_data['support'])
        with col3:
            st.metric("Resistance", usdinr_data['resistance'])
        with col4:
            st.metric("RSI", usdinr_data.get('rsi', 'N/A'))
        
        st.caption(f"Trend: {usdinr_data['trend']} | As of: {usdinr_data['as_of']}")
    else:
        st.warning("USD/INR data currently unavailable")

def render_signals_dashboard(signals):
    """Render trading signals dashboard"""
    st.subheader("🎯 Trading Signals")
    
    if not signals:
        st.info("No significant trading signals detected at this time")
        return
    
    # Group signals by priority
    high_priority = [s for s in signals if s['priority'] == 'HIGH']
    medium_priority = [s for s in signals if s['priority'] == 'MEDIUM']
    
    # Display high priority signals
    if high_priority:
        st.markdown("### 🔴 High Priority Signals")
        for signal in high_priority:
            action_class = "signal-buy" if signal['action'] == 'BUY' else "signal-sell"
            with st.container():
                st.markdown(f"""
                <div class="alert-high">
                    <strong>{signal['asset']}</strong> - <span class="{action_class}">{signal['action']}</span>
                    <br>Reason: {signal['reason']}
                    <br>Confidence: {signal['confidence']}
                    {f"<br>Stop Loss: {signal['stoploss']} | Target: {signal['target']}" if 'stoploss' in signal else ""}
                </div>
                """, unsafe_allow_html=True)
    
    # Display medium priority signals
    if medium_priority:
        st.markdown("### 🟡 Medium Priority Signals")
        for signal in medium_priority:
            action_class = "signal-buy" if signal['action'] == 'BUY' else "signal-sell"
            with st.container():
                st.markdown(f"""
                <div class="alert-medium">
                    <strong>{signal['asset']}</strong> - <span class="{action_class}">{signal['action']}</span>
                    <br>Reason: {signal['reason']}
                    <br>Confidence: {signal['confidence']}
                    {f"<br>Stop Loss: {signal['stoploss']} | Target: {signal['target']}" if 'stoploss' in signal else ""}
                </div>
                """, unsafe_allow_html=True)

# ---------------------------
# MAIN APP
# ---------------------------
def main():
    # Sidebar
    with st.sidebar:
        st.header("📊 Daily Dashboard")
        
        # Market status
        now = datetime.now()
        market_open = dtime(9, 15)
        market_close = dtime(15, 30)
        if market_open <= now.time() <= market_close:
            st.success("🟢 Market Open")
            st.caption(f"Trading Session: {now.strftime('%H:%M:%S')}")
        else:
            st.warning("🔴 Market Closed")
            st.caption("Next session: 9:15 AM IST")
        
        st.divider()
        
        # Quick stats
        st.subheader("📈 Quick Stats")
        
        # Fetch metal prices for sidebar
        metal_prices = fetch_metal_prices(METALS_CONFIG)
        
        # Show top movers
        movers = [(metal, data['change']) for metal, data in metal_prices.items() 
                 if data.get('price') != 'N/A']
        movers.sort(key=lambda x: x[1], reverse=True)
        
        if movers:
            st.caption("Top Movers:")
            for metal, change in movers[:3]:
                arrow = "🟢" if change > 0 else "🔴"
                st.write(f"{arrow} {metal}: {change}%")
        
        st.divider()
        
        # Performance summary
        # FIX: Safe access to performance tracker
        perf_metrics = st.session_state.perf_tracker.get_performance_metrics()
        st.subheader("📊 Performance")
        st.metric("Win Rate", f"{perf_metrics['win_rate']}%")
        st.metric("Total Trades", perf_metrics['total_trades'])
        
        st.divider()
        
        # Settings
        with st.expander("⚙️ Settings"):
            st.caption("Configure thresholds:")
            threshold = st.slider("Signal Threshold", 0.5, 3.0, 1.5, 0.5)
            st.caption(f"Current threshold: {threshold}%")
    
    # Main content
    # Fetch all data
    with st.spinner("Fetching market data..."):
        metal_prices = fetch_metal_prices(METALS_CONFIG)
        usdinr_data = fetch_usdinr_analysis()
        
        # Fetch geopolitical news
        geo_news = fetch_news("geopolitics OR conflict OR tension OR sanctions", limit=20)
        geo_scorer = GeopoliticalScorer()
        geopolitical_analysis = geo_scorer.analyze_headlines(geo_news)
        
        # Generate signals
        signals = generate_trading_signals(metal_prices, geopolitical_analysis, usdinr_data)
        
        # FIX: Safe logging of signals
        if signals:
            for signal in signals:
                try:
                    st.session_state.perf_tracker.log_signal(signal, {
                        'metal_prices': {k: v.get('price') for k, v in metal_prices.items()},
                        'geopolitical_score': geopolitical_analysis['total_score'],
                        'usdinr': usdinr_data.get('price') if usdinr_data else None
                    })
                except Exception as e:
                    # Log error but continue
                    print(f"Error logging signal: {e}")
    
    # Display dashboards
    col1, col2 = st.columns([2, 1])
    
    with col1:
        render_metal_dashboard(metal_prices)
        st.divider()
        render_usdinr_dashboard(usdinr_data)
    
    with col2:
        render_geopolitical_dashboard(geopolitical_analysis)
    
    st.divider()
    render_signals_dashboard(signals)
    
    # News section
    st.divider()
    st.subheader("📰 Recent News")
    
    news_tabs = st.tabs(["Geopolitics", "Metals", "Crude", "India-US Trade"])
    
    with news_tabs[0]:
        news_items = fetch_news("geopolitics OR conflict OR tension", limit=8)
        for item in news_items:
            st.markdown(f"**[{item['title']}]({item['link']})**")
            st.caption(f"{item['source']} · {item['published']}")
            st.divider()
    
    with news_tabs[1]:
        news_items = fetch_news("gold OR silver OR copper OR aluminum prices", limit=8)
        for item in news_items:
            st.markdown(f"**[{item['title']}]({item['link']})**")
            st.caption(f"{item['source']} · {item['published']}")
            st.divider()
    
    with news_tabs[2]:
        news_items = fetch_news("crude oil OR brent OR wti OPEC", limit=8)
        for item in news_items:
            st.markdown(f"**[{item['title']}]({item['link']})**")
            st.caption(f"{item['source']} · {item['published']}")
            st.divider()
    
    with news_tabs[3]:
        news_items = fetch_news("India US trade OR tariff OR deal", limit=8)
        for item in news_items:
            st.markdown(f"**[{item['title']}]({item['link']})**")
            st.caption(f"{item['source']} · {item['published']}")
            st.divider()
    
    # Footer
    st.divider()
    st.caption("""
    ⚠️ **Disclaimer**: This is a research and analysis tool only. All signals are rule-based on historical correlation logic, 
    not predictions. Always confirm with your own analysis before making trading decisions.
    """)

if __name__ == "__main__":
    main()