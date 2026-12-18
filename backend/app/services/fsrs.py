from fsrs import Card, Rating, ReviewLog, Scheduler


def rate_card(card: Card, rating: Rating) -> tuple[Card, ReviewLog]:
    """Rate fsrs card to check when it should be re-studied."""
    scheduler = Scheduler()
    card, review_log = scheduler.review_card(card, rating)
    return card, review_log
