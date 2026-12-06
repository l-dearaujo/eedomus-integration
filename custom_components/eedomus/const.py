"""Constants for the eedomus integration."""

from datetime import timedelta

DOMAIN = "eedomus"
CONF_HOST = "host"
CONF_API_USER = "api_user"
CONF_API_SECRET = "api_secret"
DEFAULT_HOST = "http://192.168.1.69"
SCAN_INTERVAL = timedelta(seconds=30)
