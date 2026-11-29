{# Hash of one or more columns: normalised text, NULL-safe, '||' separator, md5. Used for hash keys and hashdiffs. #}
{% macro hash_cols(cols) -%}
md5(upper(concat_ws('||'
    {%- for c in cols %}, coalesce(trim(cast({{ c }} as varchar)), '^^'){% endfor -%}
)))
{%- endmacro %}

{# Business date of the current load. #}
{% macro load_date() -%}
cast(cast('{{ var("base_date") }}' as date) + to_days(cast({{ var("load_day") }} - 1 as integer)) as date)
{%- endmacro %}

{# Source file of the current load day. #}
{% macro raw_file(name) -%}
read_csv('{{ var("raw_dir") }}/day_{{ var("load_day") }}/{{ name }}.csv', header = true, all_varchar = true)
{%- endmacro %}
