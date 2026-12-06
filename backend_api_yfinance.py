from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import yfinance as yf
import time
from typing import Dict, Any, List

app = FastAPI(title="MarketPulse API", description="API pentru preluarea metricilor financiare prin yfinance")


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


CACHE: Dict[str, Dict[str, Any]] = {}
CACHE_TTL = 300  # 5 minute


def extract_company_metrics(symbol: str) -> Dict[str, Any]:
    """Extrage și normalizează metricile financiare pentru un simbol bursier."""
    ticker = yf.Ticker(symbol)
    info = ticker.info

    if not info or ("regularMarketPrice" not in info and "currentPrice" not in info):
        raise ValueError(f"Simbol invalid sau indisponibil: {symbol}")

    current_price = info.get("currentPrice") or info.get("regularMarketPrice")
    prev_close = info.get("previousClose") or info.get("regularMarketPreviousClose")

  
    change_percent = info.get("regularMarketChangePercent")
    if change_percent is None and current_price and prev_close:
        change_percent = ((current_price - prev_close) / prev_close) * 100

    
    div_yield = info.get("dividendYield")
    if div_yield is not None and div_yield < 1:
   
        div_yield = div_yield * 100

    return {
        "symbol": symbol,
        "name": info.get("shortName") or info.get("longName") or symbol,
        "sector": info.get("sector") or "Nespecificat",
        "price": round(float(current_price), 2) if current_price else None,
        "currency": info.get("currency", "USD"),
        "changePercent": round(float(change_percent), 2) if change_percent is not None else 0.0,
        "marketCap": info.get("marketCap"),
        "peRatio": round(float(info["trailingPE"]), 2) if info.get("trailingPE") else None,
        "forwardPE": round(float(info["forwardPE"]), 2) if info.get("forwardPE") else None,
        "dividendYield": round(float(div_yield), 2) if div_yield is not None else 0.0,
        "fiftyTwoWeekLow": round(float(info["fiftyTwoWeekLow"]), 2) if info.get("fiftyTwoWeekLow") else None,
        "fiftyTwoWeekHigh": round(float(info["fiftyTwoWeekHigh"]), 2) if info.get("fiftyTwoWeekHigh") else None,
    }


@app.get("/api/metrics")
def get_metrics(tickers: str = "AAPL,MSFT,NVDA,TSLA,GOOGL,AMZN"):
    """Endpoint principal care primește o listă de simboluri separate prin virgulă."""
    symbol_list: List[str] = list(dict.fromkeys(
        [t.strip().upper() for t in tickers.split(",") if t.strip()]
    ))

    if not symbol_list:
        raise HTTPException(status_code=400, detail="Te rugăm să furnizezi cel puțin un simbol bursier.")

    results = []
    errors = []
    now = time.time()

    for symbol in symbol_list:
      
        if symbol in CACHE and (now - CACHE[symbol]["timestamp"] < CACHE_TTL):
            results.append(CACHE[symbol]["data"])
            continue

        try:
            data = extract_company_metrics(symbol)
            CACHE[symbol] = {"timestamp": now, "data": data}
            results.append(data)
        except Exception as exc:
            errors.append({"symbol": symbol, "error": str(exc)})

    return {
        "source": "yfinance-live",
        "timestamp": int(now),
        "companies": results,
        "errors": errors,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)