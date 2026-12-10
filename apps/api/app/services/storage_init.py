"""Wait for S3-compatible storage and initialize the private application bucket."""

from __future__ import annotations

import logging
import time

from botocore.exceptions import BotoCoreError, ClientError

from app.services.storage import ensure_bucket

logger = logging.getLogger(__name__)


def main() -> None:
    """Retry storage setup during Compose startup, then exit for dependency gating."""

    for attempt in range(1, 31):
        try:
            ensure_bucket()
            logger.info("Private object storage bucket is ready.")
            return
        except (BotoCoreError, ClientError):
            if attempt == 30:
                raise
            time.sleep(min(2 + attempt, 10))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    main()
