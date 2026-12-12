"""Independent retry policy for interrupted SSH connections."""
def delay(attempt):
    return min(30, 5 * 2 ** min(max(attempt,0),3))

def should_retry(enabled, alive, ever_connected, fatal, clean_exit):
    return enabled and alive and ever_connected and not fatal and not clean_exit
