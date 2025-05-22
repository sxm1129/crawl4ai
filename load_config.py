# load_config.py
import config

# You can add functions here to access or validate configs if needed,
# but for now, direct import is fine.

if __name__ == '__main__':
    # Example of accessing the configurations
    print(f"URL List: {config.URL_LIST}")
    print(f"Date Range: {config.DATE_RANGE}")
    print(f"Crawl Depth: {config.CRAWL_DEPTH}")
    print(f"Output Directory: {config.OUTPUT_DIRECTORY}")
    print(f"LLM API Key: {config.LLM_API_KEY}")
    print(f"LLM Base URL: {config.LLM_BASE_URL}")
    print(f"LLM Model Name: {config.LLM_MODEL_NAME}")
    print(f"Log File: {config.LOG_FILE}")
    print(f"Log Level: {config.LOG_LEVEL}")
