select c.*, r.asset_to_move, r.from_alt_m, r.to_alt_m, r.action
from {{ ref('stg_conflicts') }} c
left join raw.resolutions r using (conflict_id)
