import json
import os
import re
import sys
import time
from html.parser import HTMLParser
from os.path import dirname, join

import requests
from dotenv import load_dotenv
from selenium import webdriver
from selenium.common.exceptions import NoSuchElementException, WebDriverException
from selenium.webdriver import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from Info.fouroneone import fouroneone
from Info.google import trace
from Info.googlemaps import maps
from Info.Spamcalls import risk
from SocialMedia.scrapefb import fb
from SocialMedia.scrapelinkedin import linked
from SocialMedia.scrapetwitter import twit
from Style.banner import banner

dotenv_path = join(dirname(__file__), ".env")
load_dotenv(dotenv_path)
api_key = os.getenv("NUMVERIFY_API_KEY")


class colors:
    yellow = "\033[1;33m"
    green = "\033[1;32m"
    red = "\033[1;31m"
    magenta = "\033[1;35m"
    darkwhite = "\033[0;37m"
    reset = "\033[0m"


class MyHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.inLink = False
        self.lasttag = None

    def handle_starttag(self, tag, attrs):
        self.inLink = False
        self.lasttag = tag
        if tag == "h1":
            attrs_dict = dict(attrs)
            if attrs_dict.get("class") == "flex-1 text-xl text-fontPrimaryColor leading-tight":
                self.inLink = True

    def handle_endtag(self, tag):
        if tag == "h1":
            self.inLink = False

    def handle_data(self, data):
        if self.lasttag == "h1" and self.inLink and data.strip():
            print(f"{colors.green}Name : {data.strip()}{colors.reset}")


class EmailHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.inLink = False
        self.lasttag = None

    def handle_starttag(self, tag, attrs):
        self.inLink = False
        self.lasttag = tag
        if tag == "div":
            attrs_dict = dict(attrs)
            if (
                attrs_dict.get("class")
                == "flex-1 h-16 leading-16 border-b border-borderColor truncate pr-4"
            ):
                self.inLink = True

    def handle_endtag(self, tag):
        if tag == "div":
            self.inLink = False

    def handle_data(self, data):
        text = data.strip()
        if self.lasttag == "div" and self.inLink and "@" in text:
            print(f"{colors.magenta}Email : {text}{colors.reset}")


def print_info_block(answer: dict, page_source: str):
    parser = MyHTMLParser()
    print(f"{colors.red}\nInfo Scan\n------------------------{colors.reset}")
    parser.feed(page_source)

    location = str(answer.get("location") or "N/A")
    maps_url = maps(location) if location != "N/A" else "N/A"

    print(
        f"{colors.green}"
        f"Valid : {answer.get('valid', 'N/A')}\n"
        f"Number: {answer.get('number', 'N/A')}\n"
        f"Local Format: {answer.get('local_format', 'N/A')}\n"
        f"International Format: {answer.get('international_format', 'N/A')}\n"
        f"Country Prefix: {answer.get('country_prefix', 'N/A')}\n"
        f"Country Code: {answer.get('country_code', 'N/A')}\n"
        f"Country Name: {answer.get('country_name', 'N/A')}\n"
        f"Location: {location}\n"
        f"Maps : {maps_url}\n"
        f"Carrier: {answer.get('carrier', 'N/A')}\n"
        f"Line Type: {answer.get('line_type', 'N/A')}"
        f"{colors.reset}"
    )


def run_module(label: str, fn, query: str):
    try:
        result = fn(query)
        if result is not None:
            print(result)
    except Exception as exc:
        print(f"{colors.yellow}[!] {label} failed: {exc}{colors.reset}")


def main():
    banner()
    query = input(f"{colors.green}\n└──=>Enter the phone number (along with prefix) :{colors.reset}").strip()
    if not query:
        print(f"{colors.red}[!] No phone number entered.{colors.reset}")
        return

    line_1 = "\nRunning Scan..."
    for ch in line_1:
        print(ch, end="")
        sys.stdout.flush()
        time.sleep(0.05)
    print()

    answer = {}
    if not api_key:
        print(f"{colors.yellow}[!] NUMVERIFY_API_KEY not set in .env; skipping Numverify lookup.{colors.reset}")
    else:
        try:
            resp = requests.get(
                "http://apilayer.net/api/validate",
                params={"access_key": api_key, "number": query},
                timeout=15,
            )
            resp.raise_for_status()
            payload = resp.json()
            if isinstance(payload, dict) and payload.get("error"):
                info = payload["error"].get("info", payload["error"])
                print(f"{colors.yellow}[!] Numverify API error: {info}{colors.reset}")
            elif isinstance(payload, dict):
                answer = payload
        except (requests.RequestException, ValueError) as exc:
            print(f"{colors.yellow}[!] Numverify request failed: {exc}{colors.reset}")

    options = webdriver.FirefoxOptions()
    options.add_argument("-headless")
    options.set_preference("dom.webnotifications.enabled", False)

    browser = None
    try:
        browser = webdriver.Firefox(options=options)
        country_code = str(answer.get("country_code") or "in").lower()
        number_only = re.sub(r"^\+\d+", "", query).lstrip("0") or query.lstrip("+")

        browser.get(f"https://www.truecaller.com/search/{country_code}/{number_only}")

        if browser.current_url == "https://www.truecaller.com/auth/sign-in":
            email_addr = os.getenv("EMAIL_ADDRESS")
            email_pass = os.getenv("EMAIL_PASSWORD")
            if not email_addr or not email_pass:
                print(
                    f"{colors.yellow}[!] Truecaller requires sign-in, and EMAIL_ADDRESS/EMAIL_PASSWORD "
                    f"are not set in .env.{colors.reset}"
                )
            else:
                try:
                    click = browser.find_element(By.XPATH, "/html/body/div/main/div/a[2]")
                    ActionChains(browser).move_to_element(click).click().perform()
                    time.sleep(5)

                    email_input = browser.find_element(By.CSS_SELECTOR, "#i0116")
                    email_input.send_keys(email_addr, Keys.ENTER)
                    time.sleep(5)

                    pass_input = browser.find_element(By.CSS_SELECTOR, "#i0118")
                    pass_input.send_keys(email_pass, Keys.ENTER)
                    time.sleep(8)
                except (NoSuchElementException, WebDriverException) as exc:
                    print(f"{colors.yellow}[!] Truecaller login flow failed: {exc}{colors.reset}")

        print_info_block(answer, browser.page_source)

        print(f"\n{colors.magenta}[*] Scanning Social Media Footprints\n-------------------------------------{colors.reset}\n")
        run_module("Facebook", fb, query)
        print()
        run_module("Twitter", twit, query)
        print()
        run_module("LinkedIn", linked, query)
        print()

        email_parser = EmailHTMLParser()
        email_parser.feed(browser.page_source)
        print()

    except WebDriverException as exc:
        print(f"{colors.red}[!] Browser/WebDriver error: {exc}{colors.reset}")
    finally:
        if browser is not None:
            browser.quit()

    print(f"{colors.darkwhite}Spamcalls.net Search\n------------{colors.reset}\n")
    run_module("Spamcalls.net", risk, query)

    print(f"{colors.darkwhite}\n411.com search\n------------{colors.reset}\n")
    run_module("411.com", fouroneone, query)

    print(f"{colors.red}\nGoogle Exception Results\n-------------{colors.reset}\n")
    run_module("Google", trace, query)
    print()


if __name__ == "__main__":
    main()