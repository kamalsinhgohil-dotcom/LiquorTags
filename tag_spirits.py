import time
import re
import requests
from bs4 import BeautifulSoup
import pandas as pd

INPUT_FILE = "Product-Level-Tags-for-Listing-Spirits.xlsx"
OUTPUT_FILE = "Product-Level-Tags-for-Listing-Spirits_tagged.xlsx"
CSV_OUTPUT_FILE = "Product-Level-Tags-for-Listing-Spirits_tagged.csv"
PRODUCT_COL = "Product "  # note the space – matches your file exactly

# ---------- Tag list ----------
ALLOWED_TAGS = [
    "Best Seller",
    "New",
    "Trending",
    "Award Winning",
    "Single Barrel",
    "Limited Edition",
    "Barrel Select",
    "Sale",
    "Holiday Special",
    "Premium",
    "Unique",
    "Additive Free",
]

# ---------- Helper: clean text ----------
def norm_text(t: str) -> str:
    return re.sub(r"\s+", " ", str(t).strip().lower())

# ---------- 1) Name-based hard rules ----------
def tag_from_name(name: str):
    n = norm_text(name)

    # Very explicit structural attributes
    if "single barrel" in n:
        return "Single Barrel"
    if "barrel select" in n or "select barrel" in n or "select reserve" in n:
        return "Barrel Select"
    if "limited" in n or "small batch" in n or "special edition" in n or "limited edition" in n:
        return "Limited Edition"
    if "additive free" in n or "no additives" in n:
        return "Additive Free"

    # Premium cues
    if any(k in n for k in ["añejo", "anejo", "extra añejo", "extra anejo", "xo", "vsop", "xo ", "reserve", "reserva", "gran ", "grand ", "royal", "rare"]):
        return "Premium"

    # Bottle/packaging uniqueness (very rough – you can tweak)
    if any(k in n for k in ["decanter", "skull", "dragon", "samurai", "horse", "shaped bottle"]):
        return "Unique"

    # Holiday cues
    if any(k in n for k in ["christmas", "xmas", "holiday", "eggnog", "pumpkin spice", "gingerbread"]):
        return "Holiday Special"

    return None  # let web-based logic decide


# ---------- 2) Google search helpers ----------
# NOTE: this uses normal Google HTML, which is fragile and must respect robots/ToS.
# For production, replace with a proper search API.
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; TagBot/1.0; +https://example.com/bot)"
}

def google_search(query, num_results=5, pause=3.0):
    """
    Very simple Google search scraper.
    For production, replace with a custom search API.
    """
    url = "https://www.google.com/search"
    params = {"q": query, "num": num_results}
    resp = requests.get(url, params=params, headers=HEADERS, timeout=15)
    time.sleep(pause)  # be gentle
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")

    results = []
    for g in soup.select("div.g"):
        a = g.select_one("a")
        if not a:
            continue
        href = a.get("href", "")
        title_el = g.select_one("h3")
        title = title_el.get_text(" ", strip=True) if title_el else ""
        snippet_el = g.select_one("span.aCOpRe, div.VwiC3b")
        snippet = snippet_el.get_text(" ", strip=True) if snippet_el else ""
        if href and title:
            results.append(
                {
                    "url": href,
                    "title": title,
                    "snippet": snippet,
                }
            )
    return results


# ---------- 3) Infer tags from search results ----------
def infer_tags_from_results(name, results):
    """
    Decide tags using how the product appears in Google/Total Wine context.
    """
    n = norm_text(name)

    is_rtd = any(k in n for k in ["ready to drink", "rtd", "cocktail", "margarita", "spritz", "seltzer"])
    tags_score = {t: 0 for t in ALLOWED_TAGS}

    for r in results:
        url = r["url"].lower()
        title = norm_text(r["title"])
        snippet = norm_text(r["snippet"])

        text = title + " " + snippet

        # Bias towards Total Wine and big retailers
        if "totalwine.com" in url:
            site_weight = 3
        elif any(domain in url for domain in ["drizly", "instacart", "reservebar", "flaviar", "wine.com"]):
            site_weight = 2
        else:
            site_weight = 1

        # Best Seller / Most popular / Customer favorites
        if any(k in text for k in ["best seller", "bestseller", "customer favorite", "most popular", "top selling", "top seller", "top pick"]):
            tags_score["Best Seller"] += 2 * site_weight

        # New
        if any(k in text for k in ["new arrival", "new!", "new release", "just released"]):
            tags_score["New"] += 2 * site_weight

        # Trending
        if any(k in text for k in ["trending", "hot right now", "popular right now", "going viral"]):
            tags_score["Trending"] += 2 * site_weight

        # Award Winning
        if any(k in text for k in ["award winning", "double gold", "gold medal", "silver medal", "bronze medal", "best gin", "best whiskey", "best rum", "rated", "score", "points"]):
            tags_score["Award Winning"] += 2 * site_weight

        # Holiday Special
        if any(k in text for k in ["holiday", "christmas", "thanksgiving", "seasonal", "limited time", "holiday pack"]):
            tags_score["Holiday Special"] += 1 * site_weight

        # Premium
        if any(k in text for k in ["luxury", "super premium", "ultra premium", "prestige", "iconic", "high-end"]):
            tags_score["Premium"] += 1 * site_weight

    # RTD & flavored trending bias
    if is_rtd:
        tags_score["Trending"] += 2

    # Pick best scored non-structural tag
    best_tag = None
    best_score = 0
    for tag, score in tags_score.items():
        if score > best_score:
            best_score = score
            best_tag = tag

    return best_tag if best_score > 0 else None


def decide_tags_for_product(name):
    """
    Combine name-based rules + web search inference.
    Returns (final_tag, total_wine_tag).
    """
    # 1) Structural / obvious tag from name
    structural = tag_from_name(name)

    # 2) Web search for deeper positioning
    query_tw = f'"{name}" site:totalwine.com'
    try:
        results = google_search(query_tw)
        if not results:
            # fallback generic search
            results = google_search(f'"{name}" spirits')
    except Exception as e:
        print(f"[WARN] Search failed for {name}: {e}")
        results = []

    inferred = infer_tags_from_results(name, results)

    # Final logic:
    # - For Final Tag: prefer structural; if none, use inferred.
    # - For Total Wine Final Tag: prefer inferred (because it’s ecommerce positioning); if none, use structural.
    final_tag = structural or inferred or ""
    tw_tag = inferred or structural or ""

    # Ensure tags are from allowed list or blank
    if final_tag not in ALLOWED_TAGS:
        final_tag = ""
    if tw_tag not in ALLOWED_TAGS:
        tw_tag = ""

    return final_tag, tw_tag


def main():
    print("Loading Excel:", INPUT_FILE)
    df = pd.read_excel(INPUT_FILE)

    if PRODUCT_COL not in df.columns:
        raise ValueError(f"Expected column '{PRODUCT_COL}' not found. Columns: {list(df.columns)}")

    final_tags = []
    tw_tags = []

    for idx, row in df.iterrows():
        name = str(row[PRODUCT_COL])
        print(f"[{idx+1}/{len(df)}] Tagging: {name}")
        try:
            final_tag, tw_tag = decide_tags_for_product(name)
        except Exception as e:
            print(f"[ERROR] Tagging failed for {name}: {e}")
            final_tag, tw_tag = "", ""
        print(f"  → Final Tag: {final_tag}, TW Tag: {tw_tag}")
        final_tags.append(final_tag)
        tw_tags.append(tw_tag)

    # Ensure columns exist, then write
    df["Final Tag"] = final_tags
    df["Total Wine Final Tag"] = tw_tags

    print("Saving tagged file to:", OUTPUT_FILE)
    df.to_excel(OUTPUT_FILE, index=False)
    
    print("Saving CSV file to:", CSV_OUTPUT_FILE)
    df.to_csv(CSV_OUTPUT_FILE, index=False)
    print("Done.")


if __name__ == "__main__":
    main()
