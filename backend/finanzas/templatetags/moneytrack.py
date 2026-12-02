from django import template

register=template.Library()

@register.filter
def cop(value):
    try:return '$ {:,.0f} COP'.format(float(value or 0)).replace(',','.')
    except (TypeError,ValueError):return '$ 0 COP'

@register.filter
def get_item(value,key):
    try:return value.get(key,'')
    except AttributeError:return ''
