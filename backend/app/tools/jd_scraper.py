"""
JD Scraper Tool - Extracts job descriptions from popular job portals.
Supports: LinkedIn, Indeed, Glassdoor, and generic pages.
"""

import httpx
from bs4 import BeautifulSoup
from typing import Optional
import re


HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}


def clean_text(text: str) -> str:
    """Clean extracted text by removing extra whitespace."""
    # Remove extra whitespace
    text = re.sub(r'\s+', ' ', text)
    # Remove leading/trailing whitespace
    text = text.strip()
    return text


def extract_linkedin_jd(soup: BeautifulSoup) -> Optional[str]:
    """Extract JD from LinkedIn job posting."""
    # LinkedIn uses various class names for job descriptions
    selectors = [
        "div.description__text",
        "div.show-more-less-html__markup",
        "section.description",
        "div[class*='description']",
    ]
    
    for selector in selectors:
        element = soup.select_one(selector)
        if element:
            return clean_text(element.get_text())
    
    return None


def extract_indeed_jd(soup: BeautifulSoup) -> Optional[str]:
    """Extract JD from Indeed job posting."""
    selectors = [
        "div#jobDescriptionText",
        "div.jobsearch-jobDescriptionText",
        "div[class*='jobDescription']",
    ]
    
    for selector in selectors:
        element = soup.select_one(selector)
        if element:
            return clean_text(element.get_text())
    
    return None


def extract_glassdoor_jd(soup: BeautifulSoup) -> Optional[str]:
    """Extract JD from Glassdoor job posting."""
    selectors = [
        "div.jobDescriptionContent",
        "div[class*='JobDetails']",
        "section[class*='Description']",
    ]
    
    for selector in selectors:
        element = soup.select_one(selector)
        if element:
            return clean_text(element.get_text())
    
    return None


def extract_naukri_jd(soup: BeautifulSoup) -> Optional[str]:
    """Extract JD from Naukri job posting."""
    selectors = [
        "section.job-desc",
        "div.job-desc",
        "div[class*='jd-container']",
        "div.dang-inner-html",
    ]
    
    for selector in selectors:
        element = soup.select_one(selector)
        if element:
            return clean_text(element.get_text())
    
    return None


def extract_generic_jd(soup: BeautifulSoup) -> Optional[str]:
    """Try to extract JD from any page using common patterns."""
    # Remove script and style elements
    for element in soup(["script", "style", "nav", "header", "footer"]):
        element.decompose()
    
    # Look for common job description containers
    selectors = [
        "article",
        "main",
        "div[class*='job']",
        "div[class*='description']",
        "div[class*='content']",
        "section[class*='job']",
    ]
    
    for selector in selectors:
        elements = soup.select(selector)
        for element in elements:
            text = clean_text(element.get_text())
            # If the text is long enough, it's probably the JD
            if len(text) > 500:
                return text
    
    # Fallback: get body text
    body = soup.find("body")
    if body:
        return clean_text(body.get_text())[:5000]  # Limit to 5000 chars
    
    return None


async def scrape_job_description(url: str) -> dict:
    """
    Scrape job description from a URL.
    
    Returns:
        dict with 'success', 'job_description', and 'error' keys
    """
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=30.0) as client:
            response = await client.get(url, headers=HEADERS)
            response.raise_for_status()
            
        soup = BeautifulSoup(response.text, "html.parser")
        
        # Detect the portal and use appropriate extractor
        url_lower = url.lower()
        
        if "linkedin.com" in url_lower:
            jd = extract_linkedin_jd(soup)
            source = "LinkedIn"
        elif "indeed.com" in url_lower:
            jd = extract_indeed_jd(soup)
            source = "Indeed"
        elif "glassdoor.com" in url_lower:
            jd = extract_glassdoor_jd(soup)
            source = "Glassdoor"
        elif "naukri.com" in url_lower:
            jd = extract_naukri_jd(soup)
            source = "Naukri"
        else:
            jd = extract_generic_jd(soup)
            source = "Generic"
        
        if jd and len(jd) > 100:
            return {
                "success": True,
                "job_description": jd,
                "source": source,
                "error": None
            }
        else:
            return {
                "success": False,
                "job_description": None,
                "source": source,
                "error": "Could not extract job description. The page structure may not be supported."
            }
            
    except httpx.HTTPStatusError as e:
        return {
            "success": False,
            "job_description": None,
            "error": f"HTTP error: {e.response.status_code}"
        }
    except httpx.RequestError as e:
        return {
            "success": False,
            "job_description": None,
            "error": f"Request failed: {str(e)}"
        }
    except Exception as e:
        return {
            "success": False,
            "job_description": None,
            "error": f"Error: {str(e)}"
        }
