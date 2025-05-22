import asyncio
import logging
from datetime import datetime
from typing import List, Dict, Optional, Tuple
from urllib.parse import urljoin

from crawl4ai import AsyncWebCrawler, CrawlerRunConfig, BrowserConfig, CacheMode
from crawl4ai.deep_crawling import BFSDeepCrawlStrategy
from crawl4ai.models import CrawlResult

# Import configurations
try:
    import config
except ImportError:
    # Fallback if config.py is not in the same directory or for testing
    class MockConfig:
        LOG_FILE = "fallback_crawler.log"
        LOG_LEVEL = "INFO"
        # Add other necessary configs if crawler.py directly uses them beyond logging
    config = MockConfig()


# Setup logging
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL.upper(), logging.INFO),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(config.LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# --- Date Extraction Logic ---
# This will be very basic for now and can be expanded.
# It tries to find dates in common formats.
# A more robust solution would involve looking for specific meta tags,
# JSON-LD data, or using NLP, but that's more complex.

def extract_publication_date_from_text(text: str) -> Optional[str]:
    '''
    Tries to find a date in YYYY-MM-DD or similar common formats from text.
    This is a placeholder and likely needs to be much more sophisticated.
    '''
    # Add more regex patterns for different date formats as needed
    # Example: "Published on: Jan 01, 2024", "2024/01/01", "01 January 2024"
    import re
    patterns = [
        r'(\d{4}-\d{1,2}-\d{1,2})', # YYYY-MM-DD
        r'(\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{4})', # DD Month YYYY
        r'((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},\s+\d{4})' # Month DD, YYYY
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            try:
                # Attempt to parse and reformat to YYYY-MM-DD to standardize
                # This part needs a robust date parsing library if formats vary widely
                date_str = match.group(1)
                # Basic parsing for YYYY-MM-DD
                if re.match(r'\d{4}-\d{1,2}-\d{1,2}', date_str):
                    parsed_date = datetime.strptime(date_str, '%Y-%m-%d')
                    return parsed_date.strftime('%Y-%m-%d')
                # Add more complex parsing for other matched formats here
                # For now, just return the matched string if not YYYY-MM-DD
                # A library like dateutil.parser would be very helpful here
                logger.debug(f"Extracted raw date string: {date_str}")
                # Simple attempt to parse common English month formats
                try:
                    parsed_date = datetime.strptime(date_str, '%d %B %Y')
                    return parsed_date.strftime('%Y-%m-%d')
                except ValueError:
                    pass
                try:
                    parsed_date = datetime.strptime(date_str, '%B %d, %Y')
                    return parsed_date.strftime('%Y-%m-%d')
                except ValueError:
                    pass
                # If parsing fails, return the raw string, or None if it's not usable
                return date_str # Or None if this format isn't useful
            except Exception as e:
                logger.debug(f"Could not parse extracted date string '{match.group(1)}': {e}")
                continue
    return None

def is_within_date_range(publication_date_str: str, start_date_str: str, end_date_str: str) -> bool:
    '''
    Checks if the given publication_date_str is within the start and end date strings.
    Assumes dates are in 'YYYY-MM-DD' format.
    '''
    try:
        publication_date = datetime.strptime(publication_date_str, '%Y-%m-%d').date()
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
        end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
        return start_date <= publication_date <= end_date
    except ValueError as e:
        logger.warning(f"Could not parse date for comparison: {publication_date_str}, {start_date_str}, {end_date_str}. Error: {e}")
        return False

async def crawl_portal(
    portal_url: str,
    crawl_depth: int,
    date_range: Tuple[str, str],
    browser_config: Optional[BrowserConfig] = None,
    run_config: Optional[CrawlerRunConfig] = None
) -> List[Dict]:
    '''
    Crawls a single portal URL, filters articles by date, and extracts content.

    Args:
        portal_url: The starting URL of the portal.
        crawl_depth: The maximum depth to crawl.
        date_range: A tuple (start_date_str, end_date_str) for filtering.
        browser_config: Optional crawl4ai BrowserConfig.
        run_config: Optional crawl4ai CrawlerRunConfig.

    Returns:
        A list of dictionaries, where each dictionary contains data
        for a successfully processed and filtered article.
        Expected keys: "url", "title", "publication_date", "raw_markdown", "cleaned_html"
    '''
    processed_articles: List[Dict] = []
    
    if browser_config is None:
        browser_config = BrowserConfig(headless=True, verbose=False) # Default
    
    if run_config is None:
        run_config = CrawlerRunConfig(
            deep_crawl_strategy=BFSDeepCrawlStrategy(max_depth=crawl_depth, include_external=False),
            cache_mode=CacheMode.ENABLED,
            verbose=False,
            # Consider adding a scraping strategy if default isn't enough
            # e.g., scraping_strategy=LXMLWebScrapingStrategy(),
        )
    elif run_config.deep_crawl_strategy is None :
        run_config.deep_crawl_strategy = BFSDeepCrawlStrategy(max_depth=crawl_depth, include_external=False)
    
    # Ensure max_depth is set if a strategy was passed without it
    if hasattr(run_config.deep_crawl_strategy, 'max_depth'):
        run_config.deep_crawl_strategy.max_depth = crawl_depth


    logger.info(f"Starting crawl for {portal_url} with depth {crawl_depth}")

    try:
        async with AsyncWebCrawler(config=browser_config) as crawler:
            # The arun method with deep_crawl_strategy will yield multiple CrawlResult objects
            # if stream=True, or a list if stream=False (default).
            # For simplicity here, let's assume stream=False or iterate if it's async iterable.
            results = await crawler.arun(url=portal_url, config=run_config)
            
            if not isinstance(results, list): # If arun returns an async generator (stream=True)
                results = [res async for res in results]

            logger.info(f"Crawled {len(results)} pages from {portal_url}. Now filtering by date...")

            for result in results:
                if not result.success:
                    logger.error(f"Failed to crawl {result.url}: {result.error_message}")
                    continue

                # Attempt to get publication date
                # 1. From metadata (if crawl4ai extracts it, depends on site structure)
                pub_date_str = result.metadata.get('date') or \
                               result.metadata.get('publish_date') or \
                               result.metadata.get('publication_date')

                # 2. If not in metadata, try to extract from the content
                # Using cleaned_html as it might contain more structured date info than raw markdown
                if not pub_date_str and result.cleaned_html:
                    # A more targeted extraction from specific elements (e.g., <time> tag, meta tags)
                    # would be better here. For now, a general text search.
                    # soup = BeautifulSoup(result.cleaned_html, 'html.parser')
                    # time_tag = soup.find('time')
                    # if time_tag and time_tag.has_attr('datetime'):
                    #    pub_date_str = time_tag['datetime']
                    # else:
                    #    pub_date_str = extract_publication_date_from_text(result.cleaned_html[:2000]) # Search in first 2000 chars
                    pub_date_str = extract_publication_date_from_text(result.cleaned_html[:2000])


                if not pub_date_str:
                    logger.debug(f"No publication date found for {result.url}. Skipping date filter.")
                    # Decide if you want to include pages without dates, or skip them.
                    # For now, let's skip if date_range is strict.
                    # If you want to include them, comment out `continue`
                    # and handle None pub_date_str later.
                    continue


                # Standardize and validate date format if possible
                # For now, assuming extract_publication_date_from_text tries to return YYYY-MM-DD
                
                is_valid_date_format = False
                try:
                    datetime.strptime(pub_date_str, '%Y-%m-%d')
                    is_valid_date_format = True
                except (ValueError, TypeError):
                    logger.warning(f"Extracted date '{pub_date_str}' for {result.url} is not in YYYY-MM-DD. Attempting to parse.")
                    # Try to parse with more flexible parser (e.g. dateutil) or skip
                    # For this example, we'll just log and skip if not YYYY-MM-DD
                    # In a real scenario, use dateutil.parser.parse(pub_date_str).strftime('%Y-%m-%d')
                    pass # It will be caught by is_within_date_range's parsing

                if not is_valid_date_format: # if not YYYY-MM-DD, skip for now
                    logger.warning(f"Date '{pub_date_str}' for {result.url} not in expected YYYY-MM-DD format. Skipping.")
                    continue


                if is_within_date_range(pub_date_str, date_range[0], date_range[1]):
                    title = result.metadata.get('title', 'No Title Found')
                    logger.info(f"Article '{title}' from {result.url} (Date: {pub_date_str}) is within range. Processing.")
                    
                    article_data = {
                        "url": result.url,
                        "title": title,
                        "publication_date": pub_date_str,
                        "raw_markdown": result.markdown.raw_markdown if result.markdown else "",
                        "fit_markdown": result.markdown.fit_markdown if result.markdown else "", # For LLM
                        "cleaned_html": result.cleaned_html, # Potentially for better synopsis or if markdown is poor
                        # Add other fields as necessary, e.g. result.metadata
                    }
                    processed_articles.append(article_data)
                else:
                    logger.debug(f"Article from {result.url} (Date: {pub_date_str}) is outside date range.")

    except Exception as e:
        logger.error(f"An error occurred while crawling {portal_url}: {e}", exc_info=True)
    
    logger.info(f"Finished crawl for {portal_url}. Found {len(processed_articles)} articles within date range.")
    return processed_articles

# --- Example Usage (for testing this module directly) ---
async def main_test():
    # Make sure config.py is in the same directory or PYTHONPATH
    # For testing, you might want to use specific test URLs and date ranges
    try:
        from config import URL_LIST, DATE_RANGE, CRAWL_DEPTH
    except ImportError:
        logger.error("config.py not found. Please create it or run this from the project root.")
        # Fallback for direct testing if config.py is missing
        URL_LIST = ["https://www.pharmnet.com.cn/news/"] # Example, use a more specific news list page
        DATE_RANGE = ("2024-01-01", "2024-03-31") # Adjust for testing
        CRAWL_DEPTH = 1 # Keep depth low for testing
        logger.warning("Using fallback configurations for testing crawler.py")


    if not URL_LIST:
        logger.info("No URLs to crawl in the test list.")
        return

    # Example: Crawl the first URL from the list
    test_url = URL_LIST[0]
    
    logger.info(f"--- Starting test crawl for {test_url} ---")
    
    # Example of more specific browser and run configs
    # browser_cfg = BrowserConfig(
    #     headless=True,
    #     user_agent="MyCustomCrawler/1.0",
    #     verbose=True
    # )
    # run_cfg = CrawlerRunConfig(
    #     deep_crawl_strategy=BFSDeepCrawlStrategy(max_depth=CRAWL_DEPTH, include_external=False),
    #     cache_mode=CacheMode.BYPASS, # Bypass cache for testing if content changes often
    #     js_code="window.scrollTo(0, document.body.scrollHeight);", # Example JS execution
    #     verbose=True
    # )

    articles = await crawl_portal(
        portal_url=test_url,
        crawl_depth=CRAWL_DEPTH,
        date_range=DATE_RANGE
        # browser_config=browser_cfg, # Optional
        # run_config=run_cfg  # Optional
    )

    if articles:
        logger.info(f"--- Test crawl for {test_url} completed. Found {len(articles)} articles: ---")
        for i, article in enumerate(articles):
            logger.info(f"Article {i+1}:")
            logger.info(f"  URL: {article['url']}")
            logger.info(f"  Title: {article['title']}")
            logger.info(f"  Publication Date: {article['publication_date']}")
            logger.info(f"  Markdown Length: {len(article['raw_markdown'])}")
            logger.info(f"  Fit Markdown Length: {len(article['fit_markdown'])}")
            logger.info("-" * 20)
    else:
        logger.info(f"--- Test crawl for {test_url} completed. No articles found within the date range. ---")

if __name__ == '__main__':
    # This allows running crawler.py directly for testing purposes.
    # Note: Ensure any dependencies like `config.py` are accessible.
    asyncio.run(main_test())
