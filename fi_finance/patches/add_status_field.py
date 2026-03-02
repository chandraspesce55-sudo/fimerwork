"""
This patch has been disabled. The status fields are now defined directly
on the `Adavance Payment Request` DocType JSON so no external migration
is required. Leaving a no-op execute to avoid accidental execution.
"""

def execute():
    # intentionally do nothing - migration disabled in favor of DocType fields
    return
