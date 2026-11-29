{% test one_current_row_per_key(model, key_column, flag_column) %}
-- Every key has exactly one current version.
select {{ key_column }}, sum(case when {{ flag_column }} then 1 else 0 end) as n_current
from {{ model }}
group by {{ key_column }}
having sum(case when {{ flag_column }} then 1 else 0 end) <> 1
{% endtest %}
