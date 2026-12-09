"""页面对象基类：封装显式等待、输入、点击、文本读取。"""
from __future__ import annotations

from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


class BasePage:
    def __init__(self, driver, base_url: str, timeout: int = 15):
        self.driver = driver
        self.base_url = base_url.rstrip("/")
        self.wait = WebDriverWait(driver, timeout)

    def open(self, path: str = "/") -> None:
        self.driver.get(f"{self.base_url}{path}")

    def find(self, locator):
        return self.wait.until(EC.presence_of_element_located(locator))

    def visible(self, locator):
        return self.wait.until(EC.visibility_of_element_located(locator))

    def click(self, locator):
        element = self.wait.until(EC.element_to_be_clickable(locator))
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", element)
        element.click()
        return element

    def click_element(self, element):
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", element)
        element.click()
        return element

    def type(self, locator, text: str, clear: bool = True):
        element = self.visible(locator)
        if clear:
            element.clear()
        element.send_keys(text)
        return element

    def clear(self, locator):
        """用键盘清空，确保 Vue 的 v-model 同步更新（clear() 有时不触发 input 事件）。"""
        element = self.visible(locator)
        element.send_keys(Keys.CONTROL, "a")
        element.send_keys(Keys.DELETE)
        return element

    def value_of(self, locator) -> str:
        return self.visible(locator).get_attribute("value") or ""

    def feedback(self, timeout: int = 5) -> str:
        """读取表单校验错误或全局消息，返回第一个非空文本。"""
        import time

        end = time.time() + timeout
        while time.time() < end:
            for selector in (".el-form-item__error", ".el-message__content"):
                elements = [e for e in self.driver.find_elements("css selector", selector) if e.text.strip()]
                if elements:
                    return elements[0].text.strip()
            time.sleep(0.2)
        return ""

    def text_of(self, locator) -> str:
        return self.visible(locator).text.strip()

    def texts(self, locator) -> list[str]:
        from selenium.common.exceptions import StaleElementReferenceException

        result: list[str] = []
        for el in self.driver.find_elements(*locator):
            try:
                text = el.text.strip()
            except StaleElementReferenceException:
                continue
            if text:
                result.append(text)
        return result

    def exists(self, locator, timeout: int = 3) -> bool:
        try:
            WebDriverWait(self.driver, timeout).until(EC.presence_of_element_located(locator))
            return True
        except Exception:  # noqa: BLE001
            return False

    def wait_url_contains(self, fragment: str, timeout: int = 15) -> None:
        WebDriverWait(self.driver, timeout).until(EC.url_contains(fragment))

    def wait_text(self, locator, expected: str, timeout: int = 15) -> None:
        WebDriverWait(self.driver, timeout).until(EC.text_to_be_present_in_element(locator, expected))

    def invisible(self, locator, timeout: int = 10) -> bool:
        try:
            WebDriverWait(self.driver, timeout).until(EC.invisibility_of_element_located(locator))
            return True
        except Exception:  # noqa: BLE001
            return False
