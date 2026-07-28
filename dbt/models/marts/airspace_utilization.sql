-- occupancy heatmap: distinct assets per grid cell + altitude band per time bucket
select
    cast(x_m / 500 as int)                          as grid_x,
    cast(y_m / 500 as int)                          as grid_y,
    cast((alt_m - 20) / 20 as int)                  as alt_band,
    count(distinct asset_id)                        as assets_present,
    count(*)                                        as telemetry_points
from {{ ref('stg_telemetry') }}
group by 1,2,3
order by assets_present desc
