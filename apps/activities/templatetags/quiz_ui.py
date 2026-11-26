"""Display helpers for activity states (labels kept out of the model to avoid migrations)."""
from django import template

register = template.Library()

STATE_LABELS = {"preparing": "準備中", "started": "進行中", "ended": "已結束"}


@register.filter
def state_label(state):
    return STATE_LABELS.get(state, state)
