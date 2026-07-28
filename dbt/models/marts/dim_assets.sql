with a as (select * from {{ ref('stg_assets') }}),
inc as (select asset_id, count(*) as num_incidents from {{ ref('stg_incidents') }} group by 1),
cf as (
    select asset_id, count(*) as num_conflicts from (
        select asset_id_a as asset_id from {{ ref('stg_conflicts') }}
        union all
        select asset_id_b from {{ ref('stg_conflicts') }}
    ) group by 1
)
select a.*, coalesce(inc.num_incidents,0) as num_incidents,
       coalesce(cf.num_conflicts,0) as num_conflicts
from a left join inc using (asset_id) left join cf using (asset_id)
