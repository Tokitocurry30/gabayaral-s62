"""Bounded pages for school-scoped notification directories."""

def inbox_page(queryset, before):
    if before is not None:
        if not before.isascii() or not before.isdecimal() or len(before) > 19:
            raise ValueError("Invalid notification cursor.")
        cursor = int(before)
        if not 0 < cursor <= 9223372036854775807:
            raise ValueError("Invalid notification cursor.")
        queryset = queryset.filter(pk__lt=cursor)
    rows = list(queryset.order_by("-pk")[:101])
    return rows[:100], rows[99].pk if len(rows) > 100 else None
