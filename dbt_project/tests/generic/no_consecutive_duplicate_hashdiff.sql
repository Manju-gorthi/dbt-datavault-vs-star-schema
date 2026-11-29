{% test no_consecutive_duplicate_hashdiff(model, key_column, hashdiff_column, order_column) %}
-- A satellite must only store CHANGES: two consecutive versions of one key never share a hashdiff.
select *
from (
    select {{ key_column }} as k, {{ hashdiff_column }} as h,
           lag({{ hashdiff_column }}) over (partition by {{ key_column }} order by {{ order_column }}) as prev_h
    from {{ model }}
)
where h = prev_h
{% endtest %}
