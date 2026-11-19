from database import counts, all_subscribers, pending_manual_renewals


def dashboard():
    return counts()


def get_all_subscribers():
    return all_subscribers()


def get_pending_payments():
    return pending_manual_renewals()
