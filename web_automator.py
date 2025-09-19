import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement
from selenium.common.exceptions import NoSuchElementException, TimeoutException
from selenium.webdriver.common.keys import Keys

# --- USER CONFIGURATION ---
# IMPORTANT: You must find the correct selectors for each service's UI elements
# using your browser's Developer Tools (F12). These are only placeholders.
# The format is ("by", "selector"), e.g., ("css", "#my-id") or ("xpath", "//div[@class='chat']")
SERVICE_CONFIG = {
    "gemini": {
        "url_match": "gemini.google.com",
        "input_selector": ("css", "div.ql-editor.textarea"),  # Placeholder
        "output_selector": ("css", "response-container"),  # Placeholder
        "submit_button_selector": ("css", "button.send-button"), # Placeholder, may not be needed if Enter works
    },
    "deepseek": {
        "url_match": "chat.deepseek.com",
        "input_selector": ("css", "textarea"),  # Placeholder
        "output_selector": ("css", "div.message-content"),  # Placeholder
        "submit_button_selector": None, # Placeholder, assuming Enter works
    },
    "manus": {
        "url_match": "manus.ai",  # This is a guess, please verify the URL
        "input_selector": ("css", "textarea#prompt"),  # Placeholder
        "output_selector": ("css", "div.response"),  # Placeholder
        "submit_button_selector": ("css", "button[type='submit']"), # Placeholder
    }
}

def attach_to_chrome(port=9222):
    """
    Attaches Selenium to a running Chrome instance.
    The user must start Chrome with: "chrome.exe --remote-debugging-port=9222"
    """
    chrome_options = Options()
    chrome_options.add_experimental_option("debuggerAddress", f"127.0.0.1:{port}")
    try:
        driver = webdriver.Chrome(options=chrome_options)
        return driver
    except Exception as e:
        print(f"Error attaching to Chrome: {e}")
        print("Please ensure Chrome is running with remote debugging enabled on the specified port.")
        return None

def wait_for_response_completion(output_element: WebElement, timeout_seconds=2.0, poll_interval=0.2):
    """
    Waits for the text content of a web element to stop changing, which
    indicates the AI has finished its streaming response.
    """
    last_text = output_element.text
    last_change_time = time.time()

    while time.time() - last_change_time < timeout_seconds:
        time.sleep(poll_interval)
        current_text = output_element.text
        if current_text != last_text:
            last_text = current_text
            last_change_time = time.time()

    return last_text

def get_ai_response(driver, service_name, prompt):
    """
    Finds the correct tab, enters the prompt, and scrapes the response.
    """
    config = SERVICE_CONFIG.get(service_name.lower())
    if not config:
        raise ValueError(f"Configuration for service '{service_name}' not found.")

    original_window = driver.current_window_handle
    found_tab = False
    for window_handle in driver.window_handles:
        driver.switch_to.window(window_handle)
        if config["url_match"] in driver.current_url:
            found_tab = True
            break

    if not found_tab:
        driver.switch_to.window(original_window)
        raise Exception(f"Tab for {service_name} not found. Ensure it's open.")

    try:
        input_box = driver.find_element(*config["input_selector"])
        input_box.clear()
        input_box.send_keys(prompt)

        if config.get("submit_button_selector"):
            driver.find_element(*config["submit_button_selector"]).click()
        else:
            input_box.send_keys(Keys.RETURN)

        time.sleep(2)  # Wait for the response to begin generating

        output_area = driver.find_element(*config["output_selector"])
        final_response = wait_for_response_completion(output_area)

        return final_response

    except (NoSuchElementException, TimeoutException) as e:
        error_message = f"Error with {service_name}: Could not find a UI element. The site's layout may have changed or the selectors in SERVICE_CONFIG are incorrect. Details: {e}"
        print(error_message)
        return error_message
    finally:
        driver.switch_to.window(original_window)

if __name__ == '__main__':
    print("This script is a module and is not intended to be run directly.")
    print("It provides functions to be used by the main dashboard application.")
    print("\nExample usage:")
    print("1. Start Chrome with: chrome.exe --remote-debugging-port=9222")
    print("2. In your main script: ")
    print("   driver = attach_to_chrome()")
    print("   if driver:")
    print("       response = get_ai_response(driver, 'gemini', 'Tell me a joke.')")
    print("       print(response)")
