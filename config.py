# List of portal URLs to crawl
URL_LIST = [
    "http://news.pharmnet.com.cn",
    "http://www.yywsw.com",
    "http://www.pharmnet.com.cn",
    "http://www.pharmnet.com.cn/yyjjb",
]

# Date range for filtering articles [YYYY-MM-DD, YYYY-MM-DD]
DATE_RANGE = ["2025-05-01", "2025-05-10"]

# Crawl depth for each portal URL
CRAWL_DEPTH = 2

# Output directory for saved files
OUTPUT_DIRECTORY = "output_data"

# LLM API Configuration
LLM_API_KEY = "sk-YOUR_API_KEY_HERE"  # Replace with your actual API key
LLM_BASE_URL = "https://mas.moments8.com/api/v1"
LLM_MODEL_NAME = "deepseek-r1-distill-qwen-32b"

# Logging configuration
LOG_FILE = "crawler.log"
LOG_LEVEL = "INFO" # e.g., INFO, DEBUG, ERROR
