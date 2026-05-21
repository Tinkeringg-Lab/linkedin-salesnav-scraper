import csv
import json
import time

from selenium import webdriver
from selenium.common.exceptions import NoSuchElementException
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager

driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()))


def is_rate_limited(driver):
    page_text = driver.page_source.lower()
    return "too many requests" in page_text or "please try again later" in page_text


def user_profile_url_from_person_link(person_link):
    """Build http://linkedin.com/in/{key} where key is the segment after /sales/lead/ before the first comma."""
    if not person_link or person_link == "NA":
        return "NA"
    marker = "/sales/lead/"
    idx = person_link.find(marker)
    if idx == -1:
        return "NA"
    after_lead = person_link[idx + len(marker) :]
    key = after_lead.split(",", 1)[0].strip()
    if not key:
        return "NA"
    return f"http://linkedin.com/in/{key}"


def write_results_to_csv(results, filename):
    with open(filename, 'a', newline='', encoding='utf-8') as file:
        writer = csv.writer(file)
        if file.tell() == 0:
            writer.writerow(
                [
                    "person_name",
                    "person_title",
                    "person_company",
                    "person_location",
                    "person_link",
                    "User Profile",
                ]
            )

        for result in results:
            person_link = result["person_link"]
            user_profile = user_profile_url_from_person_link(person_link)
            writer.writerow(
                [
                    result["person_name"],
                    result["person_title"],
                    result["person_company"],
                    result["person_location"],
                    person_link,
                    user_profile,
                ]
            )


def login_to_site(driver, config):
    print('start login')
    driver.get("https://www.linkedin.com/login")

    WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.NAME, "session_key")))

    email_field = driver.find_element(By.NAME, "session_key")
    password_field = driver.find_element(By.NAME, "session_password")

    email_field.send_keys(config['email'])
    password_field.send_keys(config['password'])
    password_field.send_keys(Keys.RETURN)

    time.sleep(15)

    WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
    driver.get(config['start_url'])


def scroll_extract(driver, items, delay_between_profiles_sec=2):
    results = []
    for index, item in enumerate(items):
        person_name = "NA"
        person_title = "NA"
        person_company = "NA"
        person_location = "NA"
        person_link = "NA"

        try:
            driver.execute_script("arguments[0].scrollIntoView(true);", item)
            print(f"Scrolled to item {index + 1}")
            WebDriverWait(driver, 10).until(EC.visibility_of(item))

            item = driver.find_elements(By.CSS_SELECTOR, "li.artdeco-list__item.pl3.pv3")[index]

            name_element = item.find_element(By.CSS_SELECTOR, "span[data-anonymize='person-name']")
            person_name = name_element.text if name_element else "NA"

            link_element = name_element.find_element(By.XPATH, "..")
            person_link = link_element.get_attribute('href') if link_element else "NA"
            print(f'the person link is {person_link}')

            title_element = item.find_element(By.CSS_SELECTOR, "span[data-anonymize='title']")
            person_title = title_element.text if title_element else "NA"

            company_element = item.find_element(By.CSS_SELECTOR, "a[data-anonymize='company-name']")
            person_company = company_element.text if company_element else "NA"

            location_element = item.find_element(By.CSS_SELECTOR, "span[data-anonymize='location']")
            person_location = location_element.text if location_element else "NA"

            print(person_name)
            results.append({
                'person_name': person_name,
                'person_title': person_title,
                'person_company': person_company,
                'person_location': person_location,
                'person_link': person_link,
            })

            time.sleep(delay_between_profiles_sec)
        except Exception as e:
            print(f"Failed to process item at index {index}: {str(e)}")
            results.append({
                'person_name': person_name,
                'person_title': person_title,
                'person_company': person_company,
                'person_location': person_location,
                'person_link': person_link,
            })
            time.sleep(delay_between_profiles_sec)

    write_results_to_csv(results, 'output.csv')

    return


def scrape_results_page(driver, profile_extract_delay_seconds=2, rate_limit_wait_seconds=60, max_rate_limit_retries=5):
    while True:
        retry_count = 0
        while is_rate_limited(driver):
            if retry_count >= max_rate_limit_retries:
                print("Rate limit persists after retries. Stopping scrape.")
                return
            retry_count += 1
            wait_time = rate_limit_wait_seconds * retry_count
            print(f"Rate limited by LinkedIn. Waiting {wait_time}s before retry {retry_count}/{max_rate_limit_retries}.")
            time.sleep(wait_time)
            driver.refresh()

        WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.CSS_SELECTOR, ".artdeco-list")))
        time.sleep(4)

        li_elements_no_soup = driver.find_elements(By.CSS_SELECTOR, "li.artdeco-list__item.pl3.pv3")
        if len(li_elements_no_soup) == 0:
            if is_rate_limited(driver):
                print("No results loaded because of rate limit.")
            else:
                print("No results found on page.")
            break
        scroll_extract(driver, li_elements_no_soup, delay_between_profiles_sec=profile_extract_delay_seconds)

        try:
            next_button = driver.find_element(By.CSS_SELECTOR, "button.artdeco-pagination__button--next")
            if next_button.is_enabled():
                next_button.click()
                print("Navigated to next page")
            else:
                print("Next button not enabled, last page reached.")
                break
        except NoSuchElementException:
            print("No more pages to navigate.")
            break
        except Exception as e:
            print(f"Error navigating to next page: {str(e)}")
            break

    return


with open('config.json', 'r') as config_file:
    config = json.load(config_file)


login_to_site(driver, config)
profile_delay = float(config.get('profile_extract_delay_seconds', 2))
rate_limit_wait = int(config.get('rate_limit_wait_seconds', 60))
max_rate_limit_retries = int(config.get('max_rate_limit_retries', 5))
scrape_results_page(
    driver,
    profile_extract_delay_seconds=profile_delay,
    rate_limit_wait_seconds=rate_limit_wait,
    max_rate_limit_retries=max_rate_limit_retries
)

time.sleep(10)

driver.quit()
