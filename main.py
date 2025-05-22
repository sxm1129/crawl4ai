import asyncio
import logging
import os

# Import project modules
try:
    import config as app_config # Using alias for clarity
    from crawler import crawl_portal
    from llm_analyzer import analyze_content_with_llm # llm_client will be handled carefully
    from data_processor import process_and_save_all
except ImportError as e:
    # Ensure logging is available for this critical error, even if config fails to load
    logging.basicConfig(level=logging.CRITICAL, format='%(asctime)s - %(levelname)s - %(message)s')
    logging.critical(f"Failed to import one or more project modules: {e}. Ensure all .py files are present.", exc_info=True)
    raise SystemExit(f"Critical module import failed: {e}")


# User-provided API key, directly embedded as per user's feedback.
# In a real app, this should ideally come from config or environment variables.
USER_PROVIDED_API_KEY = "sk-7LLnPlKU8nJSlqGEsvC2UCaJnV8I95_Q"

# Global reference for the LLM client, to be initialized properly.
# This helps manage the client that analyze_content_with_llm will use.
llm_client_instance = None

def setup_logging():
    """Configures logging for the application."""
    log_level_str = getattr(app_config, 'LOG_LEVEL', "INFO").upper()
    log_level = getattr(logging, log_level_str, logging.INFO)
    
    # Use basicConfig to set up root logger handlers and formatting
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(getattr(app_config, 'LOG_FILE', 'main_app.log')),
            logging.StreamHandler()
        ]
    )
    return logging.getLogger(__name__) # Return main application logger

logger = setup_logging() # Initialize logger early


def initialize_llm_client():
    """Initializes or re-initializes the LLM client, prioritizing user-provided key."""
    global llm_client_instance
    
    try:
        from openai import OpenAI
        import llm_analyzer # Import the module itself
    except ImportError:
        logger.error("OpenAI library not found. Cannot initialize LLM client.")
        return

    config_api_key = getattr(app_config, 'LLM_API_KEY', '')
    config_base_url = getattr(app_config, 'LLM_BASE_URL', 'https://mas.moments8.com/api/v1')
    
    final_api_key = USER_PROVIDED_API_KEY
    is_placeholder_in_config = not config_api_key or config_api_key.startswith("sk-YOUR_") or len(config_api_key) < 20

    if not is_placeholder_in_config and config_api_key != USER_PROVIDED_API_KEY:
        logger.warning(f"Using LLM_API_KEY from config.py ('{config_api_key[:10]}...') as it's set and different from the user-provided one.")
        final_api_key = config_api_key
    elif is_placeholder_in_config:
        logger.info(f"Using user-provided API key ('{USER_PROVIDED_API_KEY[:10]}...') as config.py key is a placeholder.")
    else:
        logger.info(f"Using API key ('{final_api_key[:10]}...') as specified (matches user-provided/config).")


    if not final_api_key:
        logger.error("No valid LLM API key available. LLM analysis will fail.")
        if hasattr(llm_analyzer, 'llm_client'): llm_analyzer.llm_client = None
        return

    try:
        llm_client_instance = OpenAI(api_key=final_api_key, base_url=config_base_url)
        llm_analyzer.llm_client = llm_client_instance # Update client in the imported module
        logger.info(f"LLM client initialized and set in llm_analyzer module with key '{final_api_key[:10]}...'.")
    except Exception as e:
        logger.error(f"Failed to initialize OpenAI client: {e}", exc_info=True)
        if hasattr(llm_analyzer, 'llm_client'): llm_analyzer.llm_client = None


async def process_single_article(article_data_from_crawler: dict) -> dict:
    """Analyzes a single article with LLM and prepares it for final storage."""
    title_for_log = article_data_from_crawler.get('title', article_data_from_crawler.get('url', 'Unknown Article'))
    logger.info(f"Processing article for LLM analysis: {title_for_log}")
    
    content_to_analyze = article_data_from_crawler.get('fit_markdown', '') or article_data_from_crawler.get('raw_markdown', '')
    
    if not content_to_analyze:
        logger.warning(f"No markdown content found for article: {title_for_log}. Skipping LLM analysis.")
        article_data_from_crawler['synopsis'] = "Error: No content for LLM analysis"
        article_data_from_crawler['author'] = None
        article_data_from_crawler['llm_error'] = "No content for LLM"
        return article_data_from_crawler

    try:
        llm_result = await asyncio.to_thread(
            analyze_content_with_llm,
            content_markdown=content_to_analyze,
            article_title=article_data_from_crawler.get('title'),
            article_url=article_data_from_crawler.get('url')
        )
    except Exception as e:
        logger.error(f"Unexpected error calling analyze_content_with_llm for '{title_for_log}': {e}", exc_info=True)
        llm_result = {"synopsis": None, "author": None, "error": f"Async wrapper error: {e}"}

    article_data_from_crawler['synopsis'] = llm_result.get('synopsis')
    article_data_from_crawler['author'] = llm_result.get('author')
    article_data_from_crawler['llm_error'] = llm_result.get('error')
    
    if llm_result.get('error'):
        logger.error(f"LLM analysis failed for {title_for_log}: {llm_result.get('error')}")
    else:
        logger.info(f"LLM analysis successful for: {title_for_log}")
        
    return article_data_from_crawler


async def main():
    """Main orchestration function."""
    logger.info("Starting main application workflow.")
    initialize_llm_client()

    if not hasattr(app_config, 'URL_LIST') or not app_config.URL_LIST:
        logger.error("URL_LIST not configured in config.py or is empty. Exiting.")
        return

    crawl_tasks = []
    for portal_url in app_config.URL_LIST:
        logger.info(f"Initiating crawl for portal: {portal_url}")
        crawl_tasks.append(
            crawl_portal(
                portal_url=portal_url,
                crawl_depth=getattr(app_config, 'CRAWL_DEPTH', 1),
                date_range=getattr(app_config, 'DATE_RANGE', (None, None))
            )
        )
    
    list_of_article_lists = await asyncio.gather(*crawl_tasks, return_exceptions=True)
    
    articles_for_llm_analysis = []
    for i, result_item in enumerate(list_of_article_lists):
        portal_url = app_config.URL_LIST[i]
        if isinstance(result_item, Exception):
            logger.error(f"Crawling portal {portal_url} failed: {result_item}", exc_info=result_item)
        elif result_item is None:
             logger.warning(f"Crawling portal {portal_url} returned None. Expected a list.")
        else:
            logger.info(f"Portal {portal_url} crawling returned {len(result_item)} articles for date range.")
            articles_for_llm_analysis.extend(result_item)

    if not articles_for_llm_analysis:
        logger.info("No articles found from any portal that match criteria. Exiting.")
        return
        
    logger.info(f"Total {len(articles_for_llm_analysis)} articles gathered for LLM analysis.")

    llm_processing_tasks = [process_single_article(article_data) for article_data in articles_for_llm_analysis]
    processed_articles_with_llm = await asyncio.gather(*llm_processing_tasks, return_exceptions=True)

    final_articles_to_save = []
    for i, llm_result_item in enumerate(processed_articles_with_llm):
        original_article_data = articles_for_llm_analysis[i]
        title_for_log = original_article_data.get('title', original_article_data.get('url', 'Unknown Article'))

        if isinstance(llm_result_item, Exception):
            logger.error(f"LLM processing for article '{title_for_log}' failed: {llm_result_item}", exc_info=llm_result_item)
            original_article_data['llm_error'] = str(llm_result_item)
            original_article_data['synopsis'] = "Error during LLM processing."
            final_articles_to_save.append(original_article_data)
        elif llm_result_item:
            final_articles_to_save.append(llm_result_item)

    if not final_articles_to_save:
        logger.info("No articles were successfully processed or prepared for saving. Exiting.")
        return

    logger.info(f"Total articles to save (after LLM processing/attempts): {len(final_articles_to_save)}")
    
    logger.info("Starting data saving process...")
    try:
        await asyncio.to_thread(process_and_save_all, final_articles_to_save)
        logger.info("Data saving process completed.")
    except Exception as e:
        logger.error(f"An error occurred during the saving process: {e}", exc_info=True)

    logger.info("Main application workflow finished.")


if __name__ == '__main__':
    output_dir = getattr(app_config, 'OUTPUT_DIRECTORY', 'output_data')
    if not os.path.exists(output_dir):
        os.makedirs(output_dir, exist_ok=True)
    
    logger.info(f"Application started directly via main.py. Log level: {logging.getLogger().getEffectiveLevel()}.")
    
    asyncio.run(main())
    
    logger.info("Application finished.")
