import re
from django import template

register = template.Library()

@register.filter
def clean_html(value):
    if not value:
        return value
    value = re.sub(r'<span class="ql-cursor">.*?</span>', '', value, flags=re.DOTALL)
    value = re.sub(r'<environment_details>.*?</environment_details>', '', value, flags=re.DOTALL)
    return value
