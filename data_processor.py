import os
import logging
import pandas as pd # type: ignore
from typing import List, Dict, Optional

# For PDF Generation - we'll use xhtml2pdf as it's a Python library.
try:
    from xhtml2pdf import pisa # type: ignore
except ImportError:
    pisa = None # Will skip PDF generation if library isn't present
    logging.warning("xhtml2pdf library not found. PDF generation will be skipped. Install with 'pip install xhtml2pdf'")

try:
    import markdown # For converting markdown to HTML before PDF generation
except ImportError:
    markdown = None
    logging.warning("markdown library not found. PDF generation will be affected. Install with 'pip install markdown'")


# Import configurations
try:
    import config as app_config
except ImportError:
    logging.warning("data_processor.py: config.py not found. Using fallback configurations.")
    class MockConfig:
        OUTPUT_DIRECTORY = "fallback_output_data"
        LOG_FILE = "fallback_data_processor.log"
        LOG_LEVEL = "INFO"
    app_config = MockConfig()

# Setup logger for this module
logger = logging.getLogger(__name__)
if not logger.handlers: # Ensure logging is configured
    log_level_to_set = getattr(logging, app_config.LOG_LEVEL.upper(), logging.INFO)
    logging.basicConfig(
        level=log_level_to_set,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(getattr(app_config, 'LOG_FILE', 'data_processor.log')),
            logging.StreamHandler()
        ]
    )

def ensure_output_directory():
    # This is a multi-line docstring.
    # It ensures the output directory from config exists.
    os.makedirs(app_config.OUTPUT_DIRECTORY, exist_ok=True)
    os.makedirs(os.path.join(app_config.OUTPUT_DIRECTORY, "markdown"), exist_ok=True)
    os.makedirs(os.path.join(app_config.OUTPUT_DIRECTORY, "pdf"), exist_ok=True)


def sanitize_filename(filename: str) -> str:
    # This is another multi-line docstring.
    # It sanitizes a string to be a valid filename.
    import re
    filename = str(filename) 
    filename = re.sub(r'[\/*?:"<>|]', "", filename)
    filename = filename.replace(" ", "_")
    return filename[:100]


def save_article_to_markdown(article_data: Dict, base_dir: str) -> Optional[str]:
    # Saves article data to a Markdown file.
    try:
        title = article_data.get("title", "Untitled_Article")
        filename = sanitize_filename(title) + ".md"
        filepath = os.path.join(base_dir, "markdown", filename)

        content = f"# {title}\n\n"
        if article_data.get("publication_date"):
            content += f"**Publication Date:** {article_data['publication_date']}\n"
        author = article_data.get("author")
        if author: # Only add author line if author is not None or empty
            content += f"**Author:** {author}\n"
        if article_data.get("url"):
            content += f"**Original URL:** {article_data['url']}\n\n"
        
        content += "## Synopsis\n"
        content += f"{article_data.get('synopsis', 'Not available.')}\n\n"
        
        content += "## Cleaned Content (Fit Markdown)\n"
        # Using 'fit_markdown' as the primary content for LLM analysis
        content += f"{article_data.get('fit_markdown', 'Content not available.')}\n"

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        logger.info(f"Article '{title}' saved to Markdown: {filepath}")
        return filepath
    except Exception as e:
        logger.error(f"Error saving article '{article_data.get('title')}' to Markdown: {e}", exc_info=True)
        return None


def save_to_excel(all_articles_data: List[Dict], base_dir: str) -> Optional[str]:
    # Saves all processed article data to an Excel file.
    if not all_articles_data:
        logger.info("No data to save to Excel.")
        return None
    try:
        # Ensure pandas is available
        if 'pd' not in globals():
            logging.error("Pandas (pd) is not imported. Cannot save to Excel.")
            return None

        df = pd.DataFrame(all_articles_data)
        
        # Define column order for clarity
        columns = [
            "title", "publication_date", "author", "url", 
            "synopsis", "fit_markdown", "raw_markdown", 
            # "cleaned_html" can be very large, consider omitting from Excel or truncating
            "llm_error" # If you capture errors from LLM analysis per article
        ]
        # Filter df columns to only those that exist in the dataframe to avoid KeyError
        df_columns = [col for col in columns if col in df.columns]
        df = df[df_columns]

        excel_filename = "crawled_articles_summary.xlsx"
        excel_filepath = os.path.join(base_dir, excel_filename)
        
        df.to_excel(excel_filepath, index=False, engine='openpyxl') # openpyxl is a common engine
        logger.info(f"Summary of {len(all_articles_data)} articles saved to Excel: {excel_filepath}")
        return excel_filepath
    except Exception as e:
        logger.error(f"Error saving data to Excel: {e}", exc_info=True)
        return None


def save_markdown_content_to_pdf(markdown_content: str, pdf_filepath: str) -> bool:
    # Converts Markdown content string to PDF using xhtml2pdf.
    if not pisa: # pisa from xhtml2pdf
        logger.warning("xhtml2pdf library (pisa) not found. Skipping PDF generation with this method.")
        return False
    if not markdown: # markdown library for MD to HTML conversion
        logger.warning("markdown library not found. Cannot convert markdown to HTML for PDF. Skipping.")
        return False
    
    try:
        html_content = markdown.markdown(markdown_content)
        
        # Ensure basic HTML structure for xhtml2pdf
        # This helps if the markdown conversion results in a fragment.
        if not html_content.strip().lower().startswith("<html"):
            html_content = f"<!DOCTYPE html><html><head><meta charset='UTF-8'><title>Generated PDF</title></head><body>{html_content}</body></html>"

        with open(pdf_filepath, "w+b") as pdf_file:
            pisa_status = pisa.CreatePDF(html_content, dest=pdf_file, encoding='utf-8')
        
        if not pisa_status.err:
            logger.info(f"Successfully converted to PDF: {pdf_filepath} using xhtml2pdf")
            return True
        else:
            logger.error(f"Error converting to PDF using xhtml2pdf for {pdf_filepath}: {pisa_status.err}")
            return False
    except Exception as e:
        logger.error(f"Exception during PDF generation with xhtml2pdf for {pdf_filepath}: {e}", exc_info=True)
        return False


def process_and_save_all(all_articles_data: List[Dict]):
    # Main function to orchestrate saving all data.
    if not all_articles_data:
        logger.info("No articles to process and save.")
        return

    ensure_output_directory() # Ensures ./output_data/markdown and ./output_data/pdf exist
    output_base_dir = app_config.OUTPUT_DIRECTORY
    
    markdown_files_generated_content = [] # To store content for PDF generation
    for article_data in all_articles_data:
        # Save each article to a markdown file
        md_filepath = save_article_to_markdown(article_data, output_base_dir)
        if md_filepath:
            # If markdown saving was successful, read its content for PDF conversion
            try:
                with open(md_filepath, "r", encoding="utf-8") as f:
                    md_content = f.read()
                markdown_files_generated_content.append({
                    "title": article_data.get("title", "Untitled_Article"), # For naming PDF
                    "content": md_content # For converting to PDF
                })
            except Exception as e:
                logger.error(f"Error reading generated markdown file {md_filepath} for PDF conversion: {e}")
    
    # Save all article data to a single Excel file
    save_to_excel(all_articles_data, output_base_dir)
    
    # Generate PDF files if prerequisites are met
    if pisa and markdown: # Check if xhtml2pdf and markdown libraries are available
        logger.info("Attempting to generate PDF files...")
        pdf_output_dir = os.path.join(output_base_dir, "pdf") # PDFs go into ./output_data/pdf/
        for item in markdown_files_generated_content:
            pdf_filename = sanitize_filename(item["title"]) + ".pdf"
            full_pdf_path = os.path.join(pdf_output_dir, pdf_filename)
            save_markdown_content_to_pdf(item["content"], full_pdf_path)
    else:
        logger.warning("PDF generation prerequisites (xhtml2pdf, markdown libraries) not met. Skipping PDF generation.")


# --- Example Usage (for testing this module directly) ---
def main_test_processor():
    # Test function for the data processor.
    logger.info("--- Starting Data Processor Test ---")
    # ensure_output_directory() # Called by process_and_save_all

    # Sample data similar to what previous modules would produce
    sample_articles = [
        {
            "url": "http://example.com/article1", "title": "Test Article 1: The Beginning",
            "publication_date": "2025-05-01", "author": "John Doe",
            "raw_markdown": "Raw markdown content for article 1...",
            "fit_markdown": "Fit markdown for article 1. This is **cleaned**.",
            "cleaned_html": "<html><body>Cleaned HTML for article 1</body></html>", # Included for completeness of sample data
            "synopsis": "This is a test synopsis for article 1.", "llm_error": None
        },
        {
            "url": "http://example.com/article2", "title": "Test Article 2: Advanced Topics",
            "publication_date": "2025-05-02", "author": "Jane Smith",
            "raw_markdown": "Raw markdown for article 2. More details here.",
            "fit_markdown": "Fit markdown for article 2. Focus on *key points*.",
            "cleaned_html": "<html><body>Cleaned HTML for article 2</body></html>",
            "synopsis": "Synopsis for the second test article, covering advanced topics.",
            "llm_error": "Hypothetical LLM error for testing."
        },
         {
            "url": "http://example.com/article3", "title": "Test Article 3: Special Characters /\:*?"<>|",
            "publication_date": "2025-05-03", "author": None, # No author found
            "raw_markdown": "Raw markdown for article 3.",
            "fit_markdown": "Fit markdown for article 3 with `code` example.",
            "cleaned_html": "<html><body>Cleaned HTML for article 3</body></html>",
            "synopsis": "Synopsis for article 3 with special characters in title.", "llm_error": None
        }
    ]

    process_and_save_all(sample_articles)
    
    logger.info("--- Data Processor Test Completed ---")
    logger.info(f"Please check the '{app_config.OUTPUT_DIRECTORY}' directory for outputs.")
    
    # Verification messages
    excel_path = os.path.join(app_config.OUTPUT_DIRECTORY, "crawled_articles_summary.xlsx")
    if os.path.exists(excel_path): 
        logger.info(f"Excel file created: {excel_path}")
    else:
        logger.warning(f"Excel file NOT created: {excel_path}")

    md_dir = os.path.join(app_config.OUTPUT_DIRECTORY, "markdown")
    if os.path.exists(md_dir) and os.listdir(md_dir): 
        logger.info(f"Markdown files created in: {md_dir}")
    else:
        logger.warning(f"Markdown files NOT created in: {md_dir}")
        
    pdf_dir = os.path.join(app_config.OUTPUT_DIRECTORY, "pdf")
    if os.path.exists(pdf_dir) and os.listdir(pdf_dir): 
        logger.info(f"PDF files created in: {pdf_dir}")
    elif pisa and markdown: # Only warn if we expected PDFs
        logger.warning(f"PDF files NOT created in: {pdf_dir}")


if __name__ == '__main__':
    # This allows running data_processor.py directly for testing.
    # Ensure pandas and openpyxl are installed: pip install pandas openpyxl
    # For PDF generation: pip install xhtml2pdf markdown
    
    # Configure basic logging for the test if not already configured by imports
    if not logging.getLogger().handlers: # Check if root logger has handlers
        logging.basicConfig(level=logging.INFO, 
                            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                            handlers=[logging.StreamHandler()])

    main_test_processor()
