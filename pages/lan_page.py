from selenium.webdriver.common.by import By
from pages.base_page import BasePage
import time

class LanPage(BasePage):
    """Page Object for the LAN Settings Page."""
    
    # Locators
    URL = "http://192.168.1.1/#lan/"
    
    # Using the specific selectors provided by the user
    IP_INPUT_1 = (By.CSS_SELECTOR, "#app-app-hgw > div > div.page__container > div.main-content.page__main-content > div.page-view-container.page-lan.page-view-container_large-page > div > div > div > div > div.page-section__content > div > div:nth-child(2) > div > div:nth-child(1) > div > div.label-field__content > div > input")
    IP_INPUT_2 = (By.CSS_SELECTOR, "#app-app-hgw > div > div.page__container > div.main-content.page__main-content > div.page-view-container.page-lan.page-view-container_large-page > div > div > div > div > div.page-section__content > div > div:nth-child(2) > div > div:nth-child(3) > div > div.label-field__content > div > input")
    IP_INPUT_3 = (By.CSS_SELECTOR, "#app-app-hgw > div > div.page__container > div.main-content.page__main-content > div.page-view-container.page-lan.page-view-container_large-page > div > div > div > div > div.page-section__content > div > div:nth-child(2) > div > div:nth-child(4) > div > div.label-field__content > div > input")
    
    APPLY_BUTTON = (By.XPATH, "//div[contains(@class, 'button-basic') and contains(normalize-space(), 'Apply')]")
    OK_BUTTON = (By.ID, "popup-ok")

    def navigate(self):
        """Navigates to the LAN page."""
        self.logger.info(f"Navigating to LAN page: {self.URL}")
        self.driver.get(self.URL)
        self.wait_for_page_load()
        time.sleep(3) # Ensure dynamic elements are truly ready

    def configure_ips(self, ip1, ip2, ip3):
        """Clears and sets the three IP input fields using robust enter_text."""
        self.logger.info(f"Configuring IPs: {ip1}, {ip2}, {ip3}")
        
        self.enter_text(self.IP_INPUT_1, ip1)
        self.enter_text(self.IP_INPUT_2, ip2)
        self.enter_text(self.IP_INPUT_3, ip3)

    def apply_changes(self):
        """Clicks Apply and confirms with Ok button using robust click."""
        self.logger.info("Applying LAN changes...")
        
        try:
            # 1. Click Apply
            self.click(self.APPLY_BUTTON)
            
            # 2. Click Ok in the popup
            self.logger.info("Waiting for Ok confirmation popup...")
            self.click(self.OK_BUTTON)
            
            # 3. Wait for settlement
            self.logger.info("Waiting for page to reload after apply...")
            time.sleep(2) 
            self.wait_for_page_load()
            
            return True
        except Exception as e:
            self.logger.error(f"Failed to apply LAN changes: {e}")
            self.take_screenshot("lan_apply_failed")
            return False
