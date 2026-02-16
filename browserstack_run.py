from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import os
import requests
from googletrans import Translator
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor


# PUT YOUR CREDENTIALS HERE

BROWSERSTACK_USERNAME = ""
BROWSERSTACK_ACCESS_KEY = ""

BROWSERSTACK_URL = f"https://{BROWSERSTACK_USERNAME}:{BROWSERSTACK_ACCESS_KEY}@hub-cloud.browserstack.com/wd/hub"


# Capabilities for 5 parallel runs

CAPABILITIES = [
    {  # 1. Chrome 120 on Windows 10 (from YAML)
        "browserName": "Chrome",
        "browserVersion": "120.0",
        "os": "Windows",
        "osVersion": "10",
        "name": "Chrome_120_Windows10"
    },
    {  # 2. Safari on macOS Monterey (from YAML)
        "browserName": "Safari",
        "browserVersion": "15.6",
        "os": "OS X",
        "osVersion": "Monterey",
        "name": "Safari_15_macOS_Monterey"
    },
    
    {
        "browserName": "Safari",
        "device": "iPhone 13",
        "realMobile": "true",
        "osVersion": "15",
        "name": "iPhone13_Safari"
    },

    {  # 4. Firefox on Windows 10 (additional desktop)
        "browserName": "Firefox",
        "browserVersion": "latest",
        "os": "Windows",
        "osVersion": "10",
        "name": "Firefox_Latest_Windows10"
    },
    {  # 5. Samsung Galaxy S23 - Android Chrome (additional mobile)
        "browserName": "Android",
        "device": "Samsung Galaxy S23",
        "realMobile": "true",
        "osVersion": "13.0",
        "name": "Samsung_Galaxy_S23_Android"
    }
]

# Ensure images folder exists (for local artifacts, though BrowserStack runs in cloud)
os.makedirs("images", exist_ok=True)

def accept_cookies(driver, wait):
    try:
        accept_btn = wait.until(EC.presence_of_element_located((
            By.XPATH, "//button[.//text()[contains(., 'Accept') or contains(., 'Aceptar')]]"
        )))
        driver.execute_script("arguments[0].click();", accept_btn)
        print("Cookies accepted (main page).")
        time.sleep(2)
        return
    except:
        pass

    # Try inside iframes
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

def log(msg):
    """Thread-safe print with flush."""
    print(msg, flush=True)


def get_browser_options(browser_name):
    """Return the correct Options class for each browser."""
    browser = browser_name.lower()
    if browser == "firefox":
        return webdriver.FirefoxOptions()
    elif browser == "safari":
        return webdriver.SafariOptions()
    elif browser == "edge":
        return webdriver.EdgeOptions()
    else:
        # Chrome, Chromium, Android, iPhone all use ChromeOptions on BrowserStack
        return webdriver.ChromeOptions()


def run_test(cap):
    test_name = cap.get("name")
    log(f"\n=== Starting test on: {test_name} ===")

    driver = None

    try:
        # BrowserStack options
        bstack_options = {
            "sessionName": cap.get("name"),
            "buildName": "ElPais_Opinion_Scrape_Test",
            "projectName": "BrowserStack Sample",
        }

        # Only add non-None values
        if cap.get("os"):
            bstack_options["os"] = cap["os"]
        if cap.get("osVersion"):
            bstack_options["osVersion"] = cap["osVersion"]
        if cap.get("device"):
            bstack_options["deviceName"] = cap["device"]
        if cap.get("realMobile"):
            bstack_options["realMobile"] = cap["realMobile"]

        options = get_browser_options(cap.get("browserName", "Chrome"))
        options.set_capability("bstack:options", bstack_options)

        if "browserName" in cap:
            options.set_capability("browserName", cap["browserName"])
        if "browserVersion" in cap:
            options.set_capability("browserVersion", cap["browserVersion"])

        log(f"[{test_name}] Connecting to BrowserStack...")

        driver = webdriver.Remote(
            command_executor=BROWSERSTACK_URL,
            options=options
        )

        wait = WebDriverWait(driver, 30)
        translator = Translator()

        log(f"[{test_name}] Connected! Navigating to elpais.com...")
        driver.get("https://elpais.com")

        accept_cookies(driver, wait)

        # Click Opinion
        driver.get("https://elpais.com/opinion/")


        wait.until(EC.presence_of_element_located((By.TAG_NAME, "article")))
        time.sleep(3)

        articles = driver.find_elements(By.TAG_NAME, "article")
        log(f"[{test_name}] Found {len(articles)} articles on the page.")

        # Collect first 5 articles (title + URL from h2)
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

        log(f"[{test_name}] Collected {len(article_data)} articles:")
        for i, (title, link) in enumerate(article_data, start=1):
            log(f"  {i}. {title}")

        english_titles = []

        for i, (title, article_url) in enumerate(article_data, start=1):
            log(f"[{test_name}] Processing article {i}: {title[:50]}...")

            translated = translator.translate(title, src="es", dest="en").text
            english_titles.append(translated)

            log(f"[{test_name}]   English: {translated}")

            driver.get(article_url)
            wait.until(EC.presence_of_element_located((By.TAG_NAME, "h1")))
            time.sleep(2)

            # Extract richer content
            texts = []

            paras = driver.find_elements(By.TAG_NAME, "p")
            for p in paras:
                if p.text.strip():
                    texts.append(p.text.strip())

            captions = driver.find_elements(By.TAG_NAME, "figcaption")
            for c in captions:
                if c.text.strip():
                    texts.append(c.text.strip())

            # Deduplicate
            seen = set()
            clean_texts = []
            for t in texts:
                if t not in seen:
                    seen.add(t)
                    clean_texts.append(t)

            content = "\n".join(clean_texts)
            log(f"[{test_name}] Article {i} Content (Spanish) (first 1000 chars):")
            log(content[:1000])
            
            # ----------------------------
            # Download main image (robust, real image only)
            # ----------------------------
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

        # Analyze repeated words
        log(f"[{test_name}] Analyzing repeated words in translated titles...")

        all_titles_text = " ".join(english_titles).lower()
        words = re.findall(r"\b\w+\b", all_titles_text)
        word_counts = Counter(words)

        repeated = {w: c for w, c in word_counts.items() if c > 2}
        if repeated:
            for word, count in repeated.items():
                log(f"[{test_name}]   '{word}' -> {count} times")
        else:
            log(f"[{test_name}]   No words repeated more than 2 times.")

        # Mark test as passed
        driver.execute_script('browserstack_executor: {"action": "setSessionStatus", "arguments": {"status":"passed","reason":"Test completed successfully"}}')
        log(f"\n=== PASSED: {test_name} ===")

    except Exception as e:
        log(f"\n=== FAILED: {test_name} -> {e} ===")
        if driver:
            try:
                reason = str(e).replace('"', "'")[:200]
                driver.execute_script(f'browserstack_executor: {{"action": "setSessionStatus", "arguments": {{"status":"failed","reason":"{reason}"}}}}')
            except:
                pass

    finally:
        if driver:
            driver.quit()
        log(f"=== Finished: {test_name} ===")



# Run in 5 parallel threads

if __name__ == "__main__":
    print("=" * 60, flush=True)
    print("BrowserStack Cross-Browser Test - 5 Parallel Threads", flush=True)
    print("=" * 60, flush=True)
    for cap in CAPABILITIES:
        print(f"  -> {cap['name']}", flush=True)
    print(flush=True)

    with ThreadPoolExecutor(max_workers=5) as executor:
        executor.map(run_test, CAPABILITIES)

    print("\n" + "=" * 60, flush=True)
    print("All BrowserStack tests completed!", flush=True)
    print("=" * 60, flush=True)
