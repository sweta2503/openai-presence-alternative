import os
from dotenv import load_dotenv
load_dotenv()

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger


def run_improvement_engine():
    from evaluation.improvement_engine import generate_suggestions
    suggestions = generate_suggestions()
    print(f"[Scheduler] Generated {len(suggestions)} improvement suggestions")


def run_daily_report():
    from evaluation.session_eval import generate_daily_report
    path = generate_daily_report()
    print(f"[Scheduler] Daily report saved to {path}")


if __name__ == "__main__":
    from storage.db import init_db
    init_db()

    scheduler = BlockingScheduler()

    # Weekly improvement engine — every Sunday at 9am
    scheduler.add_job(run_improvement_engine, CronTrigger(day_of_week="sun", hour=9))

    # Daily report — every day at midnight
    scheduler.add_job(run_daily_report, CronTrigger(hour=0, minute=0))

    print("Scheduler started. Ctrl+C to stop.")
    scheduler.start()
