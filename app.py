# app.py — SmartGiver (Gemini + Serper build I)
from flask_cors import CORS
from flask import Flask, request, jsonify
import joblib
import traceback

# std libs
import os, json
from urllib.parse import quote_plus

# env
from dotenv import load_dotenv
load_dotenv()

# Gemini
import google.generativeai as genai
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)

# Serper (Google Search API)
SERPER_API_KEY = os.getenv("SERPER_API_KEY", "")  # e.g. 'e3b2...'

FEATURES = ["Occasion", "Recipient", "AgeGroup", "Interests", "GiftStyle", "Budget"]
TARGET   = "GiftCategory"

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})

# ---------------- model & encoders ----------------
try:
    model = joblib.load("gift_model.pkl")
    label_encoders = joblib.load("label_encoders.pkl")

    class_maps = {}
    for col, enc in label_encoders.items():
        classes = getattr(enc, "classes_", [])
        lower_to_code = {}
        for c in classes:
            code = int(enc.transform([c])[0])
            lower_to_code[str(c).lower()] = code
        class_maps[col] = lower_to_code
    LOAD_ERROR = None
except Exception as e:
    model = None
    label_encoders = {}
    class_maps = {}
    LOAD_ERROR = e

# ---------------- helpers ----------------
def _price_hint_from_budget(budget: str) -> str:
    return {
        "low":    "$10–$50",
        "mid":    "$50–$150",
        "high":   "$150–$500",
        "luxury": "$500+",
    }.get((budget or "").lower(), "Varies")


def _extract_json(text: str):
    """Tolerant JSON extractor (handles code fences)."""
    if not text:
        return {}
    s = text.strip()
    if s.startswith("```"):
        s = s.strip("`")
        if s.lower().startswith("json"):
            s = s[4:].lstrip()
    start = s.find("{")
    end   = s.rfind("}")
    if start != -1 and end != -1 and end > start:
        s = s[start:end+1]
    try:
        return json.loads(s)
    except Exception:
        return {}


def _serper_top_link(query: str, site: str):
    """
    Return the first 'product-like' link from Serper (AliExpress/eBay),
    otherwise None.
    """
    import requests
    if not SERPER_API_KEY:
        return None

    # pick URL patterns that look like product pages
    product_patterns = []
    if "aliexpress.com" in site:
        product_patterns = ["/item/", "/i/"]
    elif "ebay.com" in site:
        product_patterns = ["/itm/"]

    payload = {
        "q": f'site:{site} "{query}"',
        "num": 10
    }
    try:
        r = requests.post(
            "https://google.serper.dev/search",
            json=payload,
            headers={"X-API-KEY": SERPER_API_KEY, "Content-Type": "application/json"},
            timeout=12,
        )
        j = r.json()
        for res in (j.get("organic") or []):
            url = res.get("link", "")
            if any(p in url for p in product_patterns):
                return url
        return None
    except Exception:
        return None


def _make_market_links(q: str):
    """
    Build marketplace links (AliExpress, eBay).
    - Try Serper for product-like pages first.
    - Fallback to site search pages (AliExpress forced to English locale).
    """
    q = (q or "").strip()
    q_enc = quote_plus(q)

    ali = _serper_top_link(q, "aliexpress.com")
    ebay = _serper_top_link(q, "ebay.com")

    if not ali:
        ali = f"https://www.aliexpress.com/w/wholesale-{q_enc}.html?locale=en_US"
    if not ebay:
        ebay = f"https://www.ebay.com/sch/i.html?_nkw={q_enc}"

    return {"aliexpress": ali, "ebay": ebay}


# ---------------- Gemini suggestion ----------------
def _call_gemini_for_items(payload: dict):
    """
    Use Gemini to return EXACTLY 3 gift ideas as:
    { "items": [ {"title","reason","price_hint","search_query"}, ... ] }
    """
    if not GEMINI_API_KEY:
        return [], "Gemini API key missing"

    price_hint = _price_hint_from_budget(payload.get("Budget"))
    predicted  = payload.get("PredictedCategory") or ""

    prompt = f"""
You are SmartGiver, a professional gift curator.

Using the user's details, propose EXACTLY 3 gift items STRICTLY inside PredictedCategory.
Return ONLY valid JSON with this exact shape:
{{
  "items": [
    {{"title":"", "reason":"", "price_hint":"{price_hint}", "search_query":""}},
    {{"title":"", "reason":"", "price_hint":"{price_hint}", "search_query":""}},
    {{"title":"", "reason":"", "price_hint":"{price_hint}", "search_query":""}}
  ]
}}

User:
- Occasion: {payload.get("Occasion")}
- Recipient: {payload.get("Recipient")}
- AgeGroup: {payload.get("AgeGroup")}
- Interests: {payload.get("Interests")}
- GiftStyle: {payload.get("GiftStyle")}
- BudgetTier: {payload.get("Budget")}
- PredictedCategory: {predicted}

Rules:
- ALL ideas must CLEARLY fit PredictedCategory (“{predicted}”). If any does not, replace it.
- Use price_hint "{price_hint}" for every item.
- 'search_query' must be a short, product-specific phrase (brand/model/attribute).
  Do NOT include country names.
- Do not add any text outside JSON.
""".strip()

    try:
        model_g = genai.GenerativeModel("gemini-1.5-flash")
        resp = model_g.generate_content(prompt)
        text = (resp.text or "").strip()
        data = _extract_json(text)
        items = (data.get("items") or [])[:3]
        for it in items:
            it.setdefault("price_hint", price_hint)
        if len(items) != 3:
            return [], "Model returned insufficient items"
        return items, None
    except Exception as e:
        return [], str(e)

# ---------------- routes ----------------
@app.get("/")
def home():
    return "🎁 SmartGiver ML API is running! (build I)"

@app.get("/health")
def health():
    return jsonify({
        "ok": (model is not None and LOAD_ERROR is None),
        "model_loaded": model is not None,
        "encoders_loaded": bool(label_encoders),
        "gemini_loaded": bool(GEMINI_API_KEY),
        "serper_loaded": bool(SERPER_API_KEY),
        "load_error": str(LOAD_ERROR) if LOAD_ERROR else None,
        "build": "I"
    })

@app.post("/predict")
def predict():
    if model is None:
        return jsonify({"error": "Model failed to load", "detail": str(LOAD_ERROR)}), 500
    try:
        data = request.get_json(silent=True) or {}
        received = {
            "Occasion":  (data.get("Occasion")  or "").strip(),
            "Recipient": (data.get("Recipient") or "").strip(),
            "AgeGroup":  (data.get("AgeGroup")  or "").strip(),
            "Interests": (data.get("Interests") or "").strip(),
            "GiftStyle": (data.get("GiftStyle") or "").strip(),
            "Budget":    (data.get("Budget")    or "").strip(),
        }

        encoded = []
        for col in FEATURES:
            val = received[col]
            if not val:
                return jsonify({"error": f"Missing field: {col}"}), 400
            cmap = class_maps.get(col, {})
            key = val.lower()
            if key not in cmap:
                valid_sample = sorted(list(cmap.keys()))[:50]
                return jsonify({
                    "error": f"Invalid value '{val}' for '{col}'",
                    "valid_options_sample": valid_sample
                }), 400
            encoded.append(cmap[key])

        pred_code = int(model.predict([encoded])[0])
        if TARGET in label_encoders:
            predicted_category = label_encoders[TARGET].inverse_transform([pred_code])[0]
        else:
            predicted_category = str(pred_code)

        return jsonify({"predicted_category": predicted_category})
    except Exception:
        return jsonify({"error": "Server error", "detail": traceback.format_exc()}), 500


@app.post("/shop-suggest")
def shop_suggest():
    """
    Body must include:
      Occasion, Recipient, AgeGroup, Interests, GiftStyle, Budget, PredictedCategory
    Returns:
      { "category": "...",
        "suggestions": [ {title, reason, price_hint, search_query, links}, ... ] }
    """
    try:
        body = request.get_json(silent=True) or {}
        required = ["Occasion","Recipient","AgeGroup","Interests","GiftStyle","Budget","PredictedCategory"]
        missing = [k for k in required if not (body.get(k) or "").strip()]
        if missing:
            return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

        items, err = _call_gemini_for_items(body)
        if err or not items:
            return jsonify({"error": f"Suggestion service failed: {err or 'no items'}"}), 502

        enriched = []
        for it in items:
            q = it.get("search_query") or it.get("title","")
            links = _make_market_links(q)
            enriched.append({
                "title": it.get("title"),
                "reason": it.get("reason"),
                "price_hint": it.get("price_hint"),
                "search_query": q,
                "links": links  # {aliexpress, ebay}
            })

        return jsonify({"category": body.get("PredictedCategory"), "suggestions": enriched})

    except Exception:
        return jsonify({"error": "Server error", "detail": traceback.format_exc()}), 500


if __name__ == "__main__":
    # Visit http://127.0.0.1:5000/health to verify everything is loaded.
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)
