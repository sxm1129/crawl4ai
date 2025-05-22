import os
import logging
from typing import Dict, Optional, Tuple

# Attempt to import OpenAI client, assuming it's installed
try:
    from openai import OpenAI, APIConnectionError, RateLimitError, APIStatusError
except ImportError:
    logging.error("OpenAI library not installed. Please install it via 'pip install openai'")
    # Define dummy classes for OpenAI exceptions if not installed, so the rest of the code can be parsed
    class OpenAI: pass
    class APIConnectionError(Exception): pass
    class RateLimitError(Exception): pass
    class APIStatusError(Exception): pass


# Import configurations
try:
    import config as app_config # Use an alias to avoid confusion with other 'config' variables
except ImportError:
    logging.warning("llm_analyzer.py: config.py not found. Using fallback LLM configurations.")
    class MockConfig:
        LLM_API_KEY = "sk-YOUR_FALLBACK_API_KEY"
        LLM_BASE_URL = "https://mas.moments8.com/api/v1" # Default from issue
        LLM_MODEL_NAME = "deepseek-r1-distill-qwen-32b" # Default from issue
        LOG_FILE = "fallback_llm_analyzer.log"
        LOG_LEVEL = "INFO"
    app_config = MockConfig()

# Setup logger for this module
logger = logging.getLogger(__name__)
# Ensure logging is configured if this module is run standalone or if main app didn't set it up yet.
if not logger.handlers:
    log_level_to_set = getattr(logging, app_config.LOG_LEVEL.upper(), logging.INFO)
    logging.basicConfig(
        level=log_level_to_set,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(getattr(app_config, 'LOG_FILE', 'llm_analyzer.log')),
            logging.StreamHandler()
        ]
    )


# Initialize the OpenAI client
# The API key can also be set via the OPENAI_API_KEY environment variable.
# If config.LLM_API_KEY is "sk-YOUR_API_KEY_HERE" or similar, it might indicate it wasn't updated.
# Real applications should have better key management.

llm_client = None
if hasattr(app_config, 'LLM_API_KEY') and app_config.LLM_API_KEY and not app_config.LLM_API_KEY.startswith("sk-YOUR_"):
    try:
        llm_client = OpenAI(
            api_key=app_config.LLM_API_KEY,
            base_url=app_config.LLM_BASE_URL
        )
    except Exception as e:
        logger.error(f"Failed to initialize OpenAI client: {e}", exc_info=True)
else:
    logger.warning(
        "LLM_API_KEY not configured properly in config.py or environment. LLM analysis will be skipped."
    )


def analyze_content_with_llm(
    content_markdown: str,
    article_title: Optional[str] = "Unknown Title",
    article_url: Optional[str] = "Unknown URL"
) -> Dict[str, Optional[str]]:
    '''
    Analyzes the given markdown content using the configured LLM.

    Args:
        content_markdown: The markdown content of the article to analyze.
        article_title: The title of the article (for context).
        article_url: The URL of the article (for context).

    Returns:
        A dictionary containing:
        - "synopsis": A summary of the content.
        - "author": The identified author (if any).
        - "error": An error message if analysis failed.
    '''
    if not llm_client:
        logger.warning("LLM client not initialized. Skipping LLM analysis.")
        return {"synopsis": None, "author": None, "error": "LLM client not initialized"}

    if not content_markdown:
        logger.warning(f"No content provided for LLM analysis for article: {article_title} ({article_url}).")
        return {"synopsis": None, "author": None, "error": "No content provided"}

    prompt = f"""
Please analyze the following article content. The article is titled "{article_title}" and was sourced from {article_url}.

Article Content (Markdown):
---
{content_markdown}
---

Based on the content, please provide:
1.  A concise synopsis of the article.
2.  The author of the article, if mentioned or clearly identifiable from the text. If not found, state "Not found".

Format your response as follows:
Synopsis: [Your generated synopsis here]
Author: [Identified author or "Not found"]
"""

    try:
        logger.debug(f"Sending content from {article_url} to LLM for analysis. Content length: {len(content_markdown)}")
        
        completion = llm_client.chat.completions.create(
            model=app_config.LLM_MODEL_NAME,
            messages=[
                {'role': 'user', 'content': prompt}
            ],
            temperature=0.5, # Adjust for desired creativity/factuality
            max_tokens=1000  # Adjust based on expected output length
        )

        response_text = completion.choices[0].message.content
        logger.debug(f"LLM response for {article_url}: {response_text}")

        # Parse the response
        synopsis: Optional[str] = None
        author: Optional[str] = None

        for line in response_text.splitlines():
            if line.lower().startswith("synopsis:"):
                synopsis = line.split(":", 1)[1].strip()
            elif line.lower().startswith("author:"):
                author = line.split(":", 1)[1].strip()
                if author.lower() == "not found":
                    author = None # Standardize to None if not found

        if synopsis is None: # Fallback if parsing fails
            logger.warning(f"Could not parse synopsis from LLM response for {article_url}. Using full response as synopsis.")
            # synopsis = response_text # Or handle as an error
            return {"synopsis": response_text, "author": author, "error": "Failed to parse LLM response for synopsis"}


        return {"synopsis": synopsis, "author": author, "error": None}

    except APIConnectionError as e:
        logger.error(f"LLM API connection error for {article_url}: {e}", exc_info=True)
        return {"synopsis": None, "author": None, "error": f"API Connection Error: {e}"}
    except RateLimitError as e:
        logger.error(f"LLM rate limit exceeded for {article_url}: {e}", exc_info=True)
        return {"synopsis": None, "author": None, "error": f"Rate Limit Error: {e}"}
    except APIStatusError as e:
        logger.error(f"LLM API status error for {article_url} (Status code: {e.status_code}): {e.message}", exc_info=True)
        return {"synopsis": None, "author": None, "error": f"API Status Error {e.status_code}: {e.message}"}
    except Exception as e:
        logger.error(f"An unexpected error occurred during LLM analysis for {article_url}: {e}", exc_info=True)
        return {"synopsis": None, "author": None, "error": f"Unexpected LLM Error: {e}"}


# --- Example Usage (for testing this module directly) ---
async def main_test_llm():
    # Ensure config.py is accessible and LLM_API_KEY is set for a real test.
    logger.info("--- Starting LLM Analyzer Test ---")

    if not llm_client:
        logger.error("LLM client not available. Cannot run LLM analysis test. Ensure API key is set in config.py.")
        return

    sample_markdown_content = """
# The Future of Pharmaceutical Research

**Posted by Dr. AI Expert on May 5, 2025**

The landscape of pharmaceutical research is undergoing a dramatic transformation,
driven by advancements in artificial intelligence and machine learning.
These technologies are accelerating drug discovery, optimizing clinical trials,
and personalizing medicine. This article explores the key trends and their
potential impact on the industry.

## Key Trends
- AI in Drug Discovery
- ML for Clinical Trial Optimization
- Personalized Medicine through Genomics
"""
    article_title_sample = "The Future of Pharmaceutical Research"
    article_url_sample = "http://example.com/future-pharma-research"

    analysis_result = analyze_content_with_llm(
        sample_markdown_content,
        article_title_sample,
        article_url_sample
    )

    logger.info("LLM Analysis Result:")
    if analysis_result["error"]:
        logger.error(f"  Error: {analysis_result['error']}")
    else:
        logger.info(f"  Synopsis: {analysis_result['synopsis']}")
        logger.info(f"  Author: {analysis_result['author']}")
    
    logger.info("--- LLM Analyzer Test Completed ---")

if __name__ == '__main__':
    # This allows running llm_analyzer.py directly for testing.
    # Note: For a real test, OPENAI_API_KEY (or app_config.LLM_API_KEY) must be valid.
    # The main_test_llm is not async, but if it were calling async functions, you'd use asyncio.run()
    # For now, analyze_content_with_llm is synchronous.
    
    # Running the test (it's synchronous)
    # If it were async: asyncio.run(main_test_llm())
    # Since it's not, just call it directly.
    # However, to be consistent if we add async calls later:
    import asyncio # Add import for consistency, though not strictly needed for current main_test_llm
    main_test_llm() # analyze_content_with_llm is sync
