from typing import Any, Dict, List, Optional

from .base import AirBase


class AirClient(AirBase):
    def get_air_data(
        self,
        data_id: str,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        return self._get_data(data_id=data_id, limit=limit, offset=offset)
