"""Worker entrypoint: registers the workflows of this project and runs them."""

import asyncio

import mistralai.workflows as workflows

from weekly_report import WeeklyReportWorkflow


async def main() -> None:
    await workflows.run_worker([WeeklyReportWorkflow])


if __name__ == "__main__":
    asyncio.run(main())
