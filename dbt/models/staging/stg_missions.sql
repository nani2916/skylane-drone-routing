select mission_id, asset_id, role, priority,
       try_cast(aoi as varchar) as aoi,
       try_cast(sensor as varchar) as sensor,
       try_cast(cargo as varchar) as cargo,
       alt, speed, start_s
from raw.missions
