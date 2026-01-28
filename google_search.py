import os
import requests
import logging
from dotenv import load_dotenv
from livekit.agents import function_tool
from datetime import datetime

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
import os
import requests
import logging
from dotenv import load_dotenv
from livekit.agents import function_tool
from datetime import datetime

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@function_tool
async def google_search(query: str) -> str:
    """
    🔍 Smart Search:
    - Fetches LIVE news updates first
    - Falls back to Google Web Search
    - Returns a clean, well-formatted organized result
    """
    logger.info(f"Query प्राप्त हुई: {query}")

    gnews_api = os.getenv("GNEWS_API_KEY")
    google_api = os.getenv("GOOGLE_SEARCH_API_KEY")
    search_engine_id = os.getenv("SEARCH_ENGINE_ID")

    final_output = []
    divider = "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

    # ------------------------------------------------------------
    # 🔹 1. Try GNews API (for live news updates)
    # ------------------------------------------------------------
    if gnews_api:
        try:
            logger.info("Fetching LIVE news updates...")
            news_url = f"https://gnews.io/api/v4/search"
            params = {
                "q": query,
                "lang": "en",
                "country": "in",
                "max": 5,
                "apikey": gnews_api
            }
            res = requests.get(news_url, params=params)

            if res.status_code == 200:
                articles = res.json().get("articles", [])
                if articles:
                    news_section = f"🗞 **LIVE NEWS UPDATES for '{query}'**\n{divider}\n"
                    for i, art in enumerate(articles, start=1):
                        title = art.get("title", "No title")
                        url = art.get("url", "")
                        desc = art.get("description", "")
                        src = art.get("source", {}).get("name", "Unknown Source")
                        published = art.get("publishedAt", "")[:16].replace("T", " ")
                        news_section += (
                            f"**{i}. {title}**\n"
                            f"📍 *{src}* — 🕒 {published}\n"
                            f"📝 {desc}\n"
                            f"🔗 [Read more]({url})\n{divider}\n"
                        )
                    final_output.append(news_section)
                else:
                    logger.info("No news found, switching to Google Search.")
            else:
                logger.warning(f"GNews error: {res.status_code}")
        except Exception as e:
            logger.error(f"GNews Error: {e}")

    # ------------------------------------------------------------
    # 🔹 2. Google Custom Search (as fallback)
    # ------------------------------------------------------------
    if google_api and search_engine_id:
        try:
            logger.info("Fetching results from Google Custom Search API...")
            url = "https://www.googleapis.com/customsearch/v1"
            params = {"key": google_api, "cx": search_engine_id, "q": query, "num": 5}
            res = requests.get(url, params=params)

            if res.status_code == 200:
                items = res.json().get("items", [])
                if items:
                    web_section = f"🌐 **WEB SEARCH RESULTS for '{query}'**\n{divider}\n"
                    for i, item in enumerate(items, start=1):
                        title = item.get("title", "No title")
                        link = item.get("link", "")
                        snippet = item.get("snippet", "")
                        web_section += (
                            f"**{i}. {title}**\n"
                            f"📝 {snippet}\n"
                            f"🔗 [Visit Site]({link})\n{divider}\n"
                        )
                    final_output.append(web_section)
                else:
                    final_output.append("❌ कोई परिणाम नहीं मिले।")
            else:
                final_output.append(f"⚠️ Google Search Error: {res.status_code} - {res.text}")
        except Exception as e:
            logger.error(f"Google Search Error: {e}")
            final_output.append(f"❌ Error: {str(e)}")
    else:
        final_output.append("❌ API keys या Search Engine ID missing है।")

    # ------------------------------------------------------------
    # 🧩 Combine and return neatly
    # ------------------------------------------------------------
    return "\n\n".join(final_output) if final_output else "❌ कोई डेटा नहीं मिला।"


@function_tool
async def time_date() -> str:
    return datetime.now().isoformat()
