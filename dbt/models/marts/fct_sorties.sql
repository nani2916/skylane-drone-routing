-- one row per mission/sortie with flight stats derived from telemetry
with t as (
    select mission_id, asset_id, role, priority,
           count(*)                         as telemetry_points,
           min(t_s)                         as start_s,
           max(t_s)                         as end_s,
           round((max(t_s)-min(t_s))/60.0,1) as duration_min,
           round(min(battery_pct),1)        as min_battery_pct,
           sum(case when link <> 'OK' then 1 else 0 end) as link_degraded_pts,
           sum(case when phase='ORBIT' then 1 else 0 end) as orbit_pts,
           sum(case when phase='DELIVER' then 1 else 0 end) as deliver_pts
    from {{ ref('stg_telemetry') }}
    group by 1,2,3,4
)
select t.*,
       m.aoi, m.sensor, m.cargo,
       -- ISR sensor-coverage proxy: orbit minutes on station
       round(t.orbit_pts * {{ var('step_seconds', 5) }} / 60.0, 1) as coverage_min,
       case when t.deliver_pts > 0 then true else false end        as delivery_completed
from t
left join {{ ref('stg_missions') }} m using (mission_id)
