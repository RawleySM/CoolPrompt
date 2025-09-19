import time
from pywinauto.application import Application
from pywinauto.findwindows import ElementNotFoundError

# --- USER CONFIGURATION ---
# IMPORTANT: You must find the correct control identifiers for each application.
# You can use tools like Inspect.exe or pywinauto's .print_control_identifiers()
# method to find the correct values for these settings.
DESKTOP_APP_CONFIG = {
    "chatgpt": {
        # The title of the main application window. Can be a regular expression.
        "main_window_title": "ChatGPT",
        # Dictionary of properties to find the input text area.
        "input_control": {"title": "Message ChatGPT", "control_type": "Edit"},  # Placeholder
        # Dictionary of properties to find the element containing the response.
        "output_control": {"class_name": "WebView2", "title": "Chat History"},  # Placeholder
        # The key sequence to send to submit the prompt.
        "submit_hotkey": "{ENTER}",
    },
    "claude": {
        "main_window_title": "Claude", # Placeholder
        "input_control": {"automation_id": "prompt-textarea"},  # Placeholder
        "output_control": {"automation_id": "chat-scroll-view"},  # Placeholder
        "submit_hotkey": "{ENTER}",
    }
}

def wait_for_text_stability(control, timeout_seconds=2.0, poll_interval=0.2):
    """
    Waits for the window_text() of a pywinauto control to stop changing.
    """
    try:
        last_text = control.window_text()
    except Exception:
        last_text = ""

    last_change_time = time.time()
    while time.time() - last_change_time < timeout_seconds:
        time.sleep(poll_interval)
        try:
            current_text = control.window_text()
        except Exception:
            current_text = last_text

        if current_text != last_text:
            last_text = current_text
            last_change_time = time.time()
    return last_text


def get_desktop_ai_response(service_name, prompt):
    """
    Connects to a running desktop application, enters a prompt, and gets the response.
    """
    config = DESKTOP_APP_CONFIG.get(service_name.lower())
    if not config:
        raise ValueError(f"Configuration for service '{service_name}' not found.")

    try:
        # Connect to the application, assuming it's already running.
        # Using 'backend="uia"' is recommended for modern applications.
        app = Application(backend="uia").connect(title_re=f".*{config['main_window_title']}.*")
        main_window = app.window(title_re=f".*{config['main_window_title']}.*")
        main_window.set_focus()

        # Find the UI controls using the configuration.
        input_edit = main_window.child_window(**config['input_control'])

        # Send the prompt.
        input_edit.set_edit_text(prompt)
        input_edit.type_keys(config['submit_hotkey'], with_spaces=True)

        # Wait a moment for the response to begin generating.
        time.sleep(2)

        # Find the output control and wait for the text to stabilize.
        # It's often best to re-find the output pane after the prompt is sent.
        output_pane = main_window.child_window(**config['output_control'])
        final_text = wait_for_text_stability(output_pane)

        return final_text

    except (ElementNotFoundError, KeyError) as e:
        error_message = (f"Error with {service_name}: Could not find a UI element. "
                         f"The application might not be running, or the identifiers in "
                         f"DESKTOP_APP_CONFIG are incorrect. Details: {e}")
        print(error_message)
        return error_message
    except Exception as e:
        print(f"An unexpected error occurred with {service_name}: {e}")
        return f"An unexpected error occurred with {service_name}: {e}"

if __name__ == '__main__':
    print("This script is a module for use by the main dashboard application.")
    print("\nTo find control identifiers for a target application:")
    print("1. Make sure the app (e.g., ChatGPT) is running.")
    print("2. In a separate Python script, execute the following:")
    print("   from pywinauto import Application")
    print("   # Use the title of the app's window")
    print("   app = Application(backend='uia').connect(title_re='.*ChatGPT.*')")
    print("   # This will print all identifiable controls in the window")
    print("   app.windows()[0].print_control_identifiers()")
    print("3. Use the output to fill in the DESKTOP_APP_CONFIG dictionary above.")
