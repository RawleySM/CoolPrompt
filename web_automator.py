import json
import time
import logging
from playwright.sync_api import Page, BrowserContext, expect, Error

# --- Constants & Setup ---
CONFIG_FILE = "browser_config.json"
# The user data directory for the main application's browser instance.
USER_DATA_DIR = "./chrome_runtime_profile"

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

try:
    with open(CONFIG_FILE, 'r') as f:
        BROWSER_CONFIG = json.load(f)
    logging.info(f"Successfully loaded configuration from {CONFIG_FILE}")
except FileNotFoundError:
    raise SystemExit(f"Error: Configuration file '{CONFIG_FILE}' not found. Please create it from 'browser_config.json.template' and fill in the selectors.")
except json.JSONDecodeError:
    raise SystemExit(f"Error: Could not decode JSON from '{CONFIG_FILE}'. Please ensure it is a valid JSON file.")

def wait_for_response_completion(page: Page, output_selector: str, timeout_seconds=3.0, poll_interval=0.2):
    """
    Waits for the text content of an element to stop changing.
    This indicates the AI has finished its streaming response.
    """
    try:
        # Wait for the last matching element to be visible. This is usually the latest response.
        output_element = page.locator(output_selector).last
        expect(output_element).to_be_visible(timeout=15000)

        last_text = output_element.inner_text()
        last_change_time = time.time()

        while time.time() - last_change_time < timeout_seconds:
            time.sleep(poll_interval)
            current_text = output_element.inner_text()
            if current_text != last_text:
                last_text = current_text
                last_change_time = time.time()

        return last_text
    except Error as e:
        logging.error(f"Playwright error while waiting for response on {page.url}: {e}")
        return f"Error: Could not find or track the response element with selector '{output_selector}'. The site's layout may have changed."

def get_ai_response(context: BrowserContext, service_name: str, prompt: str) -> str:
    """
    Finds the correct page/tab for a service, sends a prompt, and scrapes the response.
    """
    config = BROWSER_CONFIG.get(service_name)
    if not config:
        raise ValueError(f"Service '{service_name}' not found in {CONFIG_FILE}")

    page = None
    # Find if a page with the service's URL is already open
    for p in context.pages:
        try:
            # Use 'startswith' to match URLs like claude.ai/chats and claude.ai/chat/some-id
            if p.url.startswith(config["url"]):
                page = p
                logging.info(f"Found existing page for {service_name} at {p.url}")
                break
        except Error: # Page might be closed or in a weird state
            continue

    # If no page is found, create a new one
    if not page:
        logging.info(f"No existing page found for {service_name}. Creating a new one...")
        page = context.new_page()
        page.goto(config["url"], wait_until="domcontentloaded", timeout=60000)

    page.bring_to_front()

    try:
        # Interact with the page using the loaded selectors
        input_box = page.locator(config["input_selector"])
        # Wait for the element to be visible and editable
        expect(input_box).to_be_visible(timeout=15000)
        expect(input_box).to_be_editable(timeout=5000)

        input_box.fill(prompt)
        input_box.press("Enter")

        # Wait for the response to generate and return it
        response_text = wait_for_response_completion(page, config["output_selector"])

        return response_text
    except Error as e:
        logging.error(f"Playwright error during interaction with {service_name}: {e}")
        return f"Error: Failed to interact with {service_name}. The selectors in {CONFIG_FILE} might be outdated."

if __name__ == '__main__':
    # This block is for standalone testing of the automator module.
    # It requires a 'browser_config.json' to be present and configured.
    from playwright.sync_api import sync_playwright

    print("--- Running Web Automator Standalone Test ---")

    with sync_playwright() as p:
        try:
            browser_context = p.chromium.launch_persistent_context(USER_DATA_DIR, headless=False)
            print(f"Browser launched with user data directory: {USER_DATA_DIR}")
            print("If this is the first run, please log into all services (Gemini, etc.).")
            print("Close the browser when you are done to continue the test.")

            if "gemini" in BROWSER_CONFIG:
                test_prompt = "Write a very short, three-line poem about the sea."
                print(f"\nTesting with 'gemini'. Sending prompt: '{test_prompt}'")
                response = get_ai_response(browser_context, "gemini", test_prompt)
                print("\n--- Response from Gemini ---")
                print(response)
            else:
                print("\n'gemini' not found in config, skipping test.")

        except Error as e:
            print(f"\nA Playwright error occurred: {e}")
        except FileNotFoundError:
             print(f"Error: {CONFIG_FILE} not found. Please create it from the template.")
        finally:
            print("\nClosing browser context.")
            if 'browser_context' in locals():
                browser_context.close()
    print("--- Standalone Test Complete ---")