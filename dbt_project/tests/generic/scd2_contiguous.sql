{% test scd2_contiguous(model, key_column, from_column, to_column) %}
-- Versions of one key must tile the time line: each version ends exactly when the next one starts
-- (no gaps, no overlaps).
select *
from (
    select {{ key_column }} as k, {{ to_column }} as this_to,
           lead({{ from_column }}) over (partition by {{ key_column }} order by {{ from_column }}) as next_from
    from {{ model }}
)
where next_from is not null and next_from <> this_to
{% endtest %}
