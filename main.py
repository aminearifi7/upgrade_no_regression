"""
Main entry point for Home Gateway Configuration Automation.
Orchestrates: Login -> Switch to Advanced Mode.
"""
from utils.driver_factory import get_driver
from pages.login_page import LoginPage
from pages.dashboard_page import DashboardPage
from pages.lan_page import LanPage
from pages.wifi_page import WifiPage
from pages.wifi24_page import Wifi24Page
from pages.wifi5_page import Wifi5Page
from pages.wifi6_page import Wifi6Page
from pages.radio24_page import Radio24Page
from pages.radio5_page import Radio5Page
from pages.radio6_page import Radio6Page
from pages.dyndns_page import DyndnsPage
from pages.ntp_page import NtpPage
from pages.firewall_page import FirewallPage
from pages.wifi_guest_page import WifiGuestPage
from pages.users_page import UsersPage
from pages.base_page import RecoveryHandledException
from utils.logger import Logger
from utils.config import Config
import time
from utils.dm_client import DMClient
from utils.report import Report

def main():
    """Main orchestration function."""
    logger = Logger().get_logger()
    report = Report()
    driver = None
    
    try:
        logger.info("=" * 60)
        logger.info("Starting Home Gateway Configuration Automation")
        logger.info("Target URL: " + Config.BASE_URL)
        logger.info("=" * 60)
        
        # Initialize driver and page objects
        logger.info("Initializing WebDriver...")
        driver = get_driver()
        
        # Instantiate all page objects up front for cleaner flow
        login_page = LoginPage(driver)
        dashboard_page = DashboardPage(driver)
        lan_page = LanPage(driver)
        wifi_page = WifiPage(driver)
        wifi24_page = Wifi24Page(driver)
        wifi5_page = Wifi5Page(driver)
        wifi6_page = Wifi6Page(driver)
        radio24_page = Radio24Page(driver)
        radio5_page = Radio5Page(driver)
        radio6_page = Radio6Page(driver)
        dyndns_page = DyndnsPage(driver)
        ntp_page = NtpPage(driver)
        firewall_page = FirewallPage(driver)
        wifi_guest_page = WifiGuestPage(driver)
        users_page = UsersPage(driver)
        
        # 1. LOGIN PHASE
        logger.info("\n--- STEP 1: LOGIN ---")
        
        # Perform login (internally navigates to Config.BASE_URL)
        login_page.login()
        
        # 2. DASHBOARD MODE SWITCH
        logger.info("\n--- STEP 2: SWITCH TO ADVANCED MODE ---")
        
        # Wait for dashboard to load after login
        dashboard_page.wait_for_page_load()
        
        # Perform mode switch if necessary
        if dashboard_page.ensure_advanced_mode():
            logger.info("Successfully reached Advanced Mode.")
        else:
            logger.warning("Could not verify Advanced Mode switch.")
            
        # 2.1 ACS CONFIGURATION (DM)
        logger.info("\n--- STEP 2.1: ACS CONFIGURATION (DM) ---")
        acs_success = False
        for attempt in range(1, 4):
            try:
                with DMClient(host="192.168.1.1") as dm:
                    if dm.configure_acs():
                        logger.info("[REPORT] ACS Configuration -> OK_DM")
                        acs_success = True
                        break
                    else:
                        logger.error(f"ACS configuration attempt {attempt} returned False.")
            except Exception as e:
                logger.warning(f"ACS configuration attempt {attempt} failed: {e}")
            
            if attempt < 3:
                logger.info("Retrying ACS configuration in 10 seconds...")
                time.sleep(10)
        
        if not acs_success:
            logger.error("[REPORT] ACS Configuration -> FAILED after all attempts")
            
        # 3. LAN PAGE CONFIGURATION
        logger.info("\n--- STEP 3: LAN PAGE CONFIGURATION ---")
        lan_page.safe_execute(
            "LAN Configuration",
            webui_fn=lambda: (lan_page.navigate(), lan_page.configure_ips("192.168.3.5", "192.168.3.6", "192.168.3.250"), lan_page.apply_changes())[2]
        )
            
        # 4. RE-LOGIN AT NEW IP
        logger.info("\n--- STEP 4: RE-LOGIN AT NEW IP ---")
        new_ip = "192.168.3.5"
        new_url = f"http://{new_ip}"
        
        # Update Config globally after LAN change
        Config.BASE_URL = new_url
        logger.info(f"Config.BASE_URL updated to: {Config.BASE_URL}")

        logger.info(f"Waiting for gateway to be reachable at {new_ip}...")
        # Add a more robust reachability check instead of just sleep
        for attempt in range(1, 13): # 12 attempts * 5s = 60s max
            try:
                # We try a simple get to see if it responds
                driver.get(new_url)
                if "login" in driver.current_url.lower() or "hgw" in driver.page_source.lower():
                    logger.info(f"Gateway reachable at {new_ip} on attempt {attempt}.")
                    break
            except Exception:
                logger.info(f"Gateway not yet reachable at {new_ip} (attempt {attempt}/12)...")
            time.sleep(5)
            
        logger.info(f"Attempting re-login at {new_url}...")
        login_page.login(url=new_url)
        
        # 4.1 VERIFY ADVANCED MODE
        logger.info("\n--- STEP 4.1: VERIFY ADVANCED MODE AT NEW IP ---")
        dashboard_page_new_ip = DashboardPage(driver)
        dashboard_page_new_ip.wait_for_page_load()

        if dashboard_page_new_ip.ensure_advanced_mode():
             logger.info("Successfully verified/switched to Advanced Mode at new IP.")
        else:
             logger.warning("Could not verify Advanced Mode at new IP.")
        
        # 5. NAVIGATE TO NEW IP WIFI PAGE
        logger.info("\n--- STEP 5: NAVIGATE TO NEW IP WIFI PAGE ---")
        new_ip_wifi_url = f"{new_url}/#wifi/"
        logger.info(f"Navigating to new IP WiFi page: {new_ip_wifi_url}")
        driver.get(new_ip_wifi_url)
        time.sleep(5) # Stabilization buffer for SPA
        
        # Instantiate WifiPage if needed (already done up front, but ensuring fresh state if preferred)
        wifi_page = WifiPage(driver) 
        wifi_page.wait_for_page_load()
        logger.info(f"Successfully reached WiFi page at new IP: {new_ip_wifi_url}")
        
        # ============================================================
        # STEP 6: SPLIT WIFI VAPS
        # ============================================================
        def split_dm_fallback(dm):
            """DM Fallback for splitting VAPs when WebUI fails."""
            # User latest requirements: 242424, 5555, 666
            res = dm.set_wifi_ssids("242424", "5555", "666")
            if res:
                logger.info("DM Split successful. Waiting for HGW to apply and then refreshing WebUI...")
                time.sleep(12) # Buffer for split to reflect in system
                driver.get(f"{new_url}/#wifi/")
                time.sleep(15) # Increased from 5s to allow for full SPA table rendering
                wifi_page.wait_for_page_load()
            return res

        wifi_page.safe_execute(
            "Split WiFi VAPs",
            webui_fn=lambda: wifi_page.split_vaps(),
            dm_fn=split_dm_fallback
        )

        # ============================================================
        # STEP 7: WIFI 2.4GHz DETAILS PHASE
        # ============================================================
        if wifi24_page.navigate():
            def fallback_ssid_24(dm):
                res = dm.set_vap_ssid("vap2g0priv", "amine_prpl_24")
                if res:
                    driver.get(f"{new_url}/#wifi/")
                    time.sleep(5)
                    wifi24_page.navigate()
                return res

            def fallback_pwd_24(dm):
                res = dm.set_vap_password("vap2g0priv", "amine123")
                if res:
                    driver.get(f"{new_url}/#wifi/")
                    time.sleep(5)
                    wifi24_page.navigate()
                return res

            def fallback_sec_24(dm):
                res = dm.set_vap_security_mode("vap2g0priv", "WPA3-Personal")
                if res:
                    driver.get(f"{new_url}/#wifi/")
                    time.sleep(5)
                    wifi24_page.navigate()
                return res

            # 7a. SSID
            wifi24_page.safe_execute(
                "WiFi 2.4GHz SSID",
                webui_fn=lambda: wifi24_page.set_ssid_and_save("amine_prpl_24"),
                dm_fn=fallback_ssid_24
            )

            # 7b. Password
            wifi24_page.safe_execute(
                "WiFi 2.4GHz Password",
                webui_fn=lambda: wifi24_page.set_password_and_save("amine123"),
                dm_fn=fallback_pwd_24
            )

            # 7c. WPA3 Security
            wifi24_page.safe_execute(
                "WiFi 2.4GHz WPA3",
                webui_fn=lambda: wifi24_page.select_security_wpa3(),
                dm_fn=fallback_sec_24
            )

            # 7d. MAC Filtering
            wifi24_page.safe_execute(
                "WiFi 2.4GHz MAC Filter",
                webui_fn=lambda: wifi24_page.toggle_radio_and_apply(locator=wifi24_page.MAC_FILTER_ALLOW_RADIO) and \
                                 wifi24_page.toggle_radio_and_apply(locator=wifi24_page.MAC_FILTER_DISABLE_RADIO)
            )

            # 7e. Device selection
            wifi24_page.safe_execute(
                "WiFi 2.4GHz Device Selection",
                webui_fn=lambda: wifi24_page.select_first_device_and_apply()
            )
        else:
            logger.error("Skipping WiFi 2.4GHz configuration due to navigation failure.")
            report.skipped("WiFi 2.4GHz Configuration", "Navigation to details page failed")

        # Stability step
        try:
            wifi_page.navigate()
        except Exception as e:
            logger.warning(f"Stability navigation to WiFi page failed: {e}")
        time.sleep(5)

        # ============================================================
        # STEP 8: WIFI 5GHz DETAILS PHASE
        # ============================================================
        if wifi5_page.navigate():
            def fallback_ssid_5(dm):
                res = dm.set_vap_ssid("vap5g0priv", "amine_prpl_5ghz")
                if res:
                    driver.get(f"{new_url}/#wifi/")
                    time.sleep(5)
                    wifi5_page.navigate()
                return res

            def fallback_pwd_5(dm):
                res = dm.set_vap_password("vap5g0priv", "amine123")
                if res:
                    driver.get(f"{new_url}/#wifi/")
                    time.sleep(5)
                    wifi5_page.navigate()
                return res

            def fallback_sec_5(dm):
                res = dm.set_vap_security_mode("vap5g0priv", "WPA3-Personal")
                if res:
                    driver.get(f"{new_url}/#wifi/")
                    time.sleep(5)
                    wifi5_page.navigate()
                return res

            # 8a. SSID
            wifi5_page.safe_execute(
                "WiFi 5GHz SSID",
                webui_fn=lambda: wifi5_page.set_ssid_and_save("amine_prpl_5ghz"),
                dm_fn=fallback_ssid_5
            )

            # 8b. Password
            wifi5_page.safe_execute(
                "WiFi 5GHz Password",
                webui_fn=lambda: wifi5_page.set_password_and_save("amine123"),
                dm_fn=fallback_pwd_5
            )

            # 8c. WPA3 Security
            wifi5_page.safe_execute(
                "WiFi 5GHz WPA3",
                webui_fn=lambda: wifi5_page.select_security_wpa3(),
                dm_fn=fallback_sec_5
            )

            # 8d. MAC Filtering
            wifi5_page.safe_execute(
                "WiFi 5GHz MAC Filter",
                webui_fn=lambda: wifi5_page.toggle_radio_and_apply(locator=wifi5_page.MAC_FILTER_ALLOW_RADIO) and \
                                 wifi5_page.toggle_radio_and_apply(locator=wifi5_page.MAC_FILTER_DISABLE_RADIO)
            )

            # 8e. Device selection
            wifi5_page.safe_execute(
                "WiFi 5GHz Device Selection",
                webui_fn=lambda: wifi5_page.select_first_device_and_apply()
            )
        else:
            logger.error("Skipping WiFi 5GHz configuration due to navigation failure.")
            report.skipped("WiFi 5GHz Configuration", "Navigation to details page failed")

        # Stability step
        try:
            wifi_page.navigate(base_url=new_url)
        except Exception as e:
            logger.warning(f"Stability navigation to WiFi page (new IP) failed: {e}")
        time.sleep(5)

        # ============================================================
        # STEP 9: WIFI 6GHz DETAILS PHASE
        # ============================================================
        # wifi6_page = Wifi6Page(driver) # Already instantiated at the beginning
        if wifi6_page.navigate():
            def fallback_ssid_6(dm):
                res = dm.set_vap_ssid("vap6g0priv", "amine_prpl_6ghz")
                if res:
                    driver.get(f"{new_url}/#wifi/")
                    time.sleep(5)
                    wifi6_page.navigate()
                return res

            def fallback_pwd_6(dm):
                res = dm.set_vap_password("vap6g0priv", "amine123")
                if res:
                    driver.get(f"{new_url}/#wifi/")
                    time.sleep(5)
                    wifi6_page.navigate()
                return res

            def fallback_sec_6(dm):
                res = dm.set_vap_security_mode("vap6g0priv", "WPA3-Personal")
                if res:
                    driver.get(f"{new_url}/#wifi/")
                    time.sleep(5)
                    wifi6_page.navigate()
                return res

            # 9a. SSID
            wifi6_page.safe_execute(
                "WiFi 6GHz SSID",
                webui_fn=lambda: wifi6_page.set_ssid_and_save("amine_prpl_6ghz"),
                dm_fn=fallback_ssid_6
            )

            # 9b. Password
            wifi6_page.safe_execute(
                "WiFi 6GHz Password",
                webui_fn=lambda: wifi6_page.set_password_and_save("amine123"),
                dm_fn=fallback_pwd_6
            )

            # 9c. WPA3 Security
            wifi6_page.safe_execute(
                "WiFi 6GHz WPA3",
                webui_fn=lambda: wifi6_page.select_security_wpa3(),
                dm_fn=fallback_sec_6
            )

            # 9d. MAC Filtering
            wifi6_page.safe_execute(
                "WiFi 6GHz MAC Filter",
                webui_fn=lambda: wifi6_page.toggle_radio_and_apply(locator=wifi6_page.MAC_FILTER_ALLOW_RADIO) and \
                                 wifi6_page.toggle_radio_and_apply(locator=wifi6_page.MAC_FILTER_DISABLE_RADIO)
            )

            # 9e. Device selection
            wifi6_page.safe_execute(
                "WiFi 6GHz Device Selection",
                webui_fn=lambda: wifi6_page.select_first_device_and_apply()
            )
        else:
            logger.error("Skipping WiFi 6GHz configuration due to navigation failure.")
            report.skipped("WiFi 6GHz Configuration", "Navigation to details page failed")

        # Final stability step
        try:
            wifi_page.navigate()
        except Exception as e:
            logger.warning(f"Final stability navigation to WiFi page failed: {e}")
        time.sleep(5)

        # 10. RADIO 2.4GHz CONFIGURATION
        radio24_page.safe_execute(
            "Radio 2.4GHz Channel 11",
            webui_fn=lambda: (radio24_page.navigate(), radio24_page.select_channel_11())[1]
        )

        # 11. RADIO 5GHz CONFIGURATION
        radio5_page.safe_execute(
            "Radio 5GHz Channel 36",
            webui_fn=lambda: (radio5_page.navigate(), radio5_page.select_channel_36())[1]
        )

        # 12. RADIO 6GHz CONFIGURATION
        radio6_page.safe_execute(
            "Radio 6GHz Channel 37",
            webui_fn=lambda: (radio6_page.navigate(), radio6_page.select_channel_37())[1]
        )

        # 13. DYNDNS CONFIGURATION
        dyndns_page.safe_execute(
            "DynDNS Configuration",
            webui_fn=lambda: (dyndns_page.navigate(), dyndns_page.add_dyndns_client("sah.longmusic.com", "mjd.anas@gmail.com", "sahtelnet"))[1]
        )

        # 14. NTP TIMEZONE CONFIGURATION
        ntp_page.safe_execute(
            "NTP Timezone UTC-4",
            webui_fn=lambda: (ntp_page.navigate(), ntp_page.select_timezone_utc_minus4())[1]
        )

        # 15. FIREWALL CONFIGURATION
        firewall_page.safe_execute(
            "Firewall Custom Mode",
            webui_fn=lambda: (firewall_page.navigate(), firewall_page.select_custom_mode())[1]
        )

        # 16. WIFI GUEST CONFIGURATION
        wifi_guest_page.safe_execute(
            "WiFi Guest SSID",
            webui_fn=lambda: (wifi_guest_page.navigate(), wifi_guest_page.configure_guest("prpl_guest"))[1]
        )

        # 17. ADMIN PASSWORD CONFIGURATION
        users_page.safe_execute(
            "Admin Password Update",
            webui_fn=lambda: (users_page.navigate(), users_page.update_admin_password("SoftAtHome"))[1],
            dm_fn=lambda dm: dm.set_admin_password("SoftAtHome")
        )

        logger.info("\n" + "=" * 60)
        logger.info("All automation steps completed successfully!")
        logger.info("=" * 60)
        
        # Print final report
        report.print_report()
        
    except Exception as e:
        logger.error(f"Automation failed during execution: {e}")
        if driver:
            try:
                driver.save_screenshot("screenshots/main_error.png")
                logger.info("Error screenshot saved to screenshots/main_error.png")
            except:
                pass
        raise
        
    finally:
        if driver:
            logger.info("Closing browser...")
            driver.quit()
            logger.info("Browser closed.")

if __name__ == "__main__":
    main()
