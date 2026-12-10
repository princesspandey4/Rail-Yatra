from langchain.tools import tool
from railway_api import search_station, search_trains, search_seat_availability

@tool
def station_search(station_name: str):
    """Search for a railway station by name and return its station code and details."""
    return search_station(station_name)


@tool
def train_search(from_code: str, to_code: str, journey_date: str = ""):
    """Find trains between two railway station codes for an optional journey date."""
    return search_trains(from_code, to_code, journey_date or None)


@tool
def seat_availability(
    train_number: str,
    from_code: str,
    to_code: str,
    journey_date: str,
    class_code: str,
    quota_code: str = "GN"
):
    """Check seat availability for a train, route, date, travel class and quota."""
    return search_seat_availability(
        train_number,
        from_code,
        to_code,
        journey_date,
        class_code,
        quota_code
    )
