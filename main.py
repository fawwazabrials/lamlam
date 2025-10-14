import os
import re
import csv
from typing import Literal
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from simpleeval import simple_eval
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

driver = uc.Chrome(
    use_subprocess=False,
)
wait = WebDriverWait(driver, 10)
all_rows = []

FIELD_NAMES = [
    "link",
    "main_title",
    "price",
    "seller",
    "latitude",
    "longitude",
    "province",
    "locality",
    "district",
    "address",
    "postcode",
    "bedroom_count",
    "bathroom_count",
    "property_area",
    "property_type",
    "operation_type",
    "parking_spaces",
    "plot_area",
    "listing_date",
    "description",
    "facilities",
    "karakteristik",
]


def clean_longitude(long: str):
    return long.removesuffix('"')


def clean_address(addr: str):
    return addr.removeprefix("address: `").removesuffix("`,")


def parse_map_script(script_content: str):
    mapdata = {
        "latitude": "",
        "longitude": "",
        "province": "",
        "locality": "",
        "district": "",
        "address": "",
        "postcode": "",
    }
    for line in script_content.splitlines():
        if "latitude" in line:
            latitude = line.strip().removeprefix('latitude: "').removesuffix('",')
            mapdata["latitude"] = latitude
        if "longitude" in line:
            longitude = line.strip().removeprefix('longitude: "').removesuffix('",')
            mapdata["longitude"] = longitude
        if "locality" in line:
            locality = line.strip().removeprefix('locality: "').removesuffix('",')
            mapdata["locality"] = locality
        if "province" in line:
            province = line.strip().removeprefix('province: "').removesuffix('",')
            mapdata["province"] = province
        if "district" in line:
            district = line.strip().removeprefix('district: "').removesuffix('",')
            mapdata["district"] = district
        if "address" in line:
            address = line.strip().removeprefix('address: "').removesuffix('",')
            mapdata["address"] = address
        if "postcode" in line:
            postcode = line.strip().removeprefix('postcode: "').removesuffix('",')
            mapdata["postcode"] = postcode
    return mapdata


def parse_rupiah(s: str) -> int:
    s = s.strip().replace("Rp", "").replace(" ", "").replace(".", "")
    s = s.replace(",", ".")  # handle comma as decimal separator

    match = re.match(r"([\d.]+)([A-Za-z]*)", s)
    if not match:
        raise ValueError(f"Invalid format: {s}")

    number_str, unit = match.groups()
    number = float(number_str)

    multipliers = {
        "": 1,
        "Rb": 1_000,  # Ribu
        "K": 1_000,  # sometimes people use K
        "Jt": 1_000_000,  # Juta
        "M": 1_000_000,  # alternative for juta
        "Miliar": 1_000_000_000,
        "T": 1_000_000_000_000,  # Triliun
    }

    multiplier = multipliers.get(unit, 1)
    return int(number * multiplier)


def crack_captcha(
    driver: uc.Chrome,
    target: tuple[Literal["xpath"] | Literal["id"] | Literal["class name"], str],
):
    for _ in range(5):
        try:
            wait.until(
                EC.visibility_of_element_located((By.CLASS_NAME, "captcha-section"))
            )

            captcha = driver.find_element(By.CLASS_NAME, "captcha-section")
            question = captcha.find_element(By.ID, "math-question").text
            ans = int(simple_eval(question.strip().replace("×", "*")))
            captcha.find_element(By.ID, "math-answer").send_keys(str(ans))
            captcha.find_element(By.ID, "verify-btn").click()

            wait.until(EC.visibility_of_element_located(target))
            return True
        except Exception:
            continue
    return False


def read_existing_file(filepath: str):
    local_all_rows = []
    with open(filepath, mode="r", newline="") as file:
        csv_reader = csv.reader(file)
        for idx, row in enumerate(csv_reader):
            if idx == 0:
                continue
            local_all_rows.append(
                {
                    "link": row[0],
                    "main_title": row[1],
                    "price": row[2],
                    "seller": row[3],
                    "latitude": row[4],
                    "longitude": clean_longitude(row[5]),
                    "province": row[6],
                    "locality": row[7],
                    "district": row[8],
                    "address": clean_address(row[9]),
                    "postcode": row[10],
                    "bedroom_count": row[11],
                    "bathroom_count": row[12],
                    "property_area": row[13],
                    "property_type": row[14],
                    "operation_type": row[15],
                    "parking_spaces": row[16],
                    "plot_area": row[17],
                    "listing_date": row[18],
                    "description": row[19],
                    "facilities": row[20],
                    "karakteristik": row[21],
                }
            )
    return local_all_rows


lower_bound_price = 50_000_000
upper_bound_price = 100_000_000
while True:
    for i in range(1, 51):
        filename = (
            f"results/lamudi_data_{lower_bound_price}_{upper_bound_price}_{i}.csv"
        )
        if os.path.exists(filename):
            local_rows = read_existing_file(filename)
            all_rows += local_rows
            print("Skip because file exists")
            continue

        rows = []
        if i == 1:
            url = f"https://www.lamudi.co.id/jual/?min-price={lower_bound_price}&max-price={upper_bound_price}&priceCurrency=IDR&sorting=price-low&propertyTypes=townhouse%2Crumah-kavling%2Cvila"
        else:
            url = f"https://www.lamudi.co.id/jual/?min-price={lower_bound_price}&max-price={upper_bound_price}&priceCurrency=IDR&sorting=price-low&propertyTypes=townhouse%2Crumah-kavling%2Cvila&page={i}"

        print(f"[PAGE] {url}")
        driver.get(url)
        if driver.current_url != url:  # udah abis pagination
            print("masuk jir")
            break

        try:
            wait.until(
                EC.visibility_of_element_located(
                    (By.XPATH, ".//section[@class='listings']")
                )
            )
        except Exception:
            success = crack_captcha(driver, (By.XPATH, ".//section[@class='listings']"))
            if not success:
                continue

        listings = driver.find_element(By.XPATH, ".//section[@class='listings']")
        links = list(
            set(
                [
                    link.get_attribute("href")
                    for link in listings.find_elements(By.XPATH, ".//a")
                ]
            )
        )

        for link in links:
            if isinstance(link, str) and "/proyek/" in link:
                continue

            print(f"[DETAIL] {link}")
            driver.get(str(link))

            try:
                wait.until(
                    EC.visibility_of_element_located((By.CLASS_NAME, "row-details"))
                )
            except Exception:
                success = crack_captcha(driver, (By.CLASS_NAME, "row-details"))
                if not success:
                    continue
            header_detail = driver.find_element(By.CLASS_NAME, "row-details")

            try:
                main_title = header_detail.find_element(
                    By.CLASS_NAME, "main-title"
                ).text
            except Exception:
                main_title = ""

            try:
                price = header_detail.find_element(
                    By.CSS_SELECTOR, "[data-test='listing-price']"
                ).text
                price = parse_rupiah(price.strip())
            except Exception:
                price = 0

            try:
                location = header_detail.find_element(By.ID, "view-map__text").text
            except Exception:
                location = ""

            try:
                bedroom_count = header_detail.find_element(
                    By.CSS_SELECTOR, "[data-test='bedrooms-value']"
                ).text
                bedroom_count = int(bedroom_count.split(" ")[0])
            except Exception:
                bedroom_count = 0

            try:
                bathroom_count = header_detail.find_element(
                    By.CSS_SELECTOR, "[data-test='full-bathrooms-value']"
                ).text
                bathroom_count = int(bathroom_count.split(" ")[0])
            except Exception:
                bathroom_count = 0

            try:
                property_area = header_detail.find_element(
                    By.CSS_SELECTOR, "[data-test='area-value']"
                ).text
                property_area = int(property_area.split(" ")[0])
            except Exception:
                property_area = 0

            try:
                property_type = header_detail.find_element(
                    By.CSS_SELECTOR, "[data-test='property-type-value']"
                ).text
            except Exception:
                property_type = ""

            try:
                operation_type = header_detail.find_element(
                    By.CSS_SELECTOR, "[data-test='operation-type']"
                ).text
            except Exception:
                operation_type = ""

            try:
                parking_spaces = header_detail.find_element(
                    By.CSS_SELECTOR, "[data-test='parking-spaces']"
                ).text
                parking_spaces = int(parking_spaces.split(" ")[0])
            except Exception:
                parking_spaces = 0

            try:
                plot_area = header_detail.find_element(
                    By.CSS_SELECTOR, "[data-test='plot-area']"
                ).text
                plot_area = int(plot_area.split(" ")[0])
            except Exception:
                plot_area = 0

            try:
                listing_date = header_detail.find_element(By.CLASS_NAME, "date").text
            except Exception:
                listing_date = ""

            try:
                description = driver.find_element(By.ID, "description-text").text
            except Exception:
                description = ""

            try:
                seller = driver.find_element(
                    By.CLASS_NAME, "[data-test='plot-area']"
                ).text
            except Exception:
                seller = ""

            try:
                facilities = driver.find_element(By.ID, "facilities__options")
                try:
                    facilitiy_items = [
                        fac.text
                        for fac in facilities.find_elements(
                            By.CLASS_NAME, "facilities__item"
                        )
                    ]
                except Exception:
                    facilitiy_items = []
            except Exception:
                facilitiy_items = []

            try:
                karakteristik = driver.find_element(
                    By.ID, "facilities__options-building"
                )
                try:
                    karakteristik_items = [
                        fac.text
                        for fac in karakteristik.find_elements(
                            By.CLASS_NAME, "facilities__item"
                        )
                    ]
                except Exception:
                    karakteristik_items = []
            except Exception:
                karakteristik_items = []

            scripts = driver.find_elements(By.XPATH, "//script")
            right_script = ""
            for last_script in scripts:
                content = last_script.get_attribute("innerHTML")
                if isinstance(content, str) and "let pageData" in content:
                    right_script = content
                    break

            map_data = {
                "latitude": "",
                "longitude": "",
                "province": "",
                "locality": "",
                "district": "",
                "address": "",
                "postcode": "",
            }
            if right_script != "":
                map_data = parse_map_script(right_script)
                print(map_data)

            rows.append(
                {
                    "link": link,
                    "main_title": main_title,
                    "price": price,
                    "latitude": map_data["latitude"],
                    "longitude": clean_longitude(map_data["longitude"]),
                    "province": map_data["province"],
                    "locality": map_data["locality"],
                    "district": map_data["district"],
                    "address": clean_address(map_data["address"]),
                    "postcode": map_data["postcode"],
                    "bedroom_count": bedroom_count,
                    "bathroom_count": bathroom_count,
                    "property_area": property_area,
                    "property_type": property_type,
                    "operation_type": operation_type,
                    "parking_spaces": parking_spaces,
                    "plot_area": plot_area,
                    "listing_date": listing_date,
                    "description": description,
                    "facilities": "; ".join(facilitiy_items),
                    "karakteristik": "; ".join(karakteristik_items),
                }
            )

        with open(
            f"results/lamudi_data_{lower_bound_price}_{upper_bound_price}_{i}.csv",
            "w",
            newline="",
            encoding="utf-8",
        ) as f:
            writer = csv.DictWriter(f, fieldnames=FIELD_NAMES)
            writer.writeheader()
            writer.writerows(rows)

        all_rows += rows
        with open(
            "results/lamudi_current_all.csv",
            "w",
            newline="",
            encoding="utf-8",
        ) as f:
            writer = csv.DictWriter(f, fieldnames=FIELD_NAMES)
            writer.writeheader()
            writer.writerows(all_rows)

        print(f"[CURRENT] Total rows: {len(all_rows)}")

    lower_bound_price = upper_bound_price
    upper_bound_price += 50000000
