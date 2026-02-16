from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import os
import requests
from googletrans import Translator
import re
from collections import Counter


os.makedirs("images", exist_ok=True)

driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()))
driver.get("https://elpais.com")

wait = WebDriverWait(driver, 20)

# --- Handle cookie banner (robust, handles iframe too) ---
def accept_cookies(driver, wait):
    try:
        # First, try on main page
        accept_btn = wait.until(EC.presence_of_element_located((
            By.XPATH, "//button[.//text()[contains(., 'Accept') or contains(., 'Aceptar')]]"
        )))
        driver.execute_script("arguments[0].click();", accept_btn)
        print("Cookies accepted (main page).")
        time.sleep(2)
        return
    except:
        pass

    # If not found, try inside iframes
    iframes = driver.find_elements(By.TAG_NAME, "iframe")
    for iframe in iframes:
        try:
            driver.switch_to.frame(iframe)
            accept_btn = wait.until(EC.presence_of_element_located((
                By.XPATH, "//button[.//text()[contains(., 'Accept') or contains(., 'Aceptar')]]"
            )))
            driver.execute_script("arguments[0].click();", accept_btn)
            print("Cookies accepted (inside iframe).")
            time.sleep(2)
            driver.switch_to.default_content()
            return
        except:
            driver.switch_to.default_content()
            continue

    print("Cookie banner not found or already handled.")


# Call it right after opening the site
accept_cookies(driver, wait)

# --- Now click on Opinion ---
opinion_link = wait.until(EC.element_to_be_clickable((By.LINK_TEXT, "Opinión")))
driver.execute_script("arguments[0].click();", opinion_link)

# Wait for articles to load
wait.until(EC.presence_of_element_located((By.TAG_NAME, "article")))
time.sleep(3)

# Find articles
articles = driver.find_elements(By.TAG_NAME, "article")

print(f"Found {len(articles)} articles on the page.")


# Collect first 5 article titles and URLs from the h2 headline
article_data = []

for article in articles:
    try:
        h2 = article.find_element(By.TAG_NAME, "h2")
        title = h2.text.strip()
        link = h2.find_element(By.TAG_NAME, "a").get_attribute("href")

        if title and link:
            article_data.append((title, link))

        if len(article_data) == 5:
            break
    except:
        pass

print("\nCollected articles:")
for i, (title, link) in enumerate(article_data, start=1):
    print(f"{i}. {title} -> {link}")

translator = Translator()

spanish_titles = []
english_titles = []


for i, (title, article_url) in enumerate(article_data, start=1):
    try:
        print("\n==============================")
        # print(f"Article {i} Title (Spanish):")
        # print(title)
        
        spanish_titles.append(title)

        print(f"\nArticle {i} Title (Spanish):")
        print(title)

        # Translate title to English
        translated = translator.translate(title, src="es", dest="en").text
        english_titles.append(translated)

        print("Title (English):")
        print(translated)

        print(f"URL: {article_url}")

        driver.get(article_url)

        # Wait for article page to load
        wait.until(EC.presence_of_element_located((By.TAG_NAME, "h1")))
        time.sleep(2)
        
        
        # Try to extract richer content: intro + paragraphs + captions
        texts = []

        # 1) Try to get the intro/summary (standfirst)
        try:
            # This often contains the main paragraph under the title
            intro_candidates = driver.find_elements(By.XPATH, "//h2 | //p")
            for el in intro_candidates:
                txt = el.text.strip()
                if txt and len(txt) > 100:  # heuristic: intro is usually a decent-length paragraph
                    texts.append(txt)
                    break
        except:
            pass

        # 2) Normal paragraphs
        paras = driver.find_elements(By.TAG_NAME, "p")
        for p in paras:
            if p.text.strip():
                texts.append(p.text.strip())

        # 3) Image captions (important for gallery-style articles)
        captions = driver.find_elements(By.TAG_NAME, "figcaption")
        for c in captions:
            if c.text.strip():
                texts.append(c.text.strip())

        # Remove duplicates while preserving order
        seen = set()
        clean_texts = []
        for t in texts:
            if t not in seen:
                seen.add(t)
                clean_texts.append(t)

        content = "\n".join(clean_texts)

        print(f"\nArticle {i} Content (Spanish) (first 1000 chars):")
        print(content[:1000])
        
       
        # Download main image (robust, real image only)
        
        try:
            main_img_url = None

            # Look for images inside article content first
            article_imgs = driver.find_elements(By.XPATH, "//article//img | //picture//source")

            for img in article_imgs:
                # Try multiple attributes
                src = img.get_attribute("src")
                data_src = img.get_attribute("data-src")
                srcset = img.get_attribute("srcset")

                candidates = []

                if src and src.startswith("http"):
                    candidates.append(src)
                if data_src and data_src.startswith("http"):
                    candidates.append(data_src)
                if srcset:
                    # Take the largest from srcset
                    parts = [p.strip().split(" ")[0] for p in srcset.split(",") if p.strip().startswith("http")]
                    if parts:
                        candidates.append(parts[-1])

                for url in candidates:
                    if "elpais" in url:
                        main_img_url = url
                        break

                if main_img_url:
                    break

            if main_img_url:
                print("Trying image URL:", main_img_url)

                response = requests.get(main_img_url, timeout=15, stream=True)
                content_type = response.headers.get("Content-Type", "")

                if "image" in content_type:
                    # Decide extension from content-type
                    if "jpeg" in content_type or "jpg" in content_type:
                        ext = ".jpg"
                    elif "png" in content_type:
                        ext = ".png"
                    elif "webp" in content_type:
                        ext = ".webp"
                    else:
                        ext = ".img"

                    img_path = os.path.join("images", f"article_{i}{ext}")

                    with open(img_path, "wb") as f:
                        for chunk in response.iter_content(1024):
                            f.write(chunk)

                    print(f"Image saved to {img_path} ({content_type})")
                else:
                    print("URL did not return an image. Content-Type:", content_type)

            else:
                print("No suitable image URL found for this article.")

        except Exception as e:
            print("Error while downloading image:", e)

    


        # Go back to Opinion page
        driver.back()
        time.sleep(2)

    except Exception as e:
        print(f"\nArticle {i}: Error -> {e}")
        
print("\n==============================")
print("Analyzing repeated words in translated titles...")

# Combine all English titles
all_titles_text = " ".join(english_titles).lower()

# Extract words (remove punctuation)
words = re.findall(r"\b\w+\b", all_titles_text)

# Count frequency
word_counts = Counter(words)

print("\nWords repeated more than 2 times:")
found_any = False
for word, count in word_counts.items():
    if count > 2:
        print(f"{word} -> {count} times")
        found_any = True

if not found_any:
    print("No words were repeated more than 2 times.")



driver.quit()

