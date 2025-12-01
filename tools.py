"""
ISS Viewing Planner - Tool Definitions
======================================
Three tools for the ReAct agent:
1. get_iss_passes - Fetch upcoming ISS visible passes
2. check_weather - Check weather conditions for viewing
3. send_notification - Send viewing recommendation to user
"""

import requests
from datetime import datetime, timedelta
from dateutil import parser as date_parser
from typing import Optional
import os


# =============================================================================
# Configuration
# =============================================================================

N2YO_API_KEY = os.getenv("N2YO_API_KEY", "YOUR_API_KEY_HERE")
ISS_NORAD_ID = 25544  # International Space Station

# API Endpoints
GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
N2YO_VISUAL_PASSES_URL = "https://api.n2yo.com/rest/v1/satellite/visualpasses"
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

# Fallback coordinates for common cities (in case geocoding fails)
COMMON_CITIES = {
    "london": {"latitude": 51.5074, "longitude": -0.1278, "name": "London, England, UK", "timezone": "Europe/London"},
    "new york": {"latitude": 40.7128, "longitude": -74.0060, "name": "New York, NY, USA", "timezone": "America/New_York"},
    "los angeles": {"latitude": 34.0522, "longitude": -118.2437, "name": "Los Angeles, CA, USA", "timezone": "America/Los_Angeles"},
    "san francisco": {"latitude": 37.7749, "longitude": -122.4194, "name": "San Francisco, CA, USA", "timezone": "America/Los_Angeles"},
    "chicago": {"latitude": 41.8781, "longitude": -87.6298, "name": "Chicago, IL, USA", "timezone": "America/Chicago"},
    "boston": {"latitude": 42.3601, "longitude": -71.0589, "name": "Boston, MA, USA", "timezone": "America/New_York"},
    "seattle": {"latitude": 47.6062, "longitude": -122.3321, "name": "Seattle, WA, USA", "timezone": "America/Los_Angeles"},
    "tokyo": {"latitude": 35.6762, "longitude": 139.6503, "name": "Tokyo, Japan", "timezone": "Asia/Tokyo"},
    "paris": {"latitude": 48.8566, "longitude": 2.3522, "name": "Paris, France", "timezone": "Europe/Paris"},
    "sydney": {"latitude": -33.8688, "longitude": 151.2093, "name": "Sydney, Australia", "timezone": "Australia/Sydney"},
    "mumbai": {"latitude": 19.0760, "longitude": 72.8777, "name": "Mumbai, India", "timezone": "Asia/Kolkata"},
    "berlin": {"latitude": 52.5200, "longitude": 13.4050, "name": "Berlin, Germany", "timezone": "Europe/Berlin"},
    "toronto": {"latitude": 43.6532, "longitude": -79.3832, "name": "Toronto, Canada", "timezone": "America/Toronto"},
    "dubai": {"latitude": 25.2048, "longitude": 55.2708, "name": "Dubai, UAE", "timezone": "Asia/Dubai"},
}


# =============================================================================
# Helper Functions
# =============================================================================

def geocode_location(location: str) -> dict:
    """
    Convert a location string to coordinates.
    
    Args:
        location: City name (e.g., "Boston, MA") or coordinates ("42.36,-71.06")
    
    Returns:
        dict with latitude, longitude, and location name
    """
    # Check if already coordinates (must have exactly 2 numeric parts)
    if "," in location:
        parts = location.replace(" ", "").split(",")
        if len(parts) == 2:
            try:
                lat, lng = float(parts[0]), float(parts[1])
                if -90 <= lat <= 90 and -180 <= lng <= 180:
                    return {
                        "latitude": lat,
                        "longitude": lng,
                        "name": f"Coordinates ({lat:.2f}, {lng:.2f})",
                        "timezone": "UTC"
                    }
            except ValueError:
                pass  # Not valid coordinates, try geocoding
    
    # Check fallback cities first (faster and more reliable)
    location_lower = location.lower().strip()
    for city_key, city_data in COMMON_CITIES.items():
        if city_key in location_lower or location_lower.startswith(city_key):
            return city_data.copy()
    
    # Clean up the location string - just use first part if it's "City, Country"
    search_term = location.split(",")[0].strip() if "," in location else location
    
    # Use Open-Meteo Geocoding API
    try:
        response = requests.get(
            GEOCODING_URL,
            params={"name": search_term, "count": 1, "language": "en", "format": "json"},
            timeout=10
        )
        response.raise_for_status()
        data = response.json()
        
        if "results" not in data or len(data["results"]) == 0:
            # Check fallbacks again before giving up
            for city_key, city_data in COMMON_CITIES.items():
                if city_key in search_term.lower():
                    return city_data.copy()
            return {"error": f"Location '{location}' not found. Try a major city like 'London', 'New York', or 'Tokyo'."}
        
        result = data["results"][0]
        
        # Build nice location name
        name_parts = [result['name']]
        if result.get('admin1'):
            name_parts.append(result['admin1'])
        if result.get('country'):
            name_parts.append(result['country'])
            
        return {
            "latitude": result["latitude"],
            "longitude": result["longitude"],
            "name": ", ".join(name_parts),
            "timezone": result.get("timezone", "UTC"),
            "elevation": result.get("elevation", 0)
        }
    
    except requests.exceptions.RequestException as e:
        # If API fails, try fallback cities
        for city_key, city_data in COMMON_CITIES.items():
            if city_key in location_lower:
                return city_data.copy()
        return {"error": f"Geocoding failed: {str(e)}. Try 'London', 'New York', or 'Tokyo'."}


def format_timestamp(unix_ts: int, timezone: str = "UTC") -> str:
    """Convert Unix timestamp to human-readable format."""
    dt = datetime.utcfromtimestamp(unix_ts)
    return dt.strftime("%A, %B %d at %I:%M %p UTC")


def compass_direction(degrees: float) -> str:
    """Convert degrees to compass direction."""
    directions = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
                  "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
    idx = round(degrees / 22.5) % 16
    return directions[idx]


def elevation_quality(elevation: float) -> str:
    """Rate pass quality based on max elevation."""
    if elevation >= 60:
        return "Excellent (high overhead)"
    elif elevation >= 40:
        return "Good"
    elif elevation >= 20:
        return "Fair"
    else:
        return "Low (near horizon)"


# =============================================================================
# Tool 1: Get ISS Passes
# =============================================================================

def get_iss_passes(location: str, days: int = 7) -> str:
    """
    Get upcoming visible ISS passes for a location.
    
    Args:
        location: City name (e.g., "Boston, MA") or coordinates
        days: Number of days to look ahead (max 10)
    
    Returns:
        Formatted string with pass information
    """
    # Geocode the location
    geo = geocode_location(location)
    if "error" in geo:
        return geo["error"]
    
    lat = geo["latitude"]
    lng = geo["longitude"]
    location_name = geo["name"]
    
    # Check if API key is configured
    if N2YO_API_KEY == "YOUR_API_KEY_HERE":
        return (
            f"⚠️ N2YO API key not configured. To get ISS pass predictions:\n"
            f"1. Register at https://www.n2yo.com/login/register/\n"
            f"2. Get your free API key from your profile\n"
            f"3. Set the N2YO_API_KEY environment variable\n\n"
            f"Location resolved: {location_name} ({lat:.4f}, {lng:.4f})"
        )
    
    # Query N2YO API for visual passes
    try:
        url = f"{N2YO_VISUAL_PASSES_URL}/{ISS_NORAD_ID}/{lat}/{lng}/0/{min(days, 10)}/120"
        response = requests.get(
            url,
            params={"apiKey": N2YO_API_KEY},
            timeout=15
        )
        response.raise_for_status()
        data = response.json()
        
        # Check for API errors
        if "error" in data:
            return f"N2YO API error: {data['error']}"
        
        # Extract passes
        passes = data.get("passes", [])
        if not passes:
            return (
                f"No visible ISS passes found for {location_name} in the next {days} days.\n"
                f"This can happen when:\n"
                f"- The ISS orbit doesn't pass over this location during dark hours\n"
                f"- Weather predictions show poor visibility\n\n"
                f"Try extending the search to 10 days or check a nearby major city."
            )
        
        # Format output
        output_lines = [
            f"🛸 Found {len(passes)} visible ISS passes for {location_name}:\n"
        ]
        
        for i, p in enumerate(passes, 1):
            start_time = format_timestamp(p["startUTC"])
            duration = p["duration"]
            max_el = p["maxEl"]
            start_az = compass_direction(p["startAz"])
            end_az = compass_direction(p["endAz"])
            
            # Magnitude (brightness) if available
            mag = p.get("mag", "N/A")
            mag_str = f"Magnitude {mag}" if mag != "N/A" else ""
            
            output_lines.append(
                f"Pass {i}: {start_time}\n"
                f"  • Duration: {duration} seconds ({duration // 60} min {duration % 60} sec)\n"
                f"  • Max elevation: {max_el}° - {elevation_quality(max_el)}\n"
                f"  • Direction: Appears {start_az} → Disappears {end_az}\n"
                f"  {mag_str}\n"
            )
        
        output_lines.append(
            f"\n💡 Tip: Higher elevation = easier to spot. "
            f"40°+ passes are recommended for beginners."
        )
        
        return "\n".join(output_lines)
    
    except requests.exceptions.RequestException as e:
        return f"Error fetching ISS passes: {str(e)}"


# =============================================================================
# Tool 2: Check Weather
# =============================================================================

def check_weather(location: str, datetime_str: str) -> str:
    """
    Check weather conditions for ISS viewing at a specific time.
    
    Args:
        location: City name or coordinates
        datetime_str: Date/time to check (e.g., "Tuesday 9pm", "2024-11-12 21:00")
    
    Returns:
        Formatted weather conditions and viewing quality assessment
    """
    # Geocode location
    geo = geocode_location(location)
    if "error" in geo:
        return geo["error"]
    
    lat = geo["latitude"]
    lng = geo["longitude"]
    location_name = geo["name"]
    
    # Parse the datetime
    try:
        # Handle relative dates like "Tuesday 9pm"
        target_dt = date_parser.parse(datetime_str, fuzzy=True)
        
        # If the date is in the past, assume next week
        now = datetime.now()
        if target_dt < now:
            target_dt += timedelta(days=7)
        
    except (ValueError, TypeError) as e:
        return f"Could not parse datetime '{datetime_str}'. Try formats like 'Tuesday 9pm' or '2024-11-12 21:00'"
    
    # Calculate forecast days needed
    days_ahead = (target_dt.date() - now.date()).days + 1
    if days_ahead > 16:
        return f"Cannot check weather for {target_dt.strftime('%B %d')} - forecast only available up to 16 days ahead."
    
    # Query Open-Meteo API
    try:
        response = requests.get(
            OPEN_METEO_URL,
            params={
                "latitude": lat,
                "longitude": lng,
                "hourly": "cloud_cover,visibility,precipitation_probability,weather_code",
                "forecast_days": max(days_ahead, 1),
                "timezone": "auto"
            },
            timeout=10
        )
        response.raise_for_status()
        data = response.json()
        
        # Find the closest hour to target time
        hourly = data.get("hourly", {})
        times = hourly.get("time", [])
        cloud_cover = hourly.get("cloud_cover", [])
        visibility = hourly.get("visibility", [])
        precip_prob = hourly.get("precipitation_probability", [])
        weather_codes = hourly.get("weather_code", [])
        
        if not times:
            return "No weather data available for this location."
        
        # Find closest hour
        target_hour = target_dt.strftime("%Y-%m-%dT%H:00")
        closest_idx = None
        
        for i, t in enumerate(times):
            if t >= target_hour:
                closest_idx = i
                break
        
        if closest_idx is None:
            closest_idx = len(times) - 1
        
        # Extract weather at target time
        clouds = cloud_cover[closest_idx] if closest_idx < len(cloud_cover) else None
        vis = visibility[closest_idx] if closest_idx < len(visibility) else None
        precip = precip_prob[closest_idx] if closest_idx < len(precip_prob) else None
        wx_code = weather_codes[closest_idx] if closest_idx < len(weather_codes) else None
        
        # Assess viewing quality
        viewing_score = 100
        issues = []
        
        if clouds is not None:
            if clouds >= 80:
                viewing_score -= 50
                issues.append(f"Heavy cloud cover ({clouds}%)")
            elif clouds >= 50:
                viewing_score -= 30
                issues.append(f"Moderate cloud cover ({clouds}%)")
            elif clouds >= 25:
                viewing_score -= 10
                issues.append(f"Some clouds ({clouds}%)")
        
        if precip is not None and precip >= 30:
            viewing_score -= 30
            issues.append(f"Precipitation likely ({precip}%)")
        
        if vis is not None and vis < 10000:  # Less than 10km
            viewing_score -= 20
            issues.append(f"Reduced visibility ({vis/1000:.1f} km)")
        
        # Determine overall rating
        if viewing_score >= 80:
            rating = "EXCELLENT ✨"
            recommendation = "Great conditions for ISS viewing!"
        elif viewing_score >= 60:
            rating = "GOOD 👍"
            recommendation = "Favorable conditions, ISS should be visible."
        elif viewing_score >= 40:
            rating = "FAIR ⚠️"
            recommendation = "Viewing possible but conditions are not ideal."
        else:
            rating = "POOR ❌"
            recommendation = "NOT RECOMMENDED - poor viewing conditions expected."
        
        # Format output
        output = [
            f"🌤️ Weather for {location_name}",
            f"📅 {target_dt.strftime('%A, %B %d at %I:%M %p')}\n",
            f"☁️ Cloud cover: {clouds}%" if clouds is not None else "",
            f"🌧️ Precipitation chance: {precip}%" if precip is not None else "",
            f"👁️ Visibility: {vis/1000:.1f} km" if vis is not None else "",
            f"\n📊 Viewing Quality: {rating}",
            f"   Score: {viewing_score}/100",
        ]
        
        if issues:
            output.append(f"   Issues: {', '.join(issues)}")
        
        output.append(f"\n💡 {recommendation}")
        
        return "\n".join(line for line in output if line)
    
    except requests.exceptions.RequestException as e:
        return f"Error fetching weather: {str(e)}"


# =============================================================================
# Tool 3: Send Notification
# =============================================================================

def send_notification(message: str) -> str:
    """
    Send a notification to the user with ISS viewing recommendation.
    
    For MVP, this displays the notification in the console/UI.
    Future: Can integrate email, SMS, or push notifications.
    
    Args:
        message: The notification message to send
    
    Returns:
        Confirmation that notification was sent
    """
    # Format the notification
    formatted = f"""
{'='*60}
🚀 ISS VIEWING NOTIFICATION
{'='*60}

{message}

{'='*60}
Sent at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
{'='*60}
"""
    
    # For MVP, just print it (Streamlit will capture this)
    print(formatted)
    
    # In production, you could add:
    # - Email via SMTP or SendGrid
    # - SMS via Twilio
    # - Push notification via Firebase
    # - Calendar invite generation
    
    return f"✅ Notification sent successfully! The user will see your recommendation."


# =============================================================================
# Test Functions (run directly to test tools)
# =============================================================================

if __name__ == "__main__":
    print("Testing ISS Viewing Planner Tools\n")
    
    # Test geocoding
    print("1. Testing Geocoding...")
    result = geocode_location("Boston, MA")
    print(f"   Boston: {result}\n")
    
    # Test ISS passes (will show API key message if not configured)
    print("2. Testing ISS Passes...")
    result = get_iss_passes("New York City")
    print(f"   {result[:500]}...\n")
    
    # Test weather
    print("3. Testing Weather...")
    result = check_weather("Seattle", "Saturday 8pm")
    print(f"   {result}\n")
    
    # Test notification
    print("4. Testing Notification...")
    result = send_notification("Best viewing: Saturday 8:30 PM, clear skies!")
    print(f"   {result}")