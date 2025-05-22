# Web Content Crawler and Analyzer

This project is a Python-based web crawler designed to fetch articles from a list of specified news/portal websites, filter them by a given date range and crawl depth, analyze their content using a Large Language Model (LLM), and save the structured data into Markdown, Excel, and PDF formats.

## Features

-   **Configurable Crawling:** Specify a list of URLs, crawl depth, and date range for fetching articles.
-   **`crawl4ai` Integration:** Uses the `crawl4ai` library for efficient asynchronous web crawling and initial Markdown conversion.
-   **LLM Content Analysis:** Analyzes cleaned article content using an LLM (configurable, defaults to a `deepseek` model via an OpenAI-compatible API) to generate synopses and identify authors.
-   **Multiple Output Formats:** Saves processed data as:
    -   Individual Markdown files for each article.
    -   A consolidated Excel spreadsheet (`.xlsx`) summarizing all articles.
    -   Individual PDF files for each article.
-   **Error Handling & Logging:** Includes error handling for network issues, API failures, and logs progress and errors to a file (`crawler.log` by default) and the console.

## Prerequisites

-   Python 3.7+
-   Access to an OpenAI-compatible LLM API and an API key.
-   The `pip` package manager for installing Python libraries.

## Setup

1.  **Clone the Repository (if applicable):**
    ```bash
    # git clone <repository_url>
    # cd <repository_directory>
    ```

2.  **Install Dependencies:**
    This project requires several Python libraries. You can install them using pip:
    ```bash
    pip install crawl4ai openai pandas openpyxl XlsxWriter markdown xhtml2pdf
    ```
    *   `crawl4ai`: For web crawling.
    *   `openai`: For interacting with the LLM API.
    *   `pandas`: For creating Excel files.
    *   `openpyxl`, `XlsxWriter`: Excel engine for pandas. (Note: `openpyxl` is usually sufficient, `XlsxWriter` is an alternative if needed or for specific features).
    *   `markdown`: To convert generated Markdown to HTML for PDF creation.
    *   `xhtml2pdf`: For converting HTML to PDF.

3.  **Configure the Application:**
    The primary configuration is done in the `config.py` file. If this file doesn't exist or contains only placeholder values, you'll need to set it up.

    Create or edit `config.py` in the root directory with your settings:

    ```python
    # config.py

    # List of portal URLs to crawl
    URL_LIST = [
        "http://news.pharmnet.com.cn",
        "http://www.yywsw.com",
        # Add more URLs as needed
    ]

    # Date range for filtering articles [YYYY-MM-DD, YYYY-MM-DD]
    DATE_RANGE = ["2025-05-01", "2025-05-10"] # Example: May 1-10, 2025

    # Crawl depth for each portal URL
    CRAWL_DEPTH = 1 # 0 for only the initial page, 1 for initial + one level of links, etc.

    # Output directory for saved files
    OUTPUT_DIRECTORY = "output_data"

    # LLM API Configuration
    # IMPORTANT: Replace with your actual API key.
    # The user-provided key sk-7LLnPlKU8nJSlqGEsvC2UCaJnV8I95_Q is hardcoded in main.py as a fallback
    # but setting it here is preferred for clarity and if main.py changes.
    LLM_API_KEY = "sk-7LLnPlKU8nJSlqGEsvC2UCaJnV8I95_Q"
    LLM_BASE_URL = "https://mas.moments8.com/api/v1" # Provided in issue
    LLM_MODEL_NAME = "deepseek-r1-distill-qwen-32b"  # Provided in issue

    # Logging configuration
    LOG_FILE = "crawler.log" # Log file name
    LOG_LEVEL = "INFO" # Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    ```

    **Key Configuration Points:**
    *   `URL_LIST`: Add the websites you want to crawl.
    *   `DATE_RANGE`: Set the desired start and end dates for article filtering.
    *   `CRAWL_DEPTH`: Define how many levels deep the crawler should go from the initial URLs.
    *   `OUTPUT_DIRECTORY`: Specify where the output files (Markdown, Excel, PDF) will be saved.
    *   `LLM_API_KEY`: **Crucial for LLM analysis.** Enter your valid API key here. The application has a hardcoded fallback for the key `sk-7LLnPlKU8nJSlqGEsvC2UCaJnV8I95_Q` (as per user instruction), but it's best practice to set it in this config file.
    *   `LLM_BASE_URL`, `LLM_MODEL_NAME`: These are pre-filled from the issue but can be changed if needed.

## Running the Application

Once the setup and configuration are complete, you can run the application using:

```bash
python main.py
```

The script will:
1.  Load configurations.
2.  Crawl the specified URLs.
3.  Filter articles by date.
4.  Analyze content using the LLM.
5.  Save the results in the configured `OUTPUT_DIRECTORY`.

Check the console output and the `crawler.log` file for progress and any errors.

## Output Structure

The output files will be saved in the directory specified by `OUTPUT_DIRECTORY` (default is `output_data/`):

-   **`output_data/markdown/`**: Contains individual Markdown (`.md`) files for each processed article.
-   **`output_data/pdf/`**: Contains individual PDF (`.pdf`) files for each processed article, converted from their Markdown versions.
-   **`output_data/crawled_articles_summary.xlsx`**: An Excel file summarizing all processed articles, including their titles, publication dates, authors, URLs, synopses, and LLM analysis status.
-   **`crawler.log`** (or your configured log file name): Contains detailed logs of the application's execution.

## Modules

-   **`main.py`**: The main orchestration script.
-   **`config.py`**: Holds all user-defined configurations.
-   **`crawler.py`**: Handles web crawling using `crawl4ai` and date-based filtering.
-   **`llm_analyzer.py`**: Interacts with the LLM for content analysis.
-   **`data_processor.py`**: Manages saving data to Markdown, Excel, and PDF formats.

## Notes on Date Extraction

The current date extraction mechanism in `crawler.py` is basic and relies on finding common date patterns (like YYYY-MM-DD) in the page metadata or content. This might not be reliable for all websites, as date formatting and placement vary widely. For more robust date extraction, the `extract_publication_date_from_text` function in `crawler.py` would need to be enhanced (e.g., by using more sophisticated regex, looking for specific HTML tags like `<time>`, or parsing JSON-LD data).

## Troubleshooting

-   **Dependencies:** Ensure all libraries listed in `Setup > Install Dependencies` are correctly installed.
-   **API Key:** Double-check that `LLM_API_KEY` in `config.py` is correct and has not expired.
-   **Website Structure:** If no articles are found or dates are missed, it might be due to the target website's structure not matching the crawler's current extraction logic (especially for dates).
-   **Log File:** Always check `crawler.log` for detailed error messages.
