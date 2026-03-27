from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
from pages.base_page import BasePage
from utils.config import Config

class LoginPage(BasePage):
    """Page Object for the Login Page."""
    
    # Locators
    USERNAME_INPUT = (By.CSS_SELECTOR, "input.basic-input[placeholder='Username']")
    PASSWORD_INPUT = (By.CSS_SELECTOR, "input[type='password']") 
    LOGIN_BUTTON = (By.XPATH, "//*[@id='app-login']//div[contains(@class, 'login__button')]")
    LOGIN_BUTTON_TEXT = (By.XPATH, "//div[contains(text(), 'LOGIN')]")

    def login(self, url=None, max_retries=3):
        """Performs the login action at the specified URL or the default BASE_URL with retries."""
        target_url = url if url else Config.BASE_URL
        
        for attempt in range(1, max_retries + 1):
            try:
                self.open_url(target_url)
                self.logger.info(f"Attempting login at {target_url} (Attempt {attempt}/{max_retries})...")
                
                # 1. Enter Credentials
                self.enter_text(self.USERNAME_INPUT, "root")
                self.enter_text(self.PASSWORD_INPUT, "sah")
                
                # 2. Submit Login
                self.logger.info("Submitting login...")
                # Try Enter key on password field first as it's often more reliable than clicking a div
                password_elem = self.find_element(self.PASSWORD_INPUT)
                password_elem.send_keys(Keys.ENTER)
                
                time.sleep(3)
                
                # 3. Handle failure to redirect
                if "login" in self.driver.current_url.lower():
                    self.logger.warning("Still on login page after ENTER. Clicking LOGIN button...")
                    # Use a broader locator for the login button that is less likely to be stale
                    self.click(self.LOGIN_BUTTON)
                
                self.wait_for_page_load()
                self.logger.info("Login process completed.")
                return True
                
            except Exception as e:
                self.logger.warning(f"Login attempt {attempt} failed: {e}")
                if attempt == max_retries:
                    self.logger.error("All login attempts failed.")
                    raise
                self.logger.info("Retrying login in 5 seconds...")
                time.sleep(5)