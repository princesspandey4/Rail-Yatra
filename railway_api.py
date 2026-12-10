
import os
import requests
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from difflib import SequenceMatcher

# Load environment variables
load_dotenv()

API_KEY = os.getenv("RAILRADAR_API_KEY")
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")

BASE_URL = "https://api.railradar.in/v1"


# ---------------- API REQUEST ----------------

def make_api_request(url, params=None):

    if not API_KEY:
        return {
            "success": False,
            "error": "RailRadar API key is missing."
        }

    headers = {
        "Authorization": f"Bearer {API_KEY}"
    }

    try:
        response = requests.get(
            url,
            headers=headers,
            params=params,
            timeout=20
        )

        response.raise_for_status()
        return response.json()

    except requests.exceptions.HTTPError:
        try:
            return response.json()
        except ValueError:
            return {
                "success": False,
                "error": f"HTTP Error: {response.status_code}"
            }

    except requests.exceptions.RequestException as error:
        return {
            "success": False,
            "error": str(error)
        }


# ---------------- 1. STATION SEARCH ----------------

def search_station(station_name):

    url = f"{BASE_URL}/lookup/search/stations"

    params = {
        "q": station_name,
        "limit": 5
    }

    return make_api_request(url, params)


# ---------------- 2. SPELLING CORRECTION ----------------

def correct_station_spelling(station_name):

    if not GOOGLE_API_KEY:
        print("Google API key is missing.")
        return None

    try:
        llm = ChatGoogleGenerativeAI(
            model="gemini-3.5-flash-lite",
            google_api_key=GOOGLE_API_KEY
        )

        prompt = f"""
        Identify the correct Indian railway station name.

        User input: {station_name}

        Rules:
        - Correct spelling mistakes.
        - Return only the station name.
        - Do not explain.
        - If you cannot confidently identify it, return NONE.
        """

        response = llm.invoke(prompt)

        content = response.content

        # Handle Gemini response
        if isinstance(content, str):
            corrected_name = content.strip()

        elif isinstance(content, list):

            text_parts = []

            for item in content:

                if isinstance(item, dict):
                    text_parts.append(item.get("text", ""))

                elif isinstance(item, str):
                    text_parts.append(item)

            corrected_name = "".join(text_parts).strip()

        else:
            corrected_name = str(content).strip()

        corrected_name = corrected_name.strip('"').strip("'").strip()

        if corrected_name.upper() == "NONE" or not corrected_name:
            return None

        print("Gemini suggested:", corrected_name)

        # Verify corrected station using RailRadar
        result = search_station(corrected_name)

        if not result.get("success"):
            print("RailRadar verification failed.")
            return None

        stations = result.get("data", [])

        if not isinstance(stations, list) or not stations:
            print("Station not found in RailRadar.")
            return None

        # Filter unrelated stations
        matching_stations = []

        user_input = station_name.lower().strip()

        for station in stations:

            if not isinstance(station, dict):
                continue

            api_station_name = station.get("name", "").lower().strip()

            similarity = SequenceMatcher(
                None,
                user_input,
                api_station_name
            ).ratio()

            if similarity >= 0.70:
                matching_stations.append(station)

        if matching_stations:
            return matching_stations

        print("No sufficiently similar station found.")
        return None

    except Exception as error:
        print("Spelling correction error:", error)
        return None


# ---------------- 3. TRAIN SEARCH ----------------

def search_trains(from_code, to_code, journey_date=None):

    url = f"{BASE_URL}/trains/between/{from_code}/{to_code}"

    params = {}

    if journey_date:
        params["date"] = journey_date

    return make_api_request(url, params)


# ---------------- 4. SEAT AVAILABILITY ----------------

# Note: RailRadar requires a paid plan for this endpoint.

def search_seat_availability(
    train_number,
    from_code,
    to_code,
    journey_date,
    class_code,
    quota_code="GN"
):

    url = f"{BASE_URL}/trains/{train_number}/seats"

    params = {
        "source": from_code,
        "destination": to_code,
        "journeyDate": journey_date,
        "classCode": class_code,
        "quotaCode": quota_code
    }

    return make_api_request(url, params)


# ---------------- 5. COMPLETE TRAIN ROUTE ----------------

def get_train_route(train_number):

    url = f"{BASE_URL}/trains/{train_number}"

    return make_api_request(url)


# ---------------- TESTING ----------------

if __name__ == "__main__":

    print("\n1. Testing Station Search...")

    result = search_station("Delhi")

    if result.get("success") and result.get("data"):

        for station in result["data"]:
            print(station["name"], "-", station["code"])

    else:
        print("No stations found:", result)


    print("\n2. Prefix Search...")

    prefix_result = search_station("Varan")

    print(prefix_result)


    print("\n3. Spelling Mistake Search...")

    print(search_station("vanarasi"))


    print("\n4. Invalid Station Search...")

    print(search_station("xyzabc"))


    print("\n5. Spelling Correction Test...")

    corrected_result = correct_station_spelling("vanarasi")

    if corrected_result:

        for station in corrected_result:
            print(
                station["name"],
                "-",
                station["code"]
            )

    else:
        print("No verified correction found.")
