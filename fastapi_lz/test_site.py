import unittest
import os
from selenium import webdriver
from selenium.webdriver.chromium import options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


class Test(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        if os.path.exists("users.csv"):
            os.remove("users.csv")

        options = webdriver.ChromeOptions()
        options.add_argument("--ignore-certificate-errors")
        options.add_argument("--allow-insecure-localhost")
        options.add_argument("--ignore-ssl-errors=yes")
        options.add_argument("--test-type")
        options.add_experimental_option("excludeSwitches", ["enable-logging"])

        cls.driver = webdriver.Chrome(options=options)
        cls.driver.set_page_load_timeout(10)
        cls.wait = WebDriverWait(cls.driver, 5)

        cls.base_url = "https://127.0.0.1"

    def ignore_casp():
        ignore_link = webdriver.Chrome(options=options).find_element(By.CLASS_NAME, value="ignorelink")
        ignore_link.click()
    @classmethod
    def tearDownClass(cls):
        cls.driver.quit()

    def test_01_open_login_page(self):
        self.driver.get(f"{self.base_url}/login")
        self.assertIn("login", self.driver.page_source.lower())

    def test_02_register_user(self):
        self.driver.get(f"{self.base_url}/register")
        self.driver.find_element(By.NAME, "username").send_keys("testuser")
        self.driver.find_element(By.NAME, "password").send_keys("testpass")
        self.driver.find_element(By.NAME, "admin_login").send_keys("admin")
        self.driver.find_element(By.NAME, "admin_password").send_keys("12345")
        self.driver.find_element(By.NAME, "password").send_keys(Keys.RETURN)

        self.wait.until(EC.url_contains("/welcome"))
        self.assertIn("welcome", self.driver.current_url)

    def test_03_login_user(self):
        self.driver.get(f"{self.base_url}/login")
        self.driver.find_element(By.NAME, "username").send_keys("testuser")
        self.driver.find_element(By.NAME, "password").send_keys("testpass")
        self.driver.find_element(By.NAME, "password").send_keys(Keys.RETURN)

        self.wait.until(EC.url_contains("/welcome"))
        self.assertIn("welcome", self.driver.current_url)

    def test_04_login_wrong_password(self):
        self.driver.get(f"{self.base_url}/login")
        self.driver.find_element(By.NAME, "username").send_keys("testuser")
        self.driver.find_element(By.NAME, "password").send_keys("wrongpass")
        self.driver.find_element(By.NAME, "password").send_keys(Keys.RETURN)

        self.wait.until(EC.text_to_be_present_in_element((By.TAG_NAME, "body"), "Неверный пароль"))
        self.assertIn("Неверный пароль", self.driver.page_source)

    def test_05_login_wrong_username(self):
        self.driver.get(f"{self.base_url}/login")
        self.driver.find_element(By.NAME, "username").send_keys("nouser")
        self.driver.find_element(By.NAME, "password").send_keys("testpass")
        self.driver.find_element(By.NAME, "password").send_keys(Keys.RETURN)

        self.wait.until(EC.text_to_be_present_in_element((By.TAG_NAME, "body"), "Неверный логин"))
        self.assertIn("Неверный логин", self.driver.page_source)

    def test_06_admin_page_access_denied(self):
        self.driver.get(f"{self.base_url}/main/testuser")
        self.wait.until(EC.text_to_be_present_in_element((By.TAG_NAME, "body"), "нет доступа"))
        self.assertIn("нет доступа", self.driver.page_source.lower())

    def test_07_login_admin_and_access_main(self):
        self.driver.get(f"{self.base_url}/login")
        self.driver.find_element(By.NAME, "username").send_keys("admin")
        self.driver.find_element(By.NAME, "password").send_keys("12345")
        self.driver.find_element(By.NAME, "password").send_keys(Keys.RETURN)

        self.wait.until(EC.url_contains("/welcome"))
        self.assertIn("welcome", self.driver.current_url)

        self.driver.get(f"{self.base_url}/main/admin")
        self.wait.until(EC.text_to_be_present_in_element((By.TAG_NAME, "body"), "главная страница"))
        self.assertIn("главная страница", self.driver.page_source.lower())

    def test_08_logout(self):
        self.driver.get(f"{self.base_url}/logout")
        self.wait.until(EC.text_to_be_present_in_element((By.TAG_NAME, "body"), "сессия завершена"))
        self.assertIn("сессия завершена", self.driver.page_source.lower())


if __name__ == "__main__":
    unittest.main()
    
