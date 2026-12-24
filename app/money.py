"""Return and deadline arithmetic. Nothing here uses AI."""
from datetime import date, timedelta

PER_YEAR = {"yearly": 1, "half_yearly": 2, "quarterly": 4, "monthly": 12, "single": 1}


def yearly_return(instalment: float, frequency: str, paying_years: int, term_years: int, maturity: float) -> float:
    """Yearly return when instalments are paid at the start of each period
    and one lump sum arrives at the end of the policy term."""
    per_year = PER_YEAR[frequency]
    count = 1 if frequency == "single" else paying_years * per_year
    if min(instalment, count, term_years, maturity) <= 0 or (count - 1) / per_year >= term_years:
        raise ValueError("figures do not describe a savings policy")

    def shortfall(rate: float) -> float:
        paid = sum(instalment * (1 + rate) ** (term_years - i / per_year) for i in range(count))
        return paid - maturity

    low, high = -0.99, 1.0
    if shortfall(low) > 0 or shortfall(high) < 0:
        raise ValueError("return is outside the range we can calculate")
    for _ in range(100):
        middle = (low + high) / 2
        if shortfall(middle) < 0:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def total_paid(instalment: float, frequency: str, paying_years: int) -> float:
    return instalment * (1 if frequency == "single" else paying_years * PER_YEAR[frequency])


def cancel_by(received: date, free_look_days: int, today: date) -> dict:
    last_day = received + timedelta(days=free_look_days)
    return {"last_day": last_day.isoformat(), "days_left": (last_day - today).days, "window_days": free_look_days}
