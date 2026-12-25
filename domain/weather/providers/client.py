from typing import Any, Dict, List, Optional

from .base import WeatherBase


class WeatherClient(WeatherBase):
    def get_rest_data(
        self,
        data_id: str,
        location_name: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        return self._get_rest_data(data_id=data_id, location_name=location_name)
