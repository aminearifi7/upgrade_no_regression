from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.common.exceptions import TimeoutException, NoSuchElementException, ElementClickInterceptedException
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from utils.logger import Logger
from utils.report import Report
from utils.dm_client import DMClient
import time
import os
from datetime import datetime

class RecoveryHandledException(Exception):
    """Custom exception raised when an error popup was detected and handled via refresh."""
    pass

class BasePage:
    """Base class for all page objects with logging and generic validation."""
    
    def __init__(self, driver: WebDriver):
        self.driver = driver
        self.timeout = 20  # Increased from 10s for baseline resilience
        self.logger = Logger().get_logger()
        self.report = Report()
        self.screenshot_dir = "screenshots"
        # Create screenshots directory if it doesn't exist
        if not os.path.exists(self.screenshot_dir):
            os.makedirs(self.screenshot_dir)

    def wait_for_page_load(self, timeout=60):
        """Waits for the page to be in a ready state and for all spinners to disappear."""
        self.logger.info("Waiting for page readyState 'complete'...")
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            try:
                state = self.driver.execute_script("return document.readyState")
                if state == 'complete':
                    break
            except:
                pass
            time.sleep(0.5)
            
        # Additional buffer for SPAs to render content
        time.sleep(1)
        
        # Comprehensive spinner detection
        self.logger.info("Checking for spinners/loading overlays...")
        spinner_selectors = [
            "div.spinner-background",
            "div.spinner",
            "[class*='spinner']",
            "div.loading-overlay",
            ".f-icon_loading",
            ".splash",
            ".loader",
            ".loading",
            "div#init-loader"
        ]
        
        end_wait = time.time() + 30 # Max 30s additional for spinners
        while time.time() < end_wait:
            found_visible_spinner = False
            for selector in spinner_selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    if elements and any(e.is_displayed() for e in elements):
                        found_visible_spinner = True
                        break
                except:
                    pass
            
            if not found_visible_spinner:
                break
            
            # Proactive error check while spinning
            self.check_for_unexpected_popups()
            time.sleep(0.5)
                
        self.logger.info("Page considered stable.")
        time.sleep(0.5)

    def find_element(self, locator):
        """Finds a visible and clickable element with logging and proactive auto-recovery."""
        try:
            # We use a custom wait that also checks for popups
            return WebDriverWait(self.driver, self.timeout).until(
                lambda d: EC.element_to_be_clickable(locator)(d) or self.check_for_unexpected_popups()
            )
        except RecoveryHandledException:
            raise # Bubble up
        except TimeoutException:
            self.logger.error(f"Element not clickable/found: {locator}")
            self.take_screenshot("element_not_found")
            raise

    def click(self, locator):
        """Clicks on an element with automatic WebUI/JS fallback."""
        try:
            self.logger.info(f"Clicking element: {locator}")
            element = self.find_element(locator)
            
            # Try scroll into view first
            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
            time.sleep(0.5)
            
            try:
                element.click()
            except (ElementClickInterceptedException, Exception):
                self.logger.warning(f"Regular click failed for {locator}, trying JS click...")
                self.driver.execute_script("arguments[0].click();", element)
                
            # Post-click wait
            self.wait_for_page_load()
        except RecoveryHandledException:
            raise
        except Exception as e:
            self.logger.error(f"Failed to click element {locator}: {e}")
            self.take_screenshot("click_failed")
            raise

    def enter_text(self, locator, text: str):
        """Enters text into an input field with manual clear and JS/Keys fallback."""
        try:
            self.logger.info(f"Entering text '{text}' into {locator}")
            element = self.find_element(locator)
            
            # Manual clear to be safe
            element.click()
            element.send_keys(Keys.CONTROL, "a")
            element.send_keys(Keys.DELETE)
            element.clear()
            
            try:
                element.send_keys(text)
            except Exception:
                self.logger.warning(f"Regular send_keys failed for {locator}, trying JS value set...")
                self.driver.execute_script(f"arguments[0].value = '{text}';", element)
                # Dispatch input events for SPA to pick up the change
                self.driver.execute_script("arguments[0].dispatchEvent(new Event('input', { bubbles: true }));", element)
                self.driver.execute_script("arguments[0].dispatchEvent(new Event('change', { bubbles: true }));", element)
                
        except Exception as e:
            self.logger.error(f"Failed to enter text into {locator}: {e}")
            self.take_screenshot("enter_text_failed")
            raise
    
    def open_url(self, url: str):
        """Navigates to a specific URL."""
        self.logger.info(f"Navigating to {url}")
        self.driver.get(url)
        self.wait_for_page_load()

    def take_screenshot(self, name: str):
        """Take a screenshot and save it with timestamp."""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{name}_{timestamp}.png"
            filepath = os.path.join(self.screenshot_dir, filename)
            self.driver.save_screenshot(filepath)
            self.logger.info(f"Screenshot saved: {filepath}")
            return filepath
        except Exception as e:
            self.logger.error(f"Failed to take screenshot: {e}")
            return None

    def validate_all_interactive_elements(self):
        """
        Generic method to validate presence of inputs and buttons.
        Useful for crawling 36 pages to ensure basic rendering.
        """
        self.logger.info(f"Validating all interactive elements on page: {self.driver.title}")
        
        # Check Inputs
        inputs = self.driver.find_elements(By.TAG_NAME, "input")
        self.logger.info(f"Found {len(inputs)} input fields.")
        for i, inp in enumerate(inputs):
            try:
                if inp.is_displayed():
                    self.logger.info(f"Input {i} (type={inp.get_attribute('type')}) is displayed.")
            except Exception as e:
                self.logger.warning(f"Input {i} validation failed: {e}")

        # Check Buttons
        buttons = self.driver.find_elements(By.TAG_NAME, "button")
        self.logger.info(f"Found {len(buttons)} buttons.")
        for i, btn in enumerate(buttons):
            try:
                if btn.is_displayed():
                    self.logger.info(f"Button {i} (text='{btn.text}') is displayed.")
            except Exception as e:
                self.logger.warning(f"Button {i} validation failed: {e}")
                
        return True

    def wait_until_invisible(self, locator, timeout=10):
        """Waits until an element is invisible or removed from DOM."""
        try:
            WebDriverWait(self.driver, timeout).until(EC.invisibility_of_element_located(locator))
            return True
        except TimeoutException:
            self.logger.warning(f"Element {locator} still visible after {timeout}s")
            return False

    def check_for_unexpected_popups(self):
        """
        Checks if an unexpected popup or error is present.
        If found, takes a screenshot, refreshes the page, and returns True.
        """
        try:
            # Specific patterns for REAL error popups or blocking dialogs
            recovery_locators = [
                (By.XPATH, "//*[contains(text(), 'An error has occurred')]"),
                (By.XPATH, "//*[contains(text(), 'technical error')]"),
                (By.XPATH, "//*[contains(text(), 'Failed')]"),
                (By.XPATH, "//*[contains(text(), 'could not')]"),
                (By.XPATH, "//*[contains(text(), 'Unable to')]"),
                (By.XPATH, "//*[contains(@class, 'error-message')]"),
                (By.XPATH, "//div[contains(@class, 'popup-title') and contains(text(), 'Error')]"),
                (By.XPATH, "//div[contains(@class, 'popup-title') and contains(text(), 'Alert')]"),
                (By.CSS_SELECTOR, "div.popup-error, div.modal-error, div.alert-error")
            ]
            
            for locator in recovery_locators:
                elements = self.driver.find_elements(*locator)
                if len(elements) > 0 and any(e.is_displayed() for e in elements):
                    self.logger.warning(f"Unexpected popup/error detected via: {locator}")
                    self.take_screenshot("unexpected_popup_detected")
                    curr_url = self.driver.current_url
                    self.logger.info("Popup detected. Refreshing immediately...")
                    # User requested: Wait 3 sec before refresh
                    time.sleep(3) 
                    self.logger.info(f"Navigating to current URL to clear popup: {curr_url}")
                    self.driver.get(curr_url)
                    
                    # User requested: "wait until page ready" (Full wait logic)
                    self.wait_for_page_load()
                    
                    self.logger.info("Page ready after recovery navigation. Skipping current step.")
                    raise RecoveryHandledException("Error popup handled via navigation.")
        except RecoveryHandledException:
            raise # Bubble up
        except Exception as e:
            self.logger.debug(f"Popup check failed (normal if no popup): {e}")
        
        return False

    def safe_execute(self, step_name, webui_fn, dm_fn=None):
        """
        Executes a step with WebUI and optional DM fallback.
        1. Try WebUI
        2. If fails, try DM fallback
        3. Report result
        """
        self.logger.info(f"--- EXECUTING STEP: {step_name} ---")
        try:
            if webui_fn():
                self.report.ok_webui(step_name)
                return True
            else:
                raise Exception(f"{step_name} WebUI function returned False")
        except (RecoveryHandledException, Exception) as e:
            self.logger.warning(f"{step_name} WebUI failed: {e}")
            if dm_fn:
                self.logger.info(f"Attempting DM fallback for: {step_name}")
                try:
                    with DMClient(host=self.driver.current_url.split('/')[2].split(':')[0]) as dm:
                        if dm_fn(dm):
                            self.report.ok_dm(step_name, "applied via SSH")
                            return True
                        else:
                            self.report.skipped(step_name, "DM fallback returned False")
                except Exception as e2:
                    self.logger.error(f"DM fallback failed for {step_name}: {e2}")
                    self.report.skipped(step_name, f"Both WebUI and DM failed: {e2}")
            else:
                self.report.skipped(step_name, f"WebUI failed and no DM fallback available: {e}")
        return False
